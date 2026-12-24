#!/usr/bin/env python3
"""Local U1 command-line installation, explicit apply only. Never auto-download code."""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile, time, urllib.request

BUNDLE=Path(__file__).resolve().parent
BASE=Path('/usr/lib/print-companion-cli')
CONFIG=Path('/oem/printer_data/config')
SITE=Path('/etc/nginx/sites-available/fluidd')
INIT=Path('/etc/init.d/S98print-companion')
EXTRAS=Path('/home/lava/klipper/klippy/extras')
DATA=Path('/userdata/u1-addons')
NAMES=('u1_filament_profiles','u1_magnet_pause','u1_dryer','u1_camera_hook')
CONFIG_KEY='#*# <---------------------- SAVE_CONFIG'
BLOCK='# Print Companion CLI\n[include print-companion-cli.cfg]\n'
B3=Path('/userdata/bespok3d/usr/local/plugins')
STOCK={'virtual_sdcard':'38e769f078ee637c3393008e8d0dbb87dc4261ea1f1cd6ae9061fdb23673dc1e',
       'gcode_move':'1de8e2545d783ffaab34c753424f535dda235cfd0108c14335dc1f02c88a2c0c',
       'gcode':'e857546ab17e0bca13a0286cf8ea50f2271382702412a2df269183f12bc8e484'}
def digest(data):return hashlib.sha256(data).hexdigest()

def verify(root):
    hashes=json.loads((root/'sha256.json').read_text('utf8'))
    tree=list(root.rglob('*'))
    if any(p.is_symlink() for p in tree):
        raise ValueError('Refusing symbolic links in payload')
    actual={p.relative_to(root).as_posix() for p in tree if p.is_file()}
    if actual!=set(hashes)|{'sha256.json'} or not {'VERSION','install.py','files/start.py'}<=actual:
        raise ValueError('Unexpected CLI files')
    for n,h in hashes.items():
        with (root/n).open('rb') as f:
            result=hashlib.sha256()
            for block in iter(lambda: f.read(1024*1024),b''):
                result.update(block)
            if result.hexdigest()!=h:raise ValueError(n)
    if json.loads((root/'files/runtime.json').read_text('utf8'))['edition']!='standalone':
        raise ValueError('Wrong edition')
    return len(hashes)

def check_idle(status):
    if (status['webhooks']['state']!='ready' or status['print_stats']['state'] not in ('standby','complete','cancelled')
        or status['idle_timeout']['state']=='Printing'
        or status['machine_state_manager'].get('main_state') not in (0,'IDLE')
        or status['machine_state_manager'].get('action_code') not in (0,'IDLE')
        or status['exception_manager'].get('exceptions',[True])
        or len(status['print_task_config']['filament_type'])!=4
        or any(status[k]['target']!=0 for k in ('extruder','extruder1','extruder2','extruder3','heater_bed'))):
        raise ValueError('U1 must be idle and all heater targets zero')

def query(keys):
    with urllib.request.urlopen('http://127.0.0.1:7125/printer/objects/query?'+keys,timeout=4) as r:
        return json.load(r)['result']['status']

def check_machine(rollback=False):
    if rollback:
        # A configuration error at startup can leave no queryable objects.
        # Never treat shutdown, a timeout or a disconnected host as idle.
        with urllib.request.urlopen('http://127.0.0.1:7125/printer/info',timeout=4) as response:
            info=json.load(response)['result']
        if info['state']=='error' and Path(info.get('config_file','')).resolve()==(CONFIG/'printer.cfg').resolve():
            return
        if info['state']!='ready':
            raise ValueError('Cannot confirm Klipper is idle or failed at startup')
    check_idle(query('webhooks&print_stats&idle_timeout&machine_state_manager&exception_manager&print_task_config&extruder&extruder1&extruder2&extruder3&heater_bed'))

def preflight(rollback=False):
    if not hasattr(os,'geteuid') or os.geteuid()!=0 or not Path('/oem/.debug').exists():
        raise ValueError('Requires U1 SSH, persistent system changes enabled and root')
    if any(B3.glob('print-companion*')) or Path('/etc/init.d/S98u1-spool-accounting').exists():
        raise ValueError('Export your data and uninstall the other edition before switching')
    if BASE.is_symlink() or DATA.is_symlink():
        raise ValueError('Unexpected link')
    for k,h in STOCK.items():
        source=(EXTRAS.parent if k=='gcode' else EXTRAS)/(k+'.py')
        if digest(source.read_bytes())!=h:
            raise ValueError('Unsupported Klipper version: '+k)
    check_machine(rollback)
    for sub,states in {'schedule':['armed','starting'],'timed-pause':['armed','pausing','waiting_pause','resuming','checking_resume'],
                       'drying':['heating','running','paused','interrupted'],'magnet-pauses':['armed','active','pausing','waiting_insertion'],
                       'calibration-jobs':['starting','loading','calibrating','saving','finishing']}.items():
        f=DATA/'filament-ui-data'/sub/'state.json'
        if f.is_file() and json.loads(f.read_text())['state'] in states:raise ValueError('Active '+sub)

def printer_config(old):
    if any(key in old for key in ('print-companion-cli.cfg','[u1_filament_profiles]','[u1_dryer]','[u1_camera_hook]','[u1_magnet_pause]')):
        raise ValueError('Existing Companion settings')
    text,sep,tail=old.partition(CONFIG_KEY)
    return text.rstrip('\n')+'\n\n'+BLOCK+sep+tail

def nginx(old):
    matches=list(re.finditer(r'(?m)^[ \t]*server\s*\{[ \t]*\r?\n',old))
    if len(matches)!=1 or '/print-companion/' in old:
        raise ValueError('Expected one unmodified Fluidd server')
    pos=matches[0].end()
    return old[:pos]+'    include '+str(BASE)+'/current/files/location.conf.tmpl;\n'+old[pos:]

def planned():
    cfg=CONFIG/'printer.cfg'
    plans={cfg:printer_config(cfg.read_text()).encode(),SITE:nginx(SITE.read_text()).encode()}
    plans[CONFIG/'print-companion-cli.cfg']=('\n'.join((BUNDLE/'files/klipper'/(n+'.cfg')).read_text() for n in NAMES)).encode()
    plans[INIT]=(BUNDLE/'S98print-companion').read_bytes()
    for n in NAMES:plans[EXTRAS/(n+'.py')]=(BUNDLE/'files/backend'/(n+'.py')).read_bytes()
    for p in plans:
        if p.is_symlink() or (p.exists() and p not in (cfg,SITE)):raise ValueError('Foreign file: '+str(p))
    return plans

def replace(path,data,mode,uid,gid):
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.chown(tmp,uid,gid)
        os.chmod(tmp,mode)
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def run(*argv):subprocess.run(list(map(str,argv)),check=True,timeout=60)

def reload_services():
    run('nginx','-t')
    run('nginx','-s','reload')
    run('/etc/init.d/S60klipper','restart')

def restore(journal,manual=False):
    if any(p.is_symlink() for p in (BASE, journal.parent, journal)):
        raise ValueError('Unexpected recovery link')
    rows=json.loads(journal.read_text())
    allowed={CONFIG/'printer.cfg',SITE,INIT,CONFIG/'print-companion-cli.cfg'}|{EXTRAS/(k+'.py') for k in NAMES}
    if len(rows)!=len(allowed) or set(Path(v['path']) for v in rows)!=allowed:raise ValueError('Invalid recovery journal')
    for i,r in enumerate(rows):
        p=Path(r['path'])
        actual=digest(p.read_bytes()) if p.is_file() else None
        if p.is_symlink() or actual not in (r['before'],r['after']):raise ValueError('Modified since install: '+str(p))
        if (p in (CONFIG/'printer.cfg',SITE)) != bool(r['before']):
            raise ValueError('Invalid recovery target')
        if r['before']:
            backup=journal.parent/str(i)
            if backup.is_symlink() or digest(backup.read_bytes())!=r['before']:
                raise ValueError('Invalid backup')
    if manual:
        preflight(rollback=True)
    if INIT.exists():run(INIT,'stop')
    for i,r in reversed(list(enumerate(rows))):
        p=Path(r['path'])
        if r['before']:replace(p,(journal.parent/str(i)).read_bytes(),*r['owner'])
        else:p.unlink(missing_ok=True)
    reload_services()
    BASE.rename(BASE.with_name(BASE.name+'-reverted-'+str(time.time_ns())))

def install(plan):
    import pwd
    lava=pwd.getpwnam('lava')
    if DATA.exists() and DATA.stat().st_uid!=lava.pw_uid: raise ValueError('Invalid data owner')
    if shutil.disk_usage(BASE.parent).free<sum(p.stat().st_size for p in BUNDLE.rglob('*') if p.is_file())+64*1024**2:
        raise ValueError('Insufficient free space')
    if BASE.exists():raise ValueError('Existing installation. Review the saved backup first')
    # Stage on the target filesystem. A failed copy cannot reserve the live
    # installation path, modify stock files or trigger a service restart.
    with tempfile.TemporaryDirectory(prefix='.companion-stage-',dir=BASE.parent) as tmp:
        staged=Path(tmp)/'install'
        staged.mkdir(mode=0o700)
        backup=staged/'backup';backup.mkdir(mode=0o700)
        journal=backup/'manifest.json'
        rows=[]
        for i,(p,data) in enumerate(plan.items()):
            meta=None;before=None
            if p.exists():
                st=p.stat();meta=[st.st_mode&0o777,st.st_uid,st.st_gid]
                raw=p.read_bytes()
                (backup/str(i)).write_bytes(raw)
                before=digest(raw)
            rows.append(dict(path=str(p),before=before,after=digest(data),owner=meta))
        journal.write_text(json.dumps(rows,indent=2))
        shutil.copytree(BUNDLE,staged/'current')
        verify(staged/'current')
        for p in (staged/'current').rglob('*'):
            p.chmod(0o755 if p.is_dir() or p.name=='node' else 0o644)
        (staged/'current').chmod(0o755)
        staged.chmod(0o755)
        if not DATA.exists():
            DATA.mkdir(mode=0o700)
            try:
                os.chown(DATA,lava.pw_uid,lava.pw_gid)
            except BaseException:
                DATA.rmdir()
                raise
        preflight()
        if planned()!=plan:raise ValueError('Configuration changed during staging')
        if BASE.is_symlink() or BASE.exists():
            raise ValueError('Concurrent install')
        staged.rename(BASE)
    journal=BASE/'backup/manifest.json'
    try:
        for (p,data),row in zip(plan.items(),rows):
            if (digest(p.read_bytes()) if p.exists() else None)!=row['before']: raise ValueError('Concurrent edit')
            replace(p,data,*(row['owner'] or [0o755 if p==INIT else 0o644,0,0]))
        preflight()
        reload_services()
        for i in range(60):
            try:
                status=query('webhooks&'+'&'.join(NAMES))
                if (status['webhooks']['state']=='ready' and status['u1_filament_profiles']['version']==1 and
                    isinstance(status['u1_filament_profiles'].get('split_speed'),dict) and
                    ('u1_dryer' not in NAMES or status['u1_dryer']['version']==1) and
                    ('u1_magnet_pause' not in NAMES or status['u1_magnet_pause']['available']) and
                    ('u1_camera_hook' not in NAMES or status['u1_camera_hook']['installed'])):
                    break
            except (OSError,ValueError,KeyError):pass
            time.sleep(1)
        else:raise ValueError('Klipper did not become ready')
        run(INIT,'start')
        import socket
        for i in range(30):
            try:
                with socket.create_connection(('127.0.0.1',18787),timeout=1):return
            except OSError:time.sleep(1)
        raise ValueError('Companion direct API did not start')
    except BaseException:
        restore(journal)
        raise

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['verify','check','install','rollback'],nargs='?',default='verify')
    action=parser.parse_args().action
    print('Verified',verify(BUNDLE),'files')
    if action=='verify':return
    if action=='rollback':
        preflight(rollback=True)
        restore(BASE/'backup/manifest.json',manual=True)
        return
    preflight()
    if BASE.exists():raise ValueError('Already installed. Review rollback before a fresh install')
    plan=planned()
    print('Targets',*[str(p) for p in plan],sep='\n')
    if action=='install':install(plan)

if __name__=='__main__':main()
