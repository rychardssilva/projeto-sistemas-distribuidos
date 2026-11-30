"""Migra medições e locais antigos sem remover os originais do MongoDB."""
from common.http import database
from services.measurements.store import InfluxStore, control_db


def main():
    old, store, count = database('measurements'), InfluxStore(), 0
    with control_db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)')
        if db.execute("SELECT 1 FROM migrations WHERE name='mongo-to-influx-v1'").fetchone():
            print('Migração já concluída; dados atuais preservados.')
            return
        for site in old.sites.find():
            identifier = site.get('site_id', site['_id'])
            db.execute('INSERT INTO sites VALUES (?,?,?) ON CONFLICT(site_id) DO UPDATE SET name=excluded.name', (identifier, site['name'], int(site.get('is_demo', False))))
    for row in old.readings.find():
        meta = row['meta']
        if 'site_id' not in meta: meta['site_id'] = meta.get('vase_id')
        store.write(row)
        count += 1
    with control_db() as db: db.execute("INSERT OR IGNORE INTO migrations VALUES ('mongo-to-influx-v1')")
    print(f'Migração concluída: {count} leituras. Repetir não duplica; originais preservados.')


if __name__ == '__main__': main()
