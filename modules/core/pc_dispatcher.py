"""Serialize mutations on the accounting thread, independent of HTTP and voice."""
import concurrent.futures
import heapq
import queue
import re
import threading
import time

ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')


class Dispatcher:
    def __init__(self):
        self.store = None
        self.queue = queue.Queue(24)
        self.lock = threading.Lock()
        self.seen = {}
        self.expiry = []

    def call(self, ident, request, timeout):
        maximum = 1800 if request.get('operation') == 'recovery_resume' else 600
        if not self.store or not ID.fullmatch(ident) or not 0 < timeout <= maximum:
            raise ValueError('Companion not ready or invalid request')
        now = time.monotonic()
        until = now + timeout
        future = concurrent.futures.Future()
        with self.lock:
            while self.expiry and self.expiry[0][0] <= now:
                _, expired = heapq.heappop(self.expiry)
                self.seen.pop(expired, None)
            if ident in self.seen:
                raise ValueError('Duplicate request. Check the current printer state.')
            if len(self.seen) >= 4096:
                raise ValueError('Too many requests')
            self.seen[ident] = max(until, now + (90 if request['operation']=='print_player_state' else 600))
            heapq.heappush(self.expiry, (self.seen[ident], ident))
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
        if request['operation'] == '_module_switch':
            return s.features.apply_switch(request['payload'])
        return s.handle(ident, request)

    def serve_pending(self, timeout=0):
        """Process at most one command at a transaction boundary."""
        if self.store.journal.exists():
            return False
        try:
            ident, req, until, future = self.queue.get(timeout=timeout)
        except queue.Empty:
            return False
        try:
            if future.set_running_or_notify_cancel():
                if time.monotonic() >= until:
                    raise TimeoutError('Request expired')
                future.set_result(self.execute(ident, req))
        except Exception as exc:
            future.set_exception(exc)
        finally:
            self.queue.task_done()
        return True

    def serve_for(self, seconds):
        end = time.monotonic() + seconds
        while True:
            left = end - time.monotonic()
            if left <= 0 or not self.serve_pending(left):
                return
