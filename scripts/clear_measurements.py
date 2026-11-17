"""Limpa as medições para demonstração, preservando contas, locais, fotos e análises."""
import argparse
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
RESET_CODE = '''
from common.http import database
from services.measurements.app import create_app
db = database('measurements')
total = db.readings.count_documents({})
# Recriar a coleção evita as restrições de exclusão das séries temporais.
# O controle de ingestão também precisa ser limpo para permitir repetir o cenário.
db.drop_collection('readings')
db.drop_collection('ingestions')
result = create_app().test_cli_runner().invoke(args=['seed'])
if result.exit_code:
    raise RuntimeError('Falha ao recriar a coleção temporal: ' + result.output)
assert db.readings.count_documents({}) == 0
assert db.ingestions.count_documents({}) == 0
print(f'Medições removidas: {total}. Coleção temporal pronta e vazia.')
'''


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--yes', action='store_true', help='Executa sem a pergunta de confirmação.')
    args = parser.parse_args()
    if not args.yes:
        print('Serão apagadas TODAS as medições, inclusive cenários anteriores.')
        print('Usuários, locais, fotos e análises serão preservados.')
        if input('Digite LIMPAR para continuar: ').strip() != 'LIMPAR':
            print('Cancelado. Nenhum dado foi apagado.')
            return
    # Interromper a API impede gravações durante a recriação da coleção.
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
