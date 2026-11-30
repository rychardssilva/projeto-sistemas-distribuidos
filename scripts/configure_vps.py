"""Configura a conexão da apresentação sem colocar credenciais no código ou no Git."""
import getpass
import argparse
import json
from pathlib import Path
from integrations.influxdb import validate_config
from common.sites import normalize_site_id

ROOT=Path(__file__).resolve().parents[1]

def save_config(path,config):
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temporary.replace(path)


def pause_other_inputs(directory):
    path=directory/'sensor.json'
    if path.is_file():
        config=json.loads(path.read_text(encoding='utf-8'))
        config['enabled']=False
        save_config(path,config)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--pause',action='store_true',help='Pausa a coleta e volta a mostrar todos os dados locais.')
    mode.add_argument('--prepare-only',action='store_true',help='Salva o acesso sem iniciar a coleta; permite conferir antes de ativar.')
    mode.add_argument('--activate',action='store_true',help='Ativa uma configuração já salva, sem pedir novamente o token.')
    args=parser.parse_args()
    path = ROOT/'.local/influx.json'
    config = json.loads(path.read_text(encoding='utf-8'))
    if args.pause:
        config.update(enabled=False,view='all')
        save_config(path,config)
        print('Coleta pausada; leituras reais preservadas. Visualização de dados reais e simulados habilitada.')
        return
    if args.activate:
        validate_config(config)
        token_file=path.parent/'influx-token'
        if not token_file.is_file() or not token_file.read_text(encoding='utf-8').strip(): raise SystemExit('Configure primeiro o acesso com python -m scripts.configure_vps --prepare-only.')
        config.update(enabled=True,view='real');save_config(path,config)
        pause_other_inputs(path.parent)
        print('Coleta ativada. Confirme o acesso com python -m scripts.presentation_check.')
        return
    for key, label in [('url','Endereço HTTP/HTTPS da VPS'),('org','Organização'),('bucket','Bucket'),('measurement','Measurement')]:
        answer = input(f'{label} [{config.get(key, "")}]: ').strip()
        if answer: config[key] = answer
    config.setdefault('default_site', 'demonstracao')
    config.setdefault('default_sensor', 'sensor-demonstracao')
    config.setdefault('site_map', {})
    for field in ('temperature_c','humidity_pct','pressure_hpa'):
        current=config['fields'][field]
        config['fields'][field]=input(f'Nome do campo {field} [{current}]: ').strip() or current
    current=config.get('pressure_unit','Pa')
    config['pressure_unit']=input(f'Unidade da pressão: Pa ou hPa [{current}]: ').strip() or current
    config['default_site']=normalize_site_id(input(f'Local padrão sem tag [{config["default_site"]}]: ').strip() or config['default_site'])
    config['default_sensor']=input(f'Sensor padrão sem tag [{config["default_sensor"]}]: ').strip() or config['default_sensor']
    config['enabled'] = not args.prepare_only
    config['view'] = 'all' if args.prepare_only else 'real'
    validate_config(config)
    token = getpass.getpass('Token de leitura da VPS (não aparece na tela): ').strip()
    if not token: raise SystemExit('Cancelado: token obrigatório.')
    token_file=path.parent/'influx-token'
    temporary_token=token_file.with_suffix('.tmp');temporary_token.write_text(token,encoding='utf-8');temporary_token.replace(token_file)
    save_config(path,config)
    pause_other_inputs(path.parent)
    print('Configuração salva sem iniciar a coleta.' if args.prepare_only else 'Configuração salva. O coletor a lê automaticamente em até 30 segundos.')
    print('Conferir acesso e dados: python -m scripts.presentation_check')
    print('Confira: docker compose logs --tail 20 sensor-collector')


if __name__ == '__main__': main()
