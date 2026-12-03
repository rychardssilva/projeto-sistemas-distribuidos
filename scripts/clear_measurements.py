"""Limpa as medições para demonstração, preservando contas, locais, fotos e análises."""
import argparse
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
RESET_CODE = '''
from services.measurements.alerts import clear_simulated_readings
closed = clear_simulated_readings()
print('Leituras simuladas removidas do InfluxDB. Leituras reais preservadas.')
print(str(closed) + ' alertas encerrados: Leituras removidas. Regras preservadas.')
'''


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--yes', action='store_true', help='Executa sem a pergunta de confirmação.')
    parser.add_argument('--demo-only', action='store_true', help='Apaga somente leituras do modo --demo, preservando cenários semanais e com --start.')
    args = parser.parse_args()
    if not args.yes:
        print('Serão apagadas somente as leituras do modo --demo.' if args.demo_only else 'Serão apagadas somente as medições SIMULADAS do InfluxDB local.')
        if args.demo_only:print('Simulações semanais e geradas com --start serão preservadas.')
        print('Usuários, locais, fotos e análises serão preservados.')
        if input('Digite LIMPAR para continuar: ').strip() != 'LIMPAR':
            print('Cancelado. Nenhum dado foi apagado.')
            return
    # Interromper a API impede gravações simuladas durante a limpeza.
    # Um simulador em execução deve ser encerrado antes deste comando.
    state = subprocess.run(['docker', 'compose', 'ps', '--status', 'running', '--services', 'alerts-worker'], cwd=ROOT, check=True, capture_output=True, text=True)
    worker_running = 'alerts-worker' in state.stdout.splitlines()
    compose('stop', 'measurements', 'alerts-worker')
    try:
        code=RESET_CODE.replace('clear_simulated_readings()', 'clear_simulated_readings(demo_only=True)').replace('Leituras simuladas removidas do InfluxDB. Leituras reais preservadas.', 'Leituras demo removidas. Outros cenários simulados e leituras reais preservados.') if args.demo_only else RESET_CODE
        compose('run', '--rm', '-T', '--no-deps', 'measurements', 'python', '-c', code)
    finally:
        compose('start', 'measurements')
        if worker_running: compose('start', 'alerts-worker')
    print('Atualize a página de medições no navegador.')
    print('Para preencher novamente: docker compose run --rm simulator')


if __name__ == '__main__':
    main()
