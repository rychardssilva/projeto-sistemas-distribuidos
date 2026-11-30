"""Diagnóstico das entradas do sensor e da consulta alternativa ao InfluxDB remoto."""
import base64
import csv
import hashlib
import io
import json
import os
import re
import sys
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from common.domain import correlate, timestamp, utcnow
from common.photo_metadata import camera_capture
from integrations.influxdb import MAX_RESPONSE_BYTES, flux_query, parse_readings, validate_config


class DiagnosticError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def request_error(error):
    if isinstance(error, requests.exceptions.SSLError): return 'tls', 'Certificado HTTPS recusado. Confira o certificado da VPS; não desative sua verificação.'
    if isinstance(error, requests.Timeout): return 'timeout', 'A VPS não respondeu no tempo esperado. Confira rede, endereço e disponibilidade.'
    return 'network', 'Não foi possível alcançar a VPS a partir do Docker. Confira endereço, porta, rede e firewall.'


def query_csv(config, token, query):
    try:
        response=requests.post(config['url'].rstrip('/')+'/api/v2/query',params={'org':config['org']},headers={'Authorization':'Token '+token,'Content-Type':'application/vnd.flux','Accept':'application/csv'},data=query.encode('utf-8'),timeout=(5,30),stream=True,allow_redirects=False)
    except requests.RequestException as error:
        raise DiagnosticError(*request_error(error)) from None
    try:
        status=response.status_code
        if status!=200:
            code,message={401:('credentials','Acesso recusado: confira token e organização.'),403:('permissions','O token não permite esta consulta. Peça acesso de leitura ao bucket.'),404:('bucket','Organização ou bucket não encontrado/acessível. Confira os nomes e as permissões.'),400:('query','Consulta recusada. Confira bucket, organização e compatibilidade com Flux/InfluxDB 2.')}.get(status,('server','A VPS recusou a consulta. Confira o serviço InfluxDB e o endereço informado.'))
            raise DiagnosticError(code,message+f' HTTP {status}.')
        content=bytearray()
        for chunk in response.iter_content(64*1024):
            content.extend(chunk)
            if len(content)>MAX_RESPONSE_BYTES: raise DiagnosticError('response_limit','Consulta muito grande. Reduza o período com --hours.')
        return content.decode('utf-8-sig')
    except requests.RequestException as error:
        raise DiagnosticError(*request_error(error)) from None
    finally: response.close()


def records(text):
    header=None;result=[]
    for row in csv.reader(io.StringIO(text)):
        if not row or not any(row) or row[0].startswith('#'): continue
        if '_field' in row or '_measurement' in row: header=row;continue
        if header is None or len(header)!=len(row): raise DiagnosticError('csv','Resposta CSV incompatível. Confira InfluxDB 2 e a consulta Flux.')
        result.append(dict(zip(header,row)))
    return result


def add(report,code,status,message):
    report['checks'].append({'code':code,'status':status,'message':message})


def finish(report):
    statuses={check['status'] for check in report['checks']}
    report['status']='erro' if 'erro' in statuses else 'pendente' if 'pendente' in statuses else 'ok'
    return report


def diagnose_received(config, sensor, report, now, photo_at, hours):
    """Confere dados já recebidos; não pressupõe banco na VPS."""
    from services.measurements.store import InfluxStore
    report.update(input_mode=sensor['mode'], collector_enabled=bool(sensor.get('enabled')), view=config.get('view', 'all'))
    if report['view'] != 'real': add(report, 'view', 'pendente', 'Ative o modo real com python -m scripts.configure_sensor; simulações não validam a apresentação.')
    try:
        rows = InfluxStore().readings((now-timedelta(hours=hours)).isoformat(), (now+timedelta(days=1)).isoformat())
        rows = [row for row in rows if row['source'] == 'sensor_' + sensor['mode']]
        report['connection_ready'] = True
        add(report, 'local_influx', 'ok', 'Nosso InfluxDB responde. As leituras recebidas ficam armazenadas nele, sem exigir banco na VPS.')
        add(report, 'transport', 'aviso', 'Modo ' + sensor['mode'] + ': o acesso da VPS até a entrada só é comprovado quando uma leitura real chega. O diagnóstico local não comprova firewall ou túnel remoto.')
        if not rows:
            add(report, 'readings', 'pendente', 'Nenhuma leitura real recebida no período. Confira o envio HTTP ou a assinatura MQTT; aguarde o sensor.')
            return finish(report)
        report['data_ready'] = True
        latest = max(rows, key=lambda row: timestamp(row['captured_at']))
        report['latest_reading'] = {**{key: latest[key] for key in ('captured_at', 'temperature_c', 'humidity_pct', 'pressure_hpa')}, **latest['meta']}
        age = (now-timestamp(latest['captured_at'])).total_seconds(); report['latest_age_seconds'] = round(age, 1)
        add(report, 'freshness', 'ok' if -120 <= age <= 900 else 'pendente', f'Última medição recebida: {latest["captured_at"]}; idade {age:.0f} segundos. Confira os relógios se estiver no futuro ou sem atualização.')
        sites = sorted({row['meta']['site_id'] for row in rows}); report['sites_found'] = sites
        add(report, 'site', 'ok' if report['site_id'] in sites else 'pendente', 'Local escolhido: ' + report['site_id'] + '. Locais recebidos: ' + ', '.join(sites))
        if photo_at:
            match = correlate(rows, report['site_id'], photo_at, window=600)
            report['remote_association'] = {'measurement_id': match['measurement']['measurement_id'] if match['measurement'] else None, 'delta_ms': match['delta_ms'], 'window_seconds': 600}
            add(report, 'association', 'ok' if match['measurement'] else 'pendente', 'Foto e leitura recebida do mesmo local dentro de dez minutos.' if match['measurement'] else 'Aguardando leitura do mesmo local até dez minutos antes/depois da foto.')
    except Exception:
        add(report, 'local_influx', 'erro', 'Não foi possível consultar nosso InfluxDB. Confira serviço, credencial interna e configuração.')
    return finish(report)


def diagnose(config, token, payload=None, now=None, sensor=None):
    payload=payload or {};now=now or utcnow()
    report={'checked_at':now.isoformat(),'clock_reference_at':payload.get('phone_observed_at',now.isoformat()),'checks':[],'connection_ready':False,'data_ready':False,'photo_valid':False,'site_id':payload.get('site') or config.get('default_site','demonstracao') if isinstance(config,dict) else 'demonstracao'}
    photo_at=None
    if payload.get('photo_b64'):
        try:
            data=base64.b64decode(payload['photo_b64'],validate=True)
            from services.media.app import validate_image
            mime=validate_image(data)
            metadata=camera_capture(data)
            if not metadata: raise ValueError('Data EXIF ausente')
            photo_at=metadata['captured_at']
            report.update(photo_valid=True,photo={'captured_at':photo_at.isoformat(),'sha256':hashlib.sha256(data).hexdigest(),'mime':mime,'camera_offset_present':metadata['camera_offset_present']})
            add(report,'photo','ok','Foto válida; data original obtida do EXIF: '+photo_at.astimezone(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M:%S'))
            if not metadata['camera_offset_present']: add(report,'photo_timezone','aviso','O EXIF não informa deslocamento de horário. Foi aplicada a regra do sistema: horário do Rio de Janeiro. Confira o ajuste do celular.')
            age=(now-photo_at).total_seconds()
            if age < -120: add(report,'photo_future','pendente','A captura aparece no futuro em relação ao computador. Confira os relógios; a data não será corrigida automaticamente.')
        except Exception:
            add(report,'photo','erro','Foto inválida ou sem data EXIF utilizável. Use o JPEG original da câmera, até 10 MiB e 20 MP; não use print ou cópia comprimida.')
    else: add(report,'photo','pendente','Foto original ainda não conferida. Use --photo com o arquivo da câmera.')
    if payload.get('phone_time'):
        try:
            phone=timestamp(payload['phone_time'])
            reference=timestamp(payload.get('phone_observed_at',now.isoformat()))
            delta=(phone-reference).total_seconds();report['phone_delta_seconds']=round(delta,1)
            add(report,'phone_clock','ok' if abs(delta)<=120 else 'pendente',f'Diferença entre o horário informado do celular e o computador: {delta:+.0f} segundos. '+('Dentro da margem de conferência.' if abs(delta)<=120 else 'Confira data, hora e ajuste automático dos aparelhos.'))
        except (ValueError,TypeError): add(report,'phone_clock','erro','Horário do celular inválido. Informe data e hora completas.')
    else: add(report,'phone_clock','pendente','Relógio atual do celular não informado. Confira manualmente ou use --phone-time.')
    if sensor and sensor.get('enabled') and sensor.get('mode') in ('http', 'mqtt'):
        report['site_id'] = payload.get('site') or sensor.get('default_site', 'demonstracao')
        try:
            hours = int(payload.get('hours', 24))
            if not 1 <= hours <= 720: raise ValueError('Período inválido')
        except (ValueError, TypeError):
            add(report, 'period', 'erro', 'Use de 1 a 720 horas.'); return finish(report)
        return diagnose_received(config, sensor, report, now, photo_at, hours)
    try:
        validate_config(config)
        hours=int(payload.get('hours',24))
        if not 1<=hours<=720: raise ValueError('Período inválido')
    except (ValueError,TypeError,KeyError):
        add(report,'config','erro','Configuração inválida. Confira endereço, organização, bucket, measurement, campos, tags e unidade de pressão em influx.json.')
        return finish(report)
    if not token:
        add(report,'credentials','pendente','Entrada ainda não configurada. Escolha python -m scripts.configure_sensor para HTTP, MQTT ou escrita direta. Use configure_vps somente se houver um InfluxDB remoto disponível.')
        return finish(report)
    report['collector_enabled']=bool(config.get('enabled'));report['view']=config.get('view','all')
    if not config.get('enabled'): add(report,'collector','pendente','Coletor pausado. Para receber leituras no programa, execute python -m scripts.configure_vps --activate após conferir o acesso.')
    elif config.get('view')!='real': add(report,'collector','pendente','A visualização ainda inclui simulações. Ative a configuração real antes de validar a apresentação.')
    else: add(report,'collector','ok','Coleta habilitada e visualização configurada para leituras reais.')
    try:
        health=requests.get(config['url'].rstrip('/')+'/health',timeout=(5,10),allow_redirects=False)
        try:
            if health.status_code==200:
                body=health.json();version=str(body.get('version') or '') if isinstance(body,dict) else ''
                if version:
                    report['server_version']=version[:40]
                    add(report,'version','ok' if re.match(r'^v?2\.',version,re.IGNORECASE) else 'erro','Versão informada pelo servidor: '+version[:40]+'. É esperado InfluxDB 2 OSS.')
                else: add(report,'version','aviso','O servidor não divulga a versão no health. A compatibilidade será conferida pela consulta Flux.')
                server_date=health.headers.get('Date')
                if server_date:
                    try:
                        delta=(parsedate_to_datetime(server_date)-utcnow()).total_seconds()
                        report['server_clock_delta_seconds']=round(delta,1)
                        add(report,'server_clock','aviso' if abs(delta)>120 else 'ok',f'Diferença observada no relógio HTTP do servidor/proxy: {delta:+.0f} segundos. Isso não comprova o relógio do sensor.')
                    except (ValueError,TypeError,OverflowError): add(report,'server_clock','aviso','O horário HTTP do servidor/proxy não pôde ser interpretado. Confira os relógios manualmente.')
                else: add(report,'server_clock','aviso','O servidor/proxy não informou horário HTTP. Confira os relógios manualmente.')
            else: add(report,'health','aviso','Health não disponível. A consulta autenticada será usada para conferir o acesso.')
        finally: health.close()
    except (requests.RequestException,ValueError,TypeError): add(report,'health','aviso','Não foi possível obter os detalhes do health. Tentando a consulta autenticada.')
    # Inclui o dia seguinte apenas no diagnóstico para detectar relógios de sensor adiantados.
    start=(now-timedelta(hours=hours)).isoformat();stop=(now+timedelta(days=1)).isoformat();quote=json.dumps
    base=f'from(bucket: {quote(config["bucket"])}) |> range(start: time(v: {quote(start)}), stop: time(v: {quote(stop)}))'
    try:
        sample=records(query_csv(config,token,base+' |> keep(columns: ["_measurement", "_field", "_time"]) |> group() |> limit(n: 1)'))
        report['connection_ready']=True
        add(report,'access','ok','Consulta autenticada aceita: organização, token e acesso de leitura ao bucket funcionam a partir do Docker.')
        fields=records(query_csv(config,token,base+' |> filter(fn: (r) => r._measurement == '+quote(config['measurement'])+') |> drop(columns: ["_value"]) |> group(columns: ["_field"]) |> limit(n: 1)'))
        names=sorted({row['_field'] for row in fields});report['fields_found']=names
        if not names:
            add(report,'fields','pendente','Sem dados do measurement no período. '+('O bucket contém outros dados; confira o nome do measurement e o período.' if sample else 'O sensor pode ainda não ter produzido a primeira leitura.'))
            return finish(report)
        missing=sorted(set(config['fields'].values())-set(names))
        if missing:
            add(report,'fields','erro','Campos obrigatórios ausentes: '+', '.join(missing)+'. Encontrados: '+', '.join(names)+'. Ajuste o mapeamento antes da apresentação.')
            return finish(report)
        tags=sorted({key for row in fields for key in row if key and not key.startswith('_') and key not in ('result','table')})
        report['tags_found']=tags
        add(report,'tags','ok' if all(key in tags for key in config['tags'].values()) else 'aviso','Tags encontradas: '+(', '.join(tags) if tags else 'nenhuma')+'. Se as tags configuradas estiverem ausentes, serão usados o local e o sensor padrão; confira se há apenas um sensor sem identificação.')
        add(report,'fields','ok','Temperatura, umidade e pressão encontradas. Unidade de pressão configurada: '+config['pressure_unit']+'. RSSI é opcional.')
        rows=parse_readings(query_csv(config,token,flux_query(config,start,stop)),{**config,'allow_partial':True})
        if not rows:
            add(report,'readings','pendente','Há campos, mas nenhuma leitura ambiental completa no mesmo instante/local/sensor. Aguarde ou confira a estrutura dos dados.')
            return finish(report)
        report['data_ready']=True
        latest=max(rows,key=lambda row:timestamp(row['captured_at']))
        age=(now-timestamp(latest['captured_at'])).total_seconds()
        report['latest_reading']={key:latest[key] for key in ('captured_at','site_id','sensor_id','temperature_c','humidity_pct','pressure_hpa')}
        report['latest_age_seconds']=round(age,1)
        add(report,'readings','ok',f'{len(rows)} leituras completas e valores ambientais válidos; pressão convertida para hPa quando necessário.')
        local_time=timestamp(latest['captured_at']).astimezone(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M:%S')
        add(report,'latest','ok',f'Leitura mais recente: {local_time} | {latest["temperature_c"]} °C | {latest["humidity_pct"]} % | {latest["pressure_hpa"]} hPa.')
        add(report,'freshness','pendente' if age < -120 or age > 900 else 'ok',f'Idade da leitura mais recente: {age:.0f} segundos. '+('Aparece no futuro; confira relógios e interpretação dos horários.' if age < -120 else 'Sem atualização recente; confira sensor e cadência de dez minutos.' if age>900 else 'Compatível com a cadência esperada de dez minutos.'))
        sites=sorted({row['site_id'] for row in rows});report['sites_found']=sites
        if report['site_id'] not in sites: add(report,'site','pendente','Não há leitura para o local escolhido. Locais encontrados: '+', '.join(sites)+'. Use --site com o local correto; não misture sensores.')
        else: add(report,'site','ok','Local para a foto: '+report['site_id']+'. Sem tags externas, são usados os identificadores padrão configurados.')
        if photo_at:
            normalized=[{**row,'meta':{'site_id':row['site_id'],'sensor_id':row['sensor_id']},'measurement_id':row['capture_id']} for row in rows]
            match=correlate(normalized,report['site_id'],photo_at,window=600)
            report['remote_association']={'measurement_id':match['measurement']['measurement_id'] if match['measurement'] else None,'delta_ms':match['delta_ms'],'window_seconds':600}
            add(report,'association','ok' if match['measurement'] else 'pendente','Foto e leitura do mesmo local dentro da janela de dez minutos.' if match['measurement'] else 'Ainda não há leitura deste local até dez minutos antes/depois da foto. Aguarde a leitura ou confira local e relógios; a data não será alterada.')
    except DiagnosticError as error: add(report,error.code,'erro',error.message)
    except (ValueError,KeyError,TypeError,csv.Error): add(report,'data','erro','Dados incompatíveis: confira tags, site_map, números, horários e unidade Pa/hPa. Nenhuma leitura foi inventada ou corrigida automaticamente.')
    return finish(report)


def main():
    try:
        payload=json.load(sys.stdin)
        path=Path(os.getenv('INFLUX_CONFIG','/config/influx.json'))
        config=json.loads(path.read_text(encoding='utf-8'))
        token_path=Path(os.getenv('INFLUX_TOKEN_FILE','/config/influx-token'))
        token=token_path.read_text(encoding='utf-8').strip() if token_path.is_file() else os.getenv('INFLUX_TOKEN','')
        sensor_path=Path(os.getenv('SENSOR_CONFIG','/config/sensor.json'))
        sensor=json.loads(sensor_path.read_text(encoding='utf-8')) if sensor_path.is_file() else None
        report=diagnose(config,token,payload,sensor=sensor)
    except Exception:
        report=finish({'checks':[{'code':'config','status':'erro','message':'Não foi possível ler a configuração ou executar o diagnóstico. Confira os arquivos locais e o Docker.'}],'connection_ready':False,'data_ready':False,'photo_valid':False})
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
