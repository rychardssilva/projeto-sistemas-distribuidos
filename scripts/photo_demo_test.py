"""Verifica todos os resultados das fotos no navegador real, incluindo erros conhecidos do modelo."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from scripts.smoke import config

def main():
    Path('docs/evidencias/fotos').mkdir(parents=True, exist_ok=True)
    env = config()
    base = env['PUBLIC_URL']
    rows = json.loads(Path('docs/evidencias/photo-evaluation.json').read_text(encoding='utf-8'))['records']
    visited = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless=True)
        page = browser.new_page(viewport={'width': 1365, 'height': 900})
        requests = []
        page.on('request', lambda request: requests.append(request.url))
        page.goto(base)
        page.get_by_role('link', name='Entrar como operador').click()
        page.get_by_label('Usuário').fill('operador')
        page.get_by_label('Senha').fill(env['OPERATOR_PASSWORD'])
        page.get_by_role('button', name='Entrar', exact=True).click()
        page.get_by_role('button', name='Autorizar', exact=True).click()
        page.get_by_role('heading', name='O ambiente, em registros.').wait_for()
        for row in rows:
            response = page.goto(base+'/images/'+row['image_id'])
            assert response.status == 200
            page.get_by_role('heading', name='Etiqueta: '+row['observed_state'], exact=True).wait_for()
            page.wait_for_function("document.querySelector('img.photo').complete && document.querySelector('img.photo').naturalWidth > 0")
            if row['kind'] == 'digitally_edited':
                assert 'Foto modificada digitalmente (teste)' in page.inner_text('body')
            assert 'access_token' not in page.content()
            visited.append(row['file'])
            if row['file'] in ('photo-05.jpg', 'edited-02.png', 'edited-03.png'):
                page.screenshot(path='docs/evidencias/fotos/'+row['file'].split('.')[0]+'-detail.png', full_page=True)
        page.set_viewport_size({'width': 390, 'height': 844})
        page.goto(base+'/images/'+rows[-1]['image_id'])
        page.wait_for_function("document.querySelector('img.photo').complete")
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path='docs/evidencias/fotos/mobile-detail.png', full_page=True)
        assert all(url.startswith(base+'/') or url == base for url in requests)
        browser.close()
    Path('docs/evidencias/fotos/browser-photo-demo.json').write_text(json.dumps({
        'visited': visited, 'count': len(visited), 'edited_origin_visible': True,
        'real_model_errors_preserved': True, 'mobile_no_document_overflow': True,
        'only_nginx_origin_requested': True, 'human_rehearsal': False
    }, indent=2), encoding='utf-8')
    print('PASS: 16 photo details, real error retained, edited origins, mobile layout and Nginx-only requests')

if __name__ == '__main__': main()
