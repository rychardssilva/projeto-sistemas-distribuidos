"""Busca originais na pasta configurada e usa as APIs autenticadas do projeto."""
import io
import os
import time
import requests
from common.http import service_token
from common.photo_metadata import camera_capture
from services.media.app import validate_image
from services.media.drive import TOKEN_URL, DRIVE_URL

MAX_BYTES = 10*1024*1024


class Importer:
    def __init__(self):
        self.token = None

    def api(self, path, method='GET', service='media', **kwargs):
        extra_headers = kwargs.pop('headers', {})
        for _ in range(2):
            if not self.token:
                self.token = service_token('drive-importer', 'measurements:read media:read media:write analysis:write')
            response = requests.request(method, f'http://{service}:8000'+path, headers={'Authorization': 'Bearer '+self.token, **extra_headers}, timeout=30, **kwargs)
            if response.status_code != 401:
                response.raise_for_status()
                return response
            self.token = None
            for file in kwargs.get('files', {}).values():
                if isinstance(file, tuple) and hasattr(file[1], 'seek'): file[1].seek(0)
        raise ValueError('service_unavailable')

    def list_files(self, config, token):
        headers = {'Authorization': 'Bearer '+token}
        response = requests.get(DRIVE_URL+'/'+config['folder_id'], headers=headers, params={'fields': 'id,name,mimeType,trashed', 'supportsAllDrives': 'true'}, timeout=20)
        if not response.ok: raise ValueError('folder_access_failed')
        folder = response.json()
        if folder.get('trashed') or folder.get('mimeType') != 'application/vnd.google-apps.folder': raise ValueError('folder_access_failed')
        self.api('/drive/worker/status', 'POST', json={'folder_name': folder.get('name', ''), 'error': None})
        page_token = None
        while True:
            params = {'q': f"'{config['folder_id']}' in parents and trashed = false and (mimeType = 'image/jpeg' or mimeType = 'image/png')", 'fields': 'nextPageToken,files(id,name,size,mimeType)', 'pageSize': 100, 'orderBy': 'createdTime desc', 'supportsAllDrives': 'true', 'includeItemsFromAllDrives': 'true'}
            if page_token: params['pageToken'] = page_token
            response = requests.get(DRIVE_URL, headers=headers, params=params, timeout=20)
            if not response.ok: raise ValueError('folder_access_failed')
            body = response.json()
            yield from body.get('files', [])
            page_token = body.get('nextPageToken')
            if not page_token: break

    def download(self, identifier, token):
        response = requests.get(DRIVE_URL+'/'+identifier, headers={'Authorization': 'Bearer '+token}, params={'alt': 'media', 'supportsAllDrives': 'true'}, timeout=(5, 30), stream=True)
        try:
            if not response.ok: raise ValueError('download_failed')
            content = bytearray()
            for chunk in response.iter_content(64*1024):
                content.extend(chunk)
                if len(content) > MAX_BYTES: raise ValueError('image_too_large')
            return bytes(content)
        finally:
            response.close()

    def process(self, file, config, google_token):
        claimed = self.api('/drive/worker/claim', 'POST', json={'file_id': file['id'], 'filename': file.get('name'), 'folder_id': config['folder_id'], 'site_id': config['site_id']}).json()
        if not claimed['claimed']: return
        result = {'lease': claimed['lease'], 'status': 'failed', 'error': 'service_unavailable'}
        try:
            if int(file.get('size', 0)) > MAX_BYTES: raise ValueError('image_too_large')
            content = self.download(file['id'], google_token)
            try:
                validate_image(content)
                if not camera_capture(content): raise ValueError('capture_metadata_missing')
            except ValueError as exc:
                if str(exc) == 'capture_metadata_missing': raise
                raise ValueError('invalid_image') from None
            fields = {'site_id': claimed.get('site_id', config['site_id']), 'source': 'own_photo', 'drive_file_id': file['id']}
            image = self.api('/images', 'POST', headers={'Idempotency-Key': 'drive-'+file['id']}, data=fields, files={'image': (file.get('name', 'foto.jpg'), io.BytesIO(content), file.get('mimeType', 'image/jpeg'))}).json()
            result['image_id'] = image['image_id']
            try:
                self.api('/jobs', 'POST', service='analysis', json={'image_id': image['image_id']})
            except requests.RequestException:
                raise ValueError('analysis_pending') from None
            result.update(status='imported', error=None)
        except ValueError as exc:
            allowed = {'capture_metadata_missing', 'invalid_image', 'download_failed', 'analysis_pending', 'image_too_large'}
            result['error'] = str(exc) if str(exc) in allowed else 'service_unavailable'
        except requests.RequestException:
            pass
        except Exception as exc:
            from common.http import APIError
            if isinstance(exc, APIError): result['error'] = 'image_too_large' if exc.status == 413 else 'invalid_image'
            else: raise
        self.api('/drive/worker/items/'+file['id'], 'POST', json=result)

    def poll(self):
        config = self.api('/drive/worker/config').json()
        if not config.get('enabled'): return
        try:
            response = requests.post(TOKEN_URL, data={'grant_type': 'refresh_token', 'client_id': config['client_id'], 'client_secret': config['client_secret'], 'refresh_token': config['refresh_token']}, timeout=20)
            if not response.ok: raise ValueError('google_access_failed')
            token = response.json().get('access_token')
            if not token: raise ValueError('google_access_failed')
            for file in self.list_files(config, token):
                self.process(file, config, token)
            self.api('/drive/worker/status', 'POST', json={'error': None})
        except (requests.RequestException, ValueError) as exc:
            error = str(exc) if isinstance(exc, ValueError) and str(exc) in ('google_access_failed', 'folder_access_failed') else 'service_unavailable'
            self.api('/drive/worker/status', 'POST', json={'error': error})


def main():
    importer = Importer()
    while True:
        try: importer.poll()
        except Exception as exc:
            # Não registra respostas do Google, tokens, nomes de arquivos ou credenciais.
            print({'service': 'drive-importer', 'error_type': type(exc).__name__}, flush=True)
        time.sleep(30)


if __name__ == '__main__': main()
