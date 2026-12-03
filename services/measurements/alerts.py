"""Regras ambientais e histórico persistente, separados entre dados reais e simulados."""
import json
import uuid
from datetime import timedelta
from common.domain import finite, timestamp, utcnow
from common.http import APIError, protect
from flask import g, request
from services.measurements.store import control_db, InfluxStore

FIELDS={'temperature_c':(-40,85),'humidity_pct':(0,100),'pressure_hpa':(300,1100)}


def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS alert_rules (id TEXT PRIMARY KEY, site_id TEXT NOT NULL, field TEXT NOT NULL, source TEXT NOT NULL, minimum REAL, maximum REAL, since TEXT NOT NULL)')
    schema=db.execute("SELECT sql FROM sqlite_master WHERE name='alert_rules'").fetchone()[0]
    if 'UNIQUE(site_id,field,source)' in schema:
        db.execute('SAVEPOINT migrate_alert_rules')
        try:
            db.execute('CREATE TABLE alert_rules_new (id TEXT PRIMARY KEY, site_id TEXT NOT NULL, field TEXT NOT NULL, source TEXT NOT NULL, minimum REAL, maximum REAL, since TEXT NOT NULL)')
            db.execute('INSERT INTO alert_rules_new SELECT * FROM alert_rules')
            db.execute('DROP TABLE alert_rules')
            db.execute('ALTER TABLE alert_rules_new RENAME TO alert_rules')
        except Exception:
            db.execute('ROLLBACK TO migrate_alert_rules')
            raise
        finally:db.execute('RELEASE migrate_alert_rules')
    db.execute('CREATE TABLE IF NOT EXISTS environmental_alerts (id TEXT PRIMARY KEY, rule_id TEXT NOT NULL, sensor TEXT NOT NULL, direction TEXT NOT NULL, status TEXT NOT NULL, opened_at TEXT NOT NULL, resolved_at TEXT, value REAL NOT NULL, acknowledged_by TEXT, acknowledged_at TEXT, threshold REAL)')
    if 'threshold' not in {r[1] for r in db.execute('PRAGMA table_info(environmental_alerts)')}:db.execute('ALTER TABLE environmental_alerts ADD COLUMN threshold REAL')
    if 'deleted' not in {r[1] for r in db.execute('PRAGMA table_info(environmental_alerts)')}:db.execute('ALTER TABLE environmental_alerts ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0')
    if 'reading_count' not in {r[1] for r in db.execute('PRAGMA table_info(environmental_alerts)')}:db.execute('ALTER TABLE environmental_alerts ADD COLUMN reading_count INTEGER')
    if 'reading_samples' not in {r[1] for r in db.execute('PRAGMA table_info(environmental_alerts)')}:db.execute('ALTER TABLE environmental_alerts ADD COLUMN reading_samples TEXT')
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_active_alert ON environmental_alerts(rule_id,sensor) WHERE status='active'")
    db.execute('CREATE TABLE IF NOT EXISTS alert_evaluation_state (id INTEGER PRIMARY KEY,checked_at TEXT,error TEXT)')


def clear_simulated_readings(store=None,demo_only=False):
    """Limpa a simulação e encerra suas ocorrências sem indicar normalização."""
    with control_db() as db:
        tables(db)
        db.execute('BEGIN IMMEDIATE')
        store=store or InfluxStore()
        at=utcnow().isoformat()
        if demo_only:
            rows=[row for row in store.readings(respect_view=False) if row['source']=='simulated' and row['meta']['sensor_id'].startswith('bme280-demo-')]
            sensors=sorted({row['meta']['sensor_id'] for row in rows})
            store.clear(simulated_only=True,demo_sensors=sensors)
            closed=0
            for sensor in sensors:
                closed+=db.execute("UPDATE environmental_alerts SET status='readings_removed',resolved_at=? WHERE status='active' AND sensor=? AND rule_id IN (SELECT id FROM alert_rules WHERE source='simulated')",(at,sensor)).rowcount
            db.executemany('DELETE FROM ingestions WHERE measurement_id=?',[(row['measurement_id'],) for row in rows])
            return closed
        store.clear(simulated_only=True)
        result=db.execute("UPDATE environmental_alerts SET status='readings_removed',resolved_at=? WHERE status='active' AND rule_id IN (SELECT id FROM alert_rules WHERE source='simulated')",(at,))
        db.execute('DELETE FROM ingestions')
        return result.rowcount


def evaluate(rows,now=None):
    now=now or utcnow()
    with control_db() as db:
        tables(db);db.execute('BEGIN IMMEDIATE')
        for rule in db.execute('SELECT * FROM alert_rules').fetchall():
            grouped={}
            for row in rows:
                if row['source'] not in ('influxdb','sensor_http','sensor_mqtt','simulated','simulated_scenario'):continue
                real=row['source'] in ('influxdb','sensor_http','sensor_mqtt')
                if row['meta']['site_id']!=rule['site_id'] or real!=(rule['source']=='real'):continue
                captured=timestamp(row['captured_at'])
                if captured>now or rule['field'] not in row:continue
                if rule['source']=='real' and captured<max(timestamp(rule['since']),now-timedelta(days=1)):continue
                grouped.setdefault(row['meta']['sensor_id'],{})[timestamp(row['captured_at'])]=row
            for sensor,points in grouped.items():
                ordered=sorted(points.values(),key=lambda r:timestamp(r['captured_at']))
                pair=ordered[-2:]
                if len(pair)<2:continue
                def direction(row):
                    value=row[rule['field']]
                    return 'low' if rule['minimum'] is not None and value<rule['minimum'] else 'high' if rule['maximum'] is not None and value>rule['maximum'] else 'normal'
                directions=[direction(row) for row in pair]
                if directions[0]!=directions[1]:continue
                state=directions[-1];last=pair[-1];at=last['captured_at'];value=last[rule['field']]
                active=db.execute("SELECT * FROM environmental_alerts WHERE rule_id=? AND sensor=? AND status='active'",(rule['id'],sensor)).fetchone()
                if active and active['direction']!=state:
                    db.execute("UPDATE environmental_alerts SET status='resolved',resolved_at=? WHERE id=?",(at,active['id']));active=None
                if state=='normal':continue
                count=0
                for point in reversed(ordered):
                    if direction(point)!=state:break
                    count+=1
                samples=json.dumps([{'captured_at':point['captured_at'],'value':point[rule['field']]} for point in reversed(ordered[-min(count,5):])])
                if active:db.execute('UPDATE environmental_alerts SET value=?,reading_count=?,reading_samples=? WHERE id=?',(value,count,samples,active['id']))
                else:db.execute('INSERT INTO environmental_alerts(id,rule_id,sensor,direction,status,opened_at,value,threshold,reading_count,reading_samples) VALUES (?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),rule['id'],sensor,state,'active',at,value,rule['minimum'] if state=='low' else rule['maximum'],count,samples))


def register(app):
    def operator():
        if g.identity.get('principal_type')!='user':raise APIError(403,'operator_required','Somente operadores configuram alertas.')
    @app.get('/alerts')
    @protect('measurements','measurements:read')
    def listing():
        with control_db() as db:
            tables(db)
            state=db.execute('SELECT * FROM alert_evaluation_state WHERE id=1').fetchone()
            items=[dict(r) for r in db.execute("SELECT a.*,r.site_id,r.field,r.source,r.minimum,r.maximum FROM environmental_alerts a JOIN alert_rules r ON r.id=a.rule_id WHERE a.deleted=0 AND (a.status='active' OR a.id IN (SELECT id FROM environmental_alerts WHERE deleted=0 AND status!='active' ORDER BY opened_at DESC LIMIT 100)) ORDER BY (a.status='active') DESC,a.opened_at DESC")]
            for item in items:item['reading_samples']=json.loads(item['reading_samples'] or '[]')
            return {'evaluation':dict(state) if state else None,'rules':[dict(r) for r in db.execute('SELECT * FROM alert_rules ORDER BY site_id,field,source')], 'items':items, 'active_count':db.execute("SELECT count(*) FROM environmental_alerts WHERE status='active' AND deleted=0").fetchone()[0]}
    @app.delete('/alerts/<identifier>')
    @protect('measurements','measurements:write')
    def delete_alert(identifier):
        operator()
        with control_db() as db:
            tables(db)
            # Preserva o estado interno para a mesma ocorrência não reaparecer a cada verificação.
            db.execute('UPDATE environmental_alerts SET deleted=1 WHERE id=?',(identifier,))
        return '',204
    @app.delete('/alerts/rules/<identifier>')
    @protect('measurements','measurements:write')
    def delete_rule(identifier):
        operator()
        with control_db() as db:
            tables(db);db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM environmental_alerts WHERE rule_id=?',(identifier,))
            db.execute('DELETE FROM alert_rules WHERE id=?',(identifier,))
        return '',204
    @app.post('/alerts/rules')
    @protect('measurements','measurements:write')
    def save():
        operator();body=request.get_json()
        if not isinstance(body,dict) or set(body)-{'rule_id'}!={'site_id','field','source','minimum','maximum'}:raise ValueError('Regra inválida')
        rule_id=body.get('rule_id')
        if 'rule_id' in body and (not isinstance(rule_id,str) or not rule_id):raise ValueError('Identificador inválido')
        field=body['field'];source=body['source'];site=body['site_id']
        if not isinstance(field,str) or field not in FIELDS or source not in ('real','simulated'):raise ValueError('Grandeza ou origem inválida')
        low,high=body['minimum'],body['maximum']
        for value in (low,high):
            if value is not None:finite(value,*FIELDS[field])
        if low is None and high is None or low is not None and high is not None and low>=high:raise ValueError('Informe limites válidos, com mínimo menor que máximo')
        with control_db() as db:
            tables(db)
            if not isinstance(site,str) or not db.execute('SELECT 1 FROM sites WHERE site_id=?',(site,)).fetchone():raise ValueError('Local desconhecido')
            old=db.execute('SELECT * FROM alert_rules WHERE id=?',(rule_id,)).fetchone() if rule_id else None
            if rule_id and not old:raise APIError(404,'not_found','Regra não encontrada')
            if old and old['site_id']==site and old['field']==field and old['source']==source and old['minimum']==low and old['maximum']==high:return {'id':old['id'],'unchanged':True}
            identifier=old['id'] if old else str(uuid.uuid4());at=utcnow().isoformat()
            db.execute("UPDATE environmental_alerts SET status='closed',resolved_at=? WHERE rule_id=? AND status='active'",(at,identifier))
            db.execute('INSERT INTO alert_rules VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET site_id=excluded.site_id,field=excluded.field,source=excluded.source,minimum=excluded.minimum,maximum=excluded.maximum,since=excluded.since',(identifier,site,field,source,low,high,at))
        return {'id':identifier}
    @app.post('/alerts/<identifier>/acknowledge')
    @protect('measurements','measurements:write')
    def acknowledge(identifier):
        operator()
        with control_db() as db:
            tables(db)
            if not db.execute('SELECT 1 FROM environmental_alerts WHERE id=?',(identifier,)).fetchone():raise APIError(404,'not_found','Alerta não encontrado')
            db.execute('UPDATE environmental_alerts SET acknowledged_by=?,acknowledged_at=? WHERE id=? AND acknowledged_at IS NULL',(g.identity['sub'],utcnow().isoformat(),identifier))
        return '',204


def main():
    import time
    while True:
        error_type=None
        try:
            with control_db() as db:tables(db);rules=[dict(r) for r in db.execute('SELECT * FROM alert_rules')]
            if rules:
                # Testes simulados podem usar o histórico; dados reais mantêm a janela recente.
                start=None if any(r['source']=='simulated' for r in rules) else (utcnow()-timedelta(days=1)).isoformat()
                evaluate(InfluxStore().readings(start=start))
            print(json.dumps({'alerts':'ok'}),flush=True)
        except Exception as error:
            error_type=type(error).__name__
            print(json.dumps({'alerts':'error','type':error_type}),flush=True)
        try:
            with control_db() as db:
                tables(db);db.execute('INSERT OR REPLACE INTO alert_evaluation_state VALUES (1,?,?)',(utcnow().isoformat(),error_type))
        except Exception:pass
        time.sleep(30)


if __name__=='__main__':main()
