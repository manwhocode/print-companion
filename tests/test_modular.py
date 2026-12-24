"""Offline checks of both targets. No live printer, credentials or external endpoints."""
import importlib.util
import json
import math
import http.client
import subprocess
import shutil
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
        self.assertEqual(len(members),19)
        self.assertEqual({m['id'] for m in members},set(mounted)|{'print-companion'})
        self.assertEqual(json_at(B3/'print-companion-home/manifest.json')['require'][0]['service'],'print-companion')
        self.assertEqual(len(list((BUILD/'packages').glob('*.b3'))),20)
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
            with patch.object(sys,'path',list(sys.path)), patch('pc_runtime.packages',None):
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
        dryer.sensor_name='chamber'
        dryer.bind()
        with self.assertRaises(ValueError):dryer.guard(True)
        with self.assertRaises(ValueError):FeederSettings(None,None).apply({})
    def test_manual_controls(self):
        from pc_schedule_api import stock_adjust
        store=Mock()
        store.timed_pause.player_state.return_value=dict(currentJob='abc',filename='cube',canPause=True)
        def state(value):
            return dict(status=dict(print_stats=dict(filename='cube',state='printing'),
                                    u1_filament_profiles=profile,
                                    gcode_move=dict(speed_factor=value,extrude_factor=value)))
        for action,command,profile in [
            ('stock_speed','M220',dict(state='unsupported')),
            ('stock_flow','M221',dict(state='unsupported')),
            ('stock_speed','M220',dict(state='active',split_speed=dict(motionAvailable=False))),
            ('stock_flow','M221',dict(state='active',split_speed=dict(motionAvailable=False)))]:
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
            self.assertEqual(mod.boost_velocity(80,10,.1,42,500),500)
            self.assertAlmostEqual(mod.boost_velocity(80,10,1,42,500),420/(math.pi*.875**2))
            self.assertEqual(mod.boost_velocity(80,10,.1,42,150),150)
            self.assertAlmostEqual(mod.boost_velocity(80,10,.1,9,500),90/(math.pi*.875**2*.1))
    def test_invalid_boost_inputs(self):
        for mod in (profiles,standalone):
            for index in range(1,5):
                for invalid in (math.inf,math.nan,0,-1):
                    args = [80,10,.1,42,500]
                    args[index] = invalid
                    self.assertEqual(mod.boost_velocity(*args),80)

    def test_duplicate_markers_and_stale_roles(self):
        for mod in (profiles,standalone):
            s = object.__new__(mod.SplitPrintSpeed)
            s.reset()
            s.file = object()
            s.vsd = Obj(current_file=s.file)
            s.move = Obj(speed_factor=1/60)
            s.boost = {'head':0,'limit':42,'turbo':True,'pending':True}
            line = 'G1 X12 E0.2'
            for item in (';LAYER_CHANGE','; CHANGE_LAYER',';TYPE:Inner wall',line):
                s.prepare(item)
            self.assertEqual(s.layers,1)
            self.assertIsNone(s.pending)
            s.prepare(';LAYER_CHANGE')
            s.prepare(line)
            self.assertIsNone(s.pending)
            s.prepare(';FEATURE: Inner wall')
            s.prepare(line)
            self.assertIs(s.pending,line)
            s.prepare(';TYPE:')
            s.prepare(line)
            self.assertIsNone(s.pending)
            s.prepare(';TYPE:Inner wall')
            s.prepare('G1 E0.1 ; X9')
            self.assertIsNone(s.pending)
            s.prepare('N22 t1')
            self.assertEqual(s.role,'')

    def test_layer_and_role(self):
        s=object.__new__(profiles.SplitPrintSpeed)
        s.reset()
        s.boost_type='high_flow'
        s.vsd=Obj(is_cmd_from_sd=lambda:True)
        s.available=lambda:True
        nozzle=Obj(get_name=lambda:'extruder',get_status=lambda t:dict(nozzle_diameter=.4,nozzle_volume_type='high_flow'))
        s.toolhead=Obj(max_velocity=500,get_extruder=lambda:nozzle)
        s.boost_ready=lambda e:True
        s.checked_head=None
        s.task=Obj(get_status=lambda:dict(filament_type=['PLA'],filament_color_rgba=['FFFFFFFF']))
        s.single_identity=s.single_spool(0)
        s.boost={'head':0,'limit':42,'turbo':True,'pending':True}
        s.flow_limits={0:12/(math.pi*.875**2)}
        s.factors={'print':100,'travel':100}
        s.gain=0
        def move(layer,role='inner wall',line='g1'):
            s.layers=layer
            s.role=role
            s.pending='g1'
            return s.motion(line,(0,0,0,0),(10,0,0,.1),80)
        self.assertEqual(move(1),80)
        self.assertEqual(move(2),500)
        self.assertEqual(move(2,'outer wall'),80)
        self.assertEqual(move(2,line='m24'),80)
        s.boost['head']=1
        self.assertEqual(move(2),80)
    def test_nonblocking_camera(self):
        config=Mock()
        hook=photos.CameraFinishHook(config)
        hook.connect()
        stats = config.get_printer().lookup_object().get_status
        stats.return_value = dict(filename='cube.gcode', state='printing')
        hook.events.start()
        hook.begin()
        stats.return_value['state'] = 'complete'
        started,release,done=threading.Event(),threading.Event(),threading.Event()
        def slow(*args):
            started.set()
            release.wait(3)
            done.set()
        hook.capture=Mock(side_effect=slow)
        try:
            hook.events.stop()
            self.assertTrue(started.wait(1))
            self.assertFalse(done.is_set())
            hook.events.stop()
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

class FinishFrame(unittest.TestCase):
    def exercise(self, z=2.4, managed=False, sequence='layer', ready=True, homed='xyz', current=12):
        events, calls = {}, []
        stats = dict(filename='job.gcode',state='printing',info=dict(current_layer=current,total_layer=12))
        card = Obj(print_hooks=Obj(api_version=1,register_line_filter=lambda owner,cb:events.update(line=cb)),
                   is_cmd_from_sd=lambda:True, must_pause_work=False)
        tool = Mock()
        tool.get_status.return_value=dict(homed_axes=homed,axis_minimum=[0,0,-6],axis_maximum=[271,335,275],
                                          estimated_print_time=101)
        tool.get_position.return_value=[110,135,z,0]
        tool.get_last_move_time.return_value=102
        tool.manual_move.side_effect=lambda pos,v:calls.append(('move',pos,v))
        tool.dwell.side_effect=lambda t:calls.append(('dwell',t))
        gcode = Mock()
        from contextlib import nullcontext
        mutex=nullcontext()
        mutex.test=lambda:False
        gcode.get_mutex.return_value=mutex
        gcode.run_script_from_command.side_effect=lambda script:calls.append(('led',script))
        parts={'toolhead':tool,'virtual_sdcard':card,'gcode':gcode,
               'print_stats':Obj(get_status=lambda now:stats),
               'led cavity_led':Obj(get_status=lambda now:dict(color_data=[[0,0,0,.2]])),
               'gcode_move':Obj(get_status=lambda now:dict(gcode_position=[110,135,z]))}
        printer=Obj(get_reactor=lambda:Obj(monotonic=lambda:50), is_shutdown=lambda:False,
                    lookup_object=parts.get, register_event_handler=lambda name,fn:events.setdefault(name,[]).append(fn))
        adapter=photos if managed else load('cli_photo',CLI/'files/backend/u1_camera_hook.py')
        hook=adapter.CameraFinishHook(Obj(get_printer=lambda:printer))
        hook.connect()
        def queue(action,job,name,**kw):
            calls.append((action,kw))
            if action=='prime':job['ready']=ready
        hook.queue=queue
        for start in events['print_stats:new_task_start']:start()
        lines=['SET_PRINT_STATS_INFO TOTAL_LAYER=12 CURRENT_LAYER=12','; max_layer_z '+str(z),
               '; print_sequence by '+sequence,'PRINT_END','PRINT_END']
        for line in lines:self.assertIs(events['line'](line),line)
        stats['state']='complete'
        for stop in events['print_stats:stop']:stop()
        return calls

    def test_managed_camera_only_observes(self):
        calls=self.exercise(managed=True)
        self.assertEqual([x[0] for x in calls],['prime','stage','finish'])
        self.assertLessEqual(calls[1][1]['before'],photos.time.time())

    def test_move_then_stage_then_publish(self):
        calls=self.exercise()
        self.assertEqual([x[0] for x in calls],['prime','led','move','move','dwell','stage','led','finish'])
        self.assertEqual(calls[2][1], [None,None,20.4])
        self.assertEqual(calls[3][1], [20.,235.,None])
        self.assertIn('WHITE=0.200000',calls[6][1])
        self.assertGreater(calls[5][1]['before'],calls[5][1]['after'])

    def test_skip_motion_if_unavailable_or_unsafe(self):
        for opts in [dict(homed='xy'),dict(z=267),dict(sequence='object'),dict(current=10),dict(ready=False)]:
            self.assertEqual([x[0] for x in self.exercise(**opts)],['prime','finish'])

    def test_only_the_parked_frame_can_be_published(self):
        import time
        with tempfile.TemporaryDirectory() as folder, patch.object(camera,'moon') as moon:
            notify=Mock()
            path=Path(folder)/'preview.jpg'
            gallery=camera.CameraGallery(camera.StockCamera(path),folder,notify)
            gallery.change('settings',{'finishPhoto':True})
            stats=dict(filename='job.gcode',state='printing')
            moon.return_value={'status':{'print_stats':stats}}
            payload=dict(job='session1',filename='job.gcode',before=time.time()+6)
            path.write_bytes(b'\xff\xd8moving\xff\xd9')
            self.assertTrue(gallery.finish_event('prime',payload)['ready'])
            self.assertIsNone(gallery.camera.read(time.time()+.01))
            path.write_bytes(b'\xff\xd8parked\xff\xd9')
            self.assertTrue(gallery.finish_event('stage',dict(payload,after=time.time()-.1))['staged'])
            path.write_bytes(b'\xff\xd8bed-down\xff\xd9')
            self.assertEqual(gallery.entries(),[])
            notify.publish.assert_not_called()
            stats['state']='complete'
            self.assertIn('skipped',gallery.finish_event('finish',dict(payload,job='another')))
            result=gallery.finish_event('finish',payload)
            self.assertEqual(gallery.photo(result['id']).read_bytes(),b'\xff\xd8parked\xff\xd9')
            self.assertIn('skipped',gallery.finish_event('finish',payload))
            notify.publish.assert_called_once_with('photo.ready',result)


class SharedRuntime(unittest.TestCase):
    def test_handler_registry(self):
        import pc_routes
        self.assertEqual(len(pc_routes.WEB), 76)
        self.assertIn('snapmaker_catalog', direct_api.WEB)
        self.assertIn('diagnostics_state', direct_api.WEB)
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
            api.assert_called_once_with(TimedPause.QUERY+'&u1_filament_profiles=state,split_speed,capabilities')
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


class ProfileCapabilities(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name)/'job.gcode'
        self.file.write_bytes(b'; generated by Snapmaker Orca 2.4\nM109 S220\nG1 X1 E1\n;LAYER_CHANGE\n'
                              b'; filament used [g] = 9\n; nozzle_temperature = 220\n'
                              b'; nozzle_temperature_initial_layer = 220\n; nozzle_temperature_range_low = 190\n'
                              b'; nozzle_temperature_range_high = 240\n')
        self.task = dict(extruder_map_table=list(range(4)),filament_type=['PLA']*4,
                         filament_color_rgba=['000000FF']*4, flow_calibrate=False)
        self.color = dict(id='c',material='PLA',hex='#000000',nozzleTemperature=235,
                          calibration=dict(pressureAdvance=0.024))
        self.data = dict(inventory=dict(heads=['s',None,None,None],
                                        spools=[dict(id='s',colorId='c',material='PLA',hex='#000000')]),
                         library=dict(entries=[self.color]))
        self.mirror = Path(tmp.name)/'current.json'
        self.mirror.write_text(json.dumps({'format':'u1-filament-data','version':1,'data':self.data}),'utf8')

    def connect(self, pressure=False, motion=False, incomplete=False):
        port = Obj(api_version=1,register_before_resume=Mock(),register_line_filter=Mock())
        if not incomplete:
            port.register_end = Mock()
        if motion:
            port.register_motion_filter = Mock()
        task = Obj(get_status=lambda:self.task, suppress_pressure_advance_reset=Mock())
        if pressure:
            task.resume_pressure_advance_reset = Mock()
        vsd = Obj(work_timer=None,current_file=Obj(name=str(self.file)),file_position=0,
                  cmd_from_sd=False,is_cmd_from_sd=lambda:True)
        settings = {n:dict(max_temp=300) for n in ('extruder','extruder1','extruder2','extruder3','heater_bed')}
        vsd.print_hooks = port
        objects = {'virtual_sdcard':vsd, 'print_task_config':task,
                   'gcode':Mock(), 'webhooks':Mock(), 'print_stats':Obj(state='printing'),
                   'configfile':Obj(get_status=lambda t:dict(settings=settings)),
                   'toolhead':Obj(get_extruder=lambda:Obj(get_name=lambda:'extruder',
                                  get_heater=lambda:Obj(target_temp=235,max_temp=300)))}
        if motion:
            objects['gcode_move'] = Obj(speed_factor=1/60)
        printer = Obj(lookup_object=objects.get,register_event_handler=Mock(),command_error=ValueError)
        adapter = profiles.U1FilamentProfiles(Obj(get_printer=lambda:printer,get=lambda k,d:str(self.mirror)))
        adapter.connect()
        adapter.actual_k = Mock(return_value={0:.04})
        return adapter,port

    def test_incomplete_lifecycle_keeps_stock(self):
        a,port = self.connect(pressure=True,motion=True,incomplete=True)
        self.assertEqual(a.get_status()['state'],'unsupported')
        self.assertFalse(any(a.get_status()['capabilities'].values()))
        port.register_before_resume.assert_not_called()
        port.register_motion_filter.assert_not_called()
        a.gcode.register_command.assert_not_called()

    def test_temperature_with_no_motion_or_reset_pair(self):
        a,_ = self.connect()
        a.before_resume()
        self.assertEqual(a.get_status()['capabilities'],dict(temperatures=True,pressureAdvance=False,motion=False))
        self.assertEqual([c.args[0] for c in a.gcode.register_command.call_args_list],['PC_PRINT_HEAT'])
        a.vsd.file_position = a.plan.prime_offset
        self.assertEqual(a.filter_line('M109 S220'),'M109 S235')
        a.vsd.file_position += 10
        a.filter_line(';LAYER_CHANGE')
        pa = 'SET_PRESSURE_ADVANCE ADVANCE=0.01'
        self.assertEqual(a.filter_line(pa),pa)
        speed = a.get_status()['split_speed']
        self.assertIsNone(speed['boostJob'])
        self.assertFalse(speed['motionAvailable'])
        self.assertEqual(speed['heat']['nozzle']['target'],235)
        with self.assertRaisesRegex(ValueError,'Motion'):
            profiles._apply_control(a.split_speed,{'mode':'arm','job':speed['heat']['job']})
        a.actual_k.assert_not_called()
        a.task.suppress_pressure_advance_reset.assert_not_called()

    def test_pressure_readback_and_balanced_release_without_motion(self):
        a,_ = self.connect(pressure=True)
        a.before_resume()
        a.task.suppress_pressure_advance_reset.assert_called_once_with(a.OWNER)
        a.actual_k.side_effect = [{0:.04},{0:.024}]
        a.vsd.file_position = a.plan.prime_offset
        self.assertEqual(a.filter_line('M109 S220'),'M109 S235')
        a.gcode.run_script_from_command.assert_called_once_with('SET_PRESSURE_ADVANCE EXTRUDER=extruder ADVANCE=0.024')
        a.release()
        a.release()
        a.task.resume_pressure_advance_reset.assert_called_once_with(a.OWNER)
        self.assertIsNone(a.plan)

    def test_heat_only_job_does_not_read_pressure(self):
        del self.color['calibration']
        self.mirror.write_text(json.dumps({'format':'u1-filament-data','version':1,'data':self.data}),'utf8')
        a,_ = self.connect(pressure=True)
        a.before_resume()
        a.vsd.file_position = a.plan.prime_offset
        self.assertEqual(a.filter_line('M109 S220'),'M109 S235')
        a.actual_k.assert_not_called()
        a.task.suppress_pressure_advance_reset.assert_not_called()

    def test_no_readback_releases_pressure(self):
        a,_ = self.connect(pressure=True)
        a.before_resume()
        a.vsd.file_position = a.plan.prime_offset
        with self.assertRaisesRegex(ValueError,'K'):
            a.filter_line('M109 S220')
        a.task.resume_pressure_advance_reset.assert_called_once_with(a.OWNER)
        self.assertIsNone(a.plan)

    def test_motion_without_reset_suppression(self):
        a,port = self.connect(pressure=False,motion=True)
        a.before_resume()
        port.register_motion_filter.assert_called_once()
        self.assertEqual(a.get_status()['capabilities'],dict(temperatures=True,pressureAdvance=False,motion=True))
        a.vsd.file_position = a.plan.prime_offset
        self.assertEqual(a.filter_line('M109 S220'),'M109 S235')
        a.actual_k.assert_not_called()
        a.task.suppress_pressure_advance_reset.assert_not_called()
        self.assertTrue(a.get_status()['split_speed']['motionAvailable'])

    def test_native_k_and_motion(self):
        a,port = self.connect(pressure=True,motion=True)
        self.task['flow_calibrate'] = True
        a.before_resume()
        port.register_motion_filter.assert_called_once()
        self.assertTrue(all(a.get_status()['capabilities'].values()))
        a.vsd.file_position = a.plan.prime_offset
        a.filter_line('M109 S220')
        a.task.suppress_pressure_advance_reset.assert_not_called()
        a.gcode.run_script_from_command.assert_not_called()
        self.assertEqual(a.filter_line('SET_PRESSURE_ADVANCE ADVANCE=0.01'),'SET_PRESSURE_ADVANCE ADVANCE=0.04')

    def test_snapshot_ignores_history_and_separates_k_from_heat(self):
        self.data['usage'] = threading.Lock()
        for mod in (profiles,standalone):
            plan = mod.PrintPlan(self.data,self.task,str(self.file),temperatures=False)
            self.assertEqual(plan.rewrite('M109 S220',plan.prime_offset,self.task,0),'M109 S220')
            self.assertEqual(plan.k_values(self.task,{0:.05}),{0:.024})
            heat = mod.PrintPlan(self.data,self.task,str(self.file),pressure=False)
            self.color['nozzleTemperature'] = 219
            self.assertEqual(heat.resolve(self.task),{0:{'nozzleTemperature':235}})
            self.color['nozzleTemperature'] = 235
            tower = self.file.with_name('PC-temp-sample.gcode')
            tower.write_bytes(b'; PC_CALIBRATED temp\n')
            self.assertFalse(mod.PrintPlan(self.data,self.task,str(tower),pressure=False).enabled)


class PrinterModules(unittest.TestCase):
    def test_isolated_features(self):
        probe = Path(__file__).with_name('printer_probe.py')
        def verify(files, *expected):
            result = subprocess.run([sys.executable,'-I','-B',str(probe),str(files),*expected],
                                    capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr.decode('utf8','replace'))
        from pc_services import SERVICES
        verify(BUILD/'standalone-core/files')
        verify(CLI/'files',*SERVICES)
        with tempfile.TemporaryDirectory() as tmp:
            plugins = Path(tmp)
            def include(name):
                dest = plugins/name/'files'
                src = B3/name/'files'
                dest.mkdir(parents=True)
                for meta in ('runtime.json','module.json'):
                    if (src/meta).is_file():
                        shutil.copyfile(src/meta,dest/meta)
                shutil.copytree(src/'backend', dest/'backend')
            include('print-companion')
            files = plugins/'print-companion/files'
            for entry in json_at(files/'runtime.json')['modules']:
                if not entry['optional']:
                    include(entry['id'])
            verify(files)
            for key in SERVICES:
                with self.subTest(key=key):
                    name = 'print-companion-'+key
                    include(name)
                    try:
                        verify(files,key)
                    finally:
                        (plugins/name).rename(plugins/key)


class IndependentServices(unittest.TestCase):
    def test_isolated_packages(self):
        probe = Path(__file__).with_name('optional_probe.py')
        with tempfile.TemporaryDirectory() as tmp:
            plugins = Path(tmp)
            files = plugins/'print-companion/files'
            for folder in B3.glob('*/files'):
                dest = plugins/folder.parent.name/'files'
                dest.mkdir(parents=True)
                for name in ('runtime.json', 'module.json'):
                    if (folder/name).is_file():
                        shutil.copyfile(folder/name, dest/name)
                if (folder/'backend').is_dir():
                    shutil.copytree(folder/'backend', dest/'backend')
            runtime = 'print-companion-runtime/files/runtime'
            self.assertFalse((CORE/'runtime/node').exists())
            self.assertTrue((B3/runtime/'node').is_file())
            self.assertTrue((B3/runtime).with_name('licenses').joinpath('Node.js-LICENSE.txt').is_file())
            minimal = BUILD/'standalone-core/files'
            self.assertFalse((minimal/'runtime').exists())
            self.assertFalse((minimal/'backend/pc_node.py').exists())
            self.assertEqual({spec['id'] for spec in json_at(minimal/'runtime.json')['modules']},
                             {'print-companion-inventory','print-companion-usage','print-companion-profiles'})
            self.assertLess(sum(p.stat().st_size for p in (CORE/'backend').glob('*.py')), 2*1024*1024)
            self.assertEqual(len(list(B3.glob('*/files/runtime/node'))),1)
            (plugins/runtime).mkdir()
            (plugins/runtime/'node').touch()
            keys = ('camera','voice','assistant','telegram')
            for key in keys:
                manifest = json_at(B3/('print-companion-'+key)/'manifest.json')
                self.assertIn('print-companion', {r['service'] for r in manifest['require']})
                self.assertEqual('print-companion-runtime' in {r['service'] for r in manifest['require']},
                                 key in ('voice','telegram'))
                self.assertFalse({r['service'] for r in manifest['require']} &
                                 {'print-companion-'+name for name in keys})
            for group in [(), *((k,) for k in keys), *[tuple(k for k in keys if k != keep) for keep in keys], keys]:
                with self.subTest(omitted=group):
                    moved = []
                    try:
                        for key in group:
                            src = plugins/('print-companion-'+key)
                            src.rename(plugins/key)
                            moved.append((src,plugins/key))
                        result = subprocess.run([sys.executable,'-I','-B',str(probe),str(files),*group],
                                                capture_output=True,timeout=20)
                        self.assertEqual(result.returncode,0,result.stderr.decode('utf8','replace'))
                    finally:
                        for src, dst in moved:
                            dst.rename(src)
            subprocess.run([sys.executable,'-I','-B',str(probe),str(CLI/'files')],check=True,timeout=20)

    def setUp(self):
        from pc_features import Features
        from u1_camera_telegram import TelegramPhotos
        from u1_telegram_control import TelegramControl
        from telegram_alerts import Alerts
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        f = self.features = Features(self.tmp.name)
        f.installed.update(('camera','telegram','assistant','voice'))
        f.gallery = camera.CameraGallery(Mock(),f.folder,notifications=f.notifications)
        f.telegram = TelegramPhotos(f.folder,Mock(),autostart=False)
        f.telegram.call = Mock()
        f.bot = TelegramControl(f.telegram,f.gallery,moon=Mock(),enabled=f.enabled)
        f.alerts = Alerts(f)
        f.notifications.on('print.errors',f.alerts.observe)
        f.notifications.on('photo.ready',f.enqueue)
        f.telegram.save(dict(botToken='123456:'+'A'*35,chatId='7',enabled=True,
                             controlEnabled=True,errorsEnabled=True))
        f.gallery.change('settings',{'finishPhoto':True})

    def switch(self, **changes):
        return self.features.change_switch(dict(before=self.features.state(),changes=changes))

    def test_text_without_camera_and_alert_switch(self):
        import time
        f = self.features
        self.switch(camera=False)
        f.change('telegram_test',{'caption':'OK'})
        self.assertEqual(f.telegram.call.call_args.args[1], 'sendMessage')
        f.telegram.call.reset_mock()
        row = dict(time=time.time(),jobId='example',code='E01',source='observed')
        f.notifications.observe([row,row])
        self.assertEqual(f.alerts.pending.qsize(),1)
        f.alerts.deliver(*f.alerts.pending.get_nowait())
        self.assertEqual(f.telegram.call.call_count,1)
        f.gallery.camera.snapshot.assert_not_called()
        self.assertTrue(f.bot.active(f.telegram.config()))
        self.assertFalse(f.bot.supports('photo'))
        self.switch(notifications=False)
        f.notifications.observe([{**row,'code':'E02'}])
        self.assertTrue(f.alerts.pending.empty())

    def test_gallery_and_accounts_survive_switches(self):
        from pc_features import Features
        f = self.features
        original = f.telegram.config()
        f.gallery.camera.snapshot.return_value = b'sample'
        self.switch(telegram=False)
        self.assertFalse(f.bot.active(original))
        self.assertTrue(Features(self.tmp.name).enabled('notifications'))
        self.assertIn('telegram',Features(self.tmp.name).disabled)
        f.gallery.capture('finish','one.gcode',staged=b'sample')
        self.assertEqual(len(f.gallery.entries()),1)
        self.assertEqual(f.telegram.queue(),[])
        self.switch(telegram=True,voice=False,assistant=False)
        self.assertEqual(f.telegram.config(),original)
        f.gallery.capture('finish','two.gcode',staged=b'sample')
        self.assertEqual(len(f.telegram.queue()),1)
        self.assertTrue(f.bot.supports('live'))
        self.assertNotIn(original['botToken'],f.path.read_text())
        self.assertTrue(f.bot.active(original))
        self.switch(notifications=False)
        f.gallery.capture('finish','three.gcode',staged=b'sample')
        self.assertEqual(len(f.telegram.queue()),1)
        self.assertEqual(len(f.gallery.entries()),3)

    def test_service_api_is_scoped(self):
        f = self.features
        server = direct_api.LocalServer(Obj(store=Obj(features=f)),0)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        def request(mode,data,scheme='https',authenticated=True):
            conn = http.client.HTTPConnection(*server.server_address,timeout=3)
            origin = scheme+'://pc.invalid'
            token = server.access.issue(server.access.live,origin,30) if authenticated else 'bad'
            headers = {'Host':'pc.invalid','Origin':origin,'X-Companion-Scheme':scheme,
                       'Content-Type':'application/json','X-Companion-Session':token,'X-Companion-Action':mode}
            try:
                conn.request('POST','/',json.dumps(data),headers)
                reply=conn.getresponse()
                return reply.status,json.loads(reply.read())
            finally:
                conn.close()
        change = dict(before=f.state(), changes={'camera':False})
        self.assertEqual(request('modules',change,authenticated=False)[0],401)
        self.assertEqual(request('modules',change,'http')[0],403)
        self.assertEqual(request('modules',{},'http')[1]['value'],f.state())
        self.assertEqual(request('modules',change)[1]['value']['camera'],'off')
        self.assertEqual(request('modules',change)[0],400)
        for key in ('unknown','notifications'):
            self.assertEqual(request('modules',dict(before=f.state(),changes={key:1}))[0],400)
        value = dict(action='telegram_state',payload={})
        self.assertEqual(request('integration',value,'http')[0],403)
        self.assertEqual(request('integration',value,authenticated=False)[0],401)
        self.assertEqual(request('integration',value)[1]['value']['cameraAvailable'],False)
        for op in ('pc_prepare','pc_snapshot','module_switch','module_status','telegram_control','print_player_start','finish'):
            self.assertEqual(request('integration',dict(action=op,payload={}))[0],400)
        self.switch(telegram=False)
        self.assertEqual(request('integration',value)[0],400)

class PrintBedHistory(unittest.TestCase):
    def test_only_confirmed_print_mesh_resets_reminder(self):
        import time
        import u1_maintenance as maintenance
        start = time.time() - 150
        job = dict(job_id='B', start_time=start, status='in_progress', print_duration=15, filename='a')
        stats = dict(state='printing', filename='a', total_duration=150, print_duration=15)
        mesh = dict(profile_name='default', progress=dict(probe_state='aborted'), probed_matrix=[[0]*3]*3)
        response = dict(type='response', time=start+120, message='// Mesh Bed Leveling Complete')
        def api(path):
            if path.startswith('/server/history/list'): return dict(jobs=[job])
            if path.startswith('/server/gcode_store'): return dict(gcode_store=[response])
            if path.startswith('/printer/objects/query'): return dict(status=dict(print_stats=stats, bed_mesh=mesh))
            raise AssertionError(path)
        key = maintenance.KEY
        db = {key:dict(version=1, revision='old', createdAt=start-10, baseSeconds=100,
                       jobs={}, service=None, bed=None, bedEnabled=True, history=[])}
        store = Obj(get=lambda ns,k:db[k], put=lambda ns,k,v: db.update({k:v}))
        worker = maintenance.Maintenance(api)
        def poll():
            worker.poll(store, force=True)
            return db['u1_maintenance_status_v1']['bedDue']
        self.assertTrue(poll())
        mesh['progress']['probe_state']='completed'
        response['time']=start-1
        self.assertTrue(poll())
        response['time']=start+120
        mesh['probed_matrix'][0][0]=math.nan
        self.assertTrue(poll())
        mesh['probed_matrix'][0][0]=0
        self.assertFalse(poll())
        self.assertEqual(db[key]['bed']['time'],start+120)
        self.assertEqual(db[key]['bed']['seconds'],100)
        self.assertNotEqual(db[key]['revision'],'old')
        worker = maintenance.Maintenance(api)
        self.assertFalse(poll())
        job.update(status='completed',end_time=time.time())
        self.assertFalse(poll())
        self.assertEqual(len(db[key]['history']),1)
        self.assertEqual(maintenance.view(db[key])['bedPrints'],1)

if __name__=='__main__':unittest.main()
