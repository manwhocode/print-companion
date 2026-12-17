"""Run offline baseline fixtures against an assembled CLI tree, never the active release."""
from pathlib import Path
import tempfile, os, re, sys, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
fixtures = Path(os.environ.get("COMPANION_FIXTURES",ROOT.parent/'outputs'))
cli = Path(sys.argv[1]).resolve()/'files'
env=dict(os.environ,PYTHONUTF8='1',COMPANION_FIXTURES=str(fixtures),
         PYTHONPATH=str(fixtures/'b3-u1-078/test-deps'))
if Path('G:/PrintCompanion-U1-slices-20261215/towers5').exists():
    env.setdefault('PC_READY_DIR','G:/PrintCompanion-U1-slices-20261215/towers5')

def run(p):
    cmd=[sys.executable,'-B',p.name]
    if p.name=='migration.py':cmd.append(str(p.parent))
    r=subprocess.run(cmd,cwd=p.parent,env=env,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=150)
    msg=r.stdout+r.stderr
    count=re.findall(r'Ran (\d+) tests?',msg)
    if r.returncode or (p.name!='migration.py' and (not count or 'OK' not in msg)):
        print(p.name,msg[-1800:],flush=True)
        return p.name,0
    return '',int(count[-1]) if count else 0
with tempfile.TemporaryDirectory() as tmp:
    files=Path(tmp)/'files'
    dst=files/'backend'
    voice=Path(tmp)/'alexa-skill/lambda'
    voice.mkdir(parents=True)
    shutil.copytree(ROOT/'tests/voice_models',voice.parent/'models')
    shutil.copyfile(ROOT/'tests/voice_messages.json',voice/'voice_messages.json')
    shutil.copytree(cli/'backend',dst)
    shutil.copytree(cli/'ready',files/'ready')
    shutil.copytree(ROOT/'tests/legacy',dst,dirs_exist_ok=True)
    tests=sorted(dst.glob('test-*.py'))+[dst/'migration.py']
    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(run,tests))
    failed=[name for name,count in result if name]
    print(sum(n for name,n in result),'tests passed.',len(tests)-1,'suites + migration, failures:',failed)
    sys.exit(bool(failed))
