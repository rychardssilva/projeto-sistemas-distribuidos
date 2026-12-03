from datetime import timedelta
from unittest.mock import Mock
import pytest
from common.domain import timestamp
from services.measurements import alerts
from services.measurements.store import control_db

NOW=timestamp('2026-12-02T15:00:00Z')

@pytest.fixture
def configured(tmp_path,monkeypatch):
    monkeypatch.setenv('MEASUREMENTS_DB',str(tmp_path/'alerts.sqlite'))
    with control_db() as db:
        alerts.tables(db)
        db.execute("INSERT INTO alert_rules VALUES ('rule','estufa-01','temperature_c','real',NULL,30,?)",((NOW-timedelta(hours=2)).isoformat(),))

def row(minutes,value=35,sensor='sensor',source='sensor_http'):
    return {'measurement_id':str(minutes)+sensor,'captured_at':(NOW+timedelta(minutes=minutes)).isoformat(),'temperature_c':value,'source':source,'meta':{'site_id':'estufa-01','sensor_id':sensor}}

def records():
    with control_db() as db:return [dict(r) for r in db.execute('SELECT * FROM environmental_alerts')]

def test_old_unique_rule_schema_migrates_without_losing_rule(tmp_path,monkeypatch):
    monkeypatch.setenv('MEASUREMENTS_DB',str(tmp_path/'old.sqlite'))
    with control_db() as db:
        db.execute('CREATE TABLE alert_rules (id TEXT PRIMARY KEY,site_id TEXT NOT NULL,field TEXT NOT NULL,source TEXT NOT NULL,minimum REAL,maximum REAL,since TEXT NOT NULL,UNIQUE(site_id,field,source))')
        db.execute("INSERT INTO alert_rules VALUES ('old','site','temperature_c','simulated',NULL,30,?)",(NOW.isoformat(),))
        alerts.tables(db)
        assert db.execute("SELECT maximum FROM alert_rules WHERE id='old'").fetchone()[0]==30
        db.execute("INSERT INTO alert_rules VALUES ('new','site','temperature_c','simulated',NULL,35,?)",(NOW.isoformat(),))
        alerts.tables(db)
        assert db.execute('SELECT count(*) FROM alert_rules').fetchone()[0]==2

def test_confirm_deduplicate_and_resolve(configured):
    rows=[row(-40)]
    alerts.evaluate(rows,NOW);assert records()==[]
    rows.append(row(-30));alerts.evaluate(rows,NOW);alerts.evaluate(rows,NOW)
    assert len(records())==1 and records()[0]['status']=='active'
    rows.append(row(-20,25));alerts.evaluate(rows,NOW)
    assert records()[0]['status']=='active'
    rows.append(row(-10,25));alerts.evaluate(rows,NOW);alerts.evaluate(rows,NOW)
    assert len(records())==1 and records()[0]['status']=='resolved'
    rows.extend([row(-5),row(-1)]);alerts.evaluate(rows,NOW)
    assert len(records())==2 and sum(r['status']=='active' for r in records())==1

def test_no_mixing_sensors_simulations_or_future(configured):
    alerts.evaluate([row(-30),row(-20,sensor='other'),row(-10,source='simulated_scenario'),row(10)],NOW)
    assert records()==[]
    alerts.evaluate([row(-20),row(-10),row(-5,20,sensor='other')],NOW)
    assert len(records())==1

def test_count_consecutive_unique_readings_without_poll_duplicates(configured):
    rows=[row(-50,25),row(-40),row(-30),row(-20)]
    alerts.evaluate(rows+[rows[-1]],NOW);alerts.evaluate(rows,NOW)
    assert len(records())==1 and records()[0]['reading_count']==3
    alerts.evaluate(rows+[row(-10)],NOW)
    assert records()[0]['reading_count']==4
    alerts.evaluate(rows+[row(-10),row(-5,25),row(-4,25)],NOW)
    assert records()[0]['status']=='resolved' and records()[0]['reading_count']==4

def test_samples_keep_only_latest_five_and_survive_resolution(configured):
    import json
    rows=[row(-n) for n in range(9,1,-1)]
    alerts.evaluate(rows+[rows[-1]],NOW);alerts.evaluate(rows,NOW)
    record=records()[0];samples=json.loads(record['reading_samples'])
    assert record['reading_count']==8 and len(samples)==5
    assert samples[0]['captured_at']==row(-2)['captured_at']
    assert samples[-1]['captured_at']==row(-6)['captured_at']
    alerts.evaluate(rows+[row(-1,25),row(0,25)],NOW)
    assert records()[0]['reading_samples']==record['reading_samples']

def test_shared_alert_card_shows_count_and_hides_reader_controls():
    from jinja2 import Environment,FileSystemLoader
    env=Environment(loader=FileSystemLoader('services/web/templates'),autoescape=True)
    env.filters['localtime']=str
    template=env.get_template('alert_card.html')
    alert={'id':'sample','site_id':'site','field':'temperature_c','status':'active','source':'simulated','direction':'high','value':35,'threshold':30,'sensor':'sensor','opened_at':'now','reading_count':4}
    html=template.render(alert=alert,sites={},labels={'temperature_c':'Temperatura'},user_admin=False)
    assert '4 leituras consecutivas fora do limite' in html and 'Excluir alerta' not in html
    html=template.render(alert=alert,sites={},labels={'temperature_c':'Temperatura'},user_admin=True)
    assert 'Excluir alerta' in html

def test_active_alert_stays_visible_after_one_hundred_closed_events(configured,monkeypatch):
    from services.measurements import app as measurements
    identity={'active':True,'resources':['measurements'],'scope':'measurements:read','principal_type':'user','sub':'reader'}
    monkeypatch.setenv('MEASUREMENTS_SECRET','test')
    monkeypatch.setattr('common.http.requests.post',Mock(return_value=Mock(json=lambda:identity)))
    alerts.evaluate([row(-20),row(-10)],NOW)
    identifier=records()[0]['id']
    with control_db() as db:
        for n in range(105):
            db.execute("INSERT INTO environmental_alerts(id,rule_id,sensor,direction,status,opened_at,value) VALUES (?,'rule','sensor','high','resolved',?,35)",(str(n),NOW.isoformat()))
    client=measurements.create_app().test_client()
    data=client.get('/alerts',headers={'Authorization':'Bearer test'}).json
    assert data['active_count']==1 and len(data['items'])==101
    assert data['items'][0]['id']==identifier

def test_only_new_readings_and_exact_limit_is_normal(configured):
    alerts.evaluate([row(-150),row(-140)],NOW);assert records()==[]
    alerts.evaluate([row(-20,30),row(-10,30)],NOW);assert records()==[]

def test_simulated_history_before_rule_and_older_than_day_can_trigger(configured):
    with control_db() as db:db.execute("UPDATE alert_rules SET source='simulated'")
    rows=[row(-3000,source='simulated_scenario'),row(-2990,source='simulated_scenario')]
    alerts.evaluate(rows,NOW);alerts.evaluate(rows,NOW)
    assert len(records())==1 and records()[0]['status']=='active'
    assert records()[0]['threshold']==30
    with control_db() as db:db.execute('UPDATE alert_rules SET maximum=40')
    alerts.evaluate(rows,NOW)
    assert records()[0]['status']=='resolved'

def test_clear_simulation_closes_only_its_active_alerts_and_keeps_rules(configured):
    with control_db() as db:
        db.execute("INSERT INTO alert_rules VALUES ('simulation','estufa-01','temperature_c','simulated',NULL,30,?)",(NOW.isoformat(),))
    rows=[row(-20),row(-10),row(-20,source='simulated'),row(-10,source='simulated')]
    alerts.evaluate(rows,NOW)
    assert len(records())==2
    store=Mock()
    assert alerts.clear_simulated_readings(store)==1
    store.clear.assert_called_once_with(simulated_only=True)
    by_rule={r['rule_id']:r for r in records()}
    assert by_rule['rule']['status']=='active'
    assert by_rule['simulation']['status']=='readings_removed'
    assert by_rule['simulation']['reading_count']==2 and by_rule['simulation']['reading_samples']
    with control_db() as db:assert db.execute('SELECT count(*) FROM alert_rules').fetchone()[0]==2
    alerts.evaluate([],NOW)
    assert len(records())==2
    alerts.evaluate([row(-2,source='simulated'),row(-1,source='simulated')],NOW)
    assert len(records())==3
    assert sum(r['rule_id']=='simulation' and r['status']=='active' for r in records())==1

def test_failed_clear_does_not_close_alerts(configured):
    with control_db() as db:db.execute("UPDATE alert_rules SET source='simulated'")
    alerts.evaluate([row(-20,source='simulated'),row(-10,source='simulated')],NOW)
    store=Mock();store.clear.side_effect=RuntimeError('failed')
    with pytest.raises(RuntimeError):alerts.clear_simulated_readings(store)
    assert records()[0]['status']=='active'

def test_demo_clear_preserves_other_simulations_and_their_alerts(configured):
    with control_db() as db:db.execute("UPDATE alert_rules SET source='simulated'")
    demo=[row(-20,sensor='bme280-demo-estufa-01',source='simulated'),row(-10,sensor='bme280-demo-estufa-01',source='simulated')]
    historical=[row(-20,source='simulated_scenario'),row(-10,source='simulated_scenario')]
    alerts.evaluate(demo+historical,NOW)
    store=Mock();store.readings.return_value=demo+historical
    assert alerts.clear_simulated_readings(store,demo_only=True)==1
    store.readings.assert_called_once_with(respect_view=False)
    store.clear.assert_called_once_with(simulated_only=True,demo_sensors=['bme280-demo-estufa-01'])
    by_sensor={r['sensor']:r for r in records()}
    assert by_sensor['sensor']['status']=='active'
    assert by_sensor['bme280-demo-estufa-01']['status']=='readings_removed'

def test_simulated_history_still_needs_two_violations_and_excludes_future(configured):
    with control_db() as db:db.execute("UPDATE alert_rules SET source='simulated'")
    alerts.evaluate([row(-3000,source='simulated'),row(-2990,25,source='simulated'),row(10,source='simulated')],NOW)
    assert records()==[]

def test_api_permissions_validation_and_acknowledgement(configured,monkeypatch):
    from services.measurements import app as measurements
    identity={'active':True,'resources':['measurements'],'scope':'measurements:read','principal_type':'user','sub':'operator-id'}
    monkeypatch.setenv('MEASUREMENTS_SECRET','test')
    monkeypatch.setattr('common.http.requests.post',Mock(return_value=Mock(json=lambda:identity)))
    client=measurements.create_app().test_client();headers={'Authorization':'Bearer test'}
    with control_db() as db:db.execute("INSERT INTO sites(site_id,name) VALUES ('estufa-01','Estufa 01')")
    body={'site_id':'estufa-01','field':'temperature_c','source':'real','minimum':None,'maximum':32,'rule_id':'rule'}
    assert client.get('/alerts').status_code==401
    assert client.get('/alerts',headers=headers).status_code==200
    assert client.post('/alerts/rules',json=body,headers=headers).status_code==403
    identity['scope']+=' measurements:write';identity['principal_type']='client'
    assert client.post('/alerts/rules',json=body,headers=headers).status_code==403
    identity['principal_type']='user'
    assert client.post('/alerts/rules',json={**body,'minimum':40},headers=headers).status_code==400
    alerts.evaluate([row(-20),row(-10)],NOW)
    identifier=records()[0]['id']
    assert client.post('/alerts/'+identifier+'/acknowledge',headers=headers).status_code==204
    assert records()[0]['status']=='active' and records()[0]['acknowledged_by']=='operator-id'
    assert client.post('/alerts/rules',json=body,headers=headers).status_code==200
    assert records()[0]['status']=='closed'
    same=client.post('/alerts/rules',json=body,headers=headers)
    assert same.status_code==200 and same.json['unchanged'] is True
    additional={key:value for key,value in body.items() if key!='rule_id'}
    additional['maximum']=25
    created=client.post('/alerts/rules',json=additional,headers=headers)
    assert created.status_code==200 and created.json['id']!='rule'
    rules=client.get('/alerts',headers=headers).json['rules']
    assert len(rules)==2 and {r['maximum'] for r in rules}=={25,32}
    assert client.post('/alerts/rules',json={**body,'maximum':34},headers=headers).status_code==200
    rules=client.get('/alerts',headers=headers).json['rules']
    assert len(rules)==2 and {r['maximum'] for r in rules}=={25,34}

def test_delete_occurrence_does_not_reappear_and_rule_can_be_removed(configured,monkeypatch):
    from services.measurements import app as measurements
    identity={'active':True,'resources':['measurements'],'scope':'measurements:read','principal_type':'user','sub':'operator-id'}
    monkeypatch.setenv('MEASUREMENTS_SECRET','test')
    monkeypatch.setattr('common.http.requests.post',Mock(return_value=Mock(json=lambda:identity)))
    client=measurements.create_app().test_client();headers={'Authorization':'Bearer test'}
    rows=[row(-20),row(-10)];alerts.evaluate(rows,NOW);identifier=records()[0]['id']
    assert client.delete('/alerts/'+identifier,headers=headers).status_code==403
    assert client.delete('/alerts/rules/rule',headers=headers).status_code==403
    identity['scope']+=' measurements:write';identity['principal_type']='client'
    assert client.delete('/alerts/'+identifier,headers=headers).status_code==403
    identity['principal_type']='user'
    assert client.delete('/alerts/'+identifier,headers=headers).status_code==204
    alerts.evaluate(rows,NOW)
    assert client.get('/alerts',headers=headers).json['items']==[]
    assert client.get('/alerts',headers=headers).json['active_count']==0
    alerts.evaluate(rows+[row(-5,25),row(-4,25)],NOW)
    alerts.evaluate(rows+[row(-5,25),row(-4,25),row(-2),row(-1)],NOW)
    assert client.get('/alerts',headers=headers).json['active_count']==1
    assert client.delete('/alerts/rules/rule',headers=headers).status_code==204
    alerts.evaluate(rows,NOW)
    data=client.get('/alerts',headers=headers).json
    assert data['rules']==[] and data['items']==[] and records()==[]
