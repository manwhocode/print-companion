"""Exercise only simulated moves and mock Moonraker, using packaged code."""
import os,sys,zipfile,tempfile,unittest,runpy,types,math
from pathlib import Path
import ready_models
tmp=tempfile.TemporaryDirectory()
import flow_boost as fb
fixture=Path(__file__).with_name('test-u1-filament-profiles.py')
text=fixture.read_text('utf8').replace('                self.command = method',"                if name == 'PC_ADJUST_PRINT_SPEED': self.command = method")
scope={'__file__':str(fixture),'__name__':'fixture'}
exec(compile(text,str(fixture),'exec'),scope)
base=scope['SplitSpeedTests']
obj=types.SimpleNamespace

class Moves(base):
    def direct(self, **fields):
        from u1_filament_profiles import _apply_control
        import contextlib
        self.vsd.cmd_from_sd=False
        mutex=contextlib.nullcontext()
        mutex.test=lambda:False
        self.control.gcode.get_mutex=lambda:mutex
        return _apply_control(self.control,{'job':self.control.job,**fields})

    def test_direct_speed_and_guard(self):
        self.control.prepare(';LAYER_CHANGE')
        click=dict(mode='print',previous=100,delta=10)
        self.assertEqual(self.direct(**click)['print'],110)
        for change in [{},dict(previous=110,job='f'*24),dict(previous=110,delta=True),
                       dict(previous=110,script='unknown'),dict(previous=110,mode='bad')]:
            with self.assertRaises(ValueError):self.direct(**{**click,**change})
        self.assertEqual(self.control.factors['print'],110)
        self.assertEqual(self.direct(mode='travel',previous=100,delta=-10)['travel'],90)
        from u1_filament_profiles import _apply_control
        self.control.gcode.get_mutex=lambda:obj(test=lambda:True)
        with self.assertRaises(ValueError):_apply_control(self.control,dict(job=self.control.job,mode='normal'))

    def test_direct_heat(self):
        self.control.prepare(';LAYER_CHANGE')
        self.heater.max_temp=300
        self.control.heat_ranges={0:(190,240)}
        hs=obj(set_temperature=lambda h,t:setattr(h,'target_temp',t))
        self.control.heat_printer=obj(lookup_object=lambda name:hs)
        cmd={'mode':'heat','zone':'nozzle','head':0,'locked':0,'from':220,'action':'up'}
        self.assertEqual(self.direct(**cmd)['heat']['nozzle']['target'],221)
        with self.assertRaises(ValueError):self.direct(**cmd)
        self.assertEqual(self.heater.target_temp,221)

    def test_direct_arm_and_cancel(self):
        self.control.start(self.file)
        self.control.boost_type='high_flow'
        fields=dict(mode='arm',head=0,temp=220,limit=40)
        with self.assertRaises(ValueError):self.direct(**dict(fields,limit=100))
        self.assertTrue(self.direct(**fields)['boost']['pending'])
        self.assertIsNone(self.direct(mode='normal')['boost'])

    def setUp(self):
        super().setUp()
        self.heater=obj(target_temp=220,smoothed_temp=218.)
        self.nozzle=lambda t:dict(nozzle_diameter=.4,nozzle_volume_type='high_flow')
        self.control.toolhead.get_extruder=lambda:obj(get_name=lambda:'extruder',get_heater=lambda:self.heater,get_status=self.nozzle)
        self.control.boost_type='high_flow'
    def boost(self,rate=40,mode='boost',**kw):
        cfg=dict(JOB=self.control.job,MODE=mode,HEAD=0,LIMIT=rate,TEMP=220)
        cfg.update(kw)
        self.vsd.cmd_from_sd=False
        try:self.control.adjust(obj(get=cfg.get,get_int=cfg.get,get_float=cfg.get,error=ValueError))
        finally:self.vsd.cmd_from_sd=True
    def test_pause_keeps_plan_visible_without_allowing_new_boost(self):
        self.boost(rate=35, mode='arm')
        self.stats.state='paused'
        status=self.control.status()
        self.assertIsNone(status['boostJob'])
        self.assertFalse(status['printAvailable'])
        self.assertEqual(status['boost']['limit'],35)
        self.assertEqual(status['boostOffJob'],self.control.job)
        self.stats.state='printing'
        self.assertEqual(self.control.status()['boost']['limit'],35)
        self.stats.state='paused'
        with self.assertRaises(ValueError):
            self.direct(mode='normal',job='f'*24)
        self.assertIsNone(self.direct(mode='normal')['boost'])
        self.assertEqual(self.control.status()['boostOffJob'],self.control.job)
        self.assertIsNone(self.control.status()['boostJob'])
        with self.assertRaises(ValueError):
            self.direct(mode='arm',head=0,temp=220,limit=35)

    def test_vendor_change_before_handoff_and_after_pause(self):
        import contextlib
        c=self.control
        task=dict(scope['task'](),filament_vendor=['A']*4,filament_exist=[True]*4)
        c.task.get_status=lambda:task
        fields=dict(job=c.job,heads=[dict(head=0,mode='high_flow',limit=35,temp=220,material='PLA',hex='000000')])
        mutex=contextlib.nullcontext()
        mutex.test=lambda:False
        c.gcode.get_mutex=lambda:mutex
        c.arm_heads(fields,defer=True)
        task['filament_vendor'][0]='B'
        c.accept_queued_heads()
        self.assertIsNone(c.boost)
        self.assertEqual(c.boost_reason,'material')
        self.assertEqual(c.rejected_head,0)
        for group in (True,False):
            task['filament_vendor'][0]='A'
            if group:c.arm_heads(fields)
            else:self.boost(35,mode='arm')
            c.layers=2
            c.role='inner wall'
            def move():return c.move_speed([0,0,0,0],[10,0,0,.1],100)
            self.assertGreater(move(),100)
            c.checked_head=None
            task['filament_vendor'][0]='B'
            self.assertEqual(move(),100)
            self.assertIsNone(c.boost)
            self.assertEqual(c.boost_reason,'material')
            with self.assertRaises(ValueError):c.arm_heads(fields)
            with self.assertRaises(ValueError):self.boost(35,mode='arm')
            c.layers=0

    def test_nozzle_rechecked_at_handoff(self):
        import contextlib
        c=self.control
        c.task.get_status=lambda:dict(scope['task'](),filament_exist=[True]*4)
        nozzle=dict(nozzle_diameter=.4,nozzle_volume_type='high_flow')
        ext=c.toolhead.get_extruder()
        ext.get_status=lambda t:nozzle
        c.toolhead.get_extruder=lambda:ext
        mutex=contextlib.nullcontext()
        mutex.test=lambda:False
        c.gcode.get_mutex=lambda:mutex
        for field,value in [('nozzle_diameter',.6),('nozzle_volume_type','standard')]:
            c.arm_heads(dict(job=c.job,heads=[dict(head=0,mode='high_flow',limit=35,temp=220,material='PLA',hex='000000')]),defer=True)
            previous=nozzle[field]
            nozzle[field]=value
            c.accept_queued_heads()
            self.assertIsNone(c.boost)
            self.assertEqual((c.rejected_head,c.boost_reason),(0,'nozzle'))
            nozzle[field]=previous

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
                self.assertEqual(self.simulate([10,0,0,.1]),400 if hot and layer==2 else 100)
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
        s=self.simulate([10,0,0,.5],feed=180)
        self.assertAlmostEqual(s*.5*math.pi*.875**2/10,40)
        self.assertGreater(self.control.gain,0)
        self.assertEqual(self.simulate([10,0,0,.1]),400)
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
        self.assertAlmostEqual(self.control.boost['limit'],45)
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
                        raw=ready_models.read_model(kind+hf,material,[head])
                        path=Path(tmp.name)/f'PC-{kind}{hf}-{material}-H{head+1}-0123456789ab.gcode'
                        path.write_bytes(raw)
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
                            self.control.toolhead.get_extruder=lambda:obj(get_name=lambda:ext,get_heater=lambda:self.heater,get_status=self.nozzle)
                            self.boost(41.4,HEAD=head,TEMP=self.heater.target_temp)
                            self.assertAlmostEqual(self.control.boost['limit'],41.4)
    def test_orca_242_per_head(self):
        raw = """; generated by Snapmaker Orca 2.4.2
; enable_arc_fitting = 0
; enable_overhang_speed = 1,1
; filament_diameter = 1.75,1.75,1.75,1.75
; filament_max_volumetric_speed = 12,12,12,12
; nozzle_diameter = 0.4,0.4,0.4,0.4
; nozzle_volume_type = high_flow,standard,standard,standard
; spiral_mode = 0
"""
        self.control.task.get_status=lambda:dict(scope['task'](),extruder_map_table=[0,1,2,3]+[0]*28)
        f=Path(tmp.name)/'shapr3d_export.gcode'
        self.vsd.current_file=obj(name=str(f))
        def load(data):
            f.write_text(data)
            self.control.start(self.vsd.current_file)
            return self.control.status()
        two=raw.replace('1.75,1.75,1.75,1.75','1.75,1.75').replace('12,12,12,12','20,20')
        self.assertEqual(load(two)['boostTypes'],{'0':'high_flow','1':'standard'})
        puzzle=two.replace('high_flow,standard,','high_flow,high_flow,').replace('20,20','12,12')
        speed=load(puzzle)
        self.assertTrue(speed['boostJob'])
        self.assertEqual(speed['boostTypes'],{'0':'high_flow','1':'high_flow'})
        self.boost(41.4,mode='arm')
        self.assertTrue(self.control.boost['turbo'])
        self.assertNotIn('scale', self.control.boost)
        self.control.task.get_status=lambda:dict(extruder_map_table=[2,1]+[0]*30)
        self.assertEqual(load(puzzle)['boostTypes'],{'1':'high_flow'})
        self.control.task.get_status=lambda:dict(extruder_map_table=[2,3]+[0]*30)
        self.assertFalse(load(puzzle)['boostJob'])
        self.control.task.get_status=lambda:dict(extruder_map_table=[0,0]+[0]*30)
        self.assertFalse(load(two)['boostJob'])
        self.control.task.get_status=lambda:dict(extruder_map_table=[0,1,2,3]+[0]*28)
        pair=load(two.replace('high_flow,','standard,'))
        self.assertEqual(pair['caps'],{'0':20,'1':20})
        self.assertEqual(pair['boostTypes'],{'0':'standard','1':'standard'})
        self.assertTrue(pair['boostJob'])
        with self.assertRaises(ValueError):self.boost(40,mode='arm')
        self.control.task.get_status=lambda:dict(extruder_map_table=[3,1]+[0]*30)
        self.assertEqual(load(two.replace('standard','high_flow'))['boostTypes'],{'3':'high_flow','1':'high_flow'})
        self.control.task.get_status=lambda:dict(scope['task'](),extruder_map_table=[0,1,2,3]+[0]*28)
        speed=load(raw)
        self.assertEqual(speed['boostTypes'],{'0':'high_flow','1':'standard','2':'standard','3':'standard'})
        self.assertTrue(speed['boostJob'])
        self.boost(41.4,mode='arm')
        self.assertAlmostEqual(self.control.boost['limit'],41.4)
        self.assertTrue(self.control.boost['turbo'])
        self.assertNotIn('scale', self.control.boost)
        self.assertEqual(self.control.status()['caps']['0'],12)
        self.boost(41.4,mode='arm')
        for layer in (1,2):
            self.control.prepare(';LAYER_CHANGE')
            self.control.prepare(';TYPE:Inner wall')
            self.assertAlmostEqual(self.simulate([10,0,0,.1]),100 if layer==1 else 400)
        self.boost(mode='normal')
        self.assertEqual(self.simulate([10,0,0,.1]),100)
        self.boost(42)
        self.assertAlmostEqual(self.simulate([10,0,0,.1]),400)
        self.assertAlmostEqual(self.simulate([10,0,0,.1],feed=50),400)
        self.assertAlmostEqual(self.simulate([10,0,0,.1],feed=130),400)
        area=math.pi*.875**2
        e=12*10/(100*area)
        self.assertAlmostEqual(self.simulate([10,0,0,e])*e*area/10,42)
        self.assertAlmostEqual(self.simulate([10,0,0,.7])*.7*area/10,42)
        self.boost(mode='normal')
        self.boost(9)
        self.assertAlmostEqual(self.simulate([10,0,0,.1]),90/(area*.1))
        for bad in [raw.replace('= 1,1','= 1,0'),raw.replace('fitting = 0','fitting = 0,1')]:
            self.assertIsNone(load(bad)['boostJob'])
        self.control.task.get_status=lambda:dict(extruder_map_table=[1,0,2,3])
        self.assertEqual(load(raw)['boostTypes']['0'],'standard')
        with self.assertRaises(ValueError):
            self.boost(41.4,mode='arm')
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
        cmd=dict(head=0,job=job,enabled=True,turbo=True,confirmedLimit=41.4,id='s',revision=db[fb.KEY]['revision'],inventory='r',mode='high_flow')
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        db['u1_spool_usage_v1']['tracked']=r
        sent=[]
        live=dict(print_stats=dict(state='printing',filename=r['filename']),configfile=dict(settings=dict(extruder={'nozzle_diameter':.4})),
            u1_filament_profiles=dict(split_speed=dict(job=job,boostType='high_flow',printAvailable=True)),
            print_task_config=dict(filament_exist=[True],filament_color_rgba=['FFFFFFFF'],filament_type=['PLA']),extruder=dict(target=220,temperature=219))
        store.api=lambda path,data=None:sent.append(data['script']) if data else {'status':live}
        for field in [dict(confirmedLimit=12),dict(job='bad'),dict(head=True),dict(enabled=1),dict(revision='other')]:
            with self.assertRaises(ValueError):fb.handle(store,'flow_boost',dict(cmd,**field))
        self.assertFalse(sent)
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        speed=live['u1_filament_profiles']['split_speed']
        speed.update(caps={'0':12}, turboAvailable=True, directControls=True, groupAvailable=True)
        live['extruder'].update(nozzle_diameter=.4,nozzle_volume_type='high_flow')
        def api(path,data=None):
            if not data:return {'status':live}
            self.assertEqual(path,'/printer/control/print_companion')
            sent.append(data)
            speed['boost']=None if data['mode']=='normal' else dict(data['heads'][0],turbo=data['turbo'])
            return {'state':'success'}
        store.api=api
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',dict(cmd,temp=210))
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',dict(cmd,turbo=False))
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',{k:v for k,v in cmd.items() if k!='turbo'})
        r['rows'].append(dict(head=0,spoolId='different'))
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        r['rows'].pop()
        self.assertFalse(sent)
        fb.handle(store,'flow_boost',cmd)
        self.assertEqual(sent[-1]['heads'][0]['limit'],41.4)
        live['extruder']['nozzle_diameter']=.6
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        live['extruder']['nozzle_diameter']=.4
        fb.handle(store,'flow_boost',dict(job=job,enabled=False))
        speed.update(job=None,printAvailable=False,boostJob=job,beforeSecond=True)
        live['extruder'].update(target=140,temperature=112)
        fb.handle(store,'flow_boost',cmd)
        self.assertTrue(sent[-1]['turbo'])
        self.assertEqual(speed['boost']['limit'],41.4)
        n=len(sent)
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['ok'])
        row=dict(speed['boost'])
        speed['boost']['heads']=[row]
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['ok'])
        for rows in ([row,dict(row,head=1)], [dict(row,temp=210)], [dict(row,head=False)],
                     [dict(row,limit=41.4005)], [None], []):
            speed['boost']['heads']=rows
            with self.assertRaises(ValueError):fb.handle(store,'flow_boost',cmd)
        speed['boost'].pop('heads')
        self.assertEqual(len(sent),n)
        fb.handle(store,'flow_boost',dict(job=job,enabled=False))
        self.assertEqual(sent[-1]['mode'],'normal')
        once=dict(cmd,once=True,temp=220,confirmedLimit=40)
        before=repr(db[fb.KEY])
        live['extruder']['nozzle_diameter']=.6
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',once)
        live['extruder']['nozzle_diameter']=.4
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',dict(once,confirmedLimit=56))
        with self.assertRaises(ValueError):fb.handle(store,'flow_boost',dict(once,mode='standard'))
        self.assertTrue(fb.handle(store,'flow_boost',once)['ok'])
        self.assertEqual(sent[-1]['heads'][0]['limit'],40)
        self.assertEqual(repr(db[fb.KEY]),before)
        speed['boost']=None
        def slow(path,data=None):
            if data:raise TimeoutError()
            return {'status':live}
        store.api=slow
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['waiting'])
        speed['directControls']=True
        direct=[]
        def direct_api(path,data=None):
            if not data:return {'status':live}
            self.assertEqual(path,'/printer/control/print_companion')
            direct.append(data)
            if len(direct)==1:raise TimeoutError()
            speed['boost']=None if data['mode']=='normal' else dict(head=0,temp=220,limit=41.4,turbo=True)
            return {'state':'success'}
        store.api=direct_api
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['waiting'])
        self.assertEqual(len(direct),1)
        self.assertTrue(fb.handle(store,'flow_boost',cmd)['ok'])
        self.assertEqual(direct[-1],dict(mode='heads',heads=[dict(head=0,temp=220,limit=41.4,mode='high_flow',material='PLA',hex='FFFFFF')],job=job,turbo=True))
        self.assertTrue(fb.handle(store,'flow_boost',dict(cmd,enabled=False,turbo=False))['ok'])
        self.assertEqual(direct[-1],dict(mode='normal',job=job))

if __name__=='__main__':unittest.main(verbosity=2)
