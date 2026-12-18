"""Cross-feature exclusions. Run before dispatch for every transport."""
from pc_services import calibrating
import json


def require_allowed(self, operation, payload):
    if operation == 'dryer_action' and payload.get('action') in ('cancel','pause'):
        return  # Removing heat must remain possible during an interlock.
    if operation.startswith('quiet_'):
        operation = 'feeder_' + operation[6:]
    if operation in (
            'dryer_action', 'night_configure', 'timed_pause_arm', 'schedule_arm', 'print_player_start',
            'recovery_resume', 'bed_calibration_start', 'vibration_calibration_start', 'calibration_run_start',
            'feeder_apply', 'feeder_restart_check', 'import') and self.filament_unload.active:
        raise ValueError('Дождитесь завершения выгрузки филамента.')
    machine_calibration = operation in (
        'bed_calibration_prepare', 'bed_calibration_start',
        'vibration_calibration_prepare', 'vibration_calibration_start',
    )
    exclusive = machine_calibration or operation in (
        'calibration_run_start', 'feeder_apply', 'feeder_restart_check', 'import'
    )
    night_start = operation == 'night_configure' and payload.get('mode') != 'off'
    if exclusive or night_start:
        state_file = self.folder / 'drying' / 'state.json'
        if state_file.exists() and json.loads(state_file.read_text()).get('state') in ('heating', 'running', 'paused'):
            if night_start:
                raise ValueError('Ночной режим недоступен во время сушки.')
            raise ValueError('Сначала отмените сушку.')
    if (exclusive or operation in ('schedule_prepare', 'schedule_arm')) and self.timed_pause.active:
        raise ValueError('Сначала отмените таймер продолжения печати.')
    if exclusive and self.scheduler.active:
        raise ValueError('Сначала отмените отложенный запуск.')
    if operation in ('feeder_prepare', 'feeder_apply', 'feeder_restart_check', 'import') and calibrating(self):
        raise ValueError('Дождитесь завершения очереди калибровки.')
