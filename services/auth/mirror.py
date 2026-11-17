"""Mantém um espelho local para consulta, sem importar alterações para o banco principal."""
import html
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path


class DatabaseMirror:
    def __init__(self, source, directory, timeout=2):
        self.source = source
        self.directory = Path(directory)
        self.lock = threading.Lock()
        self.timeout = timeout

    def refresh(self):
        with self.lock:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                copied = False
                with closing(sqlite3.connect(f'file:{Path(self.source).as_posix()}?mode=ro', uri=True)) as source:
                    try:
                        deadline = time.monotonic()+self.timeout
                        def progress(status, remaining, total):
                            if time.monotonic() > deadline:
                                raise sqlite3.OperationalError('Tempo limite ao atualizar o espelho')
                        # Atualiza o mesmo arquivo em uma transação SQLite para preservar conexões abertas.
                        with closing(sqlite3.connect(self.directory/'auth.sqlite', timeout=self.timeout)) as target:
                            source.backup(target, pages=128, progress=progress, sleep=0.05)
                        copied = True
                    except (OSError, sqlite3.Error):
                        logging.getLogger(__name__).warning('Cópia SQLite local indisponível; nova tentativa automática em até 10 segundos.')
                    rows = source.execute('SELECT id, username, scope FROM users ORDER BY username').fetchall()
                updated = datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M:%S UTC')
                body = ''.join('<tr><td>'+html.escape(user_id)+'</td><td>'+html.escape(name)+'</td><td>'+('Operador' if ':write' in scope else 'Leitor')+'</td></tr>' for user_id, name, scope in rows)
                page = '''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="10">
<title>Usuários do Observatório Ambiental</title><style>body{font:16px/1.6 system-ui;background:#f4f6f0;color:#193e31;max-width:850px;margin:40px auto;padding:24px}table{border-collapse:collapse;width:100%;background:white}th,td{text-align:left;padding:12px;border-bottom:1px solid #dce4d9;overflow-wrap:anywhere}th{background:#193e31;color:white}p{color:#52675a}</style>
<h1>Usuários cadastrados</h1><p>Espelho para consulta. Alterações neste arquivo não modificam o sistema.</p>
<p>Atualização: '''+updated+''' · Total: '''+str(len(rows))+'''</p><p>'''+('Cópia SQLite atualizada. No visualizador, atualize a consulta para recarregar as linhas.' if copied else 'A lista abaixo está atualizada, mas a cópia SQLite não foi atualizada nesta rodada. Libere transações abertas no visualizador e confira o acesso à pasta.')+'''</p><table><thead><tr><th>ID</th><th>Usuário</th><th>Perfil</th></tr></thead><tbody>'''+body+'''</tbody></table><p>A página recarrega a cada 10 segundos. Com o Docker parado, mostra a última cópia disponível.</p></html>'''
                preview = self.directory/'usuarios.proximo.html'
                preview.write_text(page, encoding='utf-8')
                preview.replace(self.directory/'usuarios.html')
                return copied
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
