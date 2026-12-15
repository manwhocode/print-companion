"""Exercise only simulated moves and mock Moonraker, using packaged code."""
import os,sys,zipfile,tempfile,unittest,runpy,types,math
from pathlib import Path
from build import CHECKOUT,WORK,VERSION
tmp=tempfile.TemporaryDirectory()
with zipfile.ZipFile(WORK/f'dist/print-companion-{VERSION}.b3') as z:
    for name in ('flow_boost','u1_filament_profiles'):
        z.extract('files/backend/'+name+'.py',tmp.name)
sys.path.insert(0,str(Path(tmp.name)/'files/backend'))
import flow_boost as fb
base=runpy.run_path(str(CHECKOUT/'backend/test-u1-filament-profiles.py'))['SplitSpeedTests']
obj=types.SimpleNamespace

class Moves(base):
    def setUp(self):
        super().setUp()
        self.heater=obj(target_temp=220,smoothed_temp=218.)
        self.control.toolhead.get_extruder=lambda:obj(get_name=lambda:'extruder',get_heater=lambda:self.heater)
        self.control.boost_type='high_flow'
    def boost(self,rate=16,mode='boost',**kw):
        cfg=dict(JOB=self.control.job,MODE=mode,HEAD=0,LIMIT=rate,TEMP=220)
        cfg.update(kw)
        self.vsd.cmd_from_sd=False
        try:self.control.adjust(obj(get=cfg.get,get_int=cfg.get,get_float=cfg.get,error=ValueError))
        finally:self.vsd.cmd_from_sd=True
    def test_arm_in_warmup(self):
        for hot in (False,True):
            self.control.start(self.file)
            self.control.boost_type='high_flow'
            self.heater.target_temp=self.heater.smoothed_temp=140
            self.assertFalse(self.control.status()['printAvailable'])
            self.assertTrue(self.control.status()['boostJob'])
            self.boost(mode='arm')
            self.boost(mode='arm')
            self.assertTrue(self.control.status()['boost']['pending'])
            self.boost(mode='normal')
            self.assertIsNone(self.control.boost)
            self.boost(mode='arm')
            if hot:self.heater.target_temp=self.heater.smoothed_temp=220
            for layer in (1,2):
                self.control.prepare(';LAYER_CHANGE')
                self.control.prepare(';TYPE:Inner wall')
                self.assertEqual(self.simulate([10,0,0,.1]),200 if hot and layer==2 else 100)
            if hot:self.assertFalse(self.control.status()['boost']['pending'])
            else:self.assertIsNone(self.control.boost)
            self.control.start(self.file)
            self.assertIsNone(self.control.boost)
    def test_heat(self):
        c=self.control
        self.vsd.cmd_from_sd=False
        self.heater.max_temp=300
        bed=obj(target_temp=65,max_temp=100)
        hs=obj(lookup_heater=lambda name:bed,set_temperature=lambda h,t:setattr(h,'target_temp',t))
        c.heat_printer=obj(lookup_object=lambda name:hs)
        c.heat_ranges={0:(190,240)}
        c.prepare(';LAYER_CHANGE')
        rejected=[]
        def adjust(zone,op,**kw):
            info=c.heat_status()[zone]
            p=dict(ZONE=zone,ACTION=op,JOB=c.job,HEAD=info['head'],FROM=info['target'],LOCKED=int(info['locked']))
            p.update(kw)
            c.change_heat(obj(get=p.get,get_int=p.get,respond_info=rejected.append))
        adjust('nozzle','up')
        adjust('bed','down')
        adjust('bed','lock')
        adjust('nozzle','lock')
        self.assertEqual(c.locked_line('M104 S230'),'M104 S221')
        self.assertEqual(c.locked_line('M140 S60'),'M140 S64')
        adjust('nozzle','down')
        self.assertEqual(c.locked_line('M109 S210'),'M109 S220')
        adjust('bed','up',JOB='stale')
        self.assertEqual(bed.target_temp,64)
        self.assertTrue(rejected)
        c.prepare('T1')
        self.assertNotIn('nozzle',c.locks)
        self.assertEqual(c.locked_line('M140 S0'),'M140 S0')
        self.assertEqual(c.locks,{})
        c.temperature_test=True
        self.assertFalse(c.heat_status())
        c.start(self.file)
        self.assertFalse(c.locks)
    def test_limit(self):
        self.boost()
        self.control.prepare(';TYPE:Inner wall')
        self.assertEqual(self.simulate([10,0,0,.4]),100)
        self.control.prepare(';LAYER_CHANGE')
        self.control.prepare(';TYPE:Inner wall')
        s=self.simulate([10,0,0,.4])
        self.assertAlmostEqual(s*.4*math.pi*.875**2/10,16)
        self.assertGreater(self.control.gain,0)
        self.assertEqual(self.simulate([10,0,0,.1]),200)
        self.assertEqual(self.simulate([10,0,0,0]),100)
        for tag in ('Outer wall','Top surface','Bridge','Overhang wall','Support'):
            self.control.prepare(';TYPE:'+tag)
            self.assertEqual(self.simulate([10,0,0,.1]),100)
        self.control.prepare(';TYPE:Inner wall')
        self.assertEqual(self.simulate([10,0,1,.1]),100)
        self.assertEqual(self.simulate([10,0,0,-.1]),100)
        self.heater.target_temp=230
        self.assertEqual(self.simulate([10,0,0,.1]),100)
        self.assertIsNone(self.control.boost)
    def test_caps_and_reset(self):
        for bad in (dict(rate=56),dict(rate=float('nan')),dict(JOB='expired'),dict(HEAD=3),dict(TEMP=240)):
            with self.assertRaises(ValueError):self.boost(**bad)
        self.boost(45)
        self.assertAlmostEqual(self.control.boost['limit'],20)
        self.boost(mode='normal')
        self.assertIsNone(self.control.boost)
        self.boost()
        self.control.start(self.file)
        self.assertIsNone(self.control.boost)
        self.assertEqual(self.control.gain,0)
    def test_real_demo_slices(self):
        for kind in ('xyz','quality'):
            for hf in ('','hf'):
                for material in ('PLA','PETG','ASA','ABS'):
                    for head in range(4):
                        raw=WORK.parent/'u1-calibration-test/ready'/f'{kind}{hf}-{material}-{head}.gcode'
                        path=Path(tmp.name)/f'PC-{kind}{hf}-{material}-H{head+1}-0123456789ab.gcode'
                        path.write_bytes(raw.read_bytes())
                        self.vsd.current_file=obj(name=str(path))
                        self.control.start(self.vsd.current_file)
                        self.assertEqual(self.control.boost_type,'high_flow' if hf else 'standard',path.name)
                        self.assertFalse(self.control.status()['printAvailable'])
                        self.control.prepare(';LAYER_CHANGE')
                        self.assertTrue(self.control.status()['printAvailable'])
                        self.assertIn(str(head),self.control.status()['caps'])
                        if hf:
                            self.heater.target_temp=self.heater.smoothed_temp=fb.TEMPS['high_flow'][material]
                            ext='extruder'+(str(head) if head else '')
                            self.control.toolhead.get_extruder=lambda:obj(get_name=lambda:ext,get_heater=lambda:self.heater)
                            self.boost(41.4,HEAD=head,TEMP=self.heater.target_temp)
                            self.assertAlmostEqual(self.control.boost['limit'],{'PLA':40,'PETG':30,'ABS':22,'ASA':22}[material])
    def test_profile(self):
        raw=Path(self.file.name).read_text()+'; nozzle_diameter = 0.4,0.4,0.4,0.4\n; nozzle_volume_type = high_flow\n; spiral_mode = 0\n'
        for name,expected in [('Model.gcode','high_flow'),('PC-SpeedTestStructure-HF-PLA-H1.gcode',''),('PC-temp-PLA-H1-123456abcdef.gcode',''),
          ('PC-ironing10-PLA-H1-123456abcdef.gcode',''),('PC-xyz-PLA-H1-123456abcdef.gcode',''),('PC-flow-PLA-H1-123456abcdef.gcode','')]:
            f=Path(tmp.name)/name
            f.write_text(raw)
            self.control.start(obj(name=str(f)))
            self.assertEqual(self.control.boost_type,expected)

class Storage(unittest.TestCase):
    def test_state(self):
        s=dict(id='s',hex='#FFFFFF',material='PLA',name='Test',colorId='c')
        r=dict(id='A',state='applied',status='cancelled',filename='PC-SpeedTestStructure-HF-PLA-H1-40-60-1-aaaaaaaaaaaa.gcode',
               rows=[dict(head=0,spoolId='s',colorId='c')])
        db=dict(u1_spool_inventory_v1=dict(spools=[s],heads=['s',None,None,None],revision='r'),u1_spool_usage_v1=dict(records=[r]))
        store=obj(get=lambda ns,k,v=None:db.get(k,v),put=lambda ns,k,v:db.update({k:v}))
        p=dict(id='s',test='A',height=6,margin=10,inventory='r',previous='')
        self.assertEqual(fb.handle(store,'flow_save',p)['limit'],41.4)
        for bad in (dict(height=-1),dict(height=21),dict(height=True),dict(margin=0),dict(test='old')):
            with self.assertRaises(ValueError):fb.calculate([r],s,dict(p,**bad))
        prev=db[fb.KEY]['revision']
        p=dict(id='s',mode='standard',temp=220,limit=25,inventory='r',previous=prev)
        with self.assertRaises(ValueError):fb.handle(store,'flow_save',dict(p,limit=33))
        fb.handle(store,'flow_save',p)
        self.assertEqual(len(fb.handle(store,'flow_state',{})['items']),2)
        with self.assertRaises(ValueError):fb.handle(store,'flow_save',p)
        job='a'*24
        cmd=dict(head=0,job=job,enabled=True,id='s',revision=db[fb.KEY]['revision'],inventory='r',mode='high_flow')
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        db['u1_spool_usage_v1']['tracked']=r
        sent=[]
        live=dict(print_stats=dict(state='printing',filename=r['filename']),configfile=dict(settings=dict(extruder={'nozzle_diameter':.4})),
            u1_filament_profiles=dict(split_speed=dict(job=job,boostType='high_flow',printAvailable=True)),
            print_task_config=dict(filament_exist=[True],filament_color_rgba=['FFFFFFFF'],filament_type=['PLA']),extruder=dict(target=220,temperature=219))
        store.api=lambda path,data=None:sent.append(data['script']) if data else {'status':live}
        for field in [dict(job='bad'),dict(head=True),dict(enabled=1),dict(revision='other')]:
            with self.assertRaises(ValueError):fb.handle(store,'flow_boost',dict(cmd,**field))
        self.assertFalse(sent)
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        def api(path,data=None):
            if not data:return {'status':live}
            line=data['script']
            import re
            parts=re.compile('([A-Z_]+|[A-Z*/])').split(line.upper())
            self.assertEqual(parts[1]+parts[2].strip(),'PC_ADJUST_PRINT_SPEED')
            sent.append(line)
            live['u1_filament_profiles']['split_speed']['boost']=None if 'MODE=normal' in line else dict(head=0,temp=220)
        store.api=api
        fb.handle(store,'flow_boost',cmd)
        self.assertIn('HEAD=0 LIMIT=41.400000 TEMP=220',sent[-1])
        fb.handle(store,'flow_boost',dict(cmd,enabled=False))
        live['u1_filament_profiles']['split_speed'].update(job=None,printAvailable=False,boostJob=job,beforeSecond=True)
        live['extruder'].update(target=140,temperature=112)
        fb.handle(store,'flow_boost',cmd)
        self.assertIn('MODE=arm',sent[-1])
        speed=live['u1_filament_profiles']['split_speed']
        speed.update(caps={'0':40})
        speed['boost']['limit']=40
        n=len(sent)
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['ok'])
        self.assertEqual(len(sent),n)
        fb.handle(store,'flow_boost',dict(cmd,enabled=False))
        self.assertIn('MODE=normal',sent[-1])
        def slow(path,data=None):
            if data:raise TimeoutError()
            return {'status':live}
        store.api=slow
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['waiting'])

if __name__=='__main__':unittest.main(verbosity=2)
