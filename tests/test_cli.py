"""Installer tests use disposable local directories and mocked U1 system services."""
from contextlib import ExitStack
from pathlib import Path
import hashlib, json, os, sys, tempfile, unittest
from unittest.mock import patch, Mock, MagicMock
from types import SimpleNamespace as Obj

bundle=Path(sys.argv.pop(1)).resolve()/('standalone-core' if '--core' in sys.argv else 'standalone')
if '--core' in sys.argv:
    sys.argv.remove('--core')
sys.path.insert(0,str(bundle))
import install as cli

class Transaction(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        root=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        src=root/'source'
        for name in ['config','extras','source/files/klipper','source/files/backend']:
            (root/name).mkdir(parents=True)
        for name in ['S98print-companion','install.py','files/start.py','VERSION',
                     *('files/klipper/'+x+'.cfg' for x in cli.NAMES),
                     *('files/backend/'+x+'.py' for x in cli.NAMES),'files/runtime.json']:
            (src/name).write_bytes((bundle/name).read_bytes())
        self.hashes={f.relative_to(src).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
                     for f in src.rglob('*') if f.is_file()}
        (src/'sha256.json').write_text(json.dumps(self.hashes))
        self.run_service=Mock()
        status={'webhooks':dict(state='ready'),'u1_filament_profiles':dict(version=1,split_speed={}),
                'u1_dryer':dict(version=1),'u1_magnet_pause':dict(available=True),'u1_camera_hook':dict(installed=True)}
        stack.enter_context(patch.multiple(cli,BUNDLE=src,BASE=root/'cli',CONFIG=root/'config',
            SITE=root/'web',INIT=root/'init',EXTRAS=root/'extras',DATA=root/'data',
            preflight=Mock(),run=self.run_service,query=Mock(return_value={k:status[k] for k in ('webhooks',*cli.NAMES)})))
        stack.enter_context(patch.dict(sys.modules,{'pwd':Obj(getpwnam=lambda name:Obj(pw_uid=999,pw_gid=998))}))
        stack.enter_context(patch.object(os,'chown',Mock(),create=True))
        stack.enter_context(patch('socket.create_connection',return_value=MagicMock()))
        self.cfg=cli.CONFIG/'printer.cfg'
        self.cfg.write_bytes(b'[printer]\n# stock\n')
        cli.SITE.write_bytes(b'server {\n  listen 80;\n}\n')
        self.original={f:f.read_bytes() for f in (self.cfg,cli.SITE)}
        self.journal=cli.BASE/'backup/manifest.json'

    def restored(self):
        self.assertFalse(cli.BASE.exists())
        self.assertFalse(cli.INIT.exists())
        self.assertFalse(any(cli.EXTRAS.iterdir()))
        self.assertFalse((cli.CONFIG/'print-companion-cli.cfg').exists())
        for p,data in self.original.items():self.assertEqual(p.read_bytes(),data)
        self.assertTrue(cli.DATA.is_dir())

    def test_roundtrip(self):
        cli.install(cli.planned())
        self.assertEqual(cli.query.call_args[0][0].split('&'), ['webhooks',*cli.NAMES])
        self.assertEqual(set(p.stem for p in cli.EXTRAS.glob('*.py')), set(cli.NAMES))
        self.assertIn(cli.BLOCK,self.cfg.read_text())
        self.assertTrue(cli.INIT.exists())
        self.assertTrue((cli.EXTRAS/'u1_filament_profiles.py').exists())
        cli.restore(self.journal)
        self.restored()

    def test_failed_stage_allows_retry(self):
        for failure in (OSError('copy'), KeyboardInterrupt()):
            with patch.object(cli.shutil,'copytree',side_effect=failure):
                with self.assertRaises(type(failure)):
                    cli.install(cli.planned())
            self.assertFalse(cli.BASE.exists())
            self.assertFalse(list(cli.BASE.parent.glob('.companion-stage-*')))
            for path,raw in self.original.items():
                self.assertEqual(path.read_bytes(),raw)
        self.run_service.assert_not_called()
        cli.install(cli.planned())
        cli.restore(self.journal)
        self.restored()

    def test_rollback_only_allows_confirmed_startup_failure(self):
        with patch.object(cli.urllib.request,'urlopen') as fetch, patch.object(cli.json,'load') as response:
            for state in ('startup','shutdown','disconnected','error'):
                response.return_value = dict(result=dict(state=state,config_file='other'))
                with self.assertRaises(ValueError):
                    cli.check_machine(rollback=True)
            response.return_value = dict(result=dict(state='error',config_file=str(self.cfg)))
            cli.check_machine(rollback=True)
            cli.query.assert_not_called()
            response.return_value = dict(result=dict(state='ready'))
            cli.query.return_value = {'webhooks':{'state':'ready'},'print_stats':{'state':'printing'}}
            with self.assertRaises(ValueError):
                cli.check_machine(rollback=True)
            fetch.side_effect = TimeoutError()
            with self.assertRaises(TimeoutError):
                cli.check_machine(rollback=True)

    def test_invalid_backup_prevents_all_writes(self):
        cli.install(cli.planned())
        data=self.cfg.read_bytes()
        (self.journal.parent/'0').write_bytes(b'damaged')
        with self.assertRaisesRegex(ValueError,'Invalid backup'):
            cli.restore(self.journal)
        self.assertEqual(self.cfg.read_bytes(),data)
        self.assertTrue(cli.INIT.exists())

    def test_bad_web_configuration(self):
        def fail_once(*args):
            if args==('nginx','-t') and self.run_service.call_count==1:raise RuntimeError('invalid test config')
        self.run_service.side_effect=fail_once
        with self.assertRaisesRegex(RuntimeError,'invalid test config'):cli.install(cli.planned())
        self.restored()

    def test_user_change_preserved(self):
        cli.install(cli.planned())
        self.cfg.write_bytes(b'# edited after install\n')
        with self.assertRaisesRegex(ValueError,'Modified since install'):cli.restore(self.journal)
        self.assertEqual(self.cfg.read_bytes(),b'# edited after install\n')
        self.assertTrue(self.journal.is_file())

    def test_tampering(self):
        (cli.BUNDLE/'files/start.py').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'start.py'):cli.verify(cli.BUNDLE)
        self.run_service.assert_not_called()

if __name__=='__main__':unittest.main()
