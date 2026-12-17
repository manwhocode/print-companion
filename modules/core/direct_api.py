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

GRANTS = 'b3_pc_grants'
MAX_BODY = 8 * 1024 * 1024
ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
KEY = re.compile(r'[0-9a-f]{64}')
WEB = frozenset("""
    internet_speed telegram_link_status flow_state flow_save flow_boost tower_packs
    ready_model_find ironing_save ready_model camera_session companion_info
    models_state models_save models_delete models_stats logs_export logs_prepare_clear logs_clear
    dryer_notifications dryer_state dryer_profiles dryer_profile_save dryer_action
    filament_unload_state filament_unload_prepare filament_unload_start
    quiet_state quiet_apply quiet_restart_check night_state night_configure
    print_player_state print_player_action print_player_prepare print_player_start
    magnet_state magnet_prepare magnet_arm magnet_action recovery_state recovery_prepare recovery_resume
    timed_pause_state timed_pause_prepare timed_pause_arm timed_pause_cancel
    schedule_state schedule_prepare schedule_arm schedule_cancel maintenance_state maintenance_change
    bed_calibration_prepare bed_calibration_start vibration_calibration_prepare vibration_calibration_start
    calibration_run_state calibration_run_prepare calibration_run_start calibration_run_stop
    feeder_state feeder_prepare feeder_apply feeder_restart_check
    export backups load_backup preview import calibration_mode library inventory calibration review
""".split())


class Dispatcher:
    def __init__(self):
        self.store = None
        self.queue = queue.Queue(24)
        self.lock = threading.Lock()
        self.seen = {}

    def call(self, ident, request, timeout):
        maximum = 1800 if request.get('operation') == 'recovery_resume' else 600
        if not self.store or not ID.fullmatch(ident) or not 0 < timeout <= maximum:
            raise ValueError('Companion not ready or invalid request')
        now = time.monotonic()
        until = now + timeout
        future = concurrent.futures.Future()
        with self.lock:
            self.seen = {k:v for k,v in self.seen.items() if v > now}
            if ident in self.seen:
                raise ValueError('Duplicate request. Check the current printer state.')
            if len(self.seen) >= 4096:
                raise ValueError('Too many requests')
            self.seen[ident] = max(until, now + (90 if request['operation']=='print_player_state' else 600))
        if request['operation'] == 'print_player_state':
            # No mutations. Handler uses fresh status and history, never a cached authorization.
            return self.execute(ident, request)
        self.queue.put_nowait((ident, request, until, future))
        try:
            return future.result(timeout)
        except concurrent.futures.TimeoutError:
            future.cancel()
            raise

    def execute(self, ident, request):
        s = self.store
        if request['expiresAt'] <= time.time():
            raise ValueError('Request expired')
        # This display is built exclusively from the live printer and history.
        # It neither reads nor authorizes changes to inventory during a commit.
        if request['operation'] == 'print_player_state':
            return s.handle(ident, request)
        if s.journal.exists():
            raise ValueError('Storage recovery pending')
        control=s.get('b3_print_companion','u1_data_storage_v1',{})
        if control.get('state')!='ready' or control.get('version')!=1:
            raise ValueError('Storage recovery pending')
        return s.handle(ident, request)

    def serve_for(self, seconds):
        # Wait on the queue instead of sleeping between service ticks.
        end = time.monotonic() + seconds
        while not self.store.journal.exists():
            left = end - time.monotonic()
            if left <= 0:
                return
            try:
                ident, req, until, future = self.queue.get(timeout=left)
            except queue.Empty:
                return
            try:
                if not future.set_running_or_notify_cancel():
                    continue
                if time.monotonic() >= until:
                    raise TimeoutError('Request expired')
                future.set_result(self.execute(ident, req))
            except Exception as exc:
                future.set_exception(exc)
            finally:
                self.queue.task_done()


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
        if mode == 'call' and not gate.valid(origin, h.get('X-Companion-Session')):
            return self.respond(401, {'renew':True})
        size = int(h.get('Content-Length','0'))
        if not 0 < size <= (MAX_BODY if mode == 'call' else 256):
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
