"""Independent optional services. Keep pre-split credential paths across upgrades."""
from importlib.util import find_spec
import json
import logging
from pathlib import Path
import threading

from pc_notifications import Notifications
from pc_services import SERVICES, require_stoppable
from pc_storage import atomic

INTEGRATIONS = {'camera':'u1_camera', 'assistant':'advisor', 'telegram':'u1_camera_telegram', 'voice':'voice'}
KEYS = ('camera', 'telegram', 'voice', 'assistant', 'notifications', *SERVICES)


def background(name, target):
    threading.Thread(target=target, name=name, daemon=True).start()


class Features:
    def __init__(self, data, store=None):
        from pc_runtime import packages
        self.packages = packages
        self.store = store
        data = Path(data)
        self.folder = data / 'camera'  # Existing bot keys, outbox and private SSH socket.
        self.path = data / 'modules.json'
        self.lock = threading.Lock()
        self.installed = {'notifications'}
        self.disabled = frozenset()
        self.failed = set()
        self.deferred = set()
        self.telegram_ready = threading.Event()
        self.photos_ready = threading.Event()
        if store is not None:
            self.installed.update(store.installed_services)
            self.failed.update(store.failed_services)
        self.gallery = self.bot = self.telegram = self.announcements = None
        self.control_available = False
        self.notifications = Notifications(lambda: self.enabled('notifications'))
        try:
            values = json.loads(self.path.read_text('utf8'))
            if not isinstance(values, list) or not set(values) <= set(KEYS):
                raise ValueError()
            self.disabled = frozenset(values)
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            logging.warning('Cannot read module switches. Optional services paused.')
            self.disabled = frozenset(KEYS)

    def enabled(self, name):
        return (name in self.installed and name not in self.disabled and name not in self.failed
                and not (self.packages and name in self.packages.issues))

    def refresh_packages(self, only=None):
        if self.packages:
            was = self.packages.issues
            self.packages.scan(only=only)
            if was != self.packages.issues:
                self.wake_workers()

    def state(self):
        self.refresh_packages()
        issues = self.packages.issues if self.packages else {}
        return {key: (issues[key] if key in issues else 'failed' if key in self.failed else 'missing' if key not in self.installed
                      else 'on' if self.enabled(key) else 'off') for key in KEYS}

    def change_switch(self, payload):
        if self.store is not None:
            from direct_api import relay
            import uuid
            return relay('_module_switch', payload, str(uuid.uuid4()), 12, None)
        return self.apply_switch(payload)

    def apply_switch(self, payload):
        changes = payload.get('changes')
        if set(payload) != {'changes', 'before'} or not isinstance(changes, dict) or not changes:
            raise ValueError('Invalid module switch')
        with self.lock:
            if payload['before'] != self.state():
                raise ValueError('Module state changed')
            updated = set(self.disabled)
            for key, enabled in changes.items():
                if payload['before'].get(key) not in ('on','off') or type(enabled) is not bool:
                    raise ValueError('Invalid module switch')
                if enabled:
                    updated.discard(key)
                else:
                    updated.add(key)
            changed = updated ^ self.disabled
            if changed:
                if self.store is not None:
                    require_stoppable(self.store, {key: changes[key] for key in changed})
                # Initialize only after the whole change passed validation. Workers
                # remain gated by the previous switches until the save succeeds.
                for name in INTEGRATIONS:
                    if name in self.deferred and name in changed and changes[name]:
                        self.activate(name)
                        if name in self.failed:
                            raise ValueError('Module unavailable: '+name)
                atomic(self.path, json.dumps(sorted(updated)).encode())
                self.disabled = frozenset(updated)
                self.wake_workers()
                if changed & {'assistant','telegram'}:
                    import sys
                    chat=getattr(sys.modules.get('pc_bot_chat'),'chat',None)
                    if chat: chat.close()
                if self.bot and changed & {'camera', 'telegram'}:
                    try:
                        self.bot.modules_changed('telegram' if 'telegram' in changed else 'camera')
                    except Exception:
                        logging.warning('Cannot refresh Telegram controls. Module switches still enforced.')
                if self.announcements and changed & {'voice', 'notifications'}:
                    self.announcements.refresh()
            return self.state()

    def start(self):
        if self.store is not None and not self.enabled('schedule') and self.store.scheduler.active:
            self.store.scheduler.update(state='needs_review', message='Scheduler unavailable. Review the print before arming again.')
        for name, module in INTEGRATIONS.items():
            if self.packages and name in self.packages.issues:
                continue
            try:
                if find_spec(module) is None:
                    continue
            except (ImportError, ValueError, OSError):
                self.failed.add(name)
                logging.warning('Cannot locate %s. Other services continue.', name)
                continue
            self.installed.add(name)
            if name in self.disabled:
                self.deferred.add(name)
            else:
                self.activate(name)
        self.wake_workers()
        try:
            import media
            self.folder.mkdir(parents=True, mode=0o700, exist_ok=True)
            self.local = media.setup_socket(self)
        except Exception:
            logging.warning('Private pairing socket unavailable')
        return self

    def activate(self, name):
        self.deferred.discard(name)
        try:
            getattr(self, 'start_' + name)()
        except Exception:
            self.failed.add(name)
            logging.warning('%s unavailable. Other services continue.', name)

    def wake_workers(self):
        if self.enabled('telegram'):
            self.telegram_ready.set()
        else:
            self.telegram_ready.clear()
        if all(self.enabled(key) for key in ('telegram','notifications','camera')):
            self.photos_ready.set()
        else:
            self.photos_ready.clear()

    def start_camera(self):
        import u1_camera
        gallery = u1_camera.CameraGallery(u1_camera.StockCamera(), self.folder,
                                          notifications=self.notifications)
        self.server = u1_camera.serve(gallery, services=self)
        if not self.server:
            raise RuntimeError('Preview port unavailable')
        self.gallery = gallery
        if self.bot is not None:
            self.bot.gallery = gallery

    def start_assistant(self):
        import advisor, proposals  # Validate the optional package without opening a session.

    def start_voice(self):
        import voice
        voice.start(lambda: self.enabled('voice'))
        try:
            import announcements
            self.announcements = announcements
            announcements.start(lambda: self.enabled('voice') and self.enabled('notifications'))
        except Exception:
            logging.warning('Alexa announcements unavailable. Commands remain independent.')

    def start_telegram(self):
        from u1_camera_telegram import TelegramPhotos
        from pc_moon_client import api
        from telegram_alerts import Alerts
        self.folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.telegram = TelegramPhotos(self.folder, api, autostart=False)
        self.telegram.available = lambda: self.enabled('telegram') and self.enabled('notifications') and self.enabled('camera')
        self.alerts = Alerts(self)
        self.notifications.on('print.errors', self.alerts.observe)
        self.notifications.on('photo.ready', self.enqueue)
        background('b3-print-alerts', self.alerts.run)
        background('u1-photo-telegram', lambda: self.telegram.run(self.photos_ready))
        try:
            from u1_telegram_control import TelegramControl
            import telegram_ui
            self.bot = TelegramControl(self.telegram, self.gallery, enabled=self.enabled)
            self.control_available = True
            background('u1-telegram-control', lambda: self.bot.run(self.telegram_ready))
            background('b3-companion-link', lambda: telegram_ui.restore_chat_menu(self.bot, self.telegram_ready))
        except Exception:
            logging.warning('Telegram control unavailable. Notifications remain independent.')

    def enqueue(self, row):
        if self.enabled('telegram') and self.enabled('camera'):
            self.telegram.enqueue(row)

    def change(self, action, payload):
        if not self.enabled('telegram') or self.telegram is None:
            raise ValueError('Telegram unavailable')
        camera = self.enabled('camera') and self.gallery is not None
        if action == 'telegram_state':
            return {**self.telegram.state(), 'controlAvailable': self.control_available,
                    'cameraAvailable': camera}
        if action == 'telegram_settings':
            if payload.get('controlEnabled') is True and not self.control_available:
                raise ValueError('Telegram control unavailable')
            if not camera and payload.get('enabled') and not self.telegram.config().get('enabled'):
                raise ValueError('Camera unavailable')
            result = self.telegram.save(payload)
            if result['enabled'] and camera:
                self.gallery.change('settings', {'finishPhoto': True})
            return result
        if action == 'telegram_pair':
            return self.telegram.pair()
        if action == 'telegram_connect':
            return self.telegram.connect()
        if action == 'telegram_test':
            row = self.gallery.capture_lit() if camera else None
            return self.telegram.test(row, str(payload.get('caption', 'Print Companion · Telegram'))[:200])
        raise ValueError('Unknown Telegram action')
