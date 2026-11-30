"""Executa as suítes de integração em sequência: os testes de falha interrompem serviços compartilhados."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import json
import os
import argparse
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


@clean_test_data
def main():
    root = Path(__file__).resolve().parents[1]
    suites = ['test_local', 'environment_check', 'legacy_check', 'simulator_check', 'smoke', 'environment_browser', 'api_edges', 'internal_checks', 'failure_tests', 'recovery_tests', 'pipeline_lifecycle', 'ui_failures', 'registration_browser_test', 'mirror_check']
    parser = argparse.ArgumentParser()
    parser.add_argument('--suites', nargs='+', choices=suites)
    parser.add_argument('--output', default=str(evidence_dir()), help='Evidence directory relative to the repository')
    args = parser.parse_args()
    output = root / args.output
    output.mkdir(parents=True, exist_ok=True)
    summary = output / 'summary.json'
    results = json.loads(summary.read_text(encoding='utf-8')) if args.suites and summary.exists() else []
    for name in args.suites or suites:
        print('RUN '+name, flush=True)
        start = time.monotonic()
        result = subprocess.run([sys.executable, '-u', '-X', 'utf8', '-m', 'scripts.'+name],
                                cwd=root, env={**os.environ, 'SD_EVIDENCE_DIR': str(output)}, capture_output=True, text=True, encoding='utf-8', errors='replace')
        log = '\n'.join(line.rstrip() for line in (result.stdout + result.stderr).splitlines()).rstrip()+'\n'
        (output / (name+'.txt')).write_text(log, encoding='utf-8')
        results = [item for item in results if item['suite'] != name]
        results.append({'suite': name, 'exit_code': result.returncode, 'finished_at_utc': datetime.now(timezone.utc).isoformat(),
                        'seconds': round(time.monotonic()-start, 2)})
        (output / 'summary.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(f'{name}: exit={result.returncode}', flush=True)
        if result.returncode:
            print(log[-3000:])
            return result.returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
