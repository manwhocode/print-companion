"""Bundle the 668 validated Orca slices without editing their commands."""
from pathlib import Path
import os, hashlib, json, lzma, re
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[2] / 'outputs/u1-calibration-test'
OUT = ROOT / 'ready-pack'
KINDS = tuple(f'flow{lo}s{step}' for lo in (5,10,15) for step in (5,10)) + tuple(f'flowhf{lo}to{lo+width}' for width in (20,30) for lo in range(10,61-width,10)) + ('quality','xyz','qualityhf','xyzhf','ironing10','ironing35','ironing60','ironingall') + tuple('ironingh%dp%s'%(h,n) for h in (16,24,28) for n in ('10','35','60','all'))
MATERIALS = ('PLA','PETG','ASA','ABS')

TOWERS=Path(os.environ.get('PC_READY_DIR', ROOT/'ready'))
def tower_keys():
    templates=[(180,220),(200,240),(220,250),(230,280),(250,300)]
    stock=json.loads(Path(__file__).with_name('calibrationStock.json').read_text('utf8'))
    for mode,name in (('','materials'),('hf','highFlow')):
        for m in MATERIALS:
            profile=stock[name][m]
            low,high=[int(profile['nozzle_temperature_range_'+k][0]) for k in ('low','high')]
            for end,start in sorted({(max(a,low),min(b,high)) for a,b in templates}):
                if start>end:
                    yield f'temp{start}to{end}{mode}-{m}'

def pack(key):
    entries = []
    data = bytearray()
    for tool in '0123':
        raw = ((TOWERS if key.startswith(('temp','ironingh')) else ROOT/'ready') / f'{key}-{tool}.gcode').read_bytes()
        assert 100000 < len(raw) < (32*1024*1024 if key.startswith("temp") else 16000000)
        assert not re.search(rb'(?i)C:[\\/]+Users|/home/|192\.168\.|api[_-]?key\s*=\s*\w',raw)
        entries.append(dict(tools=tool,length=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
        data.extend(raw)
    (OUT / (key+'.xz')).write_bytes(lzma.compress(data,preset=4))
    return key,entries

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        catalog=dict(pool.map(pack,[k+'-'+m for k in KINDS for m in MATERIALS]))
    (OUT/'catalog.json').write_text(json.dumps(catalog,sort_keys=True))
    import subprocess,sys
    subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('tower_packs.py'))],check=True)
    print(sum(map(len,catalog.values())),'slices',sum((OUT/(k+'.xz')).stat().st_size for k in catalog),'compressed bytes')
