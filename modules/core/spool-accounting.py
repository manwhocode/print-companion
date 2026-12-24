#!/usr/bin/env python3
"""Track spool use from Moonraker history without sending printer commands."""
import logging
from logging.handlers import RotatingFileHandler
import time
from u1_data_store import DataStore
from u1_print_errors import ErrorMonitor, ErrorStream
from pc_print_common import native_start, websocket_client

from pc_moon_client import api, get_item
from pc_usage import observe, tick


def run():
    import fcntl
    with open('/userdata/bespok3d/var/lib/print-companion-accounting/accounting.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        from pc_features import Features
        store = DataStore(api, calibration_execute=lambda script: api('/printer/gcode/script', {'script': script}, timeout=1800), print_start=native_start)
        try:
            websocket_client()
            websocket_ready = True
        except RuntimeError as error:
            logging.warning('%s. Polling remains enabled.', error)
            websocket_ready = False
        store.timed_pause.start_supported = store.scheduler.start_supported = websocket_ready
        store.features = Features(store.folder, store).start()
        if store.dryer is not None:
            store.dryer.speech_available = lambda: store.features.enabled('voice') and store.features.enabled('notifications')
        alerts = store.features.notifications
        error_monitor = ErrorMonitor(api, get_item)
        error_stream = None
        import direct_api
        api_started = False
        initialized = False
        last_poll = 0
        while True:
            try:
                if not initialized or store.journal.exists():
                    store.recover()
                    initialized = True
                    if not api_started:
                        direct_api.start(store)
                        api_started = True
                    if websocket_ready and error_stream is None:
                        try:
                            error_stream = ErrorStream(store.folder)
                            error_stream.start()
                        except Exception:
                            logging.exception('Error stream initialization failed; polling remains enabled')
                # Service a waiting UI command before starting the background work.
                if direct_api.dispatch.serve_pending() and store.journal.exists():
                    continue
                if time.monotonic() - last_poll >= 5:
                    store.features.refresh_packages()
                    try:
                        if store.features.enabled('recovery'):
                            store.recovery.capture()
                    except Exception:
                        logging.exception('Checkpoint observation failed; printer recovery files unchanged')
                    revision = store.write_serial
                    items = observe(store, error_monitor, error_stream, alerts)
                    try:
                        if store.features.enabled('maintenance'):
                            store.maintenance.poll(store)
                    except Exception:
                        logging.exception('Maintenance update failed; spool accounting remains enabled')
                    store.sync_mirror(items if revision == store.write_serial else None)
                    del items
                    last_poll = time.monotonic()
                if store.features.enabled('drying'):
                    store.dryer.heartbeat()
                if direct_api.dispatch.serve_pending() and store.journal.exists():
                    continue
                store.process_requests()
                if store.features.enabled('calibration'):
                    store.process_calibration_events()
                if store.features.enabled('night'):
                    store.night.tick(store)
                try:
                    if store.features.enabled('schedule'):
                        store.timed_pause.tick(store)
                except Exception:
                    logging.exception('Timed pause disabled after an error')
                    if store.timed_pause.active:
                        store.timed_pause.update(state='needs_review',message='Ошибка таймера. Продолжение отключено; проверьте принтер.')
                try:
                    if store.features.enabled('schedule'):
                        store.scheduler.tick(store)
                except Exception:
                    logging.exception('Scheduler stopped after an error; no automatic retry')
                    if store.scheduler.active:
                        store.scheduler.update(state='needs_review',message='Ошибка планировщика. Проверьте принтер; автоматический повтор отключён.')
            except Exception:
                logging.exception('Spool accounting poll failed')
            if api_started and not store.journal.exists():
                direct_api.dispatch.serve_for(1)
            else:
                time.sleep(1)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, handlers=[RotatingFileHandler('/userdata/bespok3d/var/lib/print-companion-accounting/accounting.log', maxBytes=512 * 1024, backupCount=1)])
    try:
        run()
    except Exception:
        logging.exception('U1 data service startup failed')
        raise
