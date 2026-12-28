"""Standalone U1 service. The init script starts the process as lava."""
import os
from pathlib import Path
import runpy
import sys


def main():
    import pwd
    uid = os.getuid()
    folder = Path('/userdata/u1-addons')
    if not uid or uid != os.geteuid() or uid != pwd.getpwnam('lava').pw_uid:
        raise RuntimeError('A non-root lava process is required')
    if Path('/userdata/bespok3d/usr/local/plugins/print-companion').exists():
        raise RuntimeError('Do not run two editions')
    if folder.is_symlink() or folder.stat().st_uid != uid:
        raise RuntimeError('Invalid data owner')
    os.umask(0o077)
    os.chdir(folder)
    files = Path(__file__).resolve().parent
    code = files/'backend'
    sys.path.insert(0,str(code))
    from pc_runtime import mount
    mount(files)
    runpy.run_path(str(code/'spool-accounting.py'),run_name='__main__')


if __name__ == '__main__':
    main()
