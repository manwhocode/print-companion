import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import json
from u1_camera import StockCamera, CameraGallery


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'frame.jpg'
        self.camera = StockCamera(self.path)

    def test_reads_fresh_complete_jpeg_without_camera_commands(self):
        self.path.write_bytes(b'\xff\xd8image\xff\xd9')
        # A Windows file write can be dated slightly ahead of time.time().
        now = time.time()
        os.utime(self.path, (now - 1, now - 1))
        with patch('u1_camera.subprocess.run') as run:
            self.assertEqual(self.camera.snapshot(), self.path.read_bytes())
            run.assert_not_called()

    def test_rejects_stale_incomplete_and_oversized_frames(self):
        self.path.write_bytes(b'\xff\xd8image\xff\xd9')
        os.utime(self.path, (time.time() - 10, time.time() - 10))
        self.assertIsNone(self.camera.read())
        self.path.write_bytes(b'\xff\xd8incomplete')
        self.assertIsNone(self.camera.read())
        self.path.write_bytes(b'x' * (4 * 1024 * 1024 + 1))
        self.assertIsNone(self.camera.read())

    def test_wakes_only_lan_camera_and_limits_retries(self):
        with patch('u1_camera.subprocess.run', side_effect=OSError) as run:
            self.assertIsNone(self.camera.snapshot())
            self.assertIsNone(self.camera.snapshot())
            self.assertEqual(run.call_count, 1)
            args = run.call_args.args[0]
            self.assertIn('camera/request', args)
            self.assertIn('camera.start_monitor', args[-1])
            self.assertNotIn('stop_monitor', args[-1])

    def test_gallery_persists_photos_and_rejects_paths_and_late_finish_frames(self):
        self.path.write_bytes(b'\xff\xd8image\xff\xd9')
        gallery = CameraGallery(self.camera, Path(self.folder.name) / 'gallery')
        row = gallery.capture(filename='model.gcode')
        self.assertEqual(gallery.entries(), [row])
        self.assertEqual(CameraGallery(self.camera, gallery.folder).entries(), [row])
        with self.assertRaises(ValueError): gallery.photo('../other')
        with self.assertRaises(ValueError): gallery.selected({'ids': ['../other']})
        gallery.change('settings', {'finishPhoto': True})
        with self.assertRaises(ValueError): gallery.capture('finish', before=time.time() - 1)
        self.assertEqual(len(gallery.entries()), 1)
        gallery.change('delete', {'ids': [row['id']]})
        self.assertEqual(gallery.entries(), [])

    def test_light_has_only_the_fixed_stock_led_command(self):
        gallery = CameraGallery(self.camera, Path(self.folder.name) / 'gallery')
        with patch('u1_camera.moon') as moon:
            gallery.change('light', {'enabled': True})
            moon.assert_called_once_with('/printer/gcode/script', {'script': 'SET_LED LED=cavity_led WHITE=1'})
        with self.assertRaises(ValueError): gallery.change('light', {'enabled': 'SET_PIN'})

    def test_telegram_test_takes_new_lit_frame_and_restores_light(self):
        gallery = CameraGallery(self.camera, Path(self.folder.name) / 'gallery')
        gallery.capture = Mock(return_value={'id': 'new-frame'})
        from pc_features import Features
        services = Features(gallery.folder.parent)
        services.gallery = gallery
        services.installed.update(('camera', 'telegram'))
        services.telegram = Mock()
        def moon(path, payload=None):
            if 'led%20' in path: return {'status': {'led cavity_led': {'color_data': [[0, 0, 0, 0]]}}}
            if 'print_stats' in path: return {'status': {'print_stats': {'filename': 'model.gcode'}}}
            return {}
        with patch('u1_camera.moon', side_effect=moon) as api, patch('u1_camera.time.time', return_value=100):
            services.change('telegram_test', {'caption': 'Test photo'})
        gallery.capture.assert_called_once_with(filename='model.gcode', after=101.2)
        services.telegram.test.assert_called_once_with({'id': 'new-frame'}, 'Test photo')
        scripts=[call.args[1]['script'] for call in api.call_args_list if len(call.args)>1]
        self.assertEqual(scripts,['SET_LED LED=cavity_led WHITE=1','SET_LED LED=cavity_led WHITE=0.000000'])

    def test_capture_failure_still_restores_original_brightness(self):
        gallery = CameraGallery(self.camera, Path(self.folder.name) / 'gallery')
        gallery.capture = Mock(side_effect=ValueError('No fresh frame'))
        def moon(path, payload=None):
            if 'led%20' in path: return {'status': {'led cavity_led': {'color_data': [[0, 0, 0, .4]]}}}
            if 'print_stats' in path: return {'status': {'print_stats': {'filename': ''}}}
            return {}
        with patch('u1_camera.moon', side_effect=moon) as api:
            with self.assertRaises(ValueError): gallery.capture_lit()
        self.assertEqual(api.call_args.args[1]['script'],'SET_LED LED=cavity_led WHITE=0.400000')


if __name__ == '__main__': unittest.main()
