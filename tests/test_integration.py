"""Integration failures reproduced on unpacked .b3 files. No device I/O."""
import hashlib
import itertools
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch
import zipfile


OUT = Path(sys.argv.pop(1)).resolve()
scratch = tempfile.TemporaryDirectory()
root = Path(scratch.name).resolve()
prefix = 'print-companion'
core = root/prefix/'files'
for archive in (OUT/'packages').glob('*.b3'):
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read('manifest.json'))
        name = manifest['name']
        assert archive.name == name + '-' + manifest['version'] + '.b3'
        assert (root/name).resolve().parent == root
        for row in manifest['files']:
            n = row['path']
            assert n.startswith(('files/','doc/')) and '..' not in n.split('/') and '\\' not in n
            assert hashlib.sha256(z.read(n)).hexdigest() == row['sha256']
            if n == 'files/runtime/node':
                assert row['mode'] == '755'
            if n.startswith('files/backend/') or n in ('files/module.json','files/runtime.json','files/runtime/node'):
                z.extract(n, root/name)
sys.path.insert(0, str(core/'backend'))
import pc_runtime
assert len(pc_runtime.mount(core)) == 18
from pc_features import Features, INTEGRATIONS
from pc_routes import dispatch
from pc_services import SERVICES
from u1_camera_hook import CameraFinishHook
from u1_magnet_pause import U1MagnetPause
from u1_dryer import U1Dryer
from u1_dryer_service import Dryer
from u1_data_store import DataStore
from u1_filament_profiles import bind_events
import u1_companion_info


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.handlers = {}
        self.stats = dict(filename='cube.gcode',state='standby')
        self.printer = Mock()
        self.printer.register_event_handler.side_effect = lambda name,fn: self.handlers.setdefault(name,[]).append(fn)
        self.printer.lookup_object.return_value.get_status.side_effect = lambda now: dict(self.stats)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        config = Obj(get_printer=lambda:self.printer, get=lambda name,default:self.folder.name)
        self.camera = CameraFinishHook(config)
        self.magnets = U1MagnetPause(config)
        self.magnets.persist = Mock()
        self.magnets.matches = Mock(return_value=True)
        self.camera.finish = Mock()
        self.camera.connect()

    def emit(self, event):
        for fn in self.handlers[event]:
            fn()

    def begin(self):
        self.stats['state'] = 'standby'
        self.magnets.plan['state'] = 'armed'
        self.emit('print_stats:new_task_start')
        self.stats['state'] = 'printing'
        self.assertEqual(self.magnets.plan['state'],'active')

    def test_completion_and_same_file_again(self):
        for i in (1,2):
            self.begin()
            self.stats['state'] = 'complete'
            self.emit('print_stats:stop')
            self.emit('print_stats:stop')
            self.assertEqual(self.camera.finish.call_count,i)
            self.camera.finish.assert_called_with('cube.gcode')
            self.assertEqual(self.magnets.plan['state'],'finished')
            self.assertEqual(self.magnets.plan['endReason'],'complete')

    def test_no_photo_on_abort_or_disconnect(self):
        for reason in ('cancelled','error','disconnected'):
            self.begin()
            self.stats['state'] = reason
            self.emit('klippy:disconnect' if reason=='disconnected' else 'print_stats:stop')
            self.assertEqual(self.magnets.plan['state'],'cancelled')
            self.assertEqual(self.magnets.plan['endReason'],reason)
            self.assertFalse(self.magnets.plan['requiresManualResume'])
        self.camera.finish.assert_not_called()

    def test_late_stop_does_not_consume_new_plan(self):
        self.magnets.plan['state'] = 'armed'
        self.stats['state'] = 'complete'
        self.emit('print_stats:stop')
        self.assertEqual(self.magnets.plan['state'],'armed')
        self.begin()
        self.emit('print_stats:stop')
        self.assertEqual(self.magnets.plan['state'],'active')
        self.stats.update(filename='different.gcode',state='complete')
        self.emit('print_stats:stop')
        self.camera.finish.assert_not_called()

    def test_partial_ports_and_rollback(self):
        for cls, methods in [(U1Dryer,['register_start_guard','register_temperature_observer']),
                             (U1MagnetPause,['register_after_layer','register_after_pause',
                                            'register_before_restore','register_before_resume_without_move',
                                            'register_after_resume'])]:
            for missing in methods + [None]:
                undo = Mock()
                port = Obj(api_version=1, **{m:Mock(return_value=undo) for m in methods if m != missing})
                if not missing:
                    getattr(port,methods[-1]).side_effect = RuntimeError('busy')
                obj = object.__new__(cls)
                obj.printer = Obj(lookup_object=lambda name,d:Obj(print_hooks=port))
                obj.plan, obj.sensor_name = {}, 'test'
                obj.bind()
                self.assertFalse(getattr(obj,'ready_for_heat',False) or getattr(obj,'available',False))
                if missing:
                    for m in set(methods)-{missing}:
                        getattr(port,m).assert_not_called()
                else:
                    self.assertEqual(undo.call_count,len(methods)-1)
                    getattr(port,methods[0]).call_args.args[-1]()  # Inert after partial bind.

    def test_failed_registration_preserves_gcode(self):
        port = Obj(api_version=1,register_line_filter=Mock(return_value=None),register_end=Mock(return_value=False))
        self.assertFalse(bind_events(port,'example',[('register_line_filter',Mock()),('register_end',Mock())]))
        self.assertEqual(port.register_line_filter.call_args.args[-1]('M104 S0'),'M104 S0')

    def test_unavailable_dryer_rejects_heat_but_can_cancel(self):
        execute = Mock()
        dryer = Dryer(Mock(),self.folder.name,execute)
        dryer.state = Mock(return_value=dict(available=False,state='paused',commandVersion=3))
        store = Obj(calibration_jobs=None, scheduler=Obj(active=False), night=Obj(data={'mode':'off'}))
        for action in ('start','resume'):
            with self.assertRaisesRegex(ValueError,'u1-base'):
                dryer.action(store,dict(action=action,confirmed=True))
        execute.assert_not_called()
        dryer.state.side_effect = [dict(available=False,state='paused',commandVersion=3),dict(state='cancelled')]
        dryer.action(None,dict(action='cancel'))
        execute.assert_called_once_with('COMPANION_DRYER_CANCEL')


class Modules(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((core/'runtime.json').read_bytes())
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.enterContext(patch.object(sys,'path',list(sys.path)))
        self.enterContext(patch.object(pc_runtime,'packages',None))

    def test_all_package_combinations(self):
        integrations = [list(combo) for size in range(len(INTEGRATIONS)+1)
                        for combo in itertools.combinations(INTEGRATIONS,size)]
        cases = integrations + [[k] for k in SERVICES] + [list(SERVICES)+items for items in integrations]
        probe = Path(__file__).with_name('matrix_probe.py').resolve()

        def run(keys):
            with tempfile.TemporaryDirectory() as d:
                plugins = Path(d).resolve()
                selected = set(keys)
                if selected.intersection(('telegram','voice')):
                    selected.add('runtime')
                selected.update(spec['id'].removeprefix(prefix+'-') for spec in self.config['modules']
                                if not spec['optional'])
                for package in [prefix]+[prefix+'-'+key for key in selected]:
                    src = root/package/'files'
                    dst = plugins/package/'files'
                    shutil.copytree(src/'backend',dst/'backend')
                    meta = 'runtime.json' if package==prefix else 'module.json'
                    shutil.copyfile(src/meta,dst/meta)
                    if package==prefix+'-runtime':
                        (dst/'runtime').mkdir()
                        (dst/'runtime/node').touch()  # No native process starts on this host.
                result = subprocess.run([sys.executable,'-I','-B',str(probe),
                                         str(plugins/prefix/'files'),*keys],capture_output=True,timeout=40)
                self.assertEqual(result.returncode,0,(keys,result.stderr.decode('utf8','replace')))
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(run,cases))
        print('Checked',len(cases),'isolated package combinations')

    def test_each_version_mismatch_and_damaged_metadata(self):
        for spec in self.config['modules']:
            meta = root/spec['id']/'files/module.json'
            original = meta.read_bytes()
            try:
                for raw in (json.dumps(dict(id=spec['id'],version='0.2.0-pre.6')).encode(),b'{'):
                    meta.write_bytes(raw)
                    if spec['optional']:
                        packages = pc_runtime.Packages(core,self.config)
                        key = spec['id'].removeprefix(prefix+'-')
                        self.assertIn(key,packages.issues)
                        self.assertNotIn(str(meta.parent/'backend'),packages.paths)
                        if key == 'runtime':
                            for k in ('voice','telegram'):
                                self.assertEqual(packages.issues[k],'dependency')
                    else:
                        with self.assertRaises(RuntimeError):
                            pc_runtime.Packages(core,self.config)
            finally:
                meta.write_bytes(original)

    def test_hot_removal_and_reinstall_wait_for_restart(self):
        pc_runtime.mount(core)
        store = DataStore(Mock(),self.temp.name)
        features = store.features = Features(self.temp.name,store)
        original = root/(prefix+'-speedtest')
        removed = root/'removed'
        self.assertTrue(features.enabled('speedtest'))
        original.rename(removed)
        try:
            self.assertEqual(features.state()['speedtest'],'missing')
            self.assertTrue(features.enabled('maintenance'))
            with self.assertRaisesRegex(ValueError,'Module unavailable'):
                dispatch(store,'test','internet_speed',{})
            with self.assertRaises(ValueError):
                features.apply_switch(dict(before=features.state(),changes=dict(speedtest=True)))
        finally:
            removed.rename(original)
        self.assertEqual(features.state()['speedtest'],'restart')
        self.assertFalse(features.enabled('speedtest'))
        self.assertNotIn('speedtest',pc_runtime.Packages(core,self.config).issues)

    def test_missing_python_module_does_not_disable_siblings(self):
        p = root/(prefix+'-speedtest')/'files/backend/pc_speedtest_api.py'
        missing = p.with_suffix('.disabled')
        p.rename(missing)
        try:
            packages = pc_runtime.Packages(core,self.config)
            self.assertEqual(packages.issues,dict(speedtest='failed'))
        finally:
            missing.rename(p)

    def test_missing_calibration_plugin_still_checks_recorded_session(self):
        from pc_services import calibrating
        folder = Path(self.temp.name)
        store = Obj(calibration_jobs=None,folder=folder)
        self.assertFalse(calibrating(store))
        path = folder/'calibration-jobs/state.json'
        path.parent.mkdir()
        path.write_text('{"state":"calibrating"}')
        self.assertTrue(calibrating(store))
        path.write_text('{')
        with self.assertRaises(ValueError):
            calibrating(store)

    def test_missing_websocket_dependency_prevents_print(self):
        from pc_print_common import websocket_client
        with patch.dict(sys.modules,{'tornado.websocket':None}):
            with self.assertRaisesRegex(RuntimeError,'Tornado'):
                websocket_client()
        store = DataStore(Mock(),self.temp.name)
        store.scheduler.start_supported = False
        with self.assertRaisesRegex(ValueError,'Tornado'):
            store.scheduler.check(store,'test.gcode',[])
        store.api.assert_not_called()

    def test_update_status_is_honest_and_read_only(self):
        for _ in range(720):
            result = u1_companion_info.info()
            self.assertFalse(result['checked'])
            self.assertIsNone(result['latest'])
            self.assertIsNone(result['updateAvailable'])
        self.assertNotIn('u1_companion_update_v1',(core/'backend/u1_companion_info.py').read_text('utf8'))


if __name__ == '__main__':
    try:
        unittest.main()
    finally:
        scratch.cleanup()
