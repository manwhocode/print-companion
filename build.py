"""Build the two isolated local targets. No signing, uploading, SSH or release promotion."""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile, zipfile

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT/'VERSION').read_text('ascii').strip()
MODULES = json.loads((ROOT/'modules.json').read_text('utf8'))
REQUIRED = {'core','inventory','usage','profiles'}
OPTIONAL = set(MODULES) - REQUIRED - {'home'}
HOOKS = {'profiles':'u1_filament_profiles', 'drying':'u1_dryer',
         'magnets':'u1_magnet_pause','camera':'u1_camera_hook'}
DATA='/userdata/bespok3d/var/lib/print-companion-accounting'
CLI_DATA='/userdata/u1-addons'
APP='/usr/lib/print-companion-cli/current'
SERVICE='print-companion-accounting'
ASSETS=ROOT/'assets'
def plugin(k):return 'print-companion'+('' if k=='core' else '-'+k)
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p, v):
    p.parent.mkdir(parents=True,exist_ok=True)
    if not isinstance(v,str):v=json.dumps(v,indent=2,ensure_ascii=False)+'\n'
    p.write_text(v,'utf8',newline='\n')

def render(p, out, edition):
    if p.suffix not in ('.py','.cjs','.tmpl'):
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,out)
        return
    t=p.read_text('utf8')
    # Klipper copies each extra alone. Inline shared integration helpers at build time.
    if p.name in ('u1_camera_hook.py','u1_magnet_pause.py'):
        t += '\n\n' + (ROOT/'integration/job_end.py').read_text('utf8')
    if edition=='bespok3d' and p.name in ('u1_dryer.py','u1_magnet_pause.py','u1_filament_profiles.py'):
        t += '\n\n' + (ROOT/'integration/event_bindings.py').read_text('utf8')
    if p.name=='u1_filament_profiles.py':
        # Klipper loads one extra. Include the same job policies in either adapter
        # without touching the Python search path on the printer.
        if t.count('# PROFILE_POLICIES') != 1:
            raise ValueError('Missing or duplicated profile policies')
        parts = ('pressure', 'temperature', 'boost', 'motion')
        sources = [(p.parent/'policies'/(name+'.py')).read_text('utf8').rstrip() for name in parts]
        t = t.replace('# PROFILE_POLICIES', '\n\n\n'.join(sources))
    extra=ROOT/'adapters'/edition/p.name
    if extra.exists():
        t=t.rstrip()+'\n\n\n'+extra.read_text('utf8')
    if edition=='standalone':
        t=t.replace(DATA,CLI_DATA).replace('$BESPOK3D_PLUGINS/print-companion',APP)
    if p.suffix=='.py':
        compile(t,p.name,'exec')
    save(out,t)

def ui(files,edition):
    src=ROOT/'frontend/dist'
    dst=files/'ui'
    shutil.copytree(src,dst,ignore=shutil.ignore_patterns('*.map','sw.js','registerSW.js'))
    page=dst/'index.html'
    html=re.sub('<script id="vite-plugin-pwa:register-sw"[^>]*></script>', '',page.read_text('utf8'))
    if html.count('<html ')!=1: raise ValueError('Bad UI entry')
    save(page,html.replace('<html ',f'<html data-companion="{edition}" '))
    save(dst/'addon-status.json',dict(version=VERSION,installMode=edition))

def extract_runtime(dst, node_only):
    archive=ROOT/'vendor/alexa-runtime.zip'
    if sha(archive.read_bytes())!=archive.with_suffix('.sha256').read_text('ascii').strip():
        raise ValueError('Alexa runtime hash mismatch')
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():
            if (n!='node' and not n.startswith('node_modules/') or
                any(c in n for c in ('\\',':')) or '..' in n.split('/') or
                n.endswith(('.exe','.pyc')) or '.mypy_cache' in n.split('/')):
                raise ValueError(n)
            if (n == 'node') == node_only:
                z.extract(n,dst)

def payload(files,k,edition):
    files.mkdir(parents=True,exist_ok=True)
    for p in (ROOT/'modules'/k).glob('*'):
        if not p.is_file():continue
        if p.suffix not in ('.py','.json','.cjs','.jpg'):raise ValueError(p)
        out=files if p.name in ('start.py','pair.py','codex_io.py') else files/'backend'
        if out==files and p.name=='start.py' and edition=='standalone':
            p=ROOT/'integration/standalone/start.py'
        render(p,out/p.name,edition)
    if k=='core':
        ui(files,edition)
        render(ROOT/'integration/core/location.conf.tmpl',files/'location.conf.tmpl',edition)
        shutil.copytree(ASSETS/'files/licenses',files/'licenses',
                        ignore=shutil.ignore_patterns('node-license.txt','Node.js-LICENSE.txt'))
        save(files/'runtime.json',dict(version=VERSION,edition=edition,modules=[
             dict(id=plugin(key),optional=key in OPTIONAL,
                  backend=sorted(path.name for path in (ROOT/'modules'/key).glob('*.py')))
             for key in MODULES if key not in ('core','home')]))
        save(files/'backend/pc_version.py',f'VERSION = {VERSION!r}\nEDITION = {edition!r}\n')
    elif k=='runtime':
        extract_runtime(files/'runtime', True)
        (files/'licenses').mkdir(exist_ok=True)
        shutil.copyfile(ASSETS/'files/licenses/Node.js-LICENSE.txt',files/'licenses/Node.js-LICENSE.txt')
        (files/'runtime'/'node').chmod(0o755)
    elif k=='home':
        shutil.copytree(ROOT/'integration/home', files, dirs_exist_ok=True)
    elif k in ('models','voice'):
        name='ready' if k=='models' else 'alexa'
        dst=files/name
        shutil.copytree(ASSETS/'files'/name,dst,ignore=shutil.ignore_patterns('.mypy_cache','__pycache__','*.pyc','node','node_modules'))
        if k=='voice':
            extract_runtime(dst, False)
            render(ASSETS/'files/alexa/bridge.cjs',dst/'bridge.cjs',edition)
    if k in HOOKS:
        cfg=HOOKS[k]+'.cfg'
        save(files/'klipper'/cfg,(ROOT/'integration'/cfg).read_text('utf8'))
    if edition=='bespok3d' and k not in ('core','home'):
        save(files/'module.json',dict(id=plugin(k),version=VERSION))

def manifest(k):
    m=json.loads((ROOT/'integration/base.json').read_text('utf8'))
    name=plugin(k)
    title,description=MODULES[k]
    place=[]; restart=[]; permissions=[]
    if k=='core':
        deps=[plugin(key) for key in MODULES if key in REQUIRED and key!='core']
    elif k=='profiles':
        deps=['u1-base-print-task-config']
    elif k in REQUIRED or k=='runtime':
        deps=[]
    else:
        deps=[plugin('core')]
        if k in ('voice','telegram'):
            deps.append(plugin('runtime'))
    install={}
    if k in ('home','core'):
        file='home.conf.tmpl' if k=='home' else 'location.conf.tmpl'
        place.append({'class':'web-location','name':name+'.conf','src':'files/'+file,'render':True})
        permissions.append('web-location');restart.append('web')
    if k=='core':
        install.update(data=[SERVICE],service=[dict(name=SERVICE,command='/usr/bin/python3',
            runas='klipper',args=['-I','-B','$BESPOK3D_PLUGINS/print-companion/files/start.py'],autostart=True)])
        permissions.append('managed-service')
        m['endpoints']=[{'label':'Print Companion','path':'/print-companion/#/u1-filaments'}]
    if k in HOOKS:
        hook=HOOKS[k]
        place.extend([{'class':'klipper-config','src':'files/klipper/'+hook+'.cfg'},
                      {'class':'klipper-extra','src':'files/backend/'+hook+'.py'}])
        restart.append('klipper')
        permissions.extend(['klipper-config','klipper-extra'])
    if place:install['place']=place
    if restart:
        permissions.append('restart')
        install['restart']=restart
    m.update(name=name,title='Print Companion' if k=='core' else 'Companion '+title,
        description=description,version=VERSION,tagline=title+' for Snapmaker U1.',
        publisher='PLACEHOLDER',category='ui',channel='experiment',icon='icon.png',
        provides=[dict(service=name,exclusive=True)],
        require=[dict(service=d,cardinality='one') for d in deps],
        conflicts=['print-companion-standalone'],permissions=permissions,install=install,
        conflict_resolutions=[],files=[])
    return m

def collection():
    base=json.loads((ROOT/'integration/base.json').read_text('utf8'))
    for key in ('requires','min_daemon_version','min_app_version','min_jinni_version'):base.pop(key)
    return dict(base,kind='collection',name=plugin('suite'),version=VERSION,title='Print Companion Suite',
        tagline='Install the Print Companion modules together.',publisher='PLACEHOLDER',
        category='ui',channel='experiment',description='Print Companion modules for U1. Home is optional.',
        members=[dict(id=plugin(k),version='='+VERSION) for k in MODULES if k!='home'])

def docs(path,name,title,description):
    shutil.copytree(ASSETS/'doc',path)
    save(path/'README.md',f'# {title}\n\n{description}\n\nDevelopment build {VERSION}. See the module status before use.\n')
    save(path/'ATTRIBUTIONS.md','Print Companion by IVde. See LICENSE and NOTICE.md.\n')

def stage_b3(target):
    for k in MODULES:
        path=target/plugin(k)
        payload(path/'files',k,'bespok3d')
        docs(path/'doc',k,*MODULES[k])
        save(path/'manifest.json',manifest(k))
    m=collection()
    path=target/m['name']
    save(path/'manifest.json',m)
    docs(path/'doc','suite',m['title'],m['description'])

def stage_cli(target, minimal=False):
    selected = [k for k in MODULES if k!='home' and (not minimal or k in REQUIRED)]
    for k in selected:
        payload(target/'files',k,'standalone')
    shutil.copytree(ASSETS/'doc',target/'doc')
    for p in (ROOT/'integration/standalone').glob('*'):
        if p.name!='start.py' and p.is_file():shutil.copyfile(p,target/p.name)
    if minimal:
        runtime = target/'files/runtime.json'
        config = json.loads(runtime.read_text('utf8'))
        config['modules'] = [spec for spec in config['modules'] if not spec['optional']]
        save(runtime, config)
        # Pin the hook list in the generated installer, never infer it from missing files.
        installer=target/'install.py'
        script=installer.read_text('utf8')
        hooks=tuple(HOOKS[k] for k in selected if k in HOOKS)
        script,count=re.subn(r'^NAMES=.*$', 'NAMES='+repr(hooks),script,flags=re.M)
        if count!=1: raise ValueError('CLI hook declaration changed')
        save(installer,script)
    save(target/'VERSION',VERSION+'\n')
    save(target/'sha256.json',{p.relative_to(target).as_posix():sha(p.read_bytes())
                              for p in sorted(target.rglob('*')) if p.is_file()})

def pack(source,out):
    configured=os.environ.get('PC_BUILDER')
    cmd=['node',configured] if configured else ['node',str(next((ROOT.parent/'outputs/b3-u1-078').glob('b3-builder-*/dist/cli/main.js')))]
    env={k:v for k,v in os.environ.items() if not k.startswith('B3D_')}
    subprocess.run(cmd+['build','--source',str(source),'--release-kind','prerelease',
                        '--out',str(out),'--atom-repo','manwhocode/print-companion'],env=env,check=True)
    for z in out.rglob('*.b3'):
        validate_package(z,source)

def validate_package(z,source):
    with zipfile.ZipFile(z) as f:
        m=json.loads(f.read('manifest.json'))
        if 'manifest.json.sig' in f.namelist() or len(set(f.namelist()))!=len(f.namelist()):
            raise ValueError('Expected unsigned development archive without duplicate members')
        for row in m['files']:
            n=row['path']=row['path'].replace('\\','/')
            if n.startswith('/') or '..' in n.split('/') or not n.startswith(('files/','doc/')):
                raise ValueError(n)
            if n=='files/runtime/node':
                if os.name=='nt': row['mode']='755'
                elif row['mode']!='755': raise ValueError('Node must be executable before signing')
            if sha(f.read(n))!=row['sha256'] or sha((source/m['name']/n).read_bytes())!=row['sha256']:
                raise ValueError(n)
        if set(f.namelist())!={v['path'] for v in m['files']}|{'manifest.json'}:raise ValueError(z)
        if os.name!='nt':
            return  # Keep the Linux builder output byte-for-byte intact.
        tmp=z.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as out:
            for n in f.namelist():
                out.writestr(n,json.dumps(m,indent=2)+'\n' if n=='manifest.json' else f.read(n))
    tmp.replace(z)

def build(target, edition, package=False):
    if edition in ('standalone','both'):
        for name, label in [('standalone',''),('standalone-core','Core-')]:
            stage_cli(target/name,minimal=bool(label))
            if package:
                shutil.make_archive(str(target/('Print-Companion-CLI-'+label+VERSION)),'zip',target/name)
    if edition in ('bespok3d','both'):
        stage_b3(target/'bespok3d')
        if package:pack(target/'bespok3d',target/'packages')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    default=(ROOT/'EDITION').read_text('ascii').strip()
    if default not in ('standalone','bespok3d'):raise ValueError('Invalid EDITION')
    parser.add_argument('--edition',choices=['standalone','bespok3d','both'],default=default)
    parser.add_argument('--pack',action='store_true')
    parser.add_argument('--out',required=True,type=Path)
    opt=parser.parse_args()
    opt.out.mkdir(parents=True,exist_ok=False)
    build(opt.out.resolve(),opt.edition,opt.pack)
