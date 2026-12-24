"""Local catalog. No print, shell, external address, filename or G-code from clients."""
from pc_services import calibrating
import hashlib
import http.client
import os
import json
import re
from pathlib import Path
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent / 'ready'
NS = 'b3_print_companion'
KEY = 'u1_ironing_v1'


# Archives are optional, local-only after download. No user-controlled URLs or paths.
PACK_INDEX=ROOT/'tower-packs.json'
BUNDLES='https://raw.githubusercontent.com/manwhocode/print-companion/658da85b0d241eb2de7bc8fcc770ecc9087b2948/'
PLUGIN_CACHE=ROOT.parent.parent/'tower-cache'
DATA_CACHE=Path('/userdata/bespok3d/var/lib/print-companion-accounting/tower-cache')

def cache_path():
    # Bespok3d can restore plugin directories as read-only after an update.
    # Only writable plugin caches can hold new optional packs.
    root=PLUGIN_CACHE if PLUGIN_CACHE.is_dir() and os.access(PLUGIN_CACHE, os.W_OK | os.X_OK) else DATA_CACHE
    if root.resolve()!=root:raise ValueError('Unsafe cache')
    return root

def catalog_packs():
    return json.loads(PACK_INDEX.read_text('utf8'))

def valid_pack(path,p):
    return not path.is_symlink() and path.is_file() and path.stat().st_size==p['bytes'] and hashlib.sha256(path.read_bytes()).hexdigest()==p['sha256']

import threading
_download_lock=threading.Lock()
_progress={}
_failed=set()

def _download(key,p,path):
    import os, tempfile, urllib.request
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    try:
        until=time.monotonic()+360
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            verified=Path(tmp)/'verified.zip'
            with client.open(BUNDLES+path.name,timeout=25) as response,verified.open('wb') as f:
                while f.tell()<=p['bytes']:
                    if time.monotonic()>until: raise TimeoutError()
                    data=response.read(min(65536,p['bytes']+1-f.tell()))
                    if not data:break
                    f.write(data)
                    with _download_lock:_progress[key]=min(99,100*f.tell()//p['bytes'])
            if not valid_pack(verified,p):raise ValueError('Cache verification failed')
            os.replace(verified,path)
    except Exception:
        with _download_lock:_failed.add(key)
    finally:
        with _download_lock:_progress.pop(key,None)

def packs(store,payload):
    import shutil
    index=catalog_packs()
    root=cache_path()
    action=payload.get('action')
    key=payload.get('pack')
    if action not in ('status','get','remove','clear') or key not in index:
        raise ValueError('Unknown tower package')
    if action!='status':
        store.require_idle(calibration=True)
        if calibrating(store):raise ValueError('Calibration active')
    with _download_lock:
        if action!='status' and _progress:raise ValueError('Download active')
        if action=='get':
            p=index[key]
            root.mkdir(mode=0o700,exist_ok=True)
            if shutil.disk_usage(root).free < p['bytes']+64*1024**2:raise ValueError('Not enough space')
            path=root/(key+'.zip')
            _failed.discard(key)
            # Reuse an existing verified archive if an update changed ownership.
            legacy=PLUGIN_CACHE/path.name
            if root==DATA_CACHE and PLUGIN_CACHE.resolve()==PLUGIN_CACHE and not valid_pack(path,p) and valid_pack(legacy,p):
                import tempfile
                with tempfile.TemporaryDirectory(dir=root) as tmp:
                    staged=Path(tmp)/'verified.zip'
                    shutil.copyfile(legacy,staged)
                    if valid_pack(staged,p):os.replace(staged,path)
            if not valid_pack(path,p):
                _progress[key]=0
                try:threading.Thread(target=_download,args=(key,p,path),daemon=True).start()
                except Exception:
                    _progress.pop(key,None)
                    raise
        if action in ('remove','clear'):
            for name in (index if action=='clear' else [key]):
                path=root/(name+'.zip')
                if path.is_file() and not path.is_symlink():path.unlink()
                _failed.discard(name)
        found={k:(root/(k+'.zip')).stat().st_size for k in index
               if (root/(k+'.zip')).is_file() and not (root/(k+'.zip')).is_symlink()}
        return dict(pack=key,bytes=index[key]['bytes'],installed=valid_pack(root/(key+'.zip'),index[key]),
                    total=sum(found.values()),autoRemove=root==PLUGIN_CACHE,downloading=bool(_progress),
                    percent=_progress.get(key),failed=key in _failed)

def read_external(key,pos,size):
    import tempfile,zipfile
    name,p=next((k,v) for k,v in catalog_packs().items() if key in v['files'])
    path=cache_path()/(name+'.zip')
    if not valid_pack(path,p):raise ValueError('Download the tower pack first')
    with zipfile.ZipFile(path) as archive:
        raw=archive.read(key+'.xz')
    if hashlib.sha256(raw).hexdigest()!=p['files'][key]['sha256']:raise ValueError('Corrupt tower pack')
    # Extract in service-owned storage, independent of the package owner.
    with tempfile.TemporaryDirectory(dir=DATA_CACHE.parent if DATA_CACHE.parent.is_dir() else None) as tmp:
        path=Path(tmp)/'model.xz'
        path.write_bytes(raw)
        return extract(path,pos,size)


def save_ironing(store, payload):
    layer=payload.get("layer",20)
    if type(layer) is not int or layer not in (16,20,24,28): raise ValueError("Invalid layer height")
    inv = store.get(NS, 'u1_spool_inventory_v1')
    spool = next((s for s in inv['spools'] if s['id'] == payload['id']), None)
    if not spool or inv['revision'] != payload['revision']:
        raise ValueError('Inventory changed. Refresh and reselect the spool.')
    grid = payload['grid']
    if not isinstance(grid, list) or len(grid) != 6:
        raise ValueError('Invalid ironing grid')
    for axis, limit, i in [('speed',99,0), ('flow',80,3)]:
        lo, hi, step = grid[i:i+3]
        val = payload[axis]
        if (not all(type(n) is int for n in [lo,hi,step,val]) or
                not 1 <= lo <= val <= hi <= limit or lo == hi or step < 1 or
                (hi-lo) % step or (hi-lo)//step > 9 or (val-lo) % step):
            raise ValueError('Invalid ironing square')
    now = store.get(NS, KEY, {'revision':'','items':[]})
    if payload.get('previous') != now['revision']:
        raise ValueError('Ironing results changed. Reopen this test.')
    result = dict(id=spool['id'], manufacturer=spool.get('manufacturer') or '',
                  material=spool['material'], hex=spool['hex'],
                  secondaryHex=spool.get('secondaryHex') or '', fullSpectrum=bool(spool.get('fullSpectrum')),
                  speed=payload['speed'], flow=payload['flow'], grid=grid, layer=layer, time=int(time.time()))
    active = {s['id'] for s in inv['spools']+inv.get('trash',[])}
    # Keep color history when a spool is discarded. Newest match is first.
    def profile(r):
        return (r['manufacturer'].strip().lower(),r['material'],r['hex'].upper(),r['secondaryHex'].upper(),r['fullSpectrum'],r.get('layer',20))
    rows, seen = [], set()
    for r in [result]+now['items']:
        color = profile(r)
        if r['id'] in active and (r['id'],color) not in seen or color[0] and color not in seen:
            rows.append(r)
            seen.add((r['id'],color))
            seen.add(color)
    saved = {'revision':uuid.uuid4().hex,'items':rows}
    store.put(NS, KEY, saved)
    return saved


def extract(path, pos, size):
    try:
        import lzma
    except ImportError:
        # Stock U1 has BusyBox xz but its Python lacks _lzma.
        import subprocess
        with subprocess.Popen(['/usr/bin/xz','-dc',str(path)],stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
            try:
                while pos:
                    chunk = proc.stdout.read(min(pos,65536))
                    if not chunk:
                        raise ValueError('Truncated model pack')
                    pos -= len(chunk)
                return proc.stdout.read(size)
            finally:
                if proc.poll() is None:
                    proc.terminate()
    with lzma.open(path) as src:
        src.seek(pos)
        return src.read(size)


def model_entry(kind, material, tools, root=ROOT):
    catalog = json.loads((root/'catalog.json').read_text())
    key = kind+'-'+material
    if key not in catalog or not isinstance(tools, list) or len(tools) != (4 if kind.startswith('quadtemp') else 1) or not all(type(t) is int and 0 <= t <= 3 for t in tools):
        raise ValueError('Unknown model')
    target = ''.join(map(str, tools))
    pos = 0
    for entry in catalog[key]:
        if entry['tools'] == target:
            return entry, pos
        pos += entry['length']
    raise ValueError('No slice for those heads')


def read_model(kind, material, tools, root=ROOT):
    entry, pos = model_entry(kind, material, tools, root)
    key=kind+'-'+material
    path=root/(key+'.xz')
    if not path.exists() and kind.startswith(('temp','quadtemp')):
        data=read_external(key,pos,entry['length'])
    else:
        data=extract(path,pos,entry['length'])
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Invalid model checksum')
    return data


def prefix(kind, material, tools):
    return 'PC-'+kind+'-'+material+'-H'+''.join(str(t+1) for t in tools)+'-'


HF_RANGES = {(100,300),(200,400),(300,500),(400,600),(100,400),(200,500),(300,600)}


def ready_spec(payload, lookup=False):
    kind,material,tools = payload['kind'],payload['material'],payload['tools']
    if kind.endswith('hf') and kind!='flowhf' and not lookup and payload.get('highFlowConfirmed') is not True:
        raise ValueError('Confirm High Flow hotend')
    if kind == 'flowhf':
        values = payload.get('rangeTenths')
        if (not isinstance(values,list) or len(values)!=3 or any(type(v) is not int for v in values)
                or tuple(values[:2]) not in HF_RANGES or values[2]!=10):
            raise ValueError('Choose a High Flow preset')
        if not lookup and (payload.get('highFlowConfirmed') is not True or
                           (values[1]>550 and payload.get('aboveRatedConfirmed') is not True)):
            raise ValueError('Confirm High Flow hardware and range')
        lo,hi = values[0]//10, values[1]//10
        spec = ('flowhf%dto%d' % (lo,hi),material,tools)
        name = prefix('SpeedTestStructure-HF',material,tools)+'%d-%d-1-' % (lo,hi)
    elif kind == 'flow':
        values = payload.get('rangeTenths')
        if (not isinstance(values,list) or len(values)!=3 or any(type(v) is not int for v in values)
                or tuple(values[:2]) not in {(50,200),(100,250),(150,350)} or values[2] not in (5,10)):
            raise ValueError('Choose a SpeedTestStructure preset')
        if not lookup and values[1]>320 and payload.get('aboveRatedConfirmed') is not True:
            raise ValueError('Confirm Standard flow above 32 mm3/s')
        lo,hi,step = values
        spec = ('flow%ds%d' % (lo//10,step),material,tools)
        name = prefix('SpeedTestStructure',material,tools)+'%d-%d-%g-' % (lo//10,hi//10,step/10)
    else:
        if 'rangeTenths' in payload or kind.startswith('flow'):
            raise ValueError('Unsupported profile')
        spec = kind,material,tools
        name = prefix(*spec)
    entry, _ = model_entry(*spec)
    return spec,entry,name


def ready_hash(payload):
    return ready_spec(payload)[1]['sha256']


def find_ready(store, payload):
    """Match the exact preset, tool, material and SHA-256 of the bundled slice."""
    spec, entry, name = ready_spec(payload,lookup=True)
    match = re.compile(re.escape(name)+r'[a-f0-9]{12}\.gcode')
    size, digest = entry['length'], entry['sha256']
    candidates = []
    for path in store.scheduler.root.iterdir():
        if not match.fullmatch(path.name) or path.is_symlink() or not path.is_file():
            continue
        st = path.stat()
        if st.st_size == size:
            candidates.append((st.st_mtime_ns, path))
    for _, path in sorted(candidates, reverse=True)[:3]:
        h = hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda: f.read(131072), b''):
                h.update(block)
        if h.hexdigest() == digest:
            return {'filename':path.name}
    return {'filename':''}


def check_printer(store, tools, material):
    store.require_idle(calibration=True)
    s = store.api('/printer/objects/query?webhooks&print_task_config&configfile=settings&exception_manager')['status']
    task = s['print_task_config']
    if calibrating(store) or s['webhooks']['state'] != 'ready' or s['exception_manager']['exceptions']:
        raise ValueError('Printer not ready')
    for t in tools:
        ext = 'extruder'+(str(t) if t else '')
        if (task['filament_exist'][t] is not True or task['filament_type'][t] != material
                or float(s['configfile']['settings'][ext]['nozzle_diameter']) != 0.4):
            raise ValueError('Check head, material and nozzle')


def send(store, payload):
    kind, material, tools = payload['kind'], payload['material'], payload['tools']
    if material not in ('PLA','PETG','ASA','ABS') or not isinstance(tools,list) or len(tools)!=(4 if kind.startswith('quadtemp') else 1):
        raise ValueError('Unsupported profile')
    spec, _, base = ready_spec(payload)
    data = read_model(*spec)
    check_printer(store, tools, material)
    name = base+uuid.uuid4().hex[:12]+'.gcode'
    boundary = uuid.uuid4().hex
    start = ('--'+boundary+'\r\nContent-Disposition: form-data; name="root"\r\n\r\ngcodes\r\n--'+boundary+
             '\r\nContent-Disposition: form-data; name="file"; filename="'+name+'"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()
    end = ('\r\n--'+boundary+'--\r\n').encode()
    client = http.client.HTTPConnection('127.0.0.1',7125,timeout=35)
    try:
        client.request('POST','/server/files/upload',body=iter((start,data,end)),headers={
            'Content-Type':'multipart/form-data; boundary='+boundary,
            'Content-Length':str(len(start)+len(data)+len(end))})
        res = client.getresponse()
        if res.status not in (200,201):
            raise ValueError('Upload rejected')
        info = json.load(res)
        info = info.get('result',info)
        if info.get('item',{}).get('path') != name or info.get('print_started') or info.get('print_queued'):
            raise ValueError('Check the printer file list')
        return {'filename':name}
    finally:
        client.close()
