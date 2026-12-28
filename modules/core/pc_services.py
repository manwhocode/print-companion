"""Bind optional printer services without importing their implementations at module load."""
from importlib import import_module
from importlib.util import find_spec
import json
import logging


# Only these shipped Python modules can be selected. Routes and UI use the same keys.
SERVICES = {
    'schedule': 'u1_scheduler', 'calibration': 'u1_calibration_jobs',
    'maintenance': 'u1_maintenance', 'drying': 'u1_dryer_service',
    'recovery': 'u1_recovery', 'night': 'u1_night_mode', 'magnets': 'u1_magnet_service',
    'feeders': 'pc_feeders_api', 'models': 'pc_models_api', 'speedtest': 'pc_speedtest_api',
}
ROUTE_OWNER = {'pc_' + key + '_api': key for key in SERVICES}
DRYER_IDLE = ('idle', 'done', 'complete', 'completed', 'cancelled')


def saved(folder):
    file = folder / 'state.json'
    if not file.exists():
        return {}
    data = json.loads(file.read_text('utf8'))
    if not isinstance(data, dict):
        raise ValueError('Invalid printer service state')
    return data


def drying_recorded(folder):
    for key in ('drying', 'dryer'):
        path = folder / key
        if (path / 'state.json').exists() and saved(path).get('state') not in DRYER_IDLE:
            return True
    return False


def cooling_or_drying(store):
    if store.dryer is not None:
        return store.dryer.state().get('state') not in DRYER_IDLE
    return drying_recorded(store.folder)


def night_active(store):
    data = store.night.data if store.night is not None else saved(store.folder / 'night-mode')
    return data.get('mode', 'off') != 'off' or bool(data.get('saved'))


def calibrating(store):
    if store.calibration_jobs is not None:
        return store.calibration_jobs.active
    folder = getattr(store,'folder',None)
    if folder is None:
        return False
    # An absent plugin cannot attest to an idle printer. Keep a pending job
    # protected without disabling unrelated operations for a clean install.
    return saved(folder/'calibration-jobs').get('state') in {
        'starting','loading','calibrating','saving','finishing'
    }


def bind(store, execute, start):
    from pc_print_start import PrintStart
    from pc_print_control import PrintControl
    from u1_filament_unload import FilamentUnload
    api, folder = store.api, store.folder
    store.installed_services = set()
    from pc_runtime import packages
    store.failed_services = {key for key, issue in (packages.issues if packages else {}).items()
                             if key in SERVICES and issue != 'missing'}
    # Instant print and manual pause always have the same safety checks and ledgers.
    schedule = None
    if 'schedule' not in store.failed_services and find_spec('u1_scheduler'):
        try:
            schedule = import_module('u1_scheduler')
        except Exception:
            store.failed_services.add('schedule')
            logging.warning('Cannot load scheduler. Automatic starts disabled.')
    if schedule:
        try:
            store.scheduler = schedule.Scheduler(api, folder/'schedule', start=start)
            store.timed_pause = schedule.TimedPause(api, folder/'timed-pause')
            store.installed_services.add('schedule')
        except Exception:
            store.failed_services.add('schedule')
            logging.warning('Cannot initialize scheduler. Automatic starts disabled.')
    if 'schedule' not in store.installed_services:
        store.scheduler = PrintStart(api, folder/'schedule', start=start)
        store.timed_pause = PrintControl(api, folder/'timed-pause')
    factories = {
        'calibration': ('calibration_jobs', lambda m: m.CalibrationJobs(api, folder/'calibration-jobs', execute)),
        'maintenance': ('maintenance', lambda m: m.Maintenance(api)),
        'drying': ('dryer', lambda m: m.Dryer(api, folder/'drying', execute)),
        'recovery': ('recovery', lambda m: m.Recovery(api, folder/'recovery')),
        'magnets': ('magnets', lambda m: m.MagnetService(api, folder/'magnet-pauses')),
        'night': ('night', lambda m: m.NightMode(api, folder/'night-mode', execute)),
    }
    for key, name in SERVICES.items():
        if key == 'schedule':
            continue
        if key in factories:
            setattr(store, factories[key][0], None)
        if key in store.failed_services or not find_spec(name):
            continue
        try:
            module = import_module(name)
            if key in factories:
                attr, create = factories[key]
                setattr(store, attr, create(module))
            store.installed_services.add(key)
        except Exception:
            store.failed_services.add(key)
            logging.warning('Cannot initialize %s. Saved state left in place.', key)

    # Distinguish an intentionally omitted service from a failed or unreachable one.
    absent = 'drying' not in store.failed_services and not find_spec(SERVICES['drying'])
    store.filament_unload = FilamentUnload(api, execute, folder if absent else None)


class ModuleBusy(ValueError):
    """The selected operation is still in progress."""


def require_stoppable(store, changes):
    """Called between commands on the accounting worker. Never cancel a job by toggling UI."""
    removing = {name for name, enabled in changes.items() if not enabled}
    if not removing.intersection(SERVICES):
        return
    if 'schedule' in removing and (store.scheduler.active or store.timed_pause.active):
        raise ModuleBusy('Finish or cancel the schedule and pause timer first')
    if removing & {'maintenance', 'calibration'} and calibrating(store):
        raise ModuleBusy('Wait for calibration to finish')
    if 'night' in removing and night_active(store):
        raise ModuleBusy('Turn off night mode and wait for fan restoration')
    if 'drying' in removing and cooling_or_drying(store):
        raise ModuleBusy('Finish drying first')
    if 'magnets' in removing:
        state = store.magnets.state()
        if state.get('state') in ('armed','active','pausing','waiting_insertion') or state.get('requiresManualResume'):
            raise ModuleBusy('Finish the magnet pause first')
    if 'speedtest' in removing:
        from internet_speed import meter
        with meter.lock:
            if meter.data['running']:
                raise ModuleBusy('Finish or stop the speed test first')
