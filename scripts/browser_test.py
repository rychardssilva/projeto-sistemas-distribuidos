"""UI test using locally installed Microsoft Edge; credentials never appear in output."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from scripts.smoke import config

def main():
    env = config()
    edge = Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    if not edge.exists(): raise RuntimeError('Microsoft Edge executable not available')
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(edge), headless=True)
        page = browser.new_page(viewport={'width': 1365, 'height': 900})
        page.goto(env['PUBLIC_URL'])
        page.get_by_role('link', name='Entrar como operador').click()
        page.get_by_label('Usuário').fill('operador')
        page.get_by_label('Senha').fill(env['OPERATOR_PASSWORD'])
        page.get_by_role('button', name='Entrar', exact=True).click()
        page.get_by_role('button', name='Autorizar', exact=True).click()
        page.get_by_role('heading', name='O ambiente, em registros.').wait_for()
        page.screenshot(path='docs/evidencias/dashboard.png', full_page=True)
        page.get_by_role('link', name='Fotografias', exact=True).click()
        page.get_by_role('link', name='Consultar coleta').first.click()
        page.get_by_role('heading', name='Associação temporal').wait_for()
        page.screenshot(path='docs/evidencias/detail.png', full_page=True)
        page.set_viewport_size({'width': 390, 'height': 844})
        page.goto(env['PUBLIC_URL']+'/readings')
        page.get_by_role('heading', name='Leituras do ambiente').wait_for()
        page.screenshot(path='docs/evidencias/mobile-readings.png', full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        browser.close()
    Path('docs/evidencias/browser.txt').write_text('PASS: Edge headless, OAuth login, dashboard, photo detail and mobile readings; no horizontal document overflow.\n', encoding='utf-8')
    print('Browser UI checks passed; screenshots saved without credentials.')

if __name__ == '__main__': main()
