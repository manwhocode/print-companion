"""Offline test of packed slices and mock Moonraker requests. Never accesses a printer."""
import os, json, tempfile, hashlib, zipfile, sys, importlib, copy, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import io

root=Path(__file__).resolve().parents[2]/'outputs'
tmp=tempfile.TemporaryDirectory()
with zipfile.ZipFile(root/'b3-u1-078/dist/print-companion-0.1.35-pre.b3') as z:
    for name in z.namelist():
        if name.startswith('files/ready/') or name in ('files/backend/ready_models.py','files/backend/u1_data_store.py','files/backend/u1_maintenance.py'):
            z.extract(name,tmp.name)
sys.path.insert(0,str(Path(tmp.name)/'files/backend'))
import ready_models as rm
import u1_data_store as ds

class StorageMode(unittest.TestCase):
    def test_keep_both_k_values(self):
        measured=dict(date='2026-12-15',method='manual',pressureAdvance=0.021)
        color=dict(id='c',name='Blue',manufacturer='Test',material='PLA',hex='#123456',calibration=measured)
        spool=dict(color,id='s',colorId='c',coreId='core',coreName='Core',grams=100,tare=140,
                   calibration=dict(measured,pressureAdvance=0.028))
        raw={ds.KEYS['library']:dict(revision='l',entries=[color]),
             ds.KEYS['inventory']:dict(revision='i',spools=[spool],cores=[],heads=['s',None,None,None])}
        before=copy.deepcopy(raw)
        def commit(after,*args):
            raw.update(after)
        store=SimpleNamespace(calibration_jobs=SimpleNamespace(active=False),filament_unload=SimpleNamespace(active=False),raw=lambda:raw,
                              timed_pause=SimpleNamespace(active=False),scheduler=SimpleNamespace(active=False),
                              require_idle=lambda calibration:self.assertTrue(calibration),commit=commit)
        def switch(mode,rev):
            ds.DataStore.handle(store,'test',dict(operation='calibration_mode',payload=dict(individual=mode,revision=rev)))
        for mode in (True,False):
            rev=raw[ds.KEYS['inventory']]['revision']
            switch(mode,rev)
            self.assertEqual(raw[ds.KEYS['library']],before[ds.KEYS['library']])
            self.assertEqual(raw[ds.KEYS['inventory']]['spools'],before[ds.KEYS['inventory']]['spools'])
            self.assertIs(raw[ds.KEYS['inventory']]['individualCalibration'],mode)
            with self.assertRaises(ValueError):switch(not mode,rev)
        rev=raw[ds.KEYS['inventory']]['revision']
        with self.assertRaises(ValueError):switch('false',rev)
        store.calibration_jobs.active=True
        with self.assertRaises(ValueError):switch(True,rev)

class Store:
    def __init__(self):
        sample=dict(id='a',manufacturer='Test',material='PLA',hex='#CCCCCC')
        self.inventory=dict(spools=[sample,dict(sample,id='b')],revision='1')
        self.data={}
        self.calibration_jobs=SimpleNamespace(active=False)
    def get(self,ns,key,default=None):
        assert ns==rm.NS
        if key=='u1_spool_inventory_v1':return self.inventory
        return self.data.get(key,default)
    def put(self,ns,key,value):
        assert ns==rm.NS and key==rm.KEY
        self.data[key]=value
    def require_idle(self,calibration):assert calibration
    def api(self,path):
        return dict(status=dict(webhooks=dict(state='ready'),exception_manager=dict(exceptions=[]),
            print_task_config=dict(filament_exist=[True]*4,filament_type=['PLA']*4),
            configfile=dict(settings={'extruder':{'nozzle_diameter':0.4}})))

class Checks(unittest.TestCase):
    def test_high_flow(self):
        import re,math,base64,struct
        ranges=[(10,30),(20,40),(30,50),(40,60),(10,40),(20,50),(30,60)]
        hashes=set()
        for material,(ratio,temp,bed) in {'PLA':(.966,220,65),'PETG':(.955,245,70),'ABS':(.95,280,100),'ASA':(.94,280,100)}.items():
            for tool in range(4):
                for lo,hi in ranges:
                    payload=dict(kind='flowhf',material=material,tools=[tool],rangeTenths=[lo*10,hi*10,10])
                    with self.assertRaises(ValueError):rm.ready_hash(payload)
                    payload.update(highFlowConfirmed=True)
                    if hi>55:
                        with self.assertRaises(ValueError):rm.ready_hash(payload)
                        payload.update(aboveRatedConfirmed=True)
                    spec,entry,name=rm.ready_spec(payload)
                    self.assertTrue(name.startswith('PC-SpeedTestStructure-HF-'))
                    raw=rm.read_model(*spec)
                    hashes.add(rm.ready_hash(payload))
                    text=raw.decode()
                    self.assertIn('; nozzle_volume_type = high_flow\n',text)
                    self.assertIn('M109 S%d\n'%temp,text)
                    self.assertIn('M190 S%d\n'%bed,text)
                    self.assertEqual(set(re.findall(r'^T(\d+)$',text,re.M)),{str(tool)})
                    for n in (48,300):
                        m=re.search(r'; thumbnail begin %dx%d (\d+)\n(.*?)\n; thumbnail end'%(n,n),text,re.S)
                        b=m[2].replace('; ','').replace('\n','')
                        self.assertEqual(len(b),int(m[1]))
                        self.assertEqual(struct.unpack('>II',base64.b64decode(b,validate=True)[16:24]),(n,n))
                    original=(root/'u1-calibration-test/native'/f'SpeedTestStructure-HF-{material}-H{tool+1}-{hi-lo}/plate_1.gcode').read_text(encoding='utf8')
                    self.assertAlmostEqual(float(re.search(r'; max_z_height: (.+)',text)[1]),hi-lo,delta=.16)
                    def fixed(t):
                        return [l for l in t.splitlines() if l.strip() and not l.startswith((';','M73 ','G1 F'))]
                    self.assertEqual(fixed(text),fixed(original))
                    area=(.32*(.7-.32)+math.pi*.16**2)*ratio
                    rates=[]
                    for layer in text.split(';LAYER_CHANGE')[2:-1]:
                        z=float(re.search(r';Z:(.+)',layer)[1])
                        feeds=re.findall(r'^G1 F(\d+)$',layer,re.M)
                        self.assertEqual(len(feeds),1)
                        rates.append(int(feeds[0])/60*area)
                        self.assertAlmostEqual(rates[-1],min(hi,lo+z),delta=.101)
                    self.assertEqual(rates,sorted(rates))
                    self.assertAlmostEqual(rates[-1],hi,delta=.25)
        self.assertEqual(len(hashes),112)
        for bad in ([100,300,5],[200,600,10],[100,600,10],[400,610,10],[300,600,True]):
            with self.assertRaises(ValueError):rm.ready_hash(dict(payload,rangeTenths=bad))
        with self.assertRaises(ValueError):rm.ready_hash(dict(payload,kind='flowhf30to60'))
    def test_spirals(self):
        import math,re,base64,struct
        hashes=set()
        for material in ('PLA','PETG','ASA','ABS'):
            for tool in range(4):
                for lo,hi in ((50,200),(100,250),(150,350)):
                    for step in (5,10):
                        payload=dict(kind='flow',material=material,tools=[tool],rangeTenths=[lo,hi,step])
                        if hi>320:
                            with self.assertRaises(ValueError):rm.ready_hash(payload)
                            with self.assertRaises(ValueError):rm.ready_hash(dict(payload,aboveRatedConfirmed=1))
                            rm.ready_spec(payload,lookup=True)
                            payload.update(aboveRatedConfirmed=True)
                        spec,entry,name=rm.ready_spec(payload)
                        self.assertTrue(name.startswith('PC-SpeedTestStructure-'))
                        raw=rm.read_model(*spec)
                        hashes.add(rm.ready_hash(payload))
                        text=raw.decode()
                        for n in (48,300):
                            m=re.search(r'; thumbnail begin %dx%d (\d+)\n(.*?)\n; thumbnail end'%(n,n),text,re.S)
                            b=m[2].replace('; ','').replace('\n','')
                            self.assertEqual(len(b),int(m[1]))
                            png=base64.b64decode(b,validate=True)
                            self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n')
                            self.assertEqual(struct.unpack('>II',png[16:24]),(n,n))
                        height=(hi-lo)//step
                        original=(root/'u1-calibration-test/native'/f'SpeedTestStructure-{material}-H{tool+1}-{height}/plate_1.gcode').read_text(encoding='utf8')
                        def fixed(t):
                            return [l for l in t.splitlines() if l.strip() and not l.startswith((';','M73 ','G1 F'))]
                        self.assertEqual(fixed(text),fixed(original))
                        self.assertIn(';TYPE:Brim',text)
                        self.assertIn('; bottom_shell_layers = 0',text)
                        self.assertAlmostEqual(float(re.search(r'; max_z_height: (.+)',text)[1]),height,delta=.16)
                        area=.32*(.7-.32)+math.pi*.16**2
                        for layer in text.split(';LAYER_CHANGE')[2:-1]:
                            z=float(re.search(r';Z:(.+)',layer)[1])
                            q=min(hi,lo+step*z)/10
                            feeds=re.findall(r'^G1 F(\d+)$',layer,re.M)
                            self.assertEqual(len(feeds),1)
                            self.assertAlmostEqual(int(feeds[0])/60*area*(.98 if material=='PLA' else .95),q,delta=.101)
                        self.assertAlmostEqual(q,hi/10,delta=.16)
                        self.assertIn('; nozzle_volume_type = standard\n',text)
        self.assertEqual(len(hashes),96)
    @patch.object(rm.http.client,'HTTPConnection')
    def test_spiral_transfer(self,conn):
        payload=dict(kind='flow',material='PLA',tools=[0],rangeTenths=[100,250,10])
        store=Store()
        for v in (None,[],[50,150,5],[100,200,10],[150,250,10],[150,360,10],[10,20,True],[10,20,1.0],[0,20,1],[10,321,1],[10,100,1],
                  [10,20,0],[10,20,-1],[10,20,3],[20,10,1],[20,20,1],'x'):
            with self.assertRaises(ValueError):rm.send(store,dict(payload,rangeTenths=v))
        with self.assertRaises(ValueError):rm.send(store,dict(payload,kind='xyz'))
        conn.assert_not_called()
        with self.assertRaises(ValueError):rm.ready_hash(dict(payload,rangeTenths=[50,150,10]))
        name='PC-SpeedTestStructure-PLA-H1-10-25-1-bbbbbbbbbbbb.gcode'
        with patch.object(rm.uuid,'uuid4',return_value=SimpleNamespace(hex='b'*32)):
            res=io.BytesIO(json.dumps(dict(item=dict(path=name),print_started=False)).encode())
            res.status=201
            conn.return_value.getresponse.return_value=res
            self.assertEqual(rm.send(store,payload)['filename'],name)
        req=conn.return_value.request
        self.assertEqual(req.call_count,1)
        self.assertEqual(req.call_args.args,('POST','/server/files/upload'))
        start,data,end=list(req.call_args.kwargs['body'])
        self.assertNotIn(b'name="print"',start)
        self.assertEqual(hashlib.sha256(data).hexdigest(),rm.ready_hash(payload))
        with tempfile.TemporaryDirectory() as d:
            store.scheduler=SimpleNamespace(root=Path(d))
            path=Path(d)/name
            path.write_bytes(data)
            self.assertEqual(rm.find_ready(store,payload)['filename'],name)
            self.assertEqual(rm.find_ready(store,dict(payload,rangeTenths=[100,250,5]))['filename'],'')
            path.write_bytes(b'X'+data[1:])
            self.assertEqual(rm.find_ready(store,payload)['filename'],'')
    def test_find_verified_file(self):
        import os
        spec=dict(kind='flow',material='PLA',tools=[0],rangeTenths=[50,200,5])
        with tempfile.TemporaryDirectory() as d:
            store=SimpleNamespace(scheduler=SimpleNamespace(root=Path(d)))
            data=rm.read_model('flow5s5','PLA',[0])
            previous=Path(d)/'PC-SpeedTestStructure-PLA-H1-5-20-0.5-aaaaaaaaaaaa.gcode'
            latest=Path(d)/'PC-SpeedTestStructure-PLA-H1-5-20-0.5-bbbbbbbbbbbb.gcode'
            previous.write_bytes(data)
            os.utime(previous,(1,1))
            latest.write_bytes(data)
            self.assertEqual(rm.find_ready(store,spec)['filename'],latest.name)
            latest.write_bytes(b'X'+data[1:])
            self.assertEqual(rm.find_ready(store,spec)['filename'],previous.name)
            previous.unlink()
            self.assertEqual(rm.find_ready(store,spec)['filename'],'')
            self.assertEqual(rm.find_ready(store,dict(spec,tools=[1]))['filename'],'')
            with self.assertRaises(ValueError):rm.find_ready(store,dict(spec,kind='../flow'))
    def test_select(self):
        store=Store()
        payload=dict(id='a',revision='1',previous='',grid=[10,30,5,10,30,5],flow=15,speed=25)
        before=copy.deepcopy(store.inventory)
        first=rm.save_ironing(store,payload)
        self.assertEqual((first['items'][0]['flow'],first['items'][0]['speed']),(15,25))
        with self.assertRaises(ValueError):rm.save_ironing(store,payload)
        payload['previous']=first['revision']
        for bad in [dict(id='other'),dict(revision='wrong'),dict(speed=24),dict(flow=13),dict(flow=True),dict(grid=[0]*6)]:
            with self.assertRaises(ValueError):rm.save_ironing(store,dict(payload,**bad))
        nextrow=rm.save_ironing(store,dict(payload,id='b',flow=20))
        self.assertEqual([r['flow'] for r in nextrow['items']],[20,15])
        self.assertEqual(store.inventory,before)
        self.assertEqual(list(store.data),[rm.KEY])
    def test_demo_hotends(self):
        for kind in ('xyzhf','qualityhf'):
            spec=dict(kind=kind,material='PLA',tools=[0])
            with self.assertRaises(ValueError):rm.ready_hash(spec)
            with self.assertRaises(ValueError):rm.ready_hash(dict(spec,highFlowConfirmed=1))
            self.assertNotEqual(rm.ready_hash(dict(spec,highFlowConfirmed=True)),rm.ready_hash(dict(spec,kind=kind[:-2])))
    def test_slices(self):
        rm.PLUGIN_CACHE=Path(tmp.name)/'tower-cache'
        rm.PLUGIN_CACHE.mkdir(exist_ok=True)
        for k,info in rm.catalog_packs().items():
            data=(root/'u1-calibration-test/tower-distribution-v1'/(k+'.zip')).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(),info['sha256'])
            (rm.PLUGIN_CACHE/(k+'.zip')).write_bytes(data)
        total=0
        for key,entries in json.loads((rm.ROOT/'catalog.json').read_text()).items():
            for e in entries:
                raw=rm.read_model(*key.split('-'),list(map(int,e['tools'])))
                self.assertEqual(raw,((Path(os.environ['PC_READY_DIR']) if 'PC_READY_DIR' in os.environ and key.startswith(('temp','quadtemp','ironingh')) else root/'u1-calibration-test/ready')/(key.removeprefix('quad')+'-'+e['tools']+'.gcode')).read_bytes())
                total+=1
        self.assertEqual(total,668)
        store=SimpleNamespace(require_idle=lambda **kw:None,calibration_jobs=SimpleNamespace(active=False))
        pack='quadtemp-PLA'
        data=(rm.PLUGIN_CACHE/(pack+'.zip')).read_bytes()
        (rm.PLUGIN_CACHE/(pack+'.zip')).write_bytes(data[:-1])
        self.assertFalse(rm.packs(store,dict(pack=pack,action='status'))['installed'])
        self.assertFalse(rm.packs(store,dict(pack=pack,action='remove'))['installed'])
        self.assertEqual(rm.packs(store,dict(pack=pack,action='clear'))['total'],0)
    @patch.object(rm.http.client,'HTTPConnection')
    def test_upload(self,conn):
        store=Store()
        payload=dict(kind='xyz',material='PLA',tools=[0])
        for bad in [dict(material='ASA'),dict(kind='../xyz'),dict(tools=[0,0]),dict(tools=[-1]),dict(tools=[True])]:
            with self.assertRaises(ValueError):rm.send(store,dict(payload,**bad))
        store.calibration_jobs.active=True
        with self.assertRaises(ValueError):rm.send(store,payload)
        conn.assert_not_called()
        store.calibration_jobs.active=False
        with patch.object(rm.uuid,'uuid4',return_value=SimpleNamespace(hex='b'*32)):
            name='PC-xyz-PLA-H1-bbbbbbbbbbbb.gcode'
            res=io.BytesIO(json.dumps(dict(item=dict(path=name),print_started=False)).encode())
            res.status=201
            conn.return_value.getresponse.return_value=res
            self.assertEqual(rm.send(store,payload)['filename'],name)
        request=conn.return_value.request
        self.assertEqual(request.call_count,1)
        self.assertEqual(request.call_args.args,('POST','/server/files/upload'))
        body=b''.join(request.call_args.kwargs['body'])
        self.assertNotIn(b'name="print"',body)
        self.assertIn(b'name="root"\r\n\r\ngcodes',body)
        self.assertIn(rm.read_model('xyz','PLA',[0]),body)
        self.assertEqual(int(request.call_args.kwargs['headers']['Content-Length']),len(body))

if __name__=='__main__':unittest.main(verbosity=2)
