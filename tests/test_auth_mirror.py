import sqlite3
import time
from contextlib import closing
from services.auth.mirror import DatabaseMirror


def test_mirror_updates_and_does_not_import_local_changes(tmp_path):
    source = tmp_path/'original.sqlite'
    folder = tmp_path/'espelho'
    with sqlite3.connect(source) as db:
        db.execute('CREATE TABLE users(id TEXT PRIMARY KEY,username TEXT UNIQUE,password TEXT,scope TEXT)')
        db.execute('INSERT INTO users(id,username,password,scope) VALUES(hex(randomblob(16)),?,?,?)', ('<teste>', 'hash-nao-exibir', 'media:read'))
    db.close()
    mirror = DatabaseMirror(str(source), folder)
    assert mirror.refresh()
    page = (folder/'usuarios.html').read_text(encoding='utf-8')
    assert '&lt;teste&gt;' in page and 'hash-nao-exibir' not in page
    assert '<th>ID</th>' in page
    with sqlite3.connect(folder/'auth.sqlite') as db:
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        db.execute('DELETE FROM users')
    db.close()
    with sqlite3.connect(source) as db:
        db.execute('INSERT INTO users(id,username,password,scope) VALUES(hex(randomblob(16)),?,?,?)', ('novo', 'outro-hash', 'media:read media:write'))
    db.close()
    assert mirror.refresh()
    with sqlite3.connect(folder/'auth.sqlite') as db:
        assert db.execute('SELECT count(*) FROM users').fetchone()[0] == 2
    db.close()
    assert 'Operador' in (folder/'usuarios.html').read_text(encoding='utf-8')


def test_mirror_failure_preserves_primary_and_recovers(tmp_path):
    source = tmp_path/'original.sqlite'
    with sqlite3.connect(source) as db:
        db.execute('CREATE TABLE users(id TEXT PRIMARY KEY,username TEXT,password TEXT,scope TEXT)')
    db.close()
    blocked = tmp_path/'bloqueado'
    blocked.write_text('arquivo em vez de pasta')
    mirror = DatabaseMirror(str(source), blocked)
    assert not mirror.refresh()
    mirror.directory = tmp_path/'disponivel'
    assert mirror.refresh()


def test_open_viewer_connection_sees_new_users(tmp_path):
    source=tmp_path/'source.sqlite'
    with closing(sqlite3.connect(source)) as db:
        db.execute('CREATE TABLE users(id TEXT PRIMARY KEY,username TEXT,password TEXT,scope TEXT)')
        db.execute('INSERT INTO users(id,username,password,scope) VALUES(hex(randomblob(16)),?,?,?)', ('primeiro','hash','media:read'))
        db.commit()
    mirror=DatabaseMirror(str(source),tmp_path/'espelho')
    assert mirror.refresh()
    with closing(sqlite3.connect(mirror.directory/'auth.sqlite')) as viewer:
        assert viewer.execute('SELECT count(*) FROM users').fetchone()[0]==1
        with closing(sqlite3.connect(source)) as db:
            db.execute('INSERT INTO users(id,username,password,scope) VALUES(hex(randomblob(16)),?,?,?)', ('segundo','hash','media:read'))
            db.commit()
        assert mirror.refresh()
        assert viewer.execute('SELECT count(*) FROM users').fetchone()[0]==2
        assert viewer.execute('PRAGMA integrity_check').fetchone()[0]=='ok'


def test_locked_viewer_does_not_block_html_and_recovers(tmp_path):
    source=tmp_path/'source.sqlite'
    with closing(sqlite3.connect(source)) as db:
        db.execute('CREATE TABLE users(id TEXT PRIMARY KEY,username TEXT,password TEXT,scope TEXT)')
        db.commit()
    mirror=DatabaseMirror(str(source),tmp_path/'espelho',timeout=0.15)
    assert mirror.refresh()
    with closing(sqlite3.connect(mirror.directory/'auth.sqlite')) as viewer:
        viewer.execute('BEGIN')
        viewer.execute('SELECT * FROM users').fetchall()
        with closing(sqlite3.connect(source)) as db:
            db.execute('INSERT INTO users(id,username,password,scope) VALUES(hex(randomblob(16)),?,?,?)', ('novo','hash','media:read'))
            db.commit()
        started=time.monotonic()
        assert not mirror.refresh()
        assert time.monotonic()-started<2
        assert 'novo' in (mirror.directory/'usuarios.html').read_text(encoding='utf-8')
        viewer.rollback()
        assert mirror.refresh()
        assert viewer.execute('SELECT count(*) FROM users').fetchone()[0]==1
