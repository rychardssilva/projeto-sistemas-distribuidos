"""Comprova que o comando de avaliação falha diante de uma expectativa propositalmente incorreta."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    work = Path(tempfile.mkdtemp(prefix='evaluation-negative-', dir=root/'.local'))
    dataset = work/'datasets/demo'
    dataset.mkdir(parents=True)
    (work/'docs/evidencias').mkdir(parents=True)
    item = json.loads((root/'datasets/demo/manifest.json').read_text(encoding='utf-8'))[0]
    shutil.copy2(root/'datasets/demo'/item['file'], dataset/item['file'])
    item['scene_expected_state'] = 'intentional-negative-control'
    (dataset/'manifest.json').write_text(json.dumps([item]), encoding='utf-8')
    result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'scripts.evaluate', '--fresh'],
                            cwd=work, env={**os.environ, 'PYTHONPATH': str(root)},
                            capture_output=True, text=True, encoding='utf-8')
    evidence = json.loads((work/'docs/evidencias/evaluation.json').read_text(encoding='utf-8'))
    assert result.returncode != 0 and 'Evaluation failed' in result.stderr
    assert evidence['correct'] == 0 and evidence['results'][0]['job']['status'] == 'succeeded'
    (root/'docs/evidencias/revisao-02/evaluation-negative.json').write_text(json.dumps({
        'intentional_wrong_expectation': True, 'real_inference_succeeded': True,
        'evaluation_exit_code': result.returncode, 'job_id': evidence['results'][0]['job']['job_id']
    }, indent=2), encoding='utf-8')
    print('PASS: real inference completed; incorrect expected label makes evaluator fail')


if __name__ == '__main__':
    main()
