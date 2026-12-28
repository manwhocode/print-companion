"""Entrypoint for the Bespok3d-managed process. No privileged setup here."""
import os
from pathlib import Path
import runpy
import sys


def check_user(uid, effective, folder, standalone):
    if not uid or uid != effective:
        raise RuntimeError("A non-root Klipper user is required")
    if any(p.exists() or p.is_symlink() for p in standalone):
        raise RuntimeError("Standalone Print Companion detected. Do not run both editions.")
    if folder.is_symlink() or not folder.is_dir() or folder.stat().st_uid != uid:
        raise RuntimeError("Bespok3d must assign the service data directory to its user")


STANDALONE = (
    "/usr/lib/print-companion-cli/current",
    "/etc/init.d/S98u1-spool-accounting",
    "/home/lava/u1-addons/filament-ui/spool-accounting.py",
    "/oem/printer_data/config/u1-filament-profiles.cfg",
    "/usr/lib/print-companion/u1-boot-start.py",
)


def main():
    import pwd
    if pwd.getpwnam("lava").pw_uid != os.getuid():
        raise RuntimeError("The U1 adapter must run accounting as lava")
    folder = Path("/userdata/bespok3d/var/lib/print-companion-accounting")
    check_user(os.getuid(), os.geteuid(), folder, map(Path, STANDALONE))
    os.umask(0o077)
    os.chdir(folder)
    code = Path(__file__).resolve().parent / "backend"
    sys.path.insert(0, str(code))
    from pc_runtime import mount
    mount(code.parent)
    runpy.run_path(str(code / "spool-accounting.py"), run_name="__main__")


if __name__ == "__main__":
    main()
