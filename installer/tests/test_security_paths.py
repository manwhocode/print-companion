"""Root helper path and upgrade/removal regressions, without a printer."""
import sys,unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import install as m
from uninstall import allowed


class RootPaths(unittest.TestCase):
    def test_uid_and_write_permissions_all_matter(self):
        self.assertTrue(m.root_owned(SimpleNamespace(st_uid=0,st_mode=0o755)))
        for uid,mode in ((1000,0o755),(0,0o775),(0,0o777),(1000,0o700)):
            self.assertFalse(m.root_owned(SimpleNamespace(st_uid=uid,st_mode=mode)))

    def test_legacy_boot_hook_upgrades_and_removes_without_native_changes(self):
        native=b'#!/bin/sh\nexit 7\n# user content\n'
        old=native.replace(b'\n',b'\n'+m.LEGACY_BOOT_BLOCK.encode(),1)
        new=m.with_hook(old)
        self.assertNotIn(b'python3 /home/lava',new)
        self.assertIn(b'python3 -I /usr/lib/print-companion/',new)
        self.assertEqual(m.without_hook(new),native)
        self.assertEqual(m.with_hook(new),new)

    def test_every_root_service_entry_uses_isolated_trusted_helpers(self):
        repo=Path(__file__).resolve().parents[2]
        for name in m.SERVICES:
            text=(repo/'services'/name).read_text()
            self.assertIn('python3 -I /usr/lib/print-companion/u1-service-stop.py',text)
            if name!='S98u1-spool-accounting':
                self.assertIn('/usr/bin/python3 -- -I',text)
                self.assertNotIn('/home/lava/',text)
        self.assertTrue(allowed(m.ROOT_CORE+'/u1-service-stop.py'))
        self.assertFalse(allowed('/usr/lib/unrelated.py'))


if __name__=='__main__':unittest.main()
