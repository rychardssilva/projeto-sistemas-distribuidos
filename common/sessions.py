"""Identificadores opacos de sessão, com estado JSON armazenado apenas no SQLite privado."""
import json
import secrets
import sqlite3
import time
from pathlib import Path
from flask.sessions import SessionInterface, SessionMixin

class ServerSession(dict, SessionMixin):
    def __init__(self, data=None, sid=None):
        super().__init__(data or {})
        self.sid = sid or secrets.token_urlsafe(32)

class SQLiteSessions(SessionInterface):
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS sessions (sid TEXT PRIMARY KEY, data TEXT, expires REAL)')
    def open_session(self, app, request):
        sid = request.cookies.get(app.config['SESSION_COOKIE_NAME'])
        with sqlite3.connect(self.path) as db:
            row = db.execute('SELECT data FROM sessions WHERE sid=? AND expires>?', (sid, time.time())).fetchone()
        return ServerSession(json.loads(row[0]), sid) if row else ServerSession()
    def save_session(self, app, session, response):
        name = app.config['SESSION_COOKIE_NAME']
        with sqlite3.connect(self.path) as db:
            db.execute('DELETE FROM sessions WHERE expires<?', (time.time(),))
            if not session:
                db.execute('DELETE FROM sessions WHERE sid=?', (session.sid,))
                response.delete_cookie(name, path='/')
                return
            db.execute('INSERT OR REPLACE INTO sessions VALUES(?,?,?)', (session.sid, json.dumps(dict(session)), time.time()+1800))
        response.set_cookie(name, session.sid, max_age=1800, httponly=True, secure=app.config.get('SESSION_COOKIE_SECURE', False), samesite='Lax', path='/')
    def regenerate(self, session):
        with sqlite3.connect(self.path) as db:
            db.execute('DELETE FROM sessions WHERE sid=?', (session.sid,))
        session.sid = secrets.token_urlsafe(32)
