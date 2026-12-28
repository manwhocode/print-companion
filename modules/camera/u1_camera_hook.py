"""Stage the completion photo before bed descent. Never wait for camera I/O in Klipper."""
import json
import logging
from pathlib import Path
import re
import threading
import time
import urllib.request

FOLDER = Path('/userdata/bespok3d/var/lib/print-companion-accounting/filament-ui-data/camera')
STILL_SECONDS = 1.8


class CameraFinishHook:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.status = {'version': 2, 'installed': False, 'lastCapture': None}
        self.job = None
        self.printer.register_event_handler('klippy:ready', self.connect)

    def connect(self):
        self.events = PrintEnd(self.printer, self.finished)
        self.printer.register_event_handler('print_stats:new_task_start', self.begin)
        self.card = self.printer.lookup_object('virtual_sdcard', None)
        port = getattr(self.card, 'print_hooks', None)
        if getattr(port, 'api_version', None) == 1 and hasattr(port, 'register_line_filter'):
            ok = port.register_line_filter('print-companion-camera', self.observe)
            self.status['installed'] = ok is not False
            self.status['source'] = 'u1-base'
        else:
            self.printer.register_event_handler('print_companion:camera_line', self.observe)
            self.status.update(installed=True, source='standalone')

    def get_status(self, eventtime=None):
        return dict(self.status)

    def begin(self, *args):
        self.job = {'id': str(time.monotonic_ns()), 'ready': False, 'taken': False,
                    'by_layer': False, 'height': None, 'primed': False}
        self.status.update(lastCapture=None, phase='printing')

    def observe(self, line):
        # The SD cursor and the shutdown command must stay untouched.
        job = self.job
        if not job or job['taken'] or not line.startswith(('SET_PRINT_STATS_INFO', '; max_layer_z ', '; print_sequence ', 'PRINT_END')):
            return line
        try:
            if line.startswith('; max_layer_z '):
                job['height'] = float(line.split()[2])
                job['by_layer'] = False
            elif line.startswith('; print_sequence '):
                job['by_layer'] = line.strip() == '; print_sequence by layer'
            elif line.startswith('SET_PRINT_STATS_INFO') and not job['primed']:
                fields = dict(re.findall(r'\b(TOTAL_LAYER|CURRENT_LAYER)=(\d+)\b', line.partition(';')[0]))
                total = int(fields.get('TOTAL_LAYER') or (self.events.status().get('info') or {}).get('total_layer') or 0)
                current = int(fields.get('CURRENT_LAYER', 0))
                if total and current and current == total:
                    job['primed'] = True
                    self.queue('prime', job, self.events.filename)
            elif line.partition(';')[0].strip() == 'PRINT_END':
                job['taken'] = True
                frame(self, job)
        except Exception:
            self.status['phase'] = 'skipped'
            logging.exception('Final view unavailable; preserving stock print end')
        return line

    def finished(self, state, filename):
        if state == 'complete' and filename:
            self.finish(filename)
        self.job = None

    def finish(self, name):
        self.queue('finish', self.job, name, before=time.time()+7)

    def queue(self, action, job, filename, **bounds):
        if not job or not filename:
            return
        try:
            threading.Thread(target=self.capture, args=(action, job, filename, bounds), daemon=True).start()
        except Exception:
            logging.warning('Cannot queue completion photo')

    def capture(self, action, job, filename, bounds):
        try:
            if not json.loads((FOLDER/'settings.json').read_text()).get('finishPhoto'):
                return
            key = json.loads((FOLDER/'hook.key').read_text())
            req = urllib.request.Request('http://127.0.0.1:18786/?action='+action,
                data=json.dumps(dict(job=job['id'], filename=filename, **bounds)).encode(),
                headers={'Content-Type':'application/json','X-U1-Camera-Hook':key})
            with urllib.request.urlopen(req,timeout=18) as response:
                result = json.load(response)
            if action == 'prime':
                job['ready'] = result.get('ready') is True
            if action == 'finish' and (self.job is job or self.job is None):
                self.status.update(lastCapture=bool(result.get('id')),
                                   phase='saved' if result.get('id') else 'skipped')
        except FileNotFoundError:
            pass
        except Exception:
            if (self.job is job or self.job is None):
                self.status['lastCapture'] = False
            logging.warning('Completion photo unavailable at %s', action)


def load_config(config):
    return CameraFinishHook(config)
