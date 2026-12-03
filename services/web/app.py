import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from datetime import datetime, date, timedelta
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
import requests
from flask import g, redirect, render_template, request, session, Response, flash
from common.domain import timestamp, utcnow
from common.http import APIError, app_base
from common.sessions import SQLiteSessions
from common.sites import SITES, normalize_site_id
from common.ocr import recognized_text
from common.vision import TARGET_CLASSES

READ = 'measurements:read media:read analysis:read'
OPERATOR_SCOPES = set((READ+' measurements:write media:write analysis:write').split())


def capture_time(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo('America/Sao_Paulo'))
    return timestamp(parsed.isoformat()).isoformat()


def period_query(arguments):
    filters = {key: value for key, value in arguments.items() if key in ('site_id', 'start_date', 'end_date', 'offset', 'sort') and value}
    query = {key: value for key, value in filters.items() if key in ('site_id', 'offset', 'sort')}
    try:
        if filters.get('sort','newest') not in ('newest','oldest'):raise ValueError('Ordenação inválida')
        start = date.fromisoformat(filters['start_date']) if filters.get('start_date') else None
        end = date.fromisoformat(filters['end_date']) if filters.get('end_date') else start
        if start and end and start > end: raise ValueError('Data inicial posterior à final')
        zone = ZoneInfo('America/Sao_Paulo')
        if start: query['from'] = datetime.combine(start, datetime.min.time(), zone).isoformat()
        if end: query['to'] = (datetime.combine(end+timedelta(days=1), datetime.min.time(), zone)-timedelta(microseconds=1)).isoformat()
    except (ValueError, OverflowError):
        raise APIError(400, 'invalid_period', 'Escolha um período válido, com início anterior ou igual ao fim')
    return filters, query

def create_app():
    app = app_base('web')
    app.template_folder = str(Path(__file__).parent/'templates')
    app.static_folder = str(Path(__file__).parent/'static')
    app.config.update(SECRET_KEY=os.environ['WEB_SECRET'], SESSION_COOKIE_NAME='sd_web')
    app.session_interface = SQLiteSessions(os.getenv('WEB_DB', '/data/web.sqlite'))
    public = os.getenv('PUBLIC_URL', 'http://127.0.0.1:8080')
    auth = os.getenv('AUTH_URL', 'http://auth:8000')
    def call(service, path, method='GET', **kwargs):
        if session.get('expires', 0) <= time.time():
            session.clear()
            raise APIError(401, 'session_expired', 'Sessão expirada. Entre novamente.')
        response = requests.request(method, f'http://{service}:8000'+path, headers={'Authorization': 'Bearer '+session['token'], 'X-Request-ID': g.request_id, **kwargs.pop('headers', {})}, timeout=20, **kwargs)
        if response.status_code == 401:
            session.clear()
            raise APIError(401, 'session_expired', 'Sessão expirada. Entre novamente.')
        if not response.ok:
            raise APIError(response.status_code, 'api_error', 'Não foi possível concluir a operação. '+response.json().get('message', ''))
        return response
    @app.before_request
    def csrf():
        session.setdefault('csrf', secrets.token_urlsafe(32))
        if request.method == 'POST' and not hmac.compare_digest(session['csrf'], request.form.get('csrf', '')):
            if request.path == '/sites' and session.get('expires', 0) > time.time():
                return drive_page(site_form={'site_id': request.form.get('site_id', ''), 'name': request.form.get('name', '')}, site_error='O formulário expirou. Confira os dados e clique em Salvar local novamente.', status=400)
            if request.path.startswith('/users/') and session.get('expires', 0) > time.time():
                return users_page(error='O formulário expirou. Confira o perfil e tente novamente.', status=400)
            raise APIError(400, 'csrf_invalid', 'Formulário expirado. Recarregue a página.')
    @app.context_processor
    def context():
        logged_in = session.get('expires', 0) > time.time()
        if logged_in and not hasattr(g, 'site_catalog'):
            try: g.site_catalog = {row['site_id']: row['name'] for row in call('measurements', '/sites').json()['items']}
            except (APIError, requests.RequestException): g.site_catalog = {}
        return {'csrf': session.get('csrf'), 'logged_in': logged_in, 'writer': 'media:write' in session.get('scope', '').split(), 'user_admin': OPERATOR_SCOPES <= set(session.get('scope', '').split()), 'sites': getattr(g, 'site_catalog', {}), 'target_classes': TARGET_CLASSES, 'pipeline_version': os.getenv('PIPELINE_VERSION', 'scene-yolov8n-enhanced-ocr-v8')}
    @app.template_filter('age')
    def age(value):
        if not value: return 'Sem leitura no período'
        seconds = int((utcnow()-timestamp(value)).total_seconds())
        if seconds < 0: return 'Data de captura no futuro'
        if seconds < 60: return 'Há menos de um minuto'
        if seconds < 3600: return f'Há {seconds//60} minutos'
        if seconds < 86400: return f'Há {seconds//3600} horas'
        return f'Há {seconds//86400} dias'
    @app.template_filter('localtime')
    def localtime(value):
        if not value: return '—'
        # A zona IANA também representa o horário do Rio de Janeiro.
        return timestamp(value).astimezone(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M:%S')
    @app.template_filter('ocr_text')
    def ocr_text(result):
        # Usa também os dados de confiança de análises antigas, sem alterar o histórico.
        if not any(item.get('class') in TARGET_CLASSES for item in result.get('detections', [])) and not (result.get('ocr_mode')=='scene_fallback' and result.get('ocr_executed') is True): return ''
        return recognized_text(result.get('ocr_words', []))
    @app.template_filter('status_label')
    def status_label(value):
        return {'ready': 'Pronta', 'uploading': 'Enviando', 'failed': 'Falha', 'deleting': 'Exclusão pendente; tente excluir novamente', 'deleted': 'Excluída', 'digitally_edited': 'Foto modificada digitalmente (teste)', 'own_photo': 'Foto própria', 'authorized_photo': 'Foto autorizada', 'reused_demo': 'Reutilizada no cenário', 'synthetic_fixture': 'Teste sintético', 'simulated': 'Simulada em tempo real', 'simulated_scenario': 'Cenário simulado', 'influxdb': 'InfluxDB', 'sensor_http': 'Sensor via HTTP', 'sensor_mqtt': 'Sensor via MQTT'}.get(value, value)
    @app.template_filter('display_ocr')
    def display_ocr(job):
        if isinstance(job.get('ocr_review'),dict):return job['ocr_review'].get('text','')
        return ocr_text(job.get('result') or {})
    @app.errorhandler(APIError)
    def friendly(exc): return render_template('error.html', message=exc.message, request_id=g.request_id), exc.status
    @app.errorhandler(requests.RequestException)
    def unavailable(exc): return render_template('error.html', message='Serviço temporariamente indisponível. Tente novamente.', request_id=g.request_id), 503
    @app.route('/alerts',methods=['GET','POST'])
    def alerts():
        if request.method=='POST':
            if not OPERATOR_SCOPES<=set(session.get('scope','').split()):raise APIError(403,'operator_required','Somente operadores configuram alertas.')
            try:
                body={key:request.form.get(key,'') for key in ('site_id','field','source')}
                if request.form.get('rule_id'):body['rule_id']=request.form['rule_id']
                body.update({key:float(request.form[key]) if request.form.get(key,'').strip() else None for key in ('minimum','maximum')})
                call('measurements','/alerts/rules',method='POST',json=body)
            except (ValueError,APIError,requests.RequestException) as error:
                if isinstance(error,APIError) and error.status in (401,403):raise
                flash(error.message if isinstance(error,APIError) else 'Limites inválidos ou serviço indisponível; confira os valores.')
            else:flash('Limites salvos. As leituras simuladas já existentes serão reavaliadas.' if body['source']=='simulated' else 'Limites salvos. A avaliação começa nas novas leituras.','success')
            return redirect('/alerts')
        data=call('measurements','/alerts').json()
        selected=next((rule for rule in data['rules'] if rule['id']==request.args.get('edit')),None) if OPERATOR_SCOPES<=set(session.get('scope','').split()) else None
        return render_template('alerts.html',data=data,selected=selected)
    @app.post('/alerts/<identifier>/acknowledge')
    def acknowledge_alert(identifier):
        call('measurements','/alerts/'+identifier+'/acknowledge',method='POST',json={})
        flash('Ciência registrada. A condição continua sendo monitorada.','success')
        return redirect('/alerts')
    @app.post('/alerts/<identifier>/delete')
    def delete_alert(identifier):
        call('measurements','/alerts/'+identifier,method='DELETE')
        flash('Ocorrência excluída. Os limites continuam configurados.','success')
        return redirect('/alerts')
    @app.post('/alerts/rules/<identifier>/delete')
    def delete_alert_rule(identifier):
        call('measurements','/alerts/rules/'+identifier,method='DELETE')
        flash('Limites e ocorrências associados excluídos.','success')
        return redirect('/alerts')
    @app.get('/health/ready')
    def ready(): return {'status': 'ready'}
    @app.get('/login')
    def login():
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        scope = READ if request.args.get('profile') == 'reader' else READ+' measurements:write media:write analysis:write'
        session.update(state=state, verifier=verifier)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        arguments={'response_type':'code','client_id':'web','redirect_uri':public+'/callback','scope':scope,'state':state,'code_challenge':challenge,'code_challenge_method':'S256'}
        if request.args.get('profile')!='reader':arguments['access_mode']='account'
        return redirect(public+'/auth/oauth/authorize?'+urlencode(arguments))
    @app.get('/callback')
    def callback():
        expected = session.pop('state', None)
        if not expected or not hmac.compare_digest(expected, request.args.get('state', '')): raise APIError(400, 'state_invalid', 'Retorno de login inválido')
        verifier = session.pop('verifier', None)
        if request.args.get('error'): raise APIError(400, 'authorization_denied', 'Acesso não autorizado')
        response = requests.post(auth+'/oauth/token', auth=('web', os.environ['WEB_CLIENT_SECRET']), data={'grant_type': 'authorization_code', 'code': request.args.get('code'), 'redirect_uri': public+'/callback', 'code_verifier': verifier}, timeout=10)
        if not response.ok: raise APIError(401, 'login_failed', 'Não foi possível concluir o login')
        token = response.json()
        app.session_interface.regenerate(session)
        session.update(token=token['access_token'], scope=token['scope'], expires=time.time()+token['expires_in'])
        return redirect('/')
    @app.post('/logout')
    def logout():
        if session.get('token'):
            response = requests.post(auth+'/oauth/revoke', auth=('web', os.environ['WEB_CLIENT_SECRET']), data={'token': session['token']}, timeout=5)
            if not response.ok: raise APIError(503, 'logout_failed', 'Não foi possível revogar a sessão; tente novamente')
        session.clear()
        return redirect('/auth/logout')
    @app.get('/')
    def dashboard():
        if session.get('expires', 0) <= time.time(): return render_template('welcome.html')
        args = request.args.to_dict()
        if not args.get('start_date') and not args.get('end_date'):
            today = utcnow().astimezone(ZoneInfo('America/Sao_Paulo')).date()
            args.update(start_date=(today-timedelta(days=today.weekday())).isoformat(), end_date=(today+timedelta(days=6-today.weekday())).isoformat())
        filters, query = period_query(args)
        query.pop('offset', None)
        summary = {'total': None, 'latest': None, 'series': [], 'metrics': {}, 'source': None}
        try: summary = call('measurements', '/overview', params=query).json()
        except (APIError, requests.RequestException) as exc:
            if isinstance(exc, APIError) and exc.status < 500: raise
            flash('As medições estão temporariamente indisponíveis. As fotos permanecem acessíveis.')
        images = call('media', '/images', params={**query, 'limit': 6}).json()
        enrich_photos(images['items'],include_result=True)
        alert_data=None
        try:alert_data=call('measurements','/alerts').json()
        except (APIError,requests.RequestException):pass
        return render_template('dashboard.html', summary=summary, images=images, filters=filters,alert_data=alert_data)
    def enrich_photos(photos, include_result=False):
        if not photos:return
        for start in range(0,len(photos),12):
            batch=photos[start:start+12]
            matches={};analyses={};match_unavailable=False;analysis_unavailable=False
            try:
                matches=call('measurements','/associations',method='POST',json={'items':[{'image_id':photo['image_id'],'site_id':photo.get('site_id',photo.get('vase_id')),'captured_at':photo['captured_at'],'capture_id':photo.get('capture_id')} for photo in batch]}).json()['items']
            except (APIError,requests.RequestException) as error:
                if isinstance(error,APIError) and error.status<500:raise
                match_unavailable=True
            try:
                analyses=call('analysis','/jobs/latest',method='POST',json={'image_ids':[photo['image_id'] for photo in batch],'include_result':include_result}).json()['items']
            except (APIError,requests.RequestException) as error:
                if isinstance(error,APIError) and error.status<500:raise
                analysis_unavailable=True
            for photo in batch:
                photo.update(match=matches.get(photo['image_id'],{'measurement':None}),analysis=analyses.get(photo['image_id']),association_unavailable=match_unavailable,analysis_unavailable=analysis_unavailable)
    @app.get('/drive')
    def drive():
        saved = session.pop('site_saved', None)
        return drive_page(site_form=saved, site_saved=bool(saved))
    def drive_page(site_form=None, site_error=None, site_saved=False, status=200):
        cfg = {'configured': False, 'connected': False, 'enabled': False, 'folder_id': '', 'site_id': '', 'folder_name': '', 'last_check_at': None, 'last_error': None, 'redirect_uri': public.rstrip('/')+'/drive/callback'}
        history = {'items': [], 'total': 0, 'limit': 20, 'offset': 0}
        try: cfg = call('media', '/drive/config').json()
        except APIError as exc:
            if exc.status in (401, 403): raise
            cfg['unavailable'] = True
        except requests.RequestException: cfg['unavailable'] = True
        try: history = call('media', '/drive/items', params={'limit': 20, 'offset': request.args.get('offset', 0)}).json()
        except APIError as exc:
            if exc.status in (401, 403): raise
            history['unavailable'] = True
        except requests.RequestException: history['unavailable'] = True
        return render_template('drive.html', config=cfg, history=history, site_form=site_form or {}, site_error=site_error, site_saved=site_saved), status
    @app.post('/drive/credentials')
    def drive_credentials():
        upload = request.files.get('oauth_client')
        if not upload: raise APIError(400, 'credentials_required', 'Selecione o arquivo JSON do cliente OAuth Google')
        content = upload.read(65537)
        if len(content) > 65536: raise APIError(400, 'credentials_too_large', 'Arquivo de configuração maior que o esperado')
        try: data = json.loads(content)
        except (ValueError, UnicodeDecodeError): raise APIError(400, 'invalid_credentials_file', 'Selecione um arquivo JSON válido') from None
        call('media', '/drive/config', method='POST', json={'oauth_client': data})
        flash('Configuração Google salva. Agora conecte sua conta.')
        return redirect('/drive')
    @app.post('/drive/folder')
    def drive_folder():
        call('media', '/drive/config', method='POST', json={'folder': request.form.get('folder', ''), 'site_id': request.form.get('site_id', ''), 'enabled': request.form.get('enabled') == 'on'})
        flash('Pasta e local das próximas fotos atualizados.')
        return redirect('/drive')
    @app.post('/drive/connect')
    def drive_connect(): return redirect(call('media', '/drive/authorize', method='POST').json()['url'])
    @app.get('/drive/callback')
    def drive_callback():
        if request.args.get('error'):
            flash('A conexão com o Google não foi autorizada. Você pode tentar novamente.')
            return redirect('/drive')
        call('media', '/drive/callback', method='POST', json={'state': request.args.get('state'), 'code': request.args.get('code')})
        flash('Google conectado. Escolha a pasta, o local e ative a entrada de fotos.')
        return redirect('/drive')
    @app.post('/drive/disconnect')
    def drive_disconnect():
        call('media', '/drive/disconnect', method='POST')
        flash('Entrada pelo Drive desativada e conexão local removida. As fotos importadas foram preservadas.')
        return redirect('/drive')
    @app.post('/drive/retry/<file_id>')
    def drive_retry(file_id):
        call('media', '/drive/items/'+file_id+'/retry', method='POST')
        flash('Nova tentativa agendada.')
        return redirect('/drive')
    @app.post('/sites')
    def save_site():
        values = {'site_id': request.form.get('site_id', ''), 'name': request.form.get('name', '')}
        try:
            identifier = normalize_site_id(values['site_id'])
            name = values['name'].strip()
            if not 1 <= len(name) <= 100: raise ValueError('Informe um nome para exibição de até 100 caracteres.')
            call('measurements', '/sites', method='POST', json={'site_id': identifier, 'name': name})
        except ValueError as exc:
            return drive_page(site_form=values, site_error=str(exc), status=400)
        except APIError as exc:
            if exc.status in (401, 403): raise
            return drive_page(site_form=values, site_error=exc.message, status=exc.status)
        except requests.RequestException:
            return drive_page(site_form=values, site_error='Não foi possível salvar o local agora. Seus dados foram mantidos; tente novamente.', status=503)
        session['site_saved'] = {'site_id': identifier, 'name': name}
        return redirect('/drive#site-form')
    @app.get('/readings')
    def readings():
        return redirect('/consulta?'+urlencode({**request.args.to_dict(),'tab':'measurements'}))
    def users_page(error=None, status=200):
        try: data = call('auth', '/users', params={'limit': 20, 'offset': request.args.get('offset', request.form.get('offset', 0))}).json()
        except APIError as exc:
            if exc.status in (401, 403): raise
            error, status = error or exc.message, exc.status
            data = {'items': [], 'total': None, 'offset': 0, 'limit': 20, 'unavailable': True}
        except requests.RequestException:
            error, status = error or 'A administração de usuários está temporariamente indisponível. Tente novamente.', 503
            data = {'items': [], 'total': None, 'offset': 0, 'limit': 20, 'unavailable': True}
        return render_template('users.html', data=data, error=error, success=session.pop('role_update', None)), status
    @app.get('/users')
    def users(): return users_page()
    @app.post('/users/<user_id>/role')
    def update_user_role(user_id):
        try:
            role = request.form.get('role')
            if role not in ('leitor', 'operador'): raise APIError(400, 'invalid_role', 'Escolha leitor ou operador')
            result = call('auth', '/users/'+user_id+'/role', method='POST', json={'role': role}).json()
        except APIError as exc:
            if exc.status in (401, 403): raise
            return users_page(error=exc.message, status=exc.status)
        except requests.RequestException:
            return users_page(error='Não foi possível alterar o perfil agora. Tente novamente.', status=503)
        session['role_update'] = {'username': result['username'], 'role': result['role'], 'changed': result['changed']}
        return redirect('/users?'+urlencode({'offset': request.form.get('offset', '0')}))
    @app.route('/images', methods=['GET', 'POST'])
    def images():
        if request.method == 'POST':
            upload = request.files['image']
            fields = {k: request.form[k] for k in ('site_id', 'source', 'capture_id')}
            if request.form.get('captured_at'): fields['captured_at'] = capture_time(request.form['captured_at'])
            response = call('media', '/images', method='POST', headers={'Idempotency-Key': request.form['upload_key']}, data=fields, files={'image': (upload.filename, upload.stream, upload.mimetype)})
            image_id = response.json()['image_id']
            try: call('analysis', '/jobs', method='POST', json={'image_id': image_id})
            except (APIError, requests.RequestException): flash('Foto salva. A análise será iniciada automaticamente quando o processador estiver disponível.')
            return redirect('/images/'+image_id)
        filters, query = period_query(request.args)
        data = call('media', '/images', params=query).json()
        enrich_photos(data['items'],include_result=True)
        return render_template('images.html', data=data, filters=filters, upload_key=str(uuid.uuid4()))
    @app.get('/consulta')
    def consultation():
        args = request.args.to_dict()
        if not args.get('start_date') and not args.get('end_date'):
            args['start_date'] = utcnow().astimezone(ZoneInfo('America/Sao_Paulo')).date().isoformat()
        filters, query = period_query(args)
        tab=args.get('tab','measurements')
        if tab not in ('measurements','photos'):raise APIError(400,'invalid_tab','Escolha uma aba válida.')
        offsets={}
        try:
            for name in ('measurements','photos'):
                value=int(args.get(name+'_offset',args.get('offset',0) if tab==name else 0))
                if not 0<=value<=2**63-1:raise ValueError('Página inválida')
                offsets[name]=value
        except (ValueError,TypeError):raise APIError(400,'invalid_page','Escolha uma página válida.')
        filters.pop('offset',None)
        filters.update(tab=tab,measurements_offset=offsets['measurements'],photos_offset=offsets['photos'])
        query['offset']=offsets[tab]
        readings=photos=None
        if tab=='measurements':readings=call('measurements','/readings',params={**query,'limit':20}).json()
        else:
            photos=call('media','/images',params={key:value for key,value in {**query,'limit':10}.items() if key!='sort'}).json()
            enrich_photos(photos['items'],include_result=True)
        return render_template('consultation.html',filters=filters,readings=readings,photos=photos,tab=tab,page_data=readings if tab=='measurements' else photos)
    @app.get('/images/<image_id>')
    def detail(image_id):
        photo = call('media', '/images/'+image_id).json()
        match = None
        results = []
        def partial_error(exc, message):
            if isinstance(exc, APIError) and exc.status < 500: raise exc
            flash(message)
        try:
            match = call('measurements', '/nearest', params={'site_id': photo.get('site_id', photo.get('vase_id')), 'captured_at': photo['captured_at'], **({'capture_id': photo['capture_id']} if photo.get('capture_id') else {})}).json()
        except (APIError, requests.RequestException) as exc:
            partial_error(exc, 'Medições temporariamente indisponíveis. A foto permanece salva; atualize para consultar a associação.')
        try:
            jobs = call('analysis', '/jobs', params={'image_id': image_id}).json()['items']
            for job in jobs:
                results.append(call('analysis', '/jobs/'+job['job_id']).json())
        except (APIError, requests.RequestException) as exc:
            partial_error(exc, 'Análises temporariamente indisponíveis. Os resultados salvos serão consultados ao atualizar.')
            # Diferencie um histórico indisponível de um histórico vazio.
            if not results: results = None
        version=os.getenv('PIPELINE_VERSION','scene-yolov8n-enhanced-ocr-v8')
        analysis_pending=results is None or not any(job.get('pipeline_version')==version and job.get('status') in ('succeeded','failed') for job in results)
        draft=session.pop('ocr_review_draft',None)
        return render_template('detail.html', photo=photo, match=match, jobs=results,analysis_pending=analysis_pending,review_draft=draft)
    @app.post('/images/<image_id>/ocr-review')
    def review_ocr(image_id):
        if not OPERATOR_SCOPES<=set(session.get('scope','').split()):raise APIError(403,'operator_required','Somente operadores podem revisar o texto.')
        job_id=str(uuid.UUID(request.form.get('job_id','')))
        # O resultado revisado deve pertencer à foto aberta na tela.
        job=call('analysis','/jobs/'+job_id).json()
        if job.get('image_id')!=image_id:raise APIError(400,'wrong_image','Análise não pertence a esta foto.')
        text=request.form.get('text','')
        try:
            revision=int(request.form.get('revision','0'))
            call('analysis','/jobs/'+job_id+'/ocr-review',method='PUT',json={'text':text,'revision':revision})
        except (APIError,requests.RequestException,ValueError) as error:
            if isinstance(error,APIError) and error.status in (401,403):raise
            session['ocr_review_draft']={'job_id':job_id,'text':text[:5000]}
            flash(error.message if isinstance(error,APIError) else 'Não foi possível salvar a revisão. Seu texto foi mantido; tente novamente.')
        else:flash('Revisão do texto salva com sucesso. O resultado automático foi preservado.','success')
        return redirect('/images/'+image_id+'#ocr-'+job_id)
    @app.get('/images/<image_id>/content')
    def content(image_id):
        response = call('media', '/images/'+image_id+'/content')
        return Response(response.content, content_type=response.headers['Content-Type'])
    @app.post('/images/<image_id>/analyze')
    def analyze(image_id):
        job_id = request.form.get('job_id')
        call('analysis', '/jobs/'+job_id+'/retry' if job_id else '/jobs', method='POST', json={'image_id': image_id})
        return redirect('/images/'+image_id)
    @app.post('/images/<image_id>/delete')
    def delete_image(image_id):
        call('media', '/images/'+image_id, method='DELETE')
        flash('Foto e análises associadas excluídas.')
        return redirect('/images')
    return app
