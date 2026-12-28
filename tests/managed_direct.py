"""Run existing loopback RPC tests with the actual managed package import paths."""
import runpy, sys
from pathlib import Path
files=Path(sys.argv.pop(1)).resolve()/'bespok3d/print-companion/files'
sys.path.insert(0,str(files/'backend'))
from pc_runtime import mount
mount(files)
runpy.run_path(str(Path(__file__).parent/'legacy/test-direct.py'),run_name='__main__')
