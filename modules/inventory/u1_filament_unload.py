"""U1 filament unloading through the stock, tool-aware AUTO_FEEDING macro."""

from threading import RLock, Thread
import logging
import time
import uuid

from pc_services import DRYER_IDLE, drying_recorded
from pc_filament_checks import QUERY, loaded, require_idle, signature


FEEDERS = ('filament_feed left', 'filament_feed right')
HEATERS = ('heater_bed', 'extruder', 'extruder1', 'extruder2', 'extruder3')
IDLE_ERROR = 'Выгрузка доступна только на свободном принтере без ошибок, сушки и активного нагрева.'
HEAD_ERROR = 'Штатная выгрузка головки {p0} недоступна. Проверьте филамент и податчик.'
FLEX_ERROR = 'Гибкий филамент из головки {p0} выгружайте вручную с экрана принтера.'


class FilamentUnload:
    def __init__(self, api, execute, no_dryer_folder=None):
        self.no_dryer_folder = no_dryer_folder
        self.api = api
        self.execute = execute
        self.lock = RLock()
        self.plans = {}
        self.job = {'state': 'idle', 'heads': [], 'completed': [], 'current': None, 'message': ''}

    def state(self):
        with self.lock:
            return self.job.copy()

    @property
    def active(self):
        return self.state()['state'] == 'unloading'

    def snapshot(self):
        return self.api(QUERY + '&heater_bed&virtual_sdcard=is_active&u1_dryer=state')['status']

    def dryer_idle(self, status):
        if 'u1_dryer' in status:
            dryer = status['u1_dryer']
            return isinstance(dryer, dict) and dryer.get('state') in DRYER_IDLE
        if self.no_dryer_folder is None or drying_recorded(self.no_dryer_folder):
            return False
        objects = self.api('/printer/objects/list').get('objects')
        return isinstance(objects, list) and 'print_stats' in objects and 'u1_dryer' not in objects

    def status(self):
        status = self.snapshot()
        try:
            require_idle(status)
        except ValueError as error:
            raise ValueError(IDLE_ERROR) from error
        if (status.get('virtual_sdcard', {}).get('is_active') is not False
                or not self.dryer_idle(status)
                or any(status.get(heater, {}).get('target') != 0 for heater in HEATERS)):
            raise ValueError(IDLE_ERROR)
        return status

    @staticmethod
    def feeder(status, slot):
        channels = [status.get(module, {}).get(f'extruder{slot}') for module in FEEDERS]
        matches = [channel for channel in channels if isinstance(channel, dict)]
        return matches[0] if len(matches) == 1 else {}

    def verify_head(self, status, slot):
        task = status.get('print_task_config', {})
        types = task.get('filament_type', [])
        material = types[slot].strip().upper() if len(types) > slot and isinstance(types[slot], str) else ''
        if material.startswith(('TPU', 'TPE')) or 'FLEX' in material:
            raise ValueError(FLEX_ERROR.format(p0=slot + 1))
        feeder = self.feeder(status, slot)
        if (not material or material == 'NONE' or not loaded(status, slot)
                or feeder.get('module_exist') is not True or feeder.get('disable_auto') is not False
                or feeder.get('channel_error') != 'ok' or feeder.get('channel_error_state') != 'none'):
            raise ValueError(HEAD_ERROR.format(p0=slot + 1))
        return signature(status, slot)

    def prepare(self, target):
        if target != 'all' and (type(target) is not int or target not in range(4)):
            raise ValueError('Выберите головку для выгрузки.')
        with self.lock:
            if self.active or self.execute is None:
                raise ValueError('Выгрузка уже выполняется или недоступна.')
            status = self.status()
            commands = self.api('/printer/objects/query?gcode=commands')['status']['gcode']['commands']
            if not {'AUTO_FEEDING', 'FEED_AUTO', 'INNER_FILAMENT_UNLOAD'} <= commands.keys():
                raise ValueError('Эта прошивка не поддерживает штатную выгрузку из Print Companion.')
            heads = [slot for slot in range(4) if loaded(status, slot)] if target == 'all' else [target]
            if not heads:
                raise ValueError('В головках нет филамента.')
            signatures = [self.verify_head(status, slot) for slot in heads]
            now = time.monotonic()
            self.plans = {key: value for key, value in self.plans.items() if value[0] > now}
            ident = uuid.uuid4().hex
            self.plans[ident] = (now + 60, heads, signatures)
            return {'planId': ident, 'heads': [slot + 1 for slot in heads]}

    def start(self, ident):
        with self.lock:
            if self.active or self.execute is None:
                raise ValueError('Выгрузка уже выполняется или недоступна.')
            plan = self.plans.pop(ident, None) if isinstance(ident, str) else None
            if plan is None or plan[0] < time.monotonic():
                raise ValueError('Подтверждение выгрузки устарело. Откройте его снова.')
            _, heads, signatures = plan
            status = self.status()
            if [self.verify_head(status, slot) for slot in heads] != signatures:
                raise ValueError('Филамент изменился после подтверждения.')
            self.plans.clear()
            self.job = {'state': 'unloading', 'heads': [slot + 1 for slot in heads],
                        'completed': [], 'current': None, 'message': ''}
            Thread(target=self.run, args=(heads, signatures), daemon=True).start()
            return self.state()

    def update(self, **fields):
        with self.lock:
            self.job = {**self.job, **fields}

    def wait_for_head(self, slot):
        deadline = time.monotonic() + 30
        sensor_name = f'filament_motion_sensor e{slot}_filament'
        heated_tool = 'extruder' if slot == 0 else f'extruder{slot}'
        while time.monotonic() < deadline:
            status = self.snapshot()
            machine = status.get('machine_state_manager', {})
            feeder = self.feeder(status, slot)
            sensor = status.get(sensor_name, {})
            if (status.get('webhooks', {}).get('state') != 'ready'
                    or status.get('print_stats', {}).get('state') not in ('standby', 'complete', 'cancelled')
                    or status.get('virtual_sdcard', {}).get('is_active') is not False
                    or status.get('exception_manager', {}).get('exceptions', [True])
                    or not self.dryer_idle(status)
                    or machine.get('main_state') not in (0, 'IDLE', 10, 'AUTO_UNLOAD')
                    or machine.get('action_code') not in (0, 'IDLE', 640, 'AUTO_UNLOADING')
                    or any(status.get(heater, {}).get('target') != 0 for heater in HEATERS if heater != heated_tool)
                    or feeder.get('channel_error') != 'ok' or feeder.get('channel_state') == 'unload_fail'
                    or sensor.get('enabled') is not True):
                raise ValueError(HEAD_ERROR.format(p0=slot + 1))
            channel_finished = feeder.get('channel_state') in ('unload_finish', 'wait_insert', 'preload_finish')
            idle = (machine.get('main_state') in (0, 'IDLE') and machine.get('action_code') in (0, 'IDLE')
                    and status.get('idle_timeout', {}).get('state') in ('Idle', 'Ready')
                    and status.get(heated_tool, {}).get('target') == 0)
            if channel_finished and idle and sensor.get('filament_detected') is False:
                return
            time.sleep(0.5)
        raise TimeoutError(HEAD_ERROR.format(p0=slot + 1))

    def run(self, heads, signatures):
        for slot, expected in zip(heads, signatures):
            number = slot + 1
            self.update(current=number)
            try:
                if self.verify_head(self.status(), slot) != expected:
                    raise ValueError('Филамент изменился после подтверждения.')
                self.execute(f'AUTO_FEEDING EXTRUDER={slot} UNLOAD=1')
                self.wait_for_head(slot)
            except Exception:
                logging.exception('Native unload was not confirmed for U1 head %d', number)
                self.update(state='error', message='Выгрузка головки {p0} не подтверждена. Проверьте экран принтера.'.format(p0=number))
                return
            self.update(completed=[*self.state()['completed'], number])
        self.update(state='completed', current=None)
