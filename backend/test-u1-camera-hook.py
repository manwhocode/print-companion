import io,json,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from u1_camera_hook import CameraFinishHook

class Reactor:
    monotonic = staticmethod(time.monotonic)
    def pause(self, _): time.sleep(.001)

class HookTests(unittest.TestCase):
    def run_hook(self, enabled=True, fail=False):
        events=[]
        class Gcode:
            def register_command(self, name, handler):
                if handler is None: return lambda gcmd: events.append('stock_end')
            def run_script_from_command(self, command): events.append(command)
        class Stats:
            def get_status(self, _):return {'state':'printing','filename':'test.gcode'}
        class Led:
            def get_status(self, _):return {'color_data':[[0,0,0,0]]}
        class Toolhead:
            def wait_moves(self):events.append('wait_moves')
        class Printer:
            def register_event_handler(self,*args):pass
            def lookup_object(self,name):return {'gcode':Gcode(),'print_stats':Stats(),'led cavity_led':Led(),'toolhead':Toolhead()}[name]
            def get_reactor(self):return Reactor()
        class Config:
            def get_printer(self):return Printer()
        def capture(request, timeout):
            events.append('photo')
            self.assertIn('before',json.loads(request.data))
            if fail:raise OSError('camera offline')
            return io.BytesIO(b'{"id":"photo"}')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            (path/'settings.json').write_text(json.dumps({'finishPhoto':enabled}))
            (path/'hook.key').write_text('"test-key"')
            with patch('u1_camera_hook.FOLDER',path),patch('u1_camera_hook.urllib.request.urlopen',side_effect=capture):
                hook=CameraFinishHook(Config());hook.connect();hook.finish(object())
        return events,hook.status

    def test_waits_and_lights_photo_before_unchanged_stock_end(self):
        events,status=self.run_hook()
        self.assertEqual(events,['wait_moves','SET_LED LED=cavity_led WHITE=1','photo','SET_LED LED=cavity_led WHITE=0.000000','stock_end'])
        self.assertTrue(status['lastCapture'])

    def test_camera_failure_still_restores_light_and_finishes(self):
        events,status=self.run_hook(fail=True)
        self.assertEqual(events[-2:],['SET_LED LED=cavity_led WHITE=0.000000','stock_end'])
        self.assertFalse(status['lastCapture'])

    def test_disabled_has_no_camera_light_or_wait(self):
        events,_=self.run_hook(enabled=False)
        self.assertEqual(events,['stock_end'])

if __name__=='__main__':unittest.main()
