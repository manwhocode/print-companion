"""Queue a photo on completion. No camera, disk or network waits in Klipper."""
import json
import logging
from pathlib import Path
import threading
import time
import urllib.request

FOLDER = Path('/userdata/bespok3d/var/lib/print-companion-accounting/filament-ui-data/camera')


class CameraFinishHook:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.status = {'version': 1, 'installed': False, 'lastCapture': None}
        self.busy = threading.Lock()
        self.printer.register_event_handler('klippy:ready', self.connect)

    def connect(self):
        self.events = PrintEnd(self.printer, self.finished)
        self.status['installed'] = True

    def get_status(self, eventtime=None):
        return dict(self.status)

    def finished(self, state, filename):
        if state == 'complete' and filename:
            self.finish(filename)

    def finish(self, name):
        if not self.busy.acquire(False):
            return
        try:
            threading.Thread(target=self.capture, args=(name, time.time()+7), daemon=True).start()
        except Exception:
            self.busy.release()
            logging.warning('Cannot queue completion photo')

    def capture(self, name, deadline):
        try:
            if not json.loads((FOLDER/'settings.json').read_text()).get('finishPhoto'):
                return
            key = json.loads((FOLDER/'hook.key').read_text())
            req = urllib.request.Request('http://127.0.0.1:18786/?action=finish',
                data=json.dumps(dict(filename=name, before=deadline)).encode(),
                headers={'Content-Type':'application/json','X-U1-Camera-Hook':key})
            with urllib.request.urlopen(req,timeout=8) as response:
                self.status['lastCapture'] = bool(json.load(response).get('id'))
        except FileNotFoundError:
            pass
        except Exception:
            self.status['lastCapture'] = False
            logging.warning('Completion photo unavailable')
        finally:
            self.busy.release()


def load_config(config):
    return CameraFinishHook(config)
