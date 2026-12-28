"""Per-spool volumetric results. Saving a limit never starts or changes a print."""
import math
import re
import time
import uuid

NS='b3_print_companion'
KEY='u1_flow_limits_v1'
RATED={'standard':32,'high_flow':55}
TEST=re.compile(r'(?:.*/)?PC-SpeedTestStructure(-HF)?-(PLA|PETG|ASA|ABS)-H([1-4])-(\d{1,2})-(\d{1,2})-(0\.5|1)-[a-f0-9]{12}\.gcode')
TEMPS={'standard':dict(PLA=220,PETG=255,ABS=270,ASA=260),
       'high_flow':dict(PLA=220,PETG=245,ABS=280,ASA=280)}

def identity(s):
    return {k:s.get(k,'') for k in ('id','name','manufacturer','material','hex','colorId')}

def valid(value,low,high):
    return type(value) in (float,int) and math.isfinite(value) and low<=value<=high

def matches_spool(tracked, head, spool_id):
    assigned = {r.get('spoolId') for r in tracked.get('rows', []) if r.get('head') == head}
    return bool(spool_id) and not tracked.get('changed') and assigned == {spool_id}

def calculate(records, spool, payload):
    job=next((r for r in records if r['id']==payload['test']),None)
    if not job or job['state']!='applied' or len(job['rows'])!=1 or job['status'] not in ('completed','cancelled'):
        raise ValueError('Check the test record')
    row=job['rows'][0]
    m=TEST.fullmatch(job['filename'])
    if not m or row.get('spoolId')!=spool['id'] or row.get('head')!=int(m[3])-1 or m[2]!=spool['material'] or row.get('colorId')!=spool.get('colorId'):
        raise ValueError('Spool does not match test')
    mode='high_flow' if m[1] else 'standard'
    height,margin=payload['height'],payload['margin']
    start,end,step=int(m[4]),int(m[5]),float(m[6])
    if not valid(height,.1,(end-start)/step) or type(margin) is not int or margin not in (10,15,20):
        raise ValueError('Invalid defect height or margin')
    limit=math.floor((start+height*step)*(100-margin)/10+1e-8)/10
    return dict(mode=mode,temp=TEMPS[mode][m[2]],limit=limit,test=job['id'],height=height,margin=margin)

def temperature_ready(live, name, temp):
    # Parked heads are checked by group_profile when selected, before acceleration.
    active=(live.get('toolhead') or {}).get('extruder')
    if active in ('extruder','extruder1','extruder2','extruder3') and active!=name:
        return True
    nozzle=live[name]
    return nozzle.get('target')==temp and abs(nozzle['temperature']-temp)<=5


def head_options(store, job, heads, items, temporary=None, *, activating=False):
    # Request-scoped only. Never merge these values into the spool database.
    overrides={}
    if temporary is not None:
        if type(temporary) is not list or len(temporary)>4:
            raise ValueError('Invalid temporary limits')
        for row in temporary:
            h=row.get('head') if type(row) is dict else None
            if (type(h) is not int or h not in range(4) or h in overrides or not heads[h]
                    or row.get('id')!=heads[h]['id'] or row.get('once') is not True):
                raise ValueError('Refresh and confirm the temporary limits')
            overrides[h]=row
    names=['extruder'+(str(h) if h else '') for h in range(4)]
    config='&configfile=settings' if activating else ''
    live=store.api('/printer/objects/query?print_stats=filename,state&print_task_config'+config+
                   '&toolhead=extruder&u1_filament_profiles=split_speed&' +
                   '&'.join(n+'=nozzle_volume_type,nozzle_diameter,target,temperature' for n in names))['status']
    task=live['print_task_config']
    speed=live['u1_filament_profiles']['split_speed'] or {}
    tracked=store.get(NS,'u1_spool_usage_v1',{}).get('tracked') or {}
    if (not job or speed.get('boostJob')!=job or not speed.get('directControls')
            or not speed.get('groupAvailable') or not speed.get('turboAvailable') or speed.get('boost') or speed.get('print')!=100
            or live['print_stats']['state']!='printing'):
        return []
    def check(h):
        spool=heads[h]
        cap=(speed.get('caps') or {}).get(str(h))
        mode=(speed.get('boostTypes') or {}).get(str(h),speed.get('boostType'))
        if not cap or mode not in RATED:
            return dict(reason='file')
        if not spool:
            return dict(reason='assign')
        nozzle=live.get(names[h]) or {}
        if (nozzle.get('nozzle_volume_type')!=mode or nozzle.get('nozzle_diameter')!=.4
                or activating and live.get('configfile',{}).get('settings',{}).get(names[h],{}).get('nozzle_diameter')!=.4):
            return dict(reason='nozzle')
        profile=overrides.get(h)
        if profile is not None and profile.get('mode')!=mode:
            return dict(reason='nozzle')
        if profile is None:
            profile=next((s for s in items if s['id']==spool['id'] and s['mode']==mode),None)
        if not profile:
            return dict(reason='need')
        temp,limit=profile.get('temp'),profile.get('limit')
        if not valid(limit,1,RATED[mode]) or type(temp) is not int or not 150<=temp<=300:
            return dict(reason='badRange')
        if limit<=cap:
            return dict(reason='low')
        if (not matches_spool(tracked,h,spool['id']) or live['print_stats']['filename']!=tracked.get('filename')
                or not task['filament_exist'][h] or task['filament_type'][h]!=spool['material']
                or task['filament_color_rgba'][h][:6].upper()!=spool['hex'].lstrip('#').upper()):
            return dict(reason='material')
        if not speed.get('beforeSecond') and not temperature_ready(live,names[h],temp):
            return dict(reason='temperature')
        option=dict(id=spool['id'],limit=limit,temp=temp,mode=mode,cap=cap)
        if h in overrides:
            option['once']=True
        return option
    return [dict(head=h,**check(h)) for h in range(4)]


def enable_heads(store, payload, heads, items):
    job, selected=payload['job'],payload['heads']
    if type(selected) is not list or not 1<=len(selected)<=4:
        raise ValueError('Select a head')
    temporary=[r for r in selected if type(r) is dict and r.get('once') is True]
    options=head_options(store,job,heads,items,temporary,activating=True)
    allowed={v['head']:v for v in options if 'reason' not in v}
    rows=[]
    for row in selected:
        if type(row) is not dict or type(row.get('head')) is not int or allowed.pop(row['head'],None)!=row:
            raise ValueError('Refresh and confirm the current spool limits')
        s=heads[row['head']]
        rows.append(dict(head=row['head'],limit=row['limit'],temp=row['temp'],mode=row['mode'],
                         material=s['material'],hex=s['hex'].lstrip('#').upper()))
    try:
        fields=dict(mode='heads',job=job,heads=rows,turbo=True)
        if payload.get('surfaces'):
            fields['surfaces']=payload['surfaces']
        reply=store.api('/printer/control/print_companion',fields)
    except TimeoutError:
        return {'ok':False,'waiting':True}
    speed=reply.get('speed') or {}
    if (reply.get('state')!='success' or speed.get('boostJob')!=job
            or not matches_plan(speed.get('boost'),rows,payload.get('surfaces',0))):
        raise ValueError('Boost was not confirmed by Klipper')
    return {'ok':True}


def matches_plan(boost,expected,surfaces,*,allow_flat=False):
    if (not isinstance(boost,dict) or boost.get('turbo') is not True
            or type(boost.get('surfaces',0)) is not int or boost.get('surfaces',0)!=surfaces):
        return False
    expected_by_head={r['head']:(r['limit'],r['temp']) for r in expected}
    def matches(row):
        return (isinstance(row,dict) and type(row.get('head')) is int
                and type(row.get('limit')) in (int,float) and type(row.get('temp')) is int
                and expected_by_head.get(row['head'])==(row['limit'],row['temp']))
    # Older firmware reports only the focused head.
    if 'heads' not in boost:
        return allow_flat and len(expected)==1 and matches(boost)
    if any(key in boost for key in ('head','limit','temp')) and not matches(boost):
        return False
    rows=boost['heads']
    return (isinstance(rows,list) and len(rows)==len(expected) and all(map(matches,rows))
            and len({row['head'] for row in rows})==len(expected))


def matches_single(boost,head,rate,temp,surfaces):
    return matches_plan(boost,[dict(head=head,limit=rate,temp=temp)],surfaces,allow_flat=True)


def handle(store,operation,payload):
    inv=store.get(NS,'u1_spool_inventory_v1')
    now=store.get(NS,KEY,{'revision':'','items':[]})
    spools={s['id']:identity(s) for s in inv['spools']}
    heads=[spools.get(i) for i in inv['heads']]
    items=[v for v in now['items'] if spools.get(v['id'])==identity(v)]
    if operation=='flow_state':
        result=dict(heads=heads,items=items,revision=now['revision'],inventory=inv['revision'])
        if 'inspectHead' in payload:
            h=payload['inspectHead']
            if type(h) is not int or h not in range(4):
                raise ValueError('Invalid head')
            name='extruder'+(str(h) if h else '')
            live=store.api('/printer/objects/query?'+name+'=nozzle_volume_type,nozzle_diameter,target')['status']
            result['nozzle']=live.get(name) or {}
        if payload.get('job'):
            result['options']=head_options(store,payload['job'],heads,items,payload.get('temporary'))
        return result
    if operation=='flow_save':
        if payload['previous']!=now['revision'] or payload['inventory']!=inv['revision']:
            raise ValueError('Refresh and select the spool again')
        spool=spools[payload['id']]
        if payload.get('test'):
            result=calculate(store.get(NS,'u1_spool_usage_v1')['records'],spool,payload)
        else:
            result={k:payload[k] for k in ('mode','temp','limit')}
        mode=result['mode']
        if mode not in RATED or type(result['temp']) is not int or not 150<=result['temp']<=300 or not valid(result['limit'],1,RATED[mode]):
            raise ValueError('Invalid temperature or flow limit')
        saved=dict(spool,**result,time=int(time.time()))
        rest=[v for v in now['items'] if (v['id'],v['mode'])!=(spool['id'],mode)]
        store.put(NS,KEY,dict(revision=uuid.uuid4().hex,items=[saved]+rest))
        return saved
    if operation!='flow_boost' or not re.fullmatch('[a-f0-9]{24}',payload['job']):
        raise ValueError('Invalid job')
    job=payload['job']
    # A cached pre-Turbo dialog must not authorize a faster strategy.
    if payload.get('turbo', False) is not payload.get('enabled'):
        raise ValueError('Refresh Companion and confirm Turbo')
    surfaces=payload.get('surfaces',0)
    if type(surfaces) is not int or surfaces not in range(4) or (surfaces and payload.get('enabled') is not True):
        raise ValueError('Invalid boost surfaces')
    if 'heads' in payload and payload.get('enabled') is True:
        if payload.get('inventory')!=inv['revision'] or payload.get('revision')!=now['revision']:
            raise ValueError('Spool settings changed')
        return enable_heads(store,payload,heads,items)
    if payload.get('enabled') is False:
        script='PC_ADJUST_PRINT_SPEED MODE=normal JOB='+job
        speed=store.api('/printer/objects/query?u1_filament_profiles=split_speed')['status']['u1_filament_profiles']['split_speed']
        fields=dict(mode='normal',job=job)
    else:
        head=payload['head']
        if payload.get('enabled') is not True or type(head) is not int or head not in range(4) or not heads[head]:
            raise ValueError('Select an assigned head')
        if payload['revision']!=now['revision'] or heads[head]['id']!=payload['id'] or inv['revision']!=payload['inventory']:
            raise ValueError('Refresh and confirm the current spool')
        usage=store.get(NS,'u1_spool_usage_v1')
        tracked=usage.get('tracked') or {}
        if not matches_spool(tracked,head,payload['id']):
            raise ValueError('No matching spool for this print')
        if payload.get('once') is True:
            # One job only. Keep the saved spool profile and test history untouched.
            profile=dict(heads[head],mode=payload['mode'],temp=payload['temp'],limit=payload['confirmedLimit'])
        else:
            profile=next(v for v in items if v['id']==payload['id'] and v['mode']==payload['mode'])
        mode=profile['mode']
        rate,temp=profile['limit'],profile['temp']
        if mode not in RATED or not valid(rate,1,RATED[mode]) or type(temp) is not int or not 150<=temp<=300:
            raise ValueError('Invalid saved limit')
        # A cached pre-override dialog must not authorize more than its displayed cap.
        if payload.get('confirmedLimit')!=rate or payload.get('temp',temp)!=temp:
            raise ValueError('Refresh and confirm the spool limit')
        name='extruder'+(str(head) if head else '')
        live=store.api('/printer/objects/query?print_stats&toolhead=extruder&configfile=settings&print_task_config&u1_filament_profiles=split_speed&'+name+'=target,temperature,nozzle_volume_type,nozzle_diameter')['status']
        speed=live['u1_filament_profiles']['split_speed']
        if not speed or speed.get('motionAvailable') is False:
            raise ValueError('Motion control unavailable')
        task=live['print_task_config']
        if (live[name].get('nozzle_volume_type')!=mode or live[name].get('nozzle_diameter')!=.4
                or live.get('configfile',{}).get('settings',{}).get(name,{}).get('nozzle_diameter')!=.4):
            raise ValueError('Verify the physical nozzle for this print')
        arming=bool(speed.get('beforeSecond') and speed.get('boostJob')==job)
        previous=speed.get('boost')
        file_mode=(speed.get('boostTypes') or {}).get(str(head),speed.get('boostType'))
        if (previous and (speed.get('boostJob') or speed.get('job'))==job
                and file_mode==mode and matches_single(previous,head,rate,temp,surfaces)
                and live['print_stats']['state']=='printing'
                and live['print_stats']['filename']==tracked.get('filename')):
            return {'ok':True}
        if ((not arming and (speed.get('job')!=job or not speed.get('printAvailable'))) or
            file_mode!=mode or speed.get('boost') or
            live['print_stats']['state']!='printing' or live['print_stats']['filename']!=tracked.get('filename') or
            not task['filament_exist'][head] or task['filament_type'][head]!=profile['material'] or
            task['filament_color_rgba'][head][:6].upper()!=profile['hex'].lstrip('#').upper() or
            (not arming and not temperature_ready(live,name,temp))):
            raise ValueError('Check active print, spool, nozzle and temperature')
        # Always use the validated SD handoff, even for one head.
        if (not speed.get('directControls') or not speed.get('groupAvailable') or not speed.get('turboAvailable')
                or not 0 < float(speed.get('caps',{}).get(str(head),0)) < rate):
            raise ValueError('Turbo needs a validated head and a higher spool limit')
        selected=dict(head=head,limit=rate,temp=temp,mode=mode,material=profile['material'],hex=profile['hex'].lstrip('#').upper())
        fields=dict(mode='heads',job=job,heads=[selected],turbo=True)
        if surfaces:
            if not speed.get('surfaceBoost'):
                raise ValueError('Surface boost unavailable')
            fields['surfaces']=surfaces
    try:
        if speed.get('directControls') is True:
            response=store.api('/printer/control/print_companion',fields)
            if response.get('state')!='success':
                raise ValueError('Printer busy or boost no longer available')
        else:
            store.api('/printer/gcode/script',{'script':script})
    except TimeoutError:
        # A long startup macro can retain Klipper's command lock after the HTTP timeout.
        # Let the UI observe the original request. Never resend it automatically.
        return {'ok':False,'waiting':True}
    # Moonraker can return HTTP 200 for a command Klipper did not recognise.
    verified=store.api('/printer/objects/query?u1_filament_profiles=split_speed')['status']['u1_filament_profiles']['split_speed']
    applied=verified.get('boost')
    if payload['enabled']:
        if (not matches_single(applied,head,rate,temp,surfaces) or
                (verified.get('boostJob') or verified.get('job'))!=job):
            raise ValueError('Boost was not confirmed by Klipper')
    elif applied:
        raise ValueError('Boost is still active')
    return {'ok':True}
