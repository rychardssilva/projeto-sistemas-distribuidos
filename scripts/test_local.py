"""Diretório exclusivo de testes evita conflitos de propriedade do cache entre usuários no Windows."""
from scripts.support import evidence_dir, evidence_file
import subprocess
import sys
import tempfile
from pathlib import Path

def main():
    root = Path(__file__).resolve().parents[1]
    local = root/'.local'
    local.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pytest-', dir=evidence_dir('temporarios'), ignore_cleanup_errors=True) as temporary:
        result = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--basetemp', temporary], cwd=root, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    evidence_file('pytest.txt').write_text(output, encoding='utf-8')
    print(output.encode('ascii', 'backslashreplace').decode())
    raise SystemExit(result.returncode)

if __name__ == '__main__': main()
