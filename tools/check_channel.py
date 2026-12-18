"""One release tag identifies a single package. CI never signs or promotes a release."""
from pathlib import Path
import hashlib, json, os, sys

root=Path(__file__).resolve().parents[1]
version=(root/'VERSION').read_text('ascii').strip()
edition=(root/'EDITION').read_text('ascii').strip()
branches={'main':'standalone','bespok3d':'bespok3d'}
ref=os.environ.get('GITHUB_REF','')
branch=os.environ.get('GITHUB_BASE_REF') or ref.removeprefix('refs/heads/')
modules=json.loads((root/'modules.json').read_text('utf8'))
names=['print-companion'+('' if m=='core' else '-'+m) for m in modules]
if edition not in branches.values() or edition!=branches.get(branch,edition):
    raise SystemExit('Wrong EDITION for this branch')
tags={'standalone-v'+version} if edition=='standalone' else {'plugin-'+name+'-v'+version for name in names}
if ref.startswith('refs/tags/') and ref.removeprefix('refs/tags/') not in tags:
    raise SystemExit('Tag does not match package, edition or version')
print(edition,version)
if len(sys.argv)>1:
    out=Path(sys.argv[1])
    paths=[out/('Print-Companion-CLI-'+version+'.zip'),out/'bespok3d/print-companion-suite/manifest.json']
    paths.append(out/('Print-Companion-CLI-Core-'+version+'.zip'))
    paths+=[out/'packages'/(name+'-'+version+'.b3') for name in names]
    with (out/'SHA256SUMS').open('w',encoding='utf8',newline='\n') as dst:
        for path in sorted(paths):
            dst.write(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.relative_to(out).as_posix()+'\n')
