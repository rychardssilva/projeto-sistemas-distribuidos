"""Mantém um espelho local para consulta, sem importar alterações para o banco principal."""
import html
import logging
import sqlite3
import threading
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path


class DatabaseMirror:
    def __init__(self, source, directory):
        self.source = source
        self.directory = Path(directory)
        self.lock = threading.Lock()

    def refresh(self):
        with self.lock:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                temporary = self.directory/'auth.proximo.sqlite'
                with closing(sqlite3.connect(f'file:{Path(self.source).as_posix()}?mode=ro', uri=True)) as source:
                    target = sqlite3.connect(temporary)
                    try:
                        source.backup(target)
                        rows = target.execute('SELECT username, scope FROM users ORDER BY username').fetchall()
                    finally:
                        target.close()
                temporary.replace(self.directory/'auth.sqlite')
                updated = datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M:%S UTC')
                body = ''.join('<tr><td>'+html.escape(name)+'</td><td>'+('Operador' if ':write' in scope else 'Leitor')+'</td></tr>' for name, scope in rows)
                page = '''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="10">
<title>Usuários do Vasos</title><style>body{font:16px/1.6 system-ui;background:#f4f6f0;color:#193e31;max-width:850px;margin:40px auto;padding:24px}table{border-collapse:collapse;width:100%;background:white}th,td{text-align:left;padding:12px;border-bottom:1px solid #dce4d9;overflow-wrap:anywhere}th{background:#193e31;color:white}p{color:#52675a}</style>
<h1>Usuários cadastrados</h1><p>Espelho para consulta. Alterações neste arquivo não modificam o sistema.</p>
<p>Atualização: '''+updated+''' · Total: '''+str(len(rows))+'''</p><table><thead><tr><th>Usuário</th><th>Perfil</th></tr></thead><tbody>'''+body+'''</tbody></table><p>A página recarrega a cada 10 segundos. Com o Docker parado, mostra a última cópia disponível.</p></html>'''
                preview = self.directory/'usuarios.proximo.html'
                preview.write_text(page, encoding='utf-8')
                preview.replace(self.directory/'usuarios.html')
                return True
            except (OSError, sqlite3.Error):
                logging.getLogger(__name__).warning('Espelho local indisponível; nova tentativa automática em até 10 segundos.')
                return False

    def start(self):
        self.refresh()
        def repeat():
            while True:
                threading.Event().wait(10)
                self.refresh()
        threading.Thread(target=repeat, name='espelho-auth', daemon=True).start()
