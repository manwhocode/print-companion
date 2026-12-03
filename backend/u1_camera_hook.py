"""Capture the finished model before invoking the unchanged stock PRINT_END."""
import json
import logging
from pathlib import Path
import threading
import time
import urllib.request

FOLDER = Path('/userdata/u1-addons/filament-ui-data/camera')


class CameraFinishHook:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.printer.register_event_handler('klippy:ready', self.connect)
        self.status = {'version': 1, 'installed': False, 'lastCapture': None}

    def connect(self):
        self.gcode = self.printer.lookup_object('gcode')
        self.original = self.gcode.register_command('PRINT_END', None)
        if self.original is not None:
            self.gcode.register_command('PRINT_END', self.finish)
            self.status['installed'] = True

    def get_status(self, eventtime=None): return dict(self.status)

    def finish(self, gcmd):
        previous = None
        try:
            settings = json.loads((FOLDER / 'settings.json').read_text())
            stats = self.printer.lookup_object('print_stats').get_status(self.printer.get_reactor().monotonic())
            if settings.get('finishPhoto') and stats.get('state') == 'printing':
                self.printer.lookup_object('toolhead').wait_moves()
                led = self.printer.lookup_object('led cavity_led')
                previous = led.get_status(self.printer.get_reactor().monotonic())['color_data'][0][3]
                if previous < 1: self.gcode.run_script_from_command('SET_LED LED=cavity_led WHITE=1')
                after = time.time() + .5
                key = json.loads((FOLDER / 'hook.key').read_text())
                result = []
                def capture():
                    try:
                        request = urllib.request.Request('http://127.0.0.1:8080/?action=finish',
                            data=json.dumps({'filename': stats.get('filename', ''), 'after': after, 'before': after + 5}).encode(),
                            headers={'Content-Type': 'application/json', 'X-U1-Camera-Hook': key})
                        with urllib.request.urlopen(request, timeout=8) as response:
                            result.append(json.load(response))
                    except Exception: result.append(None)
                threading.Thread(target=capture, daemon=True).start()
                reactor = self.printer.get_reactor(); deadline = reactor.monotonic() + 9
                while not result and reactor.monotonic() < deadline: reactor.pause(reactor.monotonic() + .1)
                self.status['lastCapture'] = bool(result and result[0] and result[0].get('id'))
        except (FileNotFoundError, KeyError, ValueError):
            pass
        except Exception:
            logging.exception('Final camera photo unavailable; continuing stock PRINT_END')
        finally:
            if previous is not None and previous < 1:
                try: self.gcode.run_script_from_command('SET_LED LED=cavity_led WHITE=%.6f' % previous)
                except Exception: logging.exception('Camera could not restore the light')
        return self.original(gcmd)


def load_config(config): return CameraFinishHook(config)
