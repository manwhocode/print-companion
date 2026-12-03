"""Version information and user-defined model groups. No printer commands."""
import json,time,uuid,urllib.request,threading
import re
from pathlib import Path
from u1_recovery import atomic

REPO='https://github.com/manwhocode/print-companion'
_cache={}
_published_at=0
_refreshing=False
_cache_lock=threading.Lock()


def parse_version(value):
    match = re.fullmatch(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?', value)
    if not match: raise ValueError('Invalid semantic version')
    pre = match[4].split('.') if match[4] else []
    if any(part.isdigit() and len(part)>1 and part.startswith('0') for part in pre):
        raise ValueError('Invalid numeric prerelease identifier')
    return tuple(int(match[i]) for i in (1,2,3)), pre


def is_newer(candidate, installed):
    core, pre = parse_version(candidate)
    old_core, old_pre = parse_version(installed)
    if core != old_core: return core > old_core
    if not pre or not old_pre: return bool(old_pre) and not pre
    for left, right in zip(pre, old_pre):
        if left == right: continue
        if left.isdigit() and right.isdigit(): return int(left) > int(right)
        if left.isdigit() != right.isdigit(): return not left.isdigit()
        return left > right
    return len(pre) > len(old_pre)

def refresh_version():
    global _refreshing
    try:
        req=urllib.request.Request('https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh',headers={'User-Agent':'U1-Companion'})
        with urllib.request.urlopen(req,timeout=3) as response:raw=response.read(65536).decode()
        import re
        latest=re.search(r'^VERSION=(v[0-9A-Za-z.-]+)$',raw,re.M)[1]
        with _cache_lock:_cache.update(latest=latest,checkedAt=time.time(),error=False)
    except Exception:
        # Preserve the last successful version; a network failure is not "up to date".
        with _cache_lock:_cache.update(checkedAt=time.time(),error=True)
    finally:
        with _cache_lock:_refreshing=False

def poll(store):
    global _published_at
    if _published_at and time.monotonic()-_published_at<15:return
    state=info()
    store.put('fluidd','u1_companion_update_v1',{**state,'updatedAt':time.time()})
    _published_at=time.monotonic()

def info(force=False):
    global _refreshing
    installed=json.loads(Path('/home/lava/fluidd/u1-filaments-ui/addon-status.json').read_text())['version']
    with _cache_lock:
        interval=60 if _cache.get('error') else 86400
        if not _refreshing and (force or time.time()-_cache.get('checkedAt',0)>interval):
            _refreshing=True
            threading.Thread(target=refresh_version,daemon=True,name='companion-update-check').start()
        cached=dict(_cache)
        checking=_refreshing
    latest=cached.get('latest',installed)
    failed = cached.get('error',False)
    try: available = is_newer(latest, installed)
    except (ValueError,TypeError): available = False; failed = True
    return dict(installed=installed,latest=latest,updateAvailable=available,checkFailed=failed,checking=checking,repository=REPO)

def models(store,operation,payload):
    path=store.folder/'favorite-models.json'
    data=json.loads(path.read_text()) if path.exists() else {'models':[]}
    if operation=='models_save':
        files=payload.get('files');name=payload.get('name');ident=payload.get('id') or str(uuid.uuid4())
        if not isinstance(name,str) or not 1<=len(name.strip())<=120:raise ValueError('Invalid model name')
        if not isinstance(files,list) or not 1<=len(files)<=100 or any(not isinstance(f,str) or len(f)>512 or not f.lower().endswith('.gcode') or '..' in f.split('/') for f in files):raise ValueError('Invalid G-code files')
        if len(data['models'])>=500 and not any(m['id']==ident for m in data['models']):raise ValueError('Favorite model limit reached')
        data['models']=[m for m in data['models'] if m['id']!=ident]+[{'id':ident,'name':name.strip(),'files':list(dict.fromkeys(files))}]
        atomic(path,data)
    if operation=='models_delete':
        data['models']=[m for m in data['models'] if m['id']!=payload.get('id')];atomic(path,data)
    if operation!='models_stats':return data
    model=next(m for m in data['models'] if m['id']==payload.get('id'))
    jobs=[];seen=set();truncated=False
    for offset in range(0,10000,100):
        page=store.api('/server/history/list?limit=100&start='+str(offset))['jobs']
        for job in page:
            if job.get('job_id') not in seen and job.get('filename') in model['files']:jobs.append(job)
            seen.add(job.get('job_id'))
        if len(page)<100:break
    else:truncated=True
    usage=store.get('fluidd','u1_spool_usage_v1',{})
    records=[r for r in usage.get('records',[]) if r.get('filename') in model['files'] and r.get('state')=='applied']
    grams=sum(float(row.get('grams',0)) for r in records for row in r.get('rows',[]))
    priced=[row for r in records for row in r.get('rows',[]) if row.get('pricePerGram') is not None]
    return dict(model=model,prints=len(jobs),completed=sum(j.get('status')=='completed' for j in jobs),duration=sum(float(j.get('print_duration',0)) for j in jobs),grams=grams,cost=sum(float(r.get('grams',0))*float(r['pricePerGram']) for r in priced),priced=bool(priced),truncated=truncated,records=len(records))
