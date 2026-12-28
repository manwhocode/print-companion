"""Stock U1 readiness and filament checks for loading, calibration and print preparation."""
QUERY = '/printer/objects/query?webhooks&print_stats&idle_timeout&machine_state_manager&exception_manager&print_task_config&purifier&extruder&extruder1&extruder2&extruder3&filament_feed%20left&filament_feed%20right&filament_motion_sensor%20e0_filament&filament_motion_sensor%20e1_filament&filament_motion_sensor%20e2_filament&filament_motion_sensor%20e3_filament'


def loaded(status, slot):
    sensor = status.get('filament_motion_sensor e%d_filament' % slot, {})
    return sensor.get('enabled') is True and sensor.get('filament_detected') is True


def reason(status, slot):
    types = status.get('print_task_config', {}).get('filament_type', [])
    material = types[slot].strip().upper() if len(types) > slot else ''
    if material == 'TPU' and loaded(status, slot):
        return ''
    feeder = status.get('filament_feed left' if slot < 2 else 'filament_feed right', {}).get('extruder%d' % slot, {})
    if not feeder.get('module_exist') or feeder.get('filament_detected') is not True:
        return 'Нет филамента в головке или податчике' if material == 'TPU' else 'Нет филамента в податчике'
    if not material or material == 'NONE':
        return 'Укажите материал филамента'
    if not loaded(status, slot):
        if feeder.get('disable_auto') is not False:
            return 'Требуется ручная загрузка в головку'
        if feeder.get('channel_error') != 'ok' or feeder.get('channel_error_state') != 'none':
            return 'Сначала устраните ошибку податчика'
        if feeder.get('channel_state') not in ('preload_finish', 'load_finish'):
            return 'Податчик ещё не готов к загрузке'
    return ''


def require_idle(status, cover=False):
    machine = status.get('machine_state_manager', {})
    if (status.get('webhooks', {}).get('state') != 'ready' or status.get('print_stats', {}).get('state') not in ('standby', 'complete', 'cancelled') or
            status.get('idle_timeout', {}).get('state') not in ('Idle', 'Ready') or machine.get('main_state') not in (0, 'IDLE') or
            machine.get('action_code') not in (0, 'IDLE') or status.get('exception_manager', {}).get('exceptions', [True])):
        raise ValueError('Калибровка доступна только на свободном принтере без активных ошибок.')
    if cover and status.get('purifier', {}).get('power_detected') is not True:
        raise ValueError('Пропал сигнал подключения верхнего кожуха. Очередь остановлена; проверьте кожух и его подключение.')


def signature(status, slot):
    task = status['print_task_config']
    return [task['filament_type'][slot], task['filament_color_rgba'][slot]]
