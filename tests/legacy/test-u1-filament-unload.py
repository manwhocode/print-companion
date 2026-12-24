"""Verify the unload queue without sending printer commands."""
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch

from u1_filament_unload import FilamentUnload, HEATERS


class Printer:
    def __init__(self):
        self.commands = []
        self.fail_at = None
        self.status = {
            'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
            'idle_timeout': {'state': 'Idle'}, 'machine_state_manager': {'main_state': 0, 'action_code': 0},
            'exception_manager': {'exceptions': []}, 'virtual_sdcard': {'is_active': False},
            'u1_dryer': {'state': 'idle'},
            'print_task_config': {'filament_type': ['PLA'] * 4, 'filament_color_rgba': ['FFFFFFFF'] * 4},
            **{name: {'target': 0} for name in HEATERS},
        }
        for slot in range(4):
            self.status[f'filament_motion_sensor e{slot}_filament'] = {'enabled': True, 'filament_detected': slot != 1}
            module = 'filament_feed left' if slot < 2 else 'filament_feed right'
            self.status.setdefault(module, {})[f'extruder{slot}'] = {
                'module_exist': True, 'disable_auto': False, 'channel_error': 'ok', 'channel_error_state': 'none',
                'channel_state': 'load_finish',
            }

    def api(self, path):
        if path.endswith('gcode=commands'):
            return {'status': {'gcode': {'commands': dict.fromkeys(('AUTO_FEEDING', 'FEED_AUTO', 'INNER_FILAMENT_UNLOAD'))}}}
        return {'status': deepcopy(self.status)}

    def execute(self, command):
        self.commands.append(command)
        slot = int(command.split('EXTRUDER=')[1][0])
        module = 'filament_feed left' if slot < 2 else 'filament_feed right'
        if slot != self.fail_at:
            self.status[f'filament_motion_sensor e{slot}_filament']['filament_detected'] = False
            self.status[module][f'extruder{slot}']['channel_state'] = 'unload_finish'
        else:
            self.status[module][f'extruder{slot}']['channel_state'] = 'unload_fail'


class InlineThread:
    def __init__(self, target, args, daemon):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


class FilamentUnloadTests(TestCase):
    def setUp(self):
        self.printer = Printer()
        self.unload = FilamentUnload(self.printer.api, self.printer.execute)

    @patch('u1_filament_unload.Thread', InlineThread)
    def test_all_unloads_loaded_heads_in_order_and_does_not_repeat(self):
        plan = self.unload.prepare('all')
        self.assertEqual(plan['heads'], [1, 3, 4])
        self.assertEqual(self.printer.commands, [])
        result = self.unload.start(plan['planId'])
        self.assertEqual(result['state'], 'completed')
        self.assertEqual(result['completed'], [1, 3, 4])
        self.assertEqual(self.printer.commands, [f'AUTO_FEEDING EXTRUDER={slot} UNLOAD=1' for slot in (0, 2, 3)])
        with self.assertRaises(ValueError):
            self.unload.start(plan['planId'])

    @patch('u1_filament_unload.Thread', InlineThread)
    def test_single_head_and_failed_batch_stops_before_next_head(self):
        result = self.unload.start(self.unload.prepare(2)['planId'])
        self.assertEqual(result['completed'], [3])
        self.printer.fail_at = 0
        with self.assertLogs(level='ERROR'):
            result = self.unload.start(self.unload.prepare('all')['planId'])
        self.assertEqual(result['state'], 'error')
        self.assertEqual(self.printer.commands, ['AUTO_FEEDING EXTRUDER=2 UNLOAD=1', 'AUTO_FEEDING EXTRUDER=0 UNLOAD=1'])

    @patch('u1_filament_unload.Thread', InlineThread)
    def test_terminal_dryer_states_allow_unload_through_completion(self):
        for state, target in [('completed', 'all'), ('cancelled', 0)]:
            p = Printer()
            p.status['u1_dryer']['state'] = state
            unload = FilamentUnload(p.api, p.execute)
            self.assertEqual(unload.start(unload.prepare(target)['planId'])['state'], 'completed')

    def test_omitted_dryer_requires_clean_record_and_object_list(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        del self.printer.status['u1_dryer']
        objects = ['print_stats']
        def api(path):
            return {'objects':objects} if path == '/printer/objects/list' else self.printer.api(path)
        with TemporaryDirectory() as tmp:
            unload = FilamentUnload(api, self.printer.execute, Path(tmp))
            self.assertEqual(unload.prepare(0)['heads'], [1])
            objects.append('u1_dryer')
            with self.assertRaises(ValueError):
                unload.prepare(0)
            objects.pop()
            path = Path(tmp)/'drying/state.json'
            path.parent.mkdir()
            path.write_text('{"state":"interrupted"}')
            with self.assertRaises(ValueError):
                unload.prepare(0)
        self.assertEqual(self.printer.commands, [])

    def test_unknown_or_active_dryer_stays_blocked(self):
        for state in ('running', 'heating', 'cooling', 'starting', 'paused', 'interrupted', 'unknown', None):
            self.printer.status['u1_dryer'] = {'state': state}
            with self.assertRaises(ValueError):
                self.unload.prepare('all')
        del self.printer.status['u1_dryer']
        with self.assertRaises(ValueError):
            self.unload.prepare(0)
        self.assertEqual(self.printer.commands, [])

    def test_printing_or_flexible_material_refused_without_commands(self):
        plan = self.unload.prepare(0)
        self.printer.status['print_stats']['state'] = 'printing'
        with self.assertRaises(ValueError):
            self.unload.start(plan['planId'])
        self.printer.status['print_stats']['state'] = 'standby'
        self.printer.status['print_task_config']['filament_type'][0] = 'TPU'
        with self.assertRaises(ValueError):
            self.unload.prepare('all')
        self.assertEqual(self.printer.commands, [])

    @patch('u1_filament_unload.Thread', InlineThread)
    def test_waits_until_klipper_returns_to_ready_before_next_head(self):
        def finish_with_motion(command):
            self.printer.execute(command)
            self.printer.status['idle_timeout']['state'] = 'Printing'

        def settle(seconds):
            self.assertEqual(seconds, 0.5)
            self.printer.status['idle_timeout']['state'] = 'Ready'

        self.unload.execute = finish_with_motion
        plan = self.unload.prepare('all')
        with patch('u1_filament_unload.time.sleep', side_effect=settle) as delay:
            result = self.unload.start(plan['planId'])
        self.assertEqual(result['state'], 'completed')
        self.assertEqual(result['completed'], [1, 3, 4])
        self.assertEqual(delay.call_count, 3)

    @patch('u1_filament_unload.Thread', InlineThread)
    def test_real_print_started_during_wait_stops_the_queue(self):
        def finish_and_begin_print(command):
            self.printer.execute(command)
            self.printer.status['print_stats']['state'] = 'printing'
            self.printer.status['virtual_sdcard']['is_active'] = True

        self.unload.execute = finish_and_begin_print
        with self.assertLogs(level='ERROR'):
            result = self.unload.start(self.unload.prepare('all')['planId'])
        self.assertEqual(result['state'], 'error')
        self.assertEqual(self.printer.commands, ['AUTO_FEEDING EXTRUDER=0 UNLOAD=1'])


if __name__ == '__main__':
    main()
