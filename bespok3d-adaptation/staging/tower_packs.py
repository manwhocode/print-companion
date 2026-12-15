"""Build the bundled PLA templates and optional single / four-head archives offline."""
import hashlib, json, os, re, zipfile, lzma, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import ready_pack as r
package=r.ROOT/'tower-distribution-v1'
package.mkdir(exist_ok=True)
def digest(b):return hashlib.sha256(b).hexdigest()
def build(key):
    source,quad=key
    name=('quad' if quad else '')+source
    rows=[]
    data=bytearray()
    for tool in (['0123'] if quad else list('0123')):
        raw=(r.TOWERS/(source+'-'+tool+'.gcode')).read_bytes()
        assert 100000<len(raw)<32000000
        assert not re.search(rb'(?i)C:[\\/]+Users|/home/|192\.168\.|api[_-]?key\s*=\s*\w|onedrive|chatgpt|/users/|[A-Z]:[\\/]|[\w.+-]+@[a-z]+\.[a-z]+',raw)
        assert not re.search(rb'(?im)^; (?!host_type )\w*(?:passw|token|key|host|address|userid|user_id|uuid|serial|api_url|ip_addr)\w*\s*=\s*[^\n; ]+',raw)
        assert raw.startswith(b'; PC_CALIBRATED temp')
        rows.append(dict(tools=tool,length=len(raw),sha256=digest(raw)))
        data.extend(raw)
    compressed=lzma.compress(data,preset=4)
    assert lzma.decompress(compressed)==data
    (r.OUT/(name+'.xz')).write_bytes(compressed)
    return name,rows
if __name__=='__main__':
    cat={k:v for k,v in json.loads((r.OUT/'catalog.json').read_text()).items() if not k.startswith(('temp','quadtemp'))}
    assert len(cat)==132
    with ThreadPoolExecutor(4) as pool:
        cat.update(pool.map(build,[(k,q) for k in r.tower_keys() for q in (True,False)]))
    packs={}
    for mode in ('temp','quadtemp'):
        for m in r.MATERIALS:
            keys=sorted(k for k in cat if k.startswith(mode) and k.endswith('-'+m))
            if m=='PLA' and mode=='temp':continue
            files={}
            path=package/(mode+'-'+m+'.zip')
            with zipfile.ZipFile(path,'w') as archive:
                for k in keys:
                    raw=(r.OUT/(k+'.xz')).read_bytes()
                    files[k]=dict(bytes=len(raw),sha256=digest(raw))
                    archive.writestr(zipfile.ZipInfo(k+'.xz'),raw)
            raw=path.read_bytes()
            packs[path.stem]=dict(bytes=len(raw),sha256=digest(raw),files=files)
            print(path.name,len(raw),flush=True)
    assert len(packs)==7 and sum(map(len,cat.values()))==668
    (r.OUT/'catalog.json').write_text(json.dumps(cat,sort_keys=True))
    (r.OUT/'tower-packs.json').write_text(json.dumps(packs,sort_keys=True))
    (package/'SHA256SUMS').write_bytes(''.join(f"{p['sha256']}  {k}.zip\n" for k,p in packs.items()).encode())
    (package/'README.md').write_text("""# Print Companion temperature tower data for Snapmaker U1

Optional calibration data for Print Companion. Use the temperature tower panel in Companion to verify and load a package. Each archive contains XZ-compressed slices and is tied to its matching Companion catalog. Do not send an archive directly to the printer.

- temp packs contain individual head options. Single-head PLA is bundled with Companion.
- quadtemp packs use all four heads with one material and one bed temperature.
- Generated with Snapmaker Orca from its numbered temperature tower, 0.4 mm nozzles, 0.20 mm layers, textured PEI. See [Snapmaker Orca](https://github.com/Snapmaker/OrcaSlicer).
- Check material, nozzle, build plate and the actual temperature interval for each spool before starting a print.
""",'utf8')