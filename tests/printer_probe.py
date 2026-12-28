"""One interpreter per package set. No network, Klipper, threads or printer."""
from pathlib import Path
import runpy
import sys
import tempfile
import time
from unittest.mock import patch

files = Path(sys.argv[1])
expected = set(sys.argv[2:])
sys.path.insert(0,str(files/'backend'))
from pc_runtime import mount
mount(files)
from pc_features import Features
from pc_dispatcher import Dispatcher
from pc_routes import WEB, GROUPS
from pc_services import SERVICES, ROUTE_OWNER, ModuleBusy
from u1_data_store import DataStore

runpy.run_path(str(files/'backend/spool-accounting.py'), run_name='offline')
status = dict(webhooks=dict(state='ready'), print_stats=dict(state='standby'),
              machine_state_manager=dict(main_state=0,action_code=0),
              u1_dryer=dict(state='idle'), u1_magnet_pause=dict(state='idle'))

def api(path, *args, **kwargs):
    assert path.startswith('/printer/objects/query?') and not args, path
    return {'status':status}

with tempfile.TemporaryDirectory() as tmp:
    store = DataStore(api,tmp)
    features = store.features = Features(tmp,store)
    if not expected:
        with patch('media.setup_socket'), patch('threading.Thread.start'):
            features.start()
        assert features.installed == {'notifications'}, features.state()
    assert store.installed_services == expected, (expected,features.state())
    assert not store.failed_services
    assert '_module_switch' not in WEB
    broker = Dispatcher()
    broker.store = store
    store.get = lambda *a: dict(version=1,state='ready')
    def switch(changes):
        return broker.execute('test',dict(operation='_module_switch',expiresAt=time.time()+10,
                                          payload=dict(before=features.state(),changes=changes)))
    def panel():
        assert store.handle('test',dict(operation='print_player_state',payload={'panel':True}))['canStart']
        assert callable(store.scheduler.prepare_start) and callable(store.timed_pause.player_action)
        try:
            store.handle('test',dict(operation='print_player_prepare',payload={'filename':'..'}))
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid path accepted')
    def excluded():
        for route,key in ROUTE_OWNER.items():
            if features.enabled(key):
                continue
            try:
                store.handle('test',dict(operation=GROUPS[route][0]))
            except ValueError as exc:
                assert 'Module unavailable: '+key == str(exc), exc
            else:
                raise AssertionError(key)
    panel()
    excluded()
    def locked(key):
        before = features.state()
        try:
            switch({key:False, 'notifications':False})
        except ModuleBusy:
            assert before == features.state()
        else:
            raise AssertionError('Interrupted '+key)
    if 'schedule' in expected:
        with patch.dict(store.scheduler.job,state='armed'):
            locked('schedule')
        with patch.dict(store.timed_pause.job,state='armed'):
            locked('schedule')
    if 'calibration' in expected:
        with patch.dict(store.calibration_jobs.job,state='calibrating'):
            locked('calibration')
    if 'drying' in expected:
        with patch.object(store.dryer,'state',return_value=dict(state='cooling')):
            locked('drying')
    if 'night' in expected:
        with patch.dict(store.night.data,mode='on'):
            locked('night')
    if 'magnets' in expected:
        with patch.dict(status['u1_magnet_pause'],state='armed'):
            locked('magnets')
    if 'speedtest' in expected:
        from internet_speed import meter
        with patch.dict(meter.data,running=True):
            locked('speedtest')
    if expected:
        off = switch(dict.fromkeys(expected,False))
        assert not any(features.enabled(k) for k in SERVICES)
        assert Features(tmp,store).state() == off
        panel()
        excluded()
    # Exercise the actual dispatch and ledgers without a scheduler. Mock only
    # hardware/file snapshots and the transports that would move the printer.
    with patch.object(store.scheduler,'check',return_value={'fingerprint':'a'*64}) as check, \
            patch.object(store.scheduler,'start',return_value={'state':'success'}) as start:
        plan = store.handle('prepare',dict(operation='print_player_prepare',payload={'filename':'demo.gcode'}))
        request = dict(operation='print_player_start',payload={'token':plan['token'],'confirmed':True})
        assert store.handle('print',request)['state'] == 'started'
        assert check.call_count == 2
        try:
            store.handle('duplicate',request)
        except ValueError:
            pass
        else:
            raise AssertionError('Start token was reusable')
        start.assert_called_once_with('demo.gcode',plan['options'])
    with patch.object(store.timed_pause,'snapshot',return_value=({'print_stats':{'state':'printing'}},'job')), \
            patch.object(store.timed_pause,'control') as pause:
        request = dict(operation='print_player_action',payload={'currentJob':'job','action':'pause'})
        store.handle('pause',request)
        store.handle('pause',request)
        pause.assert_called_once_with('pause')
    if expected:
        switch(dict.fromkeys(expected,True))
        assert all(features.enabled(k) for k in expected)
