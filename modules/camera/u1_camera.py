import media
"""On-demand stock U1 camera snapshots for the existing nginx webcam proxy.

Uses the stock camera.start_monitor LAN RPC and /tmp/.monitor.jpg interface.
It never stops native camera sessions, restarts unisrv, or sends G-code.
"""
import json
import logging
import os
from pathlib import Path
import stat
import subprocess
import threading
import time
import secrets
import shutil
import uuid
import zipfile
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

EXPORT_LIMIT = 128 * 1024 * 1024
PHOTO_LIMIT = 4 * 1024 * 1024


class ZipStream:
    """Unseekable ZIP output: no whole-archive RAM buffer or temporary file."""
    def __init__(self, stream): self.stream, self.position = stream, 0
    def tell(self): return self.position
    def flush(self): self.stream.flush()
    def write(self, data):
        if self.position + len(data) > EXPORT_LIMIT + 2 * 1024 * 1024:
            raise ValueError('Photo export too large')
        self.stream.write(data)
        self.position += len(data)
        return len(data)


class StockCamera:
    def __init__(self, path='/tmp/.monitor.jpg'):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.last_wake = -float('inf')

    def read(self, after=0, before=0):
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
            with os.fdopen(fd, 'rb') as image:
                info = os.fstat(image.fileno())
                if not stat.S_ISREG(info.st_mode) or not 4 <= info.st_size <= 4 * 1024 * 1024:
                    return None
                if (after and info.st_mtime <= after) or (before and info.st_mtime >= before):
                    return None
                if not 0 <= time.time() - info.st_mtime <= 5:
                    return None
                data = image.read(4 * 1024 * 1024 + 1)
            if len(data) <= 4 * 1024 * 1024 and data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9'):
                return data
        except OSError:
            pass
        return None

    def snapshot(self):
        frame = self.read()
        if frame is not None:
            return frame
        with self.lock:
            frame = self.read()
            if frame is not None:
                return frame
            now = time.monotonic()
            if now - self.last_wake < 30:
                return None
            self.last_wake = now
            request = {'jsonrpc': '2.0', 'id': int(time.time() * 1000),
                       'method': 'camera.start_monitor', 'params': {'domain': 'lan', 'interval': 0}}
            try:
                subprocess.run(['mosquitto_pub', '-h', '127.0.0.1', '-p', '1883', '-t', 'camera/request',
                                '-m', json.dumps(request)], timeout=4, check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                logging.warning('Stock camera preview wake unavailable')
                return None
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                frame = self.read()
                if frame is not None:
                    return frame
                time.sleep(.15)
        return None


def moon(path, payload=None):
    request = urllib.request.Request('http://127.0.0.1:7125' + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=4) as response:
        return json.load(response)['result']


def atomic(path, value):
    temporary = path.with_suffix('.next')
    with temporary.open('w') as stream:
        json.dump(value, stream, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.chmod(0o600)
    os.replace(temporary, path)


class CameraGallery:
    def __init__(self, camera, folder='/userdata/bespok3d/var/lib/print-companion-accounting/filament-ui-data/camera', notifications=None):
        self.camera = camera
        self.candidate = (None, None)
        self.folder = Path(folder)
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.photos = self.folder / 'photos'
        self.photos.mkdir(mode=0o700, exist_ok=True)
        self.lock = threading.RLock()
        self.light_lock = threading.RLock()
        self.token = secrets.token_hex(24)
        key = self.folder / 'hook.key'
        if not key.exists(): atomic(key, secrets.token_hex(24))
        self.hook_key = json.loads(key.read_text())
        self.notifications = notifications

    def settings(self):
        try: return json.loads((self.folder / 'settings.json').read_text())
        except (OSError, ValueError): return {'finishPhoto': False, 'lastError': False}

    def entries(self):
        rows = []
        for path in self.photos.glob('*.json'):
            try:
                row = json.loads(path.read_text())
                if self.photo(row['id']).is_file(): rows.append(row)
            except (OSError, ValueError, KeyError): pass
        return sorted(rows, key=lambda row: row['createdAt'], reverse=True)

    def photo(self, ident):
        if not isinstance(ident, str) or str(uuid.UUID(ident)) != ident: raise ValueError('Invalid photo ID')
        return self.photos / (ident + '.jpg')

    def state(self):
        light = moon('/printer/objects/query?led%20cavity_led')['status']['led cavity_led']['color_data'][0][3]
        return {'token': self.token, 'light': light > 0, 'photos': self.entries(), **self.settings()}

    def capture(self, source='manual', filename='', after=0, before=0, staged=None):
        with self.lock:
            if source == 'finish' and not self.settings().get('finishPhoto'): return {'skipped': True}
            if len(self.entries()) >= 1000 or shutil.disk_usage(self.folder).free < 64 * 1024 * 1024:
                raise ValueError('Gallery full')
            deadline = time.monotonic() + 5
            if source == 'finish' and not staged:
                raise ValueError('Missing pre-descent frame')
            if before and time.time() >= before:
                raise ValueError('Photo deadline missed')
            frame = staged
            while staged is None:
                frame = self.camera.snapshot()
                if before and time.time() >= before: raise ValueError('Photo deadline missed')
                if frame is not None and (not after or self.camera.path.stat().st_mtime > after): break
                if time.monotonic() >= deadline: raise ValueError('No fresh camera frame')
                time.sleep(.15)
            ident = str(uuid.uuid4())
            photo = self.photo(ident)
            temporary = photo.with_suffix('.next')
            with temporary.open('wb') as stream:
                stream.write(frame); stream.flush(); os.fsync(stream.fileno())
            temporary.chmod(0o600); os.replace(temporary, photo)
            row = {'id': ident, 'createdAt': time.time(), 'source': source, 'filename': str(filename)[:512]}
            try: atomic(photo.with_suffix('.json'), row)
            except BaseException:
                photo.unlink(missing_ok=True)
                raise
            if source == 'finish':
                atomic(self.folder / 'settings.json', {**self.settings(), 'lastError': False})
                if self.notifications:
                    self.notifications.publish('photo.ready', row)
            return row

    def capture_lit(self):
        with self.light_lock:
            previous = moon('/printer/objects/query?led%20cavity_led')['status']['led cavity_led']['color_data'][0][3]
            try:
                if previous < 1:
                    moon('/printer/gcode/script', {'script': 'SET_LED LED=cavity_led WHITE=1'})
                after = time.time() + (1.2 if previous < 1 else 0)
                filename = moon('/printer/objects/query?print_stats')['status']['print_stats'].get('filename', '')
                return self.capture(filename=filename, after=after)
            finally:
                if previous < 1:
                    moon('/printer/gcode/script', {'script': 'SET_LED LED=cavity_led WHITE=%.6f' % previous})

    def finish_event(self, action, payload):
        """Keep one private candidate in RAM. Only completion can publish it."""
        job, name = payload.get('job'), payload.get('filename')
        if not job or not name or not self.settings().get('finishPhoto'):
            return {'skipped': True}
        key = (job, name)
        if action == 'prime':
            stats = moon('/printer/objects/query?print_stats')['status']['print_stats']
            if stats.get('state') != 'printing' or stats.get('filename') != name:
                return {'ready': False}
            with self.lock:
                self.candidate = (key, None)
            return {'ready': self.camera.snapshot() is not None}
        before = float(payload['before'])
        if action == 'stage':
            after = float(payload['after'])
            if not time.time()-3 <= after < before <= time.time()+16:
                return {'skipped': True}
            time.sleep(max(0, after-time.time()))
            while True:
                frame = self.camera.read(after, before)
                if frame:
                    with self.lock:
                        if self.candidate[0] == key and self.settings().get('finishPhoto'):
                            self.candidate = (key, frame)
                            return {'staged': True}
                    break
                if time.time() >= before:
                    break
                time.sleep(.075)
            return {'skipped': True}
        if action != 'finish' or time.time() >= before:
            return {'skipped': True}
        with self.lock:
            if self.candidate[0] != key:
                return {'skipped': True}
            frame = self.candidate[1]
            self.candidate = (None, None)
            if frame is None:
                raise ValueError('No fresh frame before bed descent')
            stats = moon('/printer/objects/query?print_stats')['status']['print_stats']
            if stats.get('state') != 'complete' or stats.get('filename') != name:
                return {'skipped': True}
            return self.capture('finish', name, before=before, staged=frame)

    def change(self, action, payload):
        if action == 'capture':
            return self.capture_lit()
        if action == 'light':
            if type(payload.get('enabled')) is not bool: raise ValueError('Invalid light setting')
            with self.light_lock:
                moon('/printer/gcode/script', {'script': 'SET_LED LED=cavity_led WHITE=' + ('1' if payload['enabled'] else '0')})
            return {'ok': True}
        with self.lock:
            if action == 'settings' and type(payload.get('finishPhoto')) is bool:
                atomic(self.folder / 'settings.json', {**self.settings(), 'finishPhoto': payload['finishPhoto']})
            elif action == 'delete':
                paths = self.selected(payload)
                for path in paths:
                    path.unlink(missing_ok=True); path.with_suffix('.json').unlink(missing_ok=True)
            else: raise ValueError('Invalid camera action')
        return {'ok': True}

    def selected(self, payload):
        ids = payload.get('ids')
        if not isinstance(ids, list) or not 1 <= len(ids) <= 1000: raise ValueError('Invalid selection')
        paths = [self.photo(ident) for ident in dict.fromkeys(ids)]
        if any(not path.is_file() for path in paths): raise ValueError('Photo no longer exists')
        return paths

    def export_selection(self, payload):
        paths = self.selected(payload)
        total = 0
        for path in paths:
            state = path.lstat()
            if not stat.S_ISREG(state.st_mode) or not 4 <= state.st_size <= PHOTO_LIMIT:
                raise ValueError('Invalid photo')
            total += state.st_size
        if total > EXPORT_LIMIT: raise ValueError('Photo export too large')
        return paths


def serve(gallery, port=18786, services=None):
    camera = gallery.camera
    clients = threading.BoundedSemaphore(4)
    exports = threading.BoundedSemaphore(1)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *_):
            pass

        def online(self):
            if services is not None and not services.enabled('camera'):
                self.json(503, {'error': 'camera_unavailable'})
                return False
            return True

        def do_GET(self):
            if not self.online(): return
            url = urlsplit(self.path)
            params = parse_qs(url.query)
            action = params.get('action', [''])[0]
            if not media.admit(self, action):
                self.json(403, {'error': 'camera_access_required'}); return
            if action == 'session_state':
                self.json(200, {'token': gallery.token}); return
            if url.path != '/' or action not in ('snapshot', 'state', 'photo', 'telegram_state'):
                self.send_error(404)
                return
            if not clients.acquire(blocking=False):
                self.send_error(503)
                return
            try:
                if action == 'telegram_state':
                    self.json(200, {'token': gallery.token, 'telegram': services.change('telegram_state', {})}); return
                if action == 'state':
                    self.json(200, gallery.state()); return
                if action == 'photo':
                    frame = gallery.photo(params.get('id', [''])[0]).read_bytes()
                else:
                    frame = camera.snapshot()
                self.send_response(200 if frame is not None else 503)
                self.send_header('Content-Type', 'image/jpeg' if frame is not None else 'text/plain')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Content-Length', str(len(frame) if frame is not None else 0))
                self.end_headers()
                if frame is not None:
                    self.wfile.write(frame)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                self.json(503, {'error': 'camera_unavailable'})
            finally:
                clients.release()

        def json(self, status, value):
            data = json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status); self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(data)))
            self.end_headers(); self.wfile.write(data)

        def do_POST(self):
            if not self.online(): return
            if not clients.acquire(blocking=False):
                self.json(503, {'error': 'camera_busy'}); return
            try: self.post_action()
            finally: clients.release()

        def post_action(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 <= length <= 128*1024 or self.headers.get('Transfer-Encoding'):
                    raise ValueError()
                body = self.rfile.read(length)
                if len(body) != length: raise ValueError()
            except (OSError,ValueError):
                self.json(400, {'error':'invalid_request'}); return
            params = parse_qs(urlsplit(self.path).query)
            action = params.get('action', [''])[0]
            privileged = action in ('prime','stage','finish')
            hook = privileged and secrets.compare_digest(self.headers.get('X-U1-Camera-Hook', ''), gallery.hook_key)
            if not hook:
                allowed = media.admit(self, action)
                if allowed is None: return
                if not allowed:
                    self.json(403, {'error': 'camera_access_required'}); return
            if not hook and (privileged or not secrets.compare_digest(self.headers.get('X-U1-Camera-Token', ''), gallery.token)):
                self.json(403, {'error': 'camera_session_expired'}); return
            streaming = False
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 128 * 1024: raise ValueError('Invalid request size')
                payload = json.loads(body)
                if not isinstance(payload, dict): raise ValueError('Invalid request')
                if hook:
                    result = gallery.finish_event(action, payload)
                elif action == 'download':
                    if not exports.acquire(blocking=False):
                        self.json(503, {'error': 'camera_busy'}); return
                    try:
                        with gallery.lock: paths = gallery.export_selection(payload)
                        self.send_response(200); self.send_header('Content-Type', 'application/zip')
                        self.send_header('Content-Disposition', 'attachment; filename="U1-photos.zip"')
                        self.send_header('Cache-Control', 'no-store'); self.send_header('Connection', 'close')
                        self.close_connection = True
                        self.end_headers(); streaming = True
                        with zipfile.ZipFile(ZipStream(self.wfile), 'w', compression=zipfile.ZIP_STORED) as zipped:
                            for path in paths: zipped.write(path, 'U1-' + path.name)
                    finally: exports.release()
                    return
                elif services and action.startswith(('telegram_', 'voice_', 'advisor_')):
                    # Compatibility for older tabs. New clients use the common RPC.
                    result = media.settings(services, action, payload, self.headers)
                else: result = gallery.change(action, payload)
                self.json(200, result)
            except (BrokenPipeError, ConnectionResetError): pass
            except Exception:
                if streaming:
                    self.close_connection = True
                    return  # A second JSON/HTTP response would corrupt the ZIP.
                if action == 'finish':
                    with gallery.lock: atomic(gallery.folder / 'settings.json', {**gallery.settings(), 'lastError': True})
                self.json(503, {'error': 'camera_action_failed'})

    try:
        server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    except OSError:
        logging.warning('Camera preview port unavailable; existing webcam server left unchanged')
        return None
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, name='u1-camera-preview', daemon=True).start()
    return server
