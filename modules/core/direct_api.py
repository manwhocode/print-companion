"""Local UI RPC. The accounting thread remains the only writer to the store."""
import concurrent.futures
import json
import logging
import queue
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pc_dispatcher import Dispatcher, ID
from pc_routes import WEB

GRANTS = 'b3_pc_grants'
MAX_BODY = 8 * 1024 * 1024
KEY = re.compile(r'[0-9a-f]{64}')


dispatch = Dispatcher()


def relay(operation, payload, ident, timeout, expires_at, voice_link=None):
    expires = min(time.time()+timeout, expires_at) if expires_at is not None else time.time()+timeout
    req = dict(operation=operation, payload=payload, expiresAt=expires)
    if voice_link is not None:
        req['b3VoiceLink'] = voice_link
    return dispatch.call(ident, req, min(timeout, expires-time.time()))


class Access:
    """Verify permission to write through Moonraker once per tab. No token on disk."""
    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}
        self.live = {}

    def issue(self, records, origin, ttl):
        with self.lock:
            key = secrets.token_hex(32)
            if len(records) >= 64:
                records.pop(next(iter(records)))
            records[key] = (time.monotonic()+ttl, origin)
            return key

    def open(self, store, origin, challenge):
        with self.lock:
            end, owner = self.pending.pop(challenge, (0, None))
        if owner != origin or end <= time.monotonic():
            raise PermissionError()
        if store.get(GRANTS, challenge) != 1:
            raise PermissionError()
        store.delete(GRANTS, challenge)
        return self.issue(self.live, origin, 600)

    def valid(self, origin, token):
        with self.lock:
            end, owner = self.live.get(token, (0, None))
            return owner == origin and time.monotonic() < end


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, status, result):
        data = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        try:
            self.handle_call()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except PermissionError:
            self.respond(403, {'ok':False})
        except (ValueError, KeyError, TypeError, RecursionError):
            self.respond(400, {'ok':False})
        except Exception:
            self.respond(503, {'ok':False})

    def handle_call(self):
        h = self.headers
        scheme = h.get('X-Companion-Scheme')
        origin = h.get('Origin')
        if (self.path != '/' or scheme not in ('http','https') or not h.get('Host')
                or origin != scheme+'://'+h['Host'] or h.get('Sec-Fetch-Site','same-origin') != 'same-origin'
                or h.get_content_type() != 'application/json' or h.get('Transfer-Encoding')):
            raise PermissionError()
        mode = h.get('X-Companion-Action')
        gate = self.server.access
        broker = self.server.broker
        if mode in ('call','integration','modules') and not gate.valid(origin, h.get('X-Companion-Session')):
            return self.respond(401, {'renew':True})
        size = int(h.get('Content-Length','0'))
        if not 0 < size <= (MAX_BODY if mode == 'call' else 128*1024 if mode == 'integration' else 1024 if mode == 'modules' else 256):
            return self.respond(413, {'ok':False})
        self.connection.settimeout(12)
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError()
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        if mode == 'challenge':
            return self.respond(200, {'challenge':gate.issue(gate.pending, origin, 25)})
        if mode == 'open':
            challenge = data.get('challenge','')
            if not KEY.fullmatch(challenge):
                raise PermissionError()
            return self.respond(200, {'token':gate.open(broker.store, origin, challenge)})
        if mode == 'modules':
            features = broker.store.features
            if data and scheme != 'https':
                raise PermissionError()
            from pc_services import ModuleBusy
            try:
                value = features.change_switch(data) if data else features.state()
            except ModuleBusy:
                return self.respond(200, {'ok':False, 'error':'module_busy'})
            return self.respond(200, {'ok':True, 'value':value})
        if mode == 'integration':
            # No relay into the database or untrusted action aliases. Never expose
            # local-only operations, credentials or provider exception strings.
            if scheme != 'https' or set(data) != {'action', 'payload'}:
                raise PermissionError()
            from media import settings
            import hashlib
            owner = hashlib.sha256(h['X-Companion-Session'].encode()).hexdigest()
            if hasattr(broker.store.features, 'refresh_packages'):
                broker.store.features.refresh_packages()
            value = settings(broker.store.features, data['action'], data['payload'], web_token=owner)
            return self.respond(200, {'ok':True, 'value':value})
        if mode != 'call' or set(data) != {'id','operation','payload','timeoutMs'}:
            raise ValueError()
        ident, op, ms = data['id'], data['operation'], data['timeoutMs']
        maximum = 1800000 if op == 'recovery_resume' else 300000
        if (not ID.fullmatch(ident) or op not in WEB or type(ms) is not int
                or not 0 < ms <= maximum or not isinstance(data['payload'],dict)):
            raise ValueError()
        request = dict(operation=op, payload=data['payload'], expiresAt=time.time()+ms/1000)
        json.dumps(request, allow_nan=False)
        try:
            result = broker.call(ident, request, ms/1000)
        except ValueError as exc:
            return self.respond(200, {'ok':False,'error':str(exc)[:700]})
        except (queue.Full, concurrent.futures.TimeoutError, TimeoutError):
            return self.respond(503, {'ok':False})
        self.respond(200, {'ok':True,'value':result})


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, broker, port):
        self.broker = broker
        self.access = Access()
        self.slots = threading.BoundedSemaphore(10)
        super().__init__(('127.0.0.1', port), Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        request.settimeout(15)
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def start(store):
    dispatch.store = store
    try:
        server = LocalServer(dispatch, 18787)
    except OSError:
        logging.exception('Print Companion local API unavailable')
        return
    threading.Thread(target=server.serve_forever, name='pc-api', daemon=True).start()
