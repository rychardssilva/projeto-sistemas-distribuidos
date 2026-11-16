"""Indisponibilidades reais não devem ocultar uma fotografia que ainda possa ser consultada."""
from scripts.support import evidence_dir, evidence_file
import json
import subprocess
import time
from pathlib import Path
from scripts.support import config
from scripts.smoke import login


def main():
    env = config()
    base = env['PUBLIC_URL']
    browser = login(base, 'operador', env['OPERATOR_PASSWORD'])
    import re
    gallery = browser.get(base+'/images', timeout=20)
    image_id = re.search(r'href="/images/([0-9a-f-]+)"', gallery.text).group(1)
    url = base+'/images/'+image_id
    checks = []
    for service, message in [('analysis', 'Histórico de análises temporariamente indisponível'),
                             ('measurements', 'Associação temporariamente indisponível')]:
        subprocess.run(['docker', 'compose', 'stop', service], check=True)
        try:
            response = browser.get(url, timeout=60)
            assert response.status_code == 200 and message in response.text
            assert browser.get(url+'/content', timeout=20).status_code == 200
            if service == 'analysis':
                assert 'ainda não tem tarefa' not in response.text
            else:
                assert 'Nenhuma medição compatível' not in response.text
            checks.append(service+' outage: photo preserved and unavailable state explicit')
        finally:
            subprocess.run(['docker', 'compose', 'start', service], check=True)
        for _ in range(45):
            response = browser.get(url, timeout=30)
            if response.status_code == 200 and message not in response.text:
                break
            time.sleep(2)
        else:
            raise RuntimeError(service+' did not recover')
        checks.append(service+' recovered without losing photo')
    evidence_file('ui-failures.json').write_text(json.dumps({'checks': checks, 'count': len(checks)}, indent=2), encoding='utf-8')
    print('PASS: '+str(len(checks))+' UI outage/recovery checks')


if __name__ == '__main__':
    main()
