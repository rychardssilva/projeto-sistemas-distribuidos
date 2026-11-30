"""Escolhe a forma de conexão do sensor sem exigir banco do professor."""
import argparse
import copy
import getpass
import json
import ipaddress
import secrets
import subprocess
from integrations.sensor_input import DEFAULT_CONFIG
from scripts.configure_vps import save_config
from scripts.support import ROOT


def ask(label, current):
    return input(f'{label} [{current}]: ').strip() or current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('http', 'mqtt', 'influx-write', 'influx-pull'))
    parser.add_argument('--pause', action='store_true', help='Pausa as entradas e a coleta sem apagar leituras.')
    parser.add_argument('--bind-address', default=None, help='IP local para publicar a entrada. Padrão inicial: 127.0.0.1; use um IP da rede para acesso autorizado.')
    parser.add_argument('--port', type=int, default=None, help='Porta local da entrada; padrão inicial 8088.')
    args = parser.parse_args()
    if args.bind_address is not None:
        try:
            address = ipaddress.ip_address(args.bind_address)
            if address.version != 4: raise ValueError('IPv4 obrigatório')
        except ValueError: parser.error('--bind-address exige IPv4 local, como 127.0.0.1 ou 192.168.1.10.')
    if args.port is not None and not 1 <= args.port <= 65535: parser.error('--port deve estar entre 1 e 65535.')
    directory = ROOT / '.local'; directory.mkdir(exist_ok=True)
    path = directory / 'sensor.json'
    config = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else copy.deepcopy(DEFAULT_CONFIG)
    influx_path = directory / 'influx.json'
    if not influx_path.is_file(): raise SystemExit('Prepare a instalação primeiro com python scripts/configure.py.')
    influx = json.loads(influx_path.read_text(encoding='utf-8'))
    if args.pause:
        config['enabled'] = False; influx.update(enabled=False, view='all')
        save_config(path, config); save_config(influx_path, influx)
        print('Entrada e coleta pausadas. Leituras preservadas; os serviços e a porta podem ser desligados com docker compose stop sensor-entry sensor-input mqtt-sensor.')
        return
    mode = args.mode or ask('Modo: http, mqtt, influx-write ou influx-pull', config['mode'])
    if mode not in ('http', 'mqtt', 'influx-write', 'influx-pull'): raise SystemExit('Modo inválido.')
    if mode == 'influx-pull':
        config.update(mode=mode, enabled=False); save_config(path, config)
        influx.update(enabled=False, view='all'); save_config(influx_path, influx)
        print('Use python -m scripts.configure_vps --prepare-only para a alternativa em que existe InfluxDB remoto.')
        return
    from common.sites import normalize_site_id
    config['default_site'] = normalize_site_id(ask('Local padrão quando o sensor não informar local', config['default_site']))
    config['default_sensor'] = ask('Sensor padrão quando não houver identificação', config['default_sensor'])
    if not 1 <= len(config['default_sensor']) <= 100: raise SystemExit('Sensor padrão deve ter até 100 caracteres.')
    config['pressure_unit'] = ask('Unidade de pressão: Pa ou hPa', config['pressure_unit'])
    if config['pressure_unit'] not in ('Pa', 'hPa'): raise SystemExit('Unidade deve ser Pa ou hPa.')
    for key in config['fields']: config['fields'][key] = ask('Nome do campo ' + key, config['fields'][key])
    if len(set(config['fields'].values())) != 3: raise SystemExit('Os três campos devem ser diferentes.')
    if mode in ('http', 'mqtt'):
        config['timestamp_field'] = ask('Campo com horário da medição', config['timestamp_field'])
        config['timestamp_unit'] = ask('Formato do horário: iso, s ou ms', config['timestamp_unit'])
        if config['timestamp_unit'] not in ('iso', 's', 'ms'): raise SystemExit('Formato de horário inválido.')
    if mode == 'http':
        token_path = directory / 'sensor-token'
        if not token_path.is_file(): token_path.write_text(secrets.token_urlsafe(48), encoding='utf-8')
        print('Credencial técnica privada: .local/sensor-token. Use Authorization: Bearer <conteúdo do arquivo>. Não use a senha do operador.')
    elif mode == 'mqtt':
        mqtt = config['mqtt']
        mqtt['host'] = ask('Endereço do broker, sem mqtt://', mqtt['host'])
        if not mqtt['host'] or '/' in mqtt['host']: raise SystemExit('Informe o nome/IP do broker sem protocolo ou caminho.')
        tls = ask('Usar TLS? sim/nao', 'sim' if mqtt.get('tls', True) else 'nao')
        if tls not in ('sim', 'nao'): raise SystemExit('Responda sim ou nao para TLS.')
        mqtt['tls'] = tls == 'sim'
        mqtt['port'] = int(ask('Porta do broker', 8883 if mqtt['tls'] else 1883))
        if not 1 <= mqtt['port'] <= 65535: raise SystemExit('Porta inválida.')
        mqtt['topic'] = ask('Tópico MQTT fornecido pelo professor', mqtt['topic'])
        mqtt['username'] = input('Usuário MQTT (vazio se não houver): ').strip()
        mqtt['client_id'] = 'observatorio-' + secrets.token_hex(6)
        password = getpass.getpass('Senha MQTT (vazio se não houver): ')
        (directory / 'mqtt-password').write_text(password, encoding='utf-8')
    elif mode == 'influx-write':
        result = subprocess.run(['docker', 'compose', 'exec', '-T', 'measurements', 'python', '-m', 'integrations.provision_sensor'], cwd=ROOT, capture_output=True)
        if result.returncode: raise SystemExit('Não foi possível criar o bucket/credencial. Inicie o InfluxDB e atualize a imagem measurements.')
        access = json.loads(result.stdout)
        save_config(directory / 'sensor-influx-access.json', access)
        print('Credencial somente de escrita: .local/sensor-influx-access.json. Compartilhe apenas com quem configura o sensor.')
        influx.update(url='http://influxdb:8086', org=access['organization'], bucket=access['bucket'], measurement=ask('Measurement enviado pelo sensor', 'measurements'),
                      fields=config['fields'], pressure_unit=config['pressure_unit'], default_site=config['default_site'], default_sensor=config['default_sensor'], site_map=config.get('site_map', {}),
                      tags={'site': config.get('site_field', 'site_id'), 'sensor': config.get('sensor_field', 'sensor_id')}, rssi_field=config.get('rssi_field', 'rssi'), enabled=True)
        # O coletor usa uma credencial interna; o sensor recebe somente a de escrita restrita.
        from scripts.support import config as installation
        (directory / 'influx-token').write_text(installation()['LOCAL_INFLUX_TOKEN'], encoding='utf-8')
    config.update(mode=mode, enabled=True)
    influx.update(view='real', enabled=mode == 'influx-write')
    save_config(path, config); save_config(influx_path, influx)
    if args.bind_address is not None or args.port is not None:
        env_path = ROOT / '.env'
        lines = env_path.read_text(encoding='utf-8').splitlines()
        updates = {}
        if args.bind_address is not None: updates['SENSOR_BIND'] = args.bind_address
        if args.port is not None: updates['SENSOR_PORT'] = str(args.port)
        lines = [line for line in lines if not any(line.startswith(key + '=') for key in updates)]
        env_path.write_text('\n'.join(lines + [key + '=' + value for key, value in updates.items()]) + '\n', encoding='utf-8')
    print('Modo salvo: ' + mode + '. Nenhuma leitura foi fabricada; aguarde uma medição do sensor.')
    print('Iniciar entradas: docker compose --profile sensor up -d sensor-input mqtt-sensor sensor-entry')
    print('Conferir: python -m scripts.presentation_check')
    print('Confira SENSOR_BIND/SENSOR_PORT no .env. O padrão é localhost:8088. Veja docs/CONEXAO_SENSOR.md para rede ou túnel da VPS.')


if __name__ == '__main__': main()
