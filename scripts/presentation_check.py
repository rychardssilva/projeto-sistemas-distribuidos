"""Confere a VPS, o relógio do celular e uma foto original antes da demonstração."""
import argparse
import base64
from datetime import datetime
import hashlib
import json
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
import requests
from common.domain import utcnow, timestamp
from scripts.support import ROOT, config as app_config, api_token


def remote_check(payload, docker_environment=None):
    command=['docker','compose','exec','-T']
    for key,value in (docker_environment or {}).items():
        if key not in ('INFLUX_CONFIG','INFLUX_TOKEN_FILE','SENSOR_CONFIG'): raise ValueError('Configuração de execução inválida')
        command+=['-e',key+'='+str(value)]
    command+=['measurements','python','-m','integrations.presentation_check']
    result=subprocess.run(command,cwd=ROOT,input=json.dumps(payload).encode('utf-8'),capture_output=True)
    if result.returncode:
        raise RuntimeError('Não foi possível executar o diagnóstico no Docker. Inicie os serviços e reconstrua a imagem de medições após atualizar o projeto.')
    try: return json.loads(result.stdout.decode('utf-8'))
    except (ValueError,UnicodeError): raise RuntimeError('O diagnóstico não retornou um relatório válido. Confira os serviços Docker.') from None


def phone_instant(value):
    try: instant=datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError: instant=datetime.strptime(value,'%d/%m/%Y %H:%M:%S')
    if instant.tzinfo is None: instant=instant.replace(tzinfo=ZoneInfo('America/Sao_Paulo'))
    return instant.isoformat()


def add(report,code,status,message):
    report['checks'].append({'code':code,'status':status,'message':message})


def test_photo_flow(report, data, env, wait_seconds=90, refresh=None):
    if not report.get('connection_ready') or not report.get('photo_valid') or any(check['status']=='erro' for check in report['checks']):
        add(report,'upload','pendente','Envio não realizado: resolva os erros de acesso ou da foto antes de testar o fluxo completo.')
        return
    if not report.get('collector_enabled') or report.get('view')!='real':
        add(report,'upload','pendente','Envio não realizado: ative a coleta real para evitar associação com simulações. Use python -m scripts.configure_vps --activate.')
        return
    address=urlsplit(env.get('PUBLIC_URL',''))
    if address.scheme not in ('http','https') or not address.hostname or address.username or address.password or address.query or address.fragment:
        add(report,'login','erro','PUBLIC_URL deve ser um endereço HTTP/HTTPS válido, sem credenciais ou parâmetros.')
        return
    try: token=api_token(env)
    except Exception:
        add(report,'login','erro','Não foi possível entrar como operador. Confira as contas iniciais, o Auth e PUBLIC_URL; nenhuma senha foi incluída no relatório.')
        return
    base=env['PUBLIC_URL'].rstrip('/');session=requests.Session()
    session.headers['Authorization']='Bearer '+token
    site=report['site_id'];key='presentation-'+hashlib.sha256((site+'\0'+report['photo']['sha256']).encode()).hexdigest()
    try:
        response=session.post(base+'/api/midia/images',headers={'Idempotency-Key':key},data={'site_id':site,'source':'own_photo'},files={'image':('original-da-camera',data,report['photo']['mime'])},timeout=(5,30),allow_redirects=False)
        if response.status_code not in (200,201):
            message=f'Envio recusado (HTTP {response.status_code}). Confira perfil, local cadastrado, formato e metadados da foto.'
            if response.status_code==409: message+=' Se este ensaio já foi excluído, tire outra foto original ou faça um novo envio pela interface.'
            add(report,'upload','erro',message)
            return
        photo=response.json();image_id=photo['image_id']
        import uuid
        uuid.UUID(image_id)
        report['uploaded_photo']={'image_id':image_id,'page':base+'/images/'+image_id}
        if photo.get('captured_at_source')!='exif' or timestamp(photo['captured_at'])!=timestamp(report['photo']['captured_at']):
            add(report,'upload','erro','A captura salva não corresponde ao EXIF original. A foto foi preservada para investigação.')
            return
        add(report,'upload','ok','Original enviado pelo Nginx com OAuth de operador; captura EXIF preservada. A foto permanece disponível no programa.')
        job=session.post(base+'/api/analises/jobs',json={'image_id':image_id},timeout=(5,30),allow_redirects=False)
        if job.status_code not in (200,202):
            add(report,'analysis','erro',f'Não foi possível agendar a análise (HTTP {job.status_code}). Confira API e worker de análises.')
            return
        job_id=job.json()['job_id'];uuid.UUID(job_id)
        report['uploaded_photo']['job_id']=job_id
        deadline=time.monotonic()+wait_seconds
        matched=None;analysis=None
        while True:
            association=session.get(base+'/api/medicoes/nearest',params={'site_id':site,'captured_at':photo['captured_at'],'window':600},timeout=(5,15),allow_redirects=False)
            if association.status_code==200:
                candidate=association.json();measurement=candidate.get('measurement')
                if measurement:
                    if measurement.get('source') not in ('influxdb','sensor_http','sensor_mqtt') or abs(candidate['delta_ms'])>600000 or measurement['meta']['site_id']!=site:
                        add(report,'local_association','erro','A associação retornada não é uma leitura real do mesmo local dentro de dez minutos. Confira a configuração da fonte.')
                        return
                    matched=candidate
            state=session.get(base+'/api/analises/jobs/'+job_id,timeout=(5,15),allow_redirects=False)
            if state.status_code==200:
                analysis=state.json()
                if analysis.get('status')=='failed': break
            if matched and analysis and analysis.get('status')=='succeeded': break
            if time.monotonic()>=deadline: break
            time.sleep(min(2,max(0,deadline-time.monotonic())))
        if matched:
            report['local_association']={'measurement_id':matched['measurement']['measurement_id'],'delta_ms':matched['delta_ms']}
            expected=report.get('remote_association',{}).get('measurement_id')
            if refresh and matched['measurement']['measurement_id']!=expected:
                updated=refresh()
                expected=updated.get('remote_association',{}).get('measurement_id')
                flow_checks=[check for check in report['checks'] if check['code'] in ('upload','analysis','local_association','login','flow')]
                report.update({key:value for key,value in updated.items() if key not in ('checks','status')})
                report['checks']=updated['checks']+flow_checks
            if expected==matched['measurement']['measurement_id']:
                add(report,'local_association','ok','A foto foi associada no programa à mesma leitura real conferida pelo diagnóstico, dentro de dez minutos.')
            else:
                add(report,'local_association','pendente','Existe associação real local, mas ela ainda não foi confirmada pelo diagnóstico. Uma nova leitura pode ter chegado; execute novamente.')
        else: add(report,'local_association','pendente','Foto salva, mas a leitura real ainda não chegou à associação local. Confira o coletor e aguarde a próxima leitura do sensor, cuja cadência é de dez minutos.')
        if analysis and analysis.get('status')=='succeeded':
            result=analysis.get('result',{})
            report['analysis']={'status':'succeeded','objects_count':len(result.get('detections',[])),'ocr_executed':bool(result.get('ocr_executed')),'has_text':bool(result.get('ocr',{}).get('normalized'))}
            add(report,'analysis','ok',f'Análise concluída: {len(result.get("detections",[]))} objetos-alvo. Não encontrar objeto ou texto também é um resultado válido.')
        elif analysis and analysis.get('status')=='failed': add(report,'analysis','erro','A análise falhou. Consulte a foto e os logs do analysis-worker; o arquivo permanece salvo.')
        else: add(report,'analysis','pendente','A análise ainda não terminou. Confira o worker e atualize a página da foto.')
    except (requests.RequestException,ValueError,KeyError,TypeError): add(report,'flow','erro','Não foi possível concluir o fluxo pela API. Confira Nginx, APIs, conectividade e logs; o diagnóstico não remove fotos nem leituras.')
    finally: session.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--photo',help='Arquivo JPEG/PNG original da câmera, com data EXIF.')
    parser.add_argument('--phone-time',help='Horário atual exibido no celular: AAAA-MM-DDTHH:MM:SS. Sem deslocamento, usa Rio de Janeiro.')
    parser.add_argument('--site',help='Identificador do local escolhido para a foto; padrão: configuração da demonstração.')
    parser.add_argument('--hours',type=int,default=24,help='Horas anteriores consultadas; de 1 a 720.')
    parser.add_argument('--upload',action='store_true',help='Envia a foto original como operador e confere associação e análise. A foto fica no sistema.')
    parser.add_argument('--wait',type=int,default=90,help='Espera máxima da coleta/análise em segundos; de 0 a 900.')
    args=parser.parse_args()
    if not 1<=args.hours<=720 or not 0<=args.wait<=900: parser.error('Use --hours entre 1 e 720 e --wait entre 0 e 900.')
    if args.upload and not args.photo: parser.error('--upload exige --photo com um original da câmera.')
    payload={'hours':args.hours,'site':args.site,'phone_observed_at':utcnow().isoformat()}
    data=None
    try:
        if args.phone_time: payload['phone_time']=phone_instant(args.phone_time)
        if args.photo:
            path=Path(args.photo)
            if path.stat().st_size>10*1024*1024: raise ValueError('Foto acima de 10 MiB. Use um original dentro do limite do sistema.')
            data=path.read_bytes();payload['photo_b64']=base64.b64encode(data).decode('ascii')
        report=remote_check(payload)
        if args.upload: test_photo_flow(report,data,app_config(),args.wait,refresh=lambda:remote_check(payload))
    except (OSError,ValueError,RuntimeError):
        report={'checks':[{'code':'local','status':'erro','message':'Confira o arquivo da foto, horário informado e serviços Docker. O comando deve ser executado na pasta do projeto com Python 3.12.'}]}
    statuses={check['status'] for check in report['checks']}
    report['status']='erro' if 'erro' in statuses else 'pendente' if 'pendente' in statuses else 'ok'
    report['mode']='full' if args.upload else 'readonly'
    report['flow_verified']=bool(args.upload and report['status']=='ok' and report.get('analysis',{}).get('status')=='succeeded' and report.get('local_association'))
    output=ROOT/'.local/verificacoes/apresentacao';output.mkdir(parents=True,exist_ok=True)
    (output/'ultimo-diagnostico.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    labels={'ok':'OK','aviso':'ATENÇÃO','pendente':'PENDENTE','erro':'ERRO'}
    print('\nConferência da apresentação\n')
    print('Modo: '+('envio, associação e análise da foto.' if args.upload else 'consulta e conferência; nenhuma foto é enviada.')+'\n')
    if report.get('clock_reference_at'):
        reference=timestamp(report['clock_reference_at']).astimezone(ZoneInfo('America/Sao_Paulo'))
        print('Referência do computador no início do teste: '+reference.strftime('%d/%m/%Y %H:%M:%S')+'\n')
    for check in report['checks']: print(f'[{labels[check["status"]]}] {check["message"]}')
    if report.get('uploaded_photo'): print('\nFoto no sistema: '+report['uploaded_photo']['page'])
    print('\nResultado: '+labels[report['status']])
    print('Relatório privado: .local/verificacoes/apresentacao/ultimo-diagnostico.json')
    print('Um resultado OK comprova este ensaio; não garante disponibilidade futura da VPS ou precisão de toda leitura OCR.')
    return {'ok':0,'erro':1,'pendente':2}[report['status']]


if __name__=='__main__':raise SystemExit(main())
