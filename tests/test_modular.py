"""Offline checks of both targets. No live printer, credentials or external endpoints."""
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import threading
import sys
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace as Obj
import zipfile

BUILD=Path(sys.argv.pop(1)).resolve()
CLI=BUILD/'standalone'
B3=BUILD/'bespok3d'
CORE=B3/'print-companion/files'
sys.path.insert(0,str(CORE/'backend'))
from pc_runtime import mount
mounted=mount(CORE)
import direct_api
import u1_filament_profiles as profiles
import u1_camera_hook as photos
import u1_camera as camera
from u1_dryer import U1Dryer
from u1_feeder_settings import FeederSettings
from u1_data_store import DataStore

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

installer=load('cli_install',CLI/'install.py')
standalone=load('cli_profiles',CLI/'files/backend/u1_filament_profiles.py')

def json_at(p):
    return json.loads(p.read_text('utf8'))

class Packaging(unittest.TestCase):
    def test_collection(self):
        members=json_at(B3/'print-companion-suite/manifest.json')['members']
        self.assertEqual(len(members),18)
        self.assertEqual({m['id'] for m in members},set(mounted)|{'print-companion'})
        self.assertEqual(json_at(B3/'print-companion-home/manifest.json')['require'][0]['service'],'print-companion')
        self.assertEqual(len(list((BUILD/'packages').glob('*.b3'))),19)
        for path in (BUILD/'packages').glob('*.b3'):
            with zipfile.ZipFile(path) as z:
                m=json.loads(z.read('manifest.json'))
                self.assertIn('print-companion-standalone',m['conflicts'])
                self.assertEqual(m['version'],(CLI/'VERSION').read_text().strip())
                self.assertFalse(any('.mypy_cache' in n or n.lower().endswith(('.exe','.msi','.pyc','.dmg')) for n in z.namelist()))
        self.assertFalse(any(p.suffix.lower() in ('.msi','.exe','.dmg') for p in CLI.rglob('*')))
    def test_preflight(self):
        self.assertEqual(installer.STOCK,standalone.SplitPrintSpeed.STOCK)
        self.assertGreater(installer.verify(CLI),100)
        suffix=installer.CONFIG_KEY+'\n#*# abc\n'
        cfg=installer.printer_config('[printer]\n'+suffix)
        self.assertTrue(cfg.endswith(suffix))
        with self.assertRaises(ValueError):installer.printer_config(cfg)
        with self.assertRaises(ValueError):installer.nginx('server {\n}\nserver {\n}\n')
        self.assertIn('location.conf.tmpl',installer.nginx('server {\n}\n'))
        status=dict(webhooks=dict(state='ready'),print_stats=dict(state='standby'),idle_timeout=dict(state='Ready'),
                    machine_state_manager=dict(main_state=0,action_code=0),exception_manager=dict(exceptions=[]),
                    print_task_config=dict(filament_type=['PLA']*4))
        for k in ('extruder','extruder1','extruder2','extruder3','heater_bed'):status[k]=dict(target=0)
        installer.check_idle(status)
        status['print_stats']['state']='printing'
        with self.assertRaises(ValueError):installer.check_idle(status)
        status['print_stats']['state']='standby'
        status['extruder1']['target']=200
        with self.assertRaises(ValueError):installer.check_idle(status)
    def test_no_stock_patches(self):
        self.assertNotIn('local-ca.crt',(CORE/'location.conf.tmpl').read_text())
        for p in B3.glob('*/files/backend/*.py'):
            text=p.read_text('utf8')
            for forbidden in ('vsd.do_resume =','.run_script =','.move_with_transform =','.sensor.setup_callback(', 'write_checked('):
                self.assertNotIn(forbidden,text,str(p))
            self.assertNotRegex(text,r"""register_command\(['"](PAUSE|RESUME|RESUME_BASE|M24|SET_PRINT_STATS_INFO|PRINT_END|SDCARD_PRINT_FILE)['"]""")
    def test_mount(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            files=base/'core/files'
            files.mkdir(parents=True)
            data={'edition':'bespok3d','version':'1','modules':[dict(id='x',optional=True)]}
            def write():(files/'runtime.json').write_text(json.dumps(data))
            write()
            with patch.object(sys,'path',list(sys.path)):
                self.assertEqual(mount(files),[])
                data['modules'][0]['optional']=False
                write()
                with self.assertRaisesRegex(RuntimeError,'Missing module'):mount(files)
                (base/'x/files/backend').mkdir(parents=True)
                (base/'x/files/module.json').write_text('{"id":"x","version":"2"}')
                with self.assertRaisesRegex(RuntimeError,'Mixed'):mount(files)
    def test_managed_store(self):
        self.assertIn('flow_boost',direct_api.WEB)
        with tempfile.TemporaryDirectory() as d:
            store=DataStore(Mock(),d)
            self.assertTrue(store.calibration_jobs)
    def test_missing_port(self):
        printer=Obj(lookup_object=lambda name,default:default)
        self.assertIsNone(profiles.SplitPrintSpeed.attach(printer,None,None))
        dryer=object.__new__(U1Dryer)
        dryer.printer=printer
        dryer.bind()
        with self.assertRaises(ValueError):dryer.guard(True)
        with self.assertRaises(ValueError):FeederSettings(None,None).apply({})
    def test_manual_controls(self):
        from pc_schedule_api import stock_adjust
        store=Mock()
        store.timed_pause.player_state.return_value=dict(currentJob='abc',filename='cube',canPause=True)
        def state(value):
            return dict(status=dict(print_stats=dict(filename='cube',state='printing'),
                                    u1_filament_profiles=dict(state='unsupported'),
                                    gcode_move=dict(speed_factor=value,extrude_factor=value)))
        for action,command in [('stock_speed','M220'),('stock_flow','M221')]:
            sent=[]
            def api(url,payload=None):
                if payload:sent.append(payload['script'])
                return state(1.1 if sent else 1)
            store.api=api
            payload=dict(currentJob='abc',action=action,previous=100,delta=10)
            self.assertEqual(stock_adjust(store,payload),{'percent':110})
            for bad in (dict(currentJob='other'),dict(delta=11),dict(previous='1'),{}):
                with self.assertRaises(ValueError):stock_adjust(store,dict(payload,**bad))
            self.assertEqual(sent,[command+' S110'])
    def test_k_release(self):
        adapter=object.__new__(profiles.U1FilamentProfiles)
        adapter.held=True
        adapter.task=Mock()
        adapter.split_speed=None
        adapter.release()
        adapter.release()
        adapter.task.resume_pressure_advance_reset.assert_called_once_with(adapter.OWNER)
    def test_limits(self):
        for mod in (profiles,standalone):
            self.assertEqual(mod.boost_velocity(80,10,.1,3.5,42,500),280)
            self.assertAlmostEqual(mod.boost_velocity(80,10,1,3.5,42,500),420/(math.pi*.875**2))
            self.assertEqual(mod.boost_velocity(80,10,.1,3.5,42,150),150)
            self.assertEqual(mod.boost_velocity(80,10,.1,.75,9,500),60)
    def test_layer_and_role(self):
        s=object.__new__(profiles.SplitPrintSpeed)
        s.vsd=Obj(is_cmd_from_sd=lambda:True)
        s.available=lambda:True
        s.toolhead=Obj(max_velocity=500,get_extruder=lambda:Obj(get_name=lambda:'extruder'))
        s.boost_ready=lambda e:True
        s.boost={'head':0,'limit':42,'scale':3.5,'pending':True}
        s.flow_limits={0:12/(math.pi*.875**2)}
        s.factors={'print':100,'travel':100}
        s.gain=0
        def move(layer,role='inner wall',line='g1'):
            s.layers=layer
            s.role=role
            s.pending='g1'
            return s.motion(line,(0,0,0,0),(10,0,0,.1),80)
        self.assertEqual(move(1),80)
        self.assertEqual(move(2),280)
        self.assertEqual(move(2,'outer wall'),80)
        self.assertEqual(move(2,line='m24'),80)
        s.boost['head']=1
        self.assertEqual(move(2),80)
    def test_nonblocking_camera(self):
        config=Mock()
        hook=photos.CameraFinishHook(config)
        hook.connect()
        started,release,done=threading.Event(),threading.Event(),threading.Event()
        def slow(*args):
            started.set()
            release.wait(3)
            done.set()
        hook.capture=Mock(side_effect=slow)
        try:
            hook.finish()
            self.assertTrue(started.wait(1))
            self.assertFalse(done.is_set())
            hook.finish()
            hook.capture.assert_called_once()
        finally:
            release.set()
            done.wait(1)
    def test_camera_restores_light(self):
        gallery=object.__new__(camera.CameraGallery)
        gallery.light_lock=threading.Lock()
        gallery.capture=Mock(side_effect=OSError('offline'))
        calls=[]
        def moon(route,data=None):
            if data:calls.append(data['script'])
            return {'status':{'led cavity_led':{'color_data':[[0,0,0,.3]]},'print_stats':{}}}
        with patch.object(camera,'moon',moon):
            with self.assertRaises(OSError):gallery.capture_lit()
        self.assertEqual(calls,['SET_LED LED=cavity_led WHITE=1','SET_LED LED=cavity_led WHITE=0.300000'])

class SharedRuntime(unittest.TestCase):
    def test_handler_registry(self):
        import pc_routes
        self.assertEqual(len(pc_routes.WEB), 74)
        self.assertNotIn('telegram_control', direct_api.WEB)
        self.assertIn('telegram_control', pc_routes.ROUTES)
        for module in pc_routes.GROUPS:
            self.assertTrue(callable(importlib.import_module(module).dispatch), module)
            self.assertTrue((CLI/'files/backend'/(module+'.py')).is_file(), module)
        with self.assertRaises(ValueError):
            pc_routes.dispatch(Obj(), 'test', 'unknown', {})
        with self.assertRaises(ValueError):
            pc_routes.dispatch(Obj(filament_unload=Obj(active=True)), 'test', 'print_player_start', {})

    def test_combined_panel_does_not_change_action_checks(self):
        from pc_routes import dispatch
        from u1_scheduler import TimedPause
        status = {'webhooks':{'state':'ready'}, 'print_stats':{'state':'standby'},
                  'u1_filament_profiles':{'state':'ok', 'split_speed':{'print':100}, 'other':'private'}}
        api = Mock(return_value={'status':status})
        with tempfile.TemporaryDirectory() as tmp:
            store = Obj(timed_pause=TimedPause(api, tmp))
            panel = dispatch(store, 'test', 'print_player_state', {'panel':True})
            api.assert_called_once_with(TimedPause.QUERY+'&u1_filament_profiles=state,split_speed')
            self.assertEqual(panel.pop('profile'), {'state':'ok','split_speed':{'print':100}})
            self.assertEqual(panel, dispatch(store, 'test', 'print_player_state', {}))
            api.assert_called_with(TimedPause.QUERY)
            status.pop('u1_filament_profiles')
            self.assertTrue(store.timed_pause.player_state(panel=True)['ready'])

    def test_accounting_batches_reviews_without_double_debit(self):
        import pc_usage
        usage = dict(totals={}, records=[dict(id=str(n), state='review', time=n,
                     rows=[{'spoolId':'A'}]) for n in range(100)])
        items = {'u1_spool_review_'+str(n):{'time':n, 'grams':[1.25]} for n in range(100)}
        items['u1_spool_review_0']['time'] = -1
        items[pc_usage.USAGE] = usage
        store = Mock()
        store.raw.return_value = items
        with patch.object(pc_usage,'get_item',side_effect=AssertionError('unexpected database request')):
            snapshot = pc_usage.observe(store, Mock(), None, None)
            pc_usage.tick(usage, snapshot)
        self.assertEqual(usage['totals'], {'A':123.75})
        self.assertEqual(usage['records'][0]['state'], 'review')
        store.raw.assert_called_once()
        store.commit_usage.assert_called_once_with(usage)

    def test_waiting_commands_respect_recovery_and_timeout(self):
        from concurrent.futures import Future
        rpc = direct_api.Dispatcher()
        rpc.store = Mock()
        rpc.store.journal.exists.return_value = True
        future = Future()
        rpc.queue.put(('test',{},0,future))
        self.assertFalse(rpc.serve_pending())
        self.assertFalse(future.done())
        rpc.store.journal.exists.return_value = False
        self.assertTrue(rpc.serve_pending())
        with self.assertRaises(TimeoutError):
            future.result(timeout=0)
        rpc.store.handle.assert_not_called()
        self.assertFalse(rpc.serve_pending())

    def test_entry_page_does_not_preload_tower_geometry(self):
        for package in (CORE, CLI/'files'):
            ui = package/'ui'
            self.assertNotIn('temperature-tower-', (ui/'index.html').read_text('utf8'))
            for name in ('temperature-tower', 'CalibrationLab', 'PrintChecks'):
                self.assertEqual(len(list((ui/'assets').glob(name+'-*.js'))), 1)

if __name__=='__main__':unittest.main()
