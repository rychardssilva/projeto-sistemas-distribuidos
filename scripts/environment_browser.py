"""Confere apresentação ambiental, pressão e análise genérica no navegador."""
from scripts.support import evidence_dir, evidence_file
from pathlib import Path
from playwright.sync_api import sync_playwright
from scripts.support import config

def main():
    env=config()
    folder=evidence_dir('ambiente')
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1365,'height':900})
        page.goto(env['PUBLIC_URL']+'/login')
        page.get_by_label('Usuário').fill('operador')
        page.get_by_label('Senha',exact=True).fill(env['OPERATOR_PASSWORD'])
        page.get_by_role('button',name='Entrar',exact=True).click()
        page.get_by_role('button',name='Autorizar',exact=True).click()
        page.goto(env['PUBLIC_URL']+'/readings?site_id=estufa-01')
        assert 'hPa' in page.locator('body').inner_text()
        assert 'Pressão atmosférica' in page.locator('body').inner_text()
        page.screenshot(path=str(folder/'leituras.png'),full_page=True)
        page.goto(env['PUBLIC_URL']+'/images')
        page.get_by_role('link',name='Consultar coleta').first.click()
        assert 'OCR bruto:' not in page.locator('body').inner_text()
        assert 'Versões e hash dos pesos' not in page.locator('body').inner_text()
        page.screenshot(path=str(folder/'cena.png'),full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(folder/'mobile.png'),full_page=True)
        browser.close()
    print('PASS: pressão, cena com OCR genérico e apresentação móvel.')

if __name__=='__main__':main()
