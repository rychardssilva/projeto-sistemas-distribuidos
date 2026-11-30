"""Limpa as medições para demonstração, preservando contas, locais, fotos e análises."""
import argparse
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
RESET_CODE = '''
from services.measurements.store import InfluxStore, control_db
InfluxStore().clear(simulated_only=True)
with control_db() as db: db.execute('DELETE FROM ingestions')
print('Leituras simuladas removidas do InfluxDB. Leituras reais preservadas.')
'''


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--yes', action='store_true', help='Executa sem a pergunta de confirmação.')
    args = parser.parse_args()
    if not args.yes:
        print('Serão apagadas somente as medições SIMULADAS do InfluxDB local.')
        print('Usuários, locais, fotos e análises serão preservados.')
        if input('Digite LIMPAR para continuar: ').strip() != 'LIMPAR':
            print('Cancelado. Nenhum dado foi apagado.')
            return
    # Interromper a API impede gravações simuladas durante a limpeza.
    # Um simulador em execução deve ser encerrado antes deste comando.
    compose('stop', 'measurements')
    try:
        compose('run', '--rm', '-T', '--no-deps', 'measurements', 'python', '-c', RESET_CODE)
    finally:
        compose('start', 'measurements')
    print('Atualize a página de medições no navegador.')
    print('Para preencher novamente: docker compose run --rm simulator')


if __name__ == '__main__':
    main()
