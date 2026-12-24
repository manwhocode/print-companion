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
            with z.open(n) as stream:
                assert hashlib.file_digest(stream,'sha256').hexdigest() == row['sha256']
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


class NewFeatures(unittest.TestCase):
    def test_catalog_rate_limit_uses_validated_mirror_without_losing_cache(self):
        import pc_snapmaker_catalog as catalog
        stamp = int(catalog.time.time()) - 420
        product = dict(handle='pla-filament', variants=[dict(id=101, name='PLA', public_title='Red (FF0000)')])
        feed = dict(schema=1, store='eu', updated=stamp, products=[product])
        with tempfile.TemporaryDirectory() as folder, patch.object(catalog.http.client, 'HTTPSConnection') as http:
            store = Obj(folder=Path(folder))
            def refresh(snapshot, reset=False):
                store.snapmaker_catalog = catalog.Catalog(store.folder)
                limit = Mock(status=429)
                limit.getheader.return_value = '180'
                ok = Mock(status=200)
                ok.read.return_value = json.dumps(snapshot).encode()
                ok.getheader.return_value = 'identity'
                http.return_value.getresponse.side_effect = [limit, ConnectionResetError(), ok] if reset else [limit, ok]
                dispatch(store, 'test', 'snapmaker_catalog', {'action':'refresh'})
                store.snapmaker_catalog.worker.join(3)
                return dispatch(store, 'test', 'snapmaker_catalog', {})
            saved = refresh(feed)
            self.assertFalse(saved['failed'])
            self.assertEqual(saved['updated'], stamp)
            self.assertGreater(saved['retryAfter'], 170)
            self.assertEqual(saved['rows'][0]['hex'], ['#FF0000'])
            self.assertEqual(http.call_args.args[0], 'raw.githubusercontent.com')
            self.assertFalse(refresh(feed, reset=True)['failed'])
            for bad in (dict(store='us'), dict(updated=stamp-1), dict(updated=stamp+99999),
                        dict(products=[]), dict(products=[product,product]), dict(schema=2)):
                response = refresh({**feed, **bad})
                self.assertTrue(response['failed'])
                self.assertEqual(response['rows'], saved['rows'])
                self.assertEqual(response['updated'], stamp)

    def test_catalog_market_selection_and_cache_isolation(self):
        import pc_snapmaker_catalog as catalog
        product = dict(vendor='Snapmaker', type='Materials', handle='snapspeed-pla-filament')
        def page(store, n):
            self.assertEqual(n, 1)
            labels = ['Pink (FFC0CB)']
            if store == 'shop':
                labels = [labels[0]+' / '+v for v in catalog.DESTINATIONS.values()]
            variants = [dict(id=i, public_title=v, name='PLA - '+v) for i,v in enumerate(labels, 1)]
            return '<html>var meta = '+json.dumps(dict(products=[dict(product, variants=variants)],
                    page=dict(pageType='collection')))+';</html>'
        with tempfile.TemporaryDirectory() as folder, patch.object(catalog, 'fetch', side_effect=page) as read:
            store = Obj(folder=Path(folder))
            def request(**args):
                return dispatch(store, 'test', 'snapmaker_catalog', args)
            self.assertEqual(request()['region'], 'EU')
            for bad in ['https://example.com', '../us', None, [], 'AA']:
                with self.assertRaises(ValueError):
                    request(action='select', region=bad)
            read.assert_not_called()
            for region in ['US','AU',*catalog.DESTINATIONS]:
                result = request(action='select', region=region)
                if result['busy']:
                    store.snapmaker_catalog.worker.join(3)
                result = request()
                self.assertEqual(result['region'], region)
                self.assertEqual(len(result['rows']), 1)
                row = result['rows'][0]
                self.assertEqual((row['color'],row['hex']), ('Pink',['#FFC0CB']))
                if region in catalog.DESTINATIONS:
                    self.assertEqual(row['id'],str(list(catalog.DESTINATIONS).index(region)+1))
            self.assertEqual([x.args[0] for x in read.call_args_list],['us','au','shop'])
            store.snapmaker_catalog = catalog.Catalog(store.folder)
            self.assertEqual(request()['region'], region)
            self.assertTrue(request(action='select',region='EU')['busy'])
            store.snapmaker_catalog.worker.join(3)
            self.assertEqual(request()['rows'][0]['color'], 'Pink')
            self.assertEqual(request(action='select', region='US')['rows'][0]['id'],'1')
            self.assertEqual(read.call_count,4)
            store.snapmaker_catalog = catalog.Catalog(store.folder)
            with patch.object(catalog, 'fetch', side_effect=TimeoutError):
                request(action='refresh')
                store.snapmaker_catalog.worker.join(3)
            self.assertTrue(request()['failed'])
            self.assertEqual(request()['rows'][0]['color'], 'Pink')
            self.assertFalse(request(action='select',region='CA')['failed'])

    def test_public_catalog_refresh_is_atomic_and_independent_of_inventory(self):
        import pc_snapmaker_catalog as catalog
        product = dict(vendor='Snapmaker', type='Materials', handle='silk-dual-color-pla-filament',
                       variants=[dict(id=123, public_title='Gold(AABBcc+dd1122)',
                                      name='Silk PLA (RFID) - 1kg - Gold(AABBcc+dd1122)')])
        def page(item):
            return ('<html><a href="'+catalog.PATH+'?page=2"></a><script>var meta = '+
                    json.dumps(dict(products=[item], page=dict(pageType='collection')))+';</script></html>')
        first = page(product)
        second = page(dict(product, handle='pla-rainbow-filament-1kg',
                           variants=[dict(id=124, name='PLA Rainbow - Pastel', public_title='Pastel')]))
        rows = catalog.collect(lambda n: [first, second][n-1])
        self.assertEqual(rows['123']['hex'], ['#AABBCC', '#DD1122'])
        self.assertEqual(rows['124']['hex'], [''])
        with self.assertRaises(ValueError):
            catalog.collect(lambda n: first if n == 1 else '<html>offline</html>')
        with self.assertRaises(ValueError):
            catalog.collect(lambda n: first)
        with tempfile.TemporaryDirectory() as folder:
            store = Obj(folder=Path(folder))
            def request(**args):
                return dispatch(store, 'test', 'snapmaker_catalog', args)
            self.assertEqual(request()['rows'], [])
            with self.assertRaises(ValueError):
                request(action='refresh', url='https://example.org')
            with patch.object(catalog, 'collect', return_value=rows) as download:
                self.assertTrue(request(action='refresh')['busy'])
                store.snapmaker_catalog.worker.join(3)
                self.assertFalse(request(action='refresh')['busy'])
                download.assert_called_once()
            saved = request()
            self.assertEqual(len(saved['rows']), 2)
            store.snapmaker_catalog = catalog.Catalog(store.folder)
            with patch.object(catalog, 'collect', side_effect=TimeoutError):
                request(action='refresh')
                store.snapmaker_catalog.worker.join(3)
            self.assertTrue(request()['failed'])
            self.assertEqual(request()['rows'], saved['rows'])
            self.assertEqual(len(list(store.folder.iterdir())), 1)

    def test_unload_only_relaxes_missing_sensor_for_absent_dryer(self):
        import pc_services
        for issue in ('missing', 'broken'):
            with self.subTest(issue=issue), tempfile.TemporaryDirectory() as folder, \
                    patch('pc_runtime.packages', Obj(issues={'drying':issue})), \
                    patch.object(pc_services, 'find_spec', return_value=None):
                store=Obj(folder=Path(folder),api=Mock(return_value={'objects':['print_stats']}))
                pc_services.bind(store,Mock(),Mock())
                self.assertEqual(store.filament_unload.dryer_idle({}),issue=='missing')

    def test_group_revalidates_saved_spools_and_physical_nozzles(self):
        import flow_boost as fb
        spools=[dict(id=str(n), material='PLA', hex='#abcdef') for n in range(4)]
        rows=[dict(head=h,spoolId=str(h)) for h in range(4)]
        job='f'*24
        tracked=dict(filename='job',rows=rows)
        inv=dict(spools=spools,heads=list('0123'),revision='inventory')
        now=dict(items=[dict(s,limit=40,temp=220,mode='high_flow') for s in spools],revision='limits')
        state=dict(print_stats=dict(state='printing',filename='job'),
                   print_task_config=dict(filament_exist=[True]*4,filament_type=['PLA']*4,
                                          filament_color_rgba=['ABCDEF00']*4),
                   toolhead=dict(extruder='extruder'),
                   u1_filament_profiles=dict(split_speed=dict(boostJob=job,boostType='high_flow',
                       turboAvailable=True,groupAvailable=True,directControls=True,print=100,beforeSecond=True,
                       caps={str(h):12 for h in range(4)})))
        state['configfile']=dict(settings={})
        for key in ('extruder','extruder1','extruder2','extruder3'):
            state['configfile']['settings'][key]=dict(nozzle_diameter=.4)
            state[key]=dict(nozzle_volume_type='high_flow',nozzle_diameter=.4)
        db={fb.KEY:now,'u1_spool_inventory_v1':inv,'u1_spool_usage_v1':dict(tracked=tracked)}
        sent=[]
        def api(path, body=None):
            if body is None:
                return dict(status=state)
            self.assertEqual(path,'/printer/control/print_companion')
            sent.append(body)
            return dict(state='success',speed=dict(boostJob=job,boost=dict(heads=body['heads'],turbo=body['turbo'])))
        store=Obj(api=api,get=lambda ns,key,*_:db[key])
        options=fb.handle(store,'flow_state',dict(job=job))['options']
        cmd=dict(heads=options,job=job,enabled=True,turbo=True,inventory=inv['revision'],revision=now['revision'])
        state['extruder1']['nozzle_volume_type']='standard'
        with self.assertRaises(ValueError):
            fb.handle(store,'flow_boost',cmd)
        state['extruder1']['nozzle_volume_type']='high_flow'
        state['configfile']['settings']['extruder1']['nozzle_diameter']=.6
        with self.assertRaises(ValueError):
            fb.handle(store,'flow_boost',cmd)
        state['configfile']['settings']['extruder1']['nozzle_diameter']=.4
        tracked['rows'][3]['spoolId']='other'
        with self.assertRaises(ValueError):
            fb.handle(store,'flow_boost',cmd)
        self.assertFalse(sent)
        self.assertTrue(fb.handle(store,'flow_boost',dict(cmd,heads=options[:3]))['ok'])
        self.assertEqual([x['head'] for x in sent[0]['heads']],[0,1,2])

        # Telemetry order may change, but a summary must agree with its own row.
        tracked['rows'][3]['spoolId']='3'
        def verify_group(path,body=None):
            reply=api(path,body)
            if body:
                status=reply['speed']['boost']
                status.update(body['heads'][0])
                status['heads']=list(reversed(body['heads']))
                status.update(override)
            return reply
        store.api=verify_group
        override={}
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['ok'])
        reported=sent[-1]['heads']
        for override in (dict(temp=210),dict(limit=39),dict(surfaces=1),dict(turbo=False),
                         dict(heads=[reported[0]]*4),dict(heads=[None]*4),
                         dict(heads=reported[:3]),dict(heads=[*reported[:3],dict(reported[3],temp=210)])):
            count=len(sent)
            with self.assertRaisesRegex(ValueError,'not confirmed'):
                fb.handle(store,'flow_boost',cmd)
            self.assertEqual(len(sent),count+1)
        store.api=api

        # A temporary H2 replaces a missing profile only in this request, not in storage.
        now['items'].pop(1)
        before=json.dumps(db)
        sent.clear()
        draft=dict(head=1,id='1',mode='high_flow',temp=220,limit=30,once=True)
        inspection=fb.handle(store,'flow_state',dict(inspectHead=1))
        self.assertEqual(inspection['nozzle']['nozzle_volume_type'],'high_flow')
        preview=fb.handle(store,'flow_state',dict(job=job,temporary=[draft]))['options']
        self.assertEqual(preview[1],dict(draft,cap=12))
        self.assertEqual(preview[0],options[0])
        multi=dict(cmd,heads=preview[:2])
        for change in (dict(limit=56),dict(limit=12),dict(temp=301),dict(mode='standard'),
                       dict(id='0'),dict(once=False),dict(head=True),dict(cap=11)):
            with self.assertRaises(ValueError):
                fb.handle(store,'flow_boost',dict(multi,heads=[preview[0],dict(preview[1],**change)]))
        self.assertFalse(sent)
        self.assertTrue(fb.handle(store,'flow_boost',multi)['ok'])
        self.assertEqual([r['limit'] for r in sent[0]['heads']],[40,30])
        self.assertEqual(fb.handle(store,'flow_state',dict(job=job))['options'][1]['reason'],'need')
        self.assertEqual(json.dumps(db),before)

        # A parked head may be armed. The same head must be hot when active.
        speed=state['u1_filament_profiles']['split_speed']
        speed.update(job=job,printAvailable=True,beforeSecond=False)
        state['configfile']=dict(settings=dict(extruder1=dict(nozzle_diameter=.4)))
        state['extruder1'].update(target=140,temperature=140)
        single={k:v for k,v in cmd.items() if k!='heads'}
        single.update(draft)
        single['confirmedLimit']=single.pop('limit')
        sent.clear()
        for active in ('extruder1',None,'unknown'):
            state['toolhead']['extruder']=active
            with self.assertRaises(ValueError):
                fb.handle(store,'flow_boost',single)
        self.assertFalse(sent)
        state['toolhead']['extruder']='extruder'
        def verify(path, body=None):
            reply=api(path,body)
            if body:
                speed['boost']=dict(body['heads'][0],turbo=True)
            return reply
        store.api=verify
        self.assertTrue(fb.handle(store,'flow_boost',single)['ok'])
        self.assertEqual(sent[0]['heads'][0]['head'],1)
        self.assertEqual(json.dumps(db),before)

    def test_grant_rebound_revoked_and_expired(self):
        import pc_bot_chat as pc
        chat=pc.PrivateChat()
        self.addCleanup(chat.close)
        cfg=dict(chatId='42',revision='first',controlEnabled=True)
        bot=Mock()
        bot.sender.config.return_value=cfg
        grant=dict(key='sk-'+'a'*28,model='test',status=False,consent=True)
        with self.assertRaises(ValueError):
            chat.settings(bot,'advisor_bot_start',dict(grant,consent=False))
        self.assertIsNone(chat.session)
        for event in ('revision','timeout','stop'):
            chat.settings(bot,'advisor_bot_start',grant)
            saved=chat.session
            with patch.object(pc,'ask',return_value={'answer':'response'}) as ask:
                chat.worker(bot,cfg,saved,'hi','err')
                self.assertEqual(saved['history'],[dict(q='hi',a='response')])
                self.assertNotIn('control',ask.call_args[0][0])
            if event=='timeout':
                saved['expires']=0
            elif event=='revision':
                cfg['revision']='changed'
            else:
                chat.handle(bot,cfg,'off')
            self.assertEqual(chat.settings(bot,'advisor_bot_state',{})['seconds'],0)
            self.assertEqual(saved,{})

    def test_ask_context_is_never_an_action(self):
        import advisor
        previous=[dict(q='old',a='old reply')]
        body=dict(question='new',key='sk-'+'b'*29,model='test',status=False,consent=True,history=previous)
        client=Mock()
        client.return_value.request.return_value={'status':'completed','output':[
            {'type':'message','content':[{'type':'output_text','text':'hello'}]}]}
        for control in (False,True):
            with patch('contract.parse',return_value={'answer':'hello','action':'none'}):
                advisor.answer(dict(body,control=control),client,None)
            request=json.loads(client.return_value.request.call_args[0][1]['input'])
            self.assertEqual('previous_messages' in request,not control)
            self.assertNotIn(body['key'],str(request))
        for invalid in (dict(history=previous*7),dict(history=[dict(q='x',a=body['key'])]),
                        dict(question=body['key']),dict(consent=False)):
            with self.assertRaises(ValueError):
                advisor.validate(dict(body,**invalid))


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

    def test_saved_drying_blocks_calibration_even_without_plugin(self):
        from pc_interlocks import require_allowed
        folder = Path(self.temp.name)
        store = Obj(folder=folder, dryer=None, scheduler=Obj(active=False),
                    timed_pause=Obj(active=False), filament_unload=Obj(active=False))
        for name in ('drying', 'dryer'):
            path = folder/name/'state.json'
            path.parent.mkdir(exist_ok=True)
            for state in ('interrupted','cooling','starting','running','heating','paused'):
                path.write_text(json.dumps({'state':state}))
                for op in ('bed_calibration_prepare','bed_calibration_start','vibration_calibration_prepare','calibration_run_start'):
                    with self.assertRaises(ValueError):
                        require_allowed(store,op,{})
                require_allowed(store,'dryer_action',{'action':'cancel'})
            path.write_text('{"state":"cancelled"}')
            require_allowed(store,'bed_calibration_prepare',{})

    def test_diagnostics_version_without_package_registry(self):
        from pc_diagnostics import snapshot
        from pc_version import VERSION
        for registry in (None,pc_runtime.Packages(core,self.config)):
            store=Obj(folder=Path(self.temp.name),features=Obj(packages=registry,state=lambda:{}),
                      api=lambda _: {'status':{'webhooks':{'state':'ready'},'print_stats':{'state':'standby'}}})
            self.assertEqual(snapshot(store)['version'], VERSION)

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
