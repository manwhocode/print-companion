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

def head_options(store, job, heads, items):
    names=['extruder'+(str(h) if h else '') for h in range(4)]
    live=store.api('/printer/objects/query?print_stats=filename,state&print_task_config'
                   '&toolhead=extruder&u1_filament_profiles=split_speed&' +
                   '&'.join(n+'=nozzle_volume_type,nozzle_diameter,target,temperature' for n in names))['status']
    task=live['print_task_config']
    speed=live['u1_filament_profiles']['split_speed'] or {}
    tracked=store.get(NS,'u1_spool_usage_v1',{}).get('tracked') or {}
    if (not job or speed.get('boostJob')!=job or not speed.get('directControls')
            or not speed.get('groupAvailable') or speed.get('boost') or speed.get('print')!=100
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
        if nozzle.get('nozzle_volume_type')!=mode or nozzle.get('nozzle_diameter')!=.4:
            return dict(reason='nozzle')
        profile=next((s for s in items if s['id']==spool['id'] and s['mode']==mode),None)
        if not profile:
            return dict(reason='need')
        temp,limit=profile['temp'],profile['limit']
        if not valid(limit,1,RATED[mode]) or type(temp) is not int or not 150<=temp<=300:
            return dict(reason='badRange')
        if limit<=cap:
            return dict(reason='low')
        if (tracked.get('changed') or live['print_stats']['filename']!=tracked.get('filename')
                or {r.get('spoolId') for r in tracked.get('rows',[]) if r.get('head')==h}!={spool['id']}
                or not task['filament_exist'][h] or task['filament_type'][h]!=spool['material']
                or task['filament_color_rgba'][h][:6].upper()!=spool['hex'].lstrip('#').upper()):
            return dict(reason='material')
        if (not speed.get('beforeSecond') and live['toolhead']['extruder']==names[h]
                and (nozzle['target']!=temp or abs(nozzle['temperature']-temp)>5)):
            return dict(reason='temperature')
        return dict(id=spool['id'],limit=limit,temp=temp,mode=mode,cap=cap)
    return [dict(head=h,**check(h)) for h in range(4)]


def enable_heads(store, payload, heads, items):
    job, selected=payload['job'],payload['heads']
    if type(selected) is not list or not 1<=len(selected)<=4:
        raise ValueError('Select a head')
    options=head_options(store,job,heads,items)
    allowed={v['head']:v for v in options if 'reason' not in v}
    rows=[]
    for row in selected:
        if type(row) is not dict or type(row.get('head')) is not int or allowed.pop(row['head'],None)!=row:
            raise ValueError('Refresh and confirm the current spool limits')
        s=heads[row['head']]
        rows.append(dict(head=row['head'],limit=row['limit'],temp=row['temp'],mode=row['mode'],
                         material=s['material'],hex=s['hex'].lstrip('#').upper()))
    try:
        fields=dict(mode='heads',job=job,heads=rows)
        if payload.get('turbo'):
            fields['turbo']=True
        if payload.get('surfaces'):
            fields['surfaces']=payload['surfaces']
        reply=store.api('/printer/control/print_companion',fields)
    except TimeoutError:
        return {'ok':False,'waiting':True}
    speed=reply.get('speed') or {}
    applied=(speed.get('boost') or {}).get('heads') or []
    signature=lambda x:(x['head'],x['limit'],x['temp'])
    if (reply.get('state')!='success' or speed.get('boostJob')!=job
            or (speed.get('boost') or {}).get('turbo',False) is not payload.get('turbo',False)
            or (speed.get('boost') or {}).get('surfaces',0)!=payload.get('surfaces',0)
            or list(map(signature,applied))!=list(map(signature,rows))):
        raise ValueError('Boost was not confirmed by Klipper')
    return {'ok':True}


def handle(store,operation,payload):
    inv=store.get(NS,'u1_spool_inventory_v1')
    now=store.get(NS,KEY,{'revision':'','items':[]})
    spools={s['id']:identity(s) for s in inv['spools']}
    heads=[spools.get(i) for i in inv['heads']]
    items=[v for v in now['items'] if spools.get(v['id'])==identity(v)]
    if operation=='flow_state':
        result=dict(heads=heads,items=items,revision=now['revision'],inventory=inv['revision'])
        if payload.get('job'):
            result['options']=head_options(store,payload['job'],heads,items)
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
    turbo=payload.get('turbo',False)
    if type(turbo) is not bool or (turbo and payload.get('enabled') is not True):
        raise ValueError('Invalid turbo selection')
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
        if tracked.get('changed') or not any(r['head']==head and r.get('spoolId')==payload['id'] for r in tracked.get('rows',[])):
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
        if payload.get('confirmedLimit')!=rate:
            raise ValueError('Refresh and confirm the spool limit')
        name='extruder'+(str(head) if head else '')
        live=store.api('/printer/objects/query?print_stats&configfile=settings&print_task_config&u1_filament_profiles=split_speed&'+name+'=target,temperature,nozzle_volume_type,nozzle_diameter')['status']
        speed=live['u1_filament_profiles']['split_speed']
        if not speed or speed.get('motionAvailable') is False:
            raise ValueError('Motion control unavailable')
        task=live['print_task_config']
        if payload.get('once') is True and (live[name].get('nozzle_volume_type')!=mode or live[name].get('nozzle_diameter')!=.4):
            raise ValueError('Verify the physical nozzle for this print')
        arming=bool(speed.get('beforeSecond') and speed.get('boostJob')==job)
        previous=speed.get('boost')
        file_mode=(speed.get('boostTypes') or {}).get(str(head),speed.get('boostType'))
        if (previous and (speed.get('boostJob') or speed.get('job'))==job
                and file_mode==mode and previous.get('head')==head and previous.get('surfaces',0)==surfaces
                and previous.get('turbo',False) is turbo
                and previous.get('temp')==temp and live['print_stats']['state']=='printing'
                and live['print_stats']['filename']==tracked.get('filename')
                and math.isclose(previous['limit'], rate, abs_tol=.001)):
            return {'ok':True}
        if ((not arming and (speed.get('job')!=job or not speed.get('printAvailable'))) or
            file_mode!=mode or speed.get('boost') or
            live['print_stats']['state']!='printing' or live['print_stats']['filename']!=tracked.get('filename') or
            not task['filament_exist'][head] or task['filament_type'][head]!=profile['material'] or
            task['filament_color_rgba'][head][:6].upper()!=profile['hex'].lstrip('#').upper() or
            live['configfile']['settings'][name]['nozzle_diameter']!=.4 or
            (not arming and (live[name]['target']!=temp or abs(live[name]['temperature']-temp)>5))):
            raise ValueError('Check active print, spool, nozzle and temperature')
        if speed.get('directControls') and speed.get('groupAvailable') and speed.get('surfaceBoost') and rate>float(speed.get('caps',{}).get(str(head),rate)):
            # Use the same validated SD handoff for one head as for a group.
            if live[name].get('nozzle_volume_type')!=mode or live[name].get('nozzle_diameter')!=.4:
                raise ValueError('Verify the physical nozzle for this print')
            selected=dict(head=head,limit=rate,temp=temp,mode=mode,material=profile['material'],hex=profile['hex'].lstrip('#').upper())
            fields=dict(mode='heads',job=job,heads=[selected])
        else:
            fields=dict(mode='arm' if arming else 'boost',job=job,head=head,limit=rate,temp=temp)
        if turbo:
            if fields['mode']!='heads' or not speed.get('turboAvailable'):
                raise ValueError('Turbo needs a validated head and a higher spool limit')
            fields['turbo']=True
        if surfaces:
            if not speed.get('surfaceBoost') or not speed.get('directControls'):
                raise ValueError('Surface boost unavailable')
            fields['surfaces']=surfaces
        script='PC_ADJUST_PRINT_SPEED MODE=%s JOB=%s HEAD=%d LIMIT=%.6f TEMP=%d' % ('arm' if arming else 'boost',job,head,rate,temp)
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
        if (not applied or applied.get('head')!=head or applied.get('temp')!=temp or applied.get('surfaces',0)!=surfaces or
                applied.get('turbo',False) is not turbo or
                not math.isclose(applied.get('limit',0),rate,abs_tol=.001) or
                (verified.get('boostJob') or verified.get('job'))!=job):
            raise ValueError('Boost was not confirmed by Klipper')
    elif applied:
        raise ValueError('Boost is still active')
    return {'ok':True}
