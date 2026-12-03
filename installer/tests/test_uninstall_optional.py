import importlib.util,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import install

class OptionalCamera(unittest.TestCase):
 def test_removal_under_older_installer_knows_camera_without_changing_install_modules(self):
  old={key:value for key,value in install.MODULES.items() if key!='u1_camera_hook'}
  with patch.object(install,'MODULES',old):
   spec=importlib.util.spec_from_file_location('optional_uninstall',Path(__file__).resolve().parents[1]/'uninstall.py')
   remover=importlib.util.module_from_spec(spec);spec.loader.exec_module(remover)
   self.assertNotIn('u1_camera_hook',install.MODULES)
   self.assertTrue(remover.allowed('/oem/printer_data/config/u1-camera-hook.cfg'))
   self.assertTrue(remover.allowed('/home/lava/klipper/klippy/extras/u1_camera_hook.py'))
   self.assertFalse(remover.allowed('/oem/printer_data/config/other.cfg'))
   raw=b'# user data\n# BEGIN PRINT COMPANION u1_camera_hook\n[include u1-camera-hook.cfg]\n# END PRINT COMPANION u1_camera_hook\n'
   self.assertNotIn(b'u1-camera-hook.cfg',remover.config_without_addon(raw))
   self.assertIn(b'# user data',remover.config_without_addon(raw))
   self.assertTrue(remover.preserve(install.DATA+'/filament-ui-data/camera/telegram-private.json'))
   self.assertTrue(remover.preserve(install.DATA+'/filament-ui-data/camera/photos/test.jpg'))

if __name__=='__main__':unittest.main()
