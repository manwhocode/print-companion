"""One opt-in, bounded speed test on an idle U1. No user-supplied URLs or files."""
from pc_services import calibrating
import math
import ipaddress
import socket
import os
from contextlib import nullcontext
import statistics
import subprocess
import threading
import time

BASE = 'https://speed.cloudflare.com/'
REPORT = '%{http_code} %{time_namelookup} %{time_connect} %{time_total} %{size_download} %{size_upload}'
CURL = '/usr/bin/curl'


class Aborted(Exception):
    pass


def parse(raw, up, size):
    status, dns, connect, total, received, sent = raw.split()
    if status == b'403':
        raise Aborted('blocked')
    if status != b'200' or int(sent if up else received) != size:
        raise ValueError('incomplete')
    duration = float(total)
    latency = (float(connect) - float(dns)) * 1000
    if not (math.isfinite(duration) and duration > 0 and math.isfinite(latency) and 0 <= latency <= duration * 1000):
        raise ValueError('timing')
    # End-to-end throughput, including connection setup, as in the direct U1 benchmark.
    return latency, size * 8 / duration / 1e6


HOST = 'speed.cloudflare.com'


def public_v4(value):
    try:
        addr = ipaddress.IPv4Address(value)
        return str(addr) if addr.is_global and not addr.is_multicast else ''
    except ValueError:
        return ''


class Route:
    """Keep the working edge for this run only. Fallback still verifies the HTTPS host."""
    def __init__(self, notify):
        self.address = ''
        self.notify = notify
        self.failures = 0
        self.remaining = 72000000
        self.reserve = 0
        self.optional = False

    def retry(self, reason, failed, sent):
        # Count even timed-out uploads that sent the entire body before losing the response.
        if sent < 0 or sent > self.remaining:
            raise Aborted(reason)
        self.remaining -= sent
        self.failures += 1
        self.notify(retrying=True, retries=self.failures)
        self.address = ''
        try:
            addresses = socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)
        except OSError:
            addresses = []
        for record in addresses:
            candidate = public_v4(record[4][0])
            if candidate and candidate != failed:
                self.address = candidate
                break


def transfer(up, size, guard, route):
    for attempt in range(5):
        if route.remaining - route.reserve < size:
            raise Aborted('timeout')
        try:
            value = attempt_transfer(up, size, guard, route)
            route.remaining -= size
            if attempt:
                route.notify(retrying=False)
            return value
        except Retry as err:
            guard()
            route.retry(*err.args)
            guard()
            if route.optional:
                route.notify(retrying=False)
                return None
            if attempt >= 4 or route.failures >= 10:
                raise Aborted(err.args[0])
            # Use a smaller standard sample if the failed request used the available headroom.
            if size > route.remaining - route.reserve:
                size = sample_size(float('inf'), min(size, route.remaining - route.reserve))


class Retry(Exception):
    pass


def attempt_transfer(up, size, guard, route):
    guard()
    args = [CURL, '-q', '-4', '-sS', '--proto', '=https', '--connect-timeout', '5',
            '--speed-limit', '32', '--speed-time', '3',
            '--max-time', '2.5' if size == 1024 else ('6' if size <= 1000000 else '13'), '--output', '/dev/null',
            '--write-out', REPORT + ' IP=%{remote_ip}',
            '-H', 'Accept-Encoding: identity']
    if route.address:
        args += ['--resolve', HOST + ':443:' + route.address]
    if up:
        args += ['-H', 'Expect:', '-H', 'Content-Type: application/octet-stream',
                 '-H', 'Transfer-Encoding:', '-H', 'Content-Length: ' + str(size),
                 '-X', 'POST', '-T', '-', BASE + '__up']
    else:
        args += [BASE + '__down?bytes=' + str(size) + '&rnd=' + str(time.time_ns())]
    # Linux gives curl a finite, zero-filled in-memory file. No flash writes or
    # stdin pipe to stall while the worker checks whether a print has started.
    stream = os.fdopen(os.memfd_create('pc-speed'), 'w+b') if up else nullcontext(subprocess.DEVNULL)
    with stream as source:
        if up:
            source.truncate(size)
        with subprocess.Popen(args, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
            try:
                while True:
                    try:
                        output = process.communicate(timeout=0.8)[0]
                        break
                    except subprocess.TimeoutExpired:
                        guard()
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate()
    output, _, addr = output.partition(b' IP=')
    address = public_v4(addr.decode('ascii', 'ignore'))
    if process.returncode:
        reason = {6: 'dns', 28: 'timeout', 35: 'tls', 60: 'tls'}.get(process.returncode, 'network')
        fields = output.split()
        if process.returncode in (6, 7, 28, 52, 56) and len(fields) == 6 and fields[0] in (b'000', b'200'):
            # Account for any partial transfer before retrying. Never retry HTTP denials.
            used = int(fields[5 if up else 4])
            raise Retry(reason, address or route.address, used)
        raise Aborted(reason)
    result = parse(output, up, size)
    if address:
        route.address = address
    return result


def sample_size(rate, cap):
    sizes = [100000, 1000000, 10000000, 25000000]
    return max((size for size in sizes if size <= min(cap, rate * 1000000)), default=100000)


class Meter:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.data = {'phase': 'idle', 'progress': 0, 'running': False}
        self.next_start = 0

    def request(self, store, payload):
        action = payload.get('action')
        with self.lock:
            if action == 'stop' and self.data['running']:
                self.stop.set()
            elif action == 'start' and not self.data['running']:
                if payload.get('confirm') is not True:
                    raise ValueError('Explicit start required')
                if time.monotonic() >= self.next_start:
                    self.stop.clear()
                    self.data = {'phase': 'latency', 'progress': 0, 'running': True}
                    self.next_start = time.monotonic() + 15
                    task = threading.Thread(target=self.worker, args=(store,), name='pc-speed', daemon=True)
                    try:
                        task.start()
                    except RuntimeError:
                        self.data.update(phase='error', running=False, retrying=False, reason='network')
            elif action not in ('status', 'stop', 'start'):
                raise ValueError('Unknown speed action')
            return dict(self.data, wait=max(0, math.ceil(self.next_start - time.monotonic())))

    def update(self, **fields):
        with self.lock:
            self.data.update(fields)

    def worker(self, store):
        # The data queue must stay responsive to printer controls and cancellation.
        deadline = time.monotonic() + 60
        last_check = 0

        def guard(force=False):
            nonlocal last_check
            if self.stop.is_set():
                raise Aborted('stopped')
            now = time.monotonic()
            if now >= deadline:
                raise Aborted('timeout')
            if force or now - last_check >= 0.75:
                try:
                    store.require_idle(calibration=True)
                    if calibrating(store) or store.filament_unload.active:
                        raise ValueError('Busy')
                except Exception:
                    raise Aborted('busy')
                last_check = now

        try:
            guard(True)
            route = Route(self.update)
            times = []
            for _ in range(3):
                route.optional = bool(times)
                ping = transfer(False, 1024, guard, route)
                if ping is None:
                    break
                times.append(ping[0])
                self.update(latency=round(statistics.median(times), 1), progress=5*len(times))
            for up, key, pilot, cap, start in [(False, 'down', 1000000, 25000000, 15),
                                               (True, 'up', 500000, 10000000, 55)]:
                guard(True)
                self.update(phase=key, progress=start)
                # Leave room for the upload, even if a large download stalls partway.
                route.reserve = 0 if up else 12000000
                route.optional = False
                rate = transfer(up, pilot, guard, route)[1]
                size = sample_size(rate, min(cap, route.remaining-route.reserve))
                self.update(progress=start + 8)
                samples = []
                for i in range(2):
                    guard(True)
                    if samples and size > route.remaining-route.reserve:
                        break
                    route.optional = bool(samples)
                    result = transfer(up, size, guard, route)
                    if result is None:
                        break
                    samples.append(result[1])
                    self.update(progress=start + 24 + 16 * i, **{key: round(statistics.mean(samples), 3)})
            guard(True)
            self.update(phase='done', progress=100, running=False, finished=int(time.time()))
        except Aborted as exc:
            self.update(phase='error', running=False, retrying=False, reason=str(exc))
        except FileNotFoundError:
            self.update(phase='error', running=False, retrying=False, reason='missing')
        except Exception:
            self.update(phase='error', running=False, retrying=False, reason='network')


meter = Meter()
