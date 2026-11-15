"""Run integration suites sequentially: failure tests interrupt shared services."""
import json
import argparse
import subprocess
import sys
import time
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / 'docs/evidencias/revisao'
    output.mkdir(exist_ok=True)
    suites = ['test_local', 'smoke', 'api_edges', 'evaluate', 'browser_test',
              'failure_tests', 'recovery_tests', 'pipeline_lifecycle', 'internal_checks', 'ui_failures']
    parser = argparse.ArgumentParser()
    parser.add_argument('--suites', nargs='+', choices=suites)
    args = parser.parse_args()
    summary = output / 'summary.json'
    results = json.loads(summary.read_text(encoding='utf-8')) if args.suites and summary.exists() else []
    for name in args.suites or suites:
        print('RUN '+name, flush=True)
        start = time.monotonic()
        result = subprocess.run([sys.executable, '-u', '-X', 'utf8', '-m', 'scripts.'+name],
                                cwd=root, capture_output=True, text=True, encoding='utf-8', errors='replace')
        log = '\n'.join(line.rstrip() for line in (result.stdout + result.stderr).splitlines()).rstrip()+'\n'
        (output / (name+'.txt')).write_text(log, encoding='utf-8')
        results = [item for item in results if item['suite'] != name]
        results.append({'suite': name, 'exit_code': result.returncode,
                        'seconds': round(time.monotonic()-start, 2)})
        (output / 'summary.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(f'{name}: exit={result.returncode}', flush=True)
        if result.returncode:
            print(log[-3000:])
            return result.returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
