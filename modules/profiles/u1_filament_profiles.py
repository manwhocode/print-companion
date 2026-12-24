"""Additive U1 print-file profiles. Stock files and manual heater commands are unchanged.

Only known Orca print temperatures are substituted in virtual-SD file commands.
The original file, byte offsets, cleanup temperatures and heater-off commands stay intact.
"""
import copy
import hashlib
import inspect
import json
import logging
import math
import os
import re
import secrets

NUMBER = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
BED_KEYS = {'Textured PEI Plate': 'textured_plate_temp', 'Smooth PEI Plate': 'hot_plate_temp',
            'High Temp Plate': 'hot_plate_temp', 'Engineering Plate': 'eng_plate_temp',
            'Cool Plate': 'cool_plate_temp', 'Graphic Effect Plate': 'textured_plate_temp',
            'Textured Cool Plate': 'textured_cool_plate_temp', 'Supertack Plate': 'supertack_plate_temp'}


def numeric(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Некорректная температура или K в библиотеке.')
    return value


def command(line):
    return line.split(';', 1)[0].strip()


def parameter(line, key, default=None):
    matches = re.findall(r'(?:^|\s)' + re.escape(key) + r'\s*(' + NUMBER + r')(?=\s|$)', command(line), re.I)
    if len(matches) > 1:
        raise ValueError('Повторяющийся параметр ' + key)
    return float(matches[0]) if matches else default


def replace_number(line, key, value, extended=False):
    separator = '=' if extended else r'\s*'
    pattern = r'(?i)(?<!\S)(' + re.escape(key) + separator + r')' + NUMBER + r'(?=\s|$)'
    body, sep, comment = line.partition(';')
    body, count = re.subn(pattern, lambda match: match.group(1) + format(value, '.9g'), body)
    if count != 1:
        raise ValueError('Неподдерживаемый формат параметра ' + key)
    return body + sep + comment


def vector(metadata, key):
    raw = metadata.get(key)
    if raw is None:
        raise ValueError('В G-code отсутствует поле ' + key)
    values = [float(value.strip()) for value in re.split(r'[,;]', raw)]
    if not values or any(not math.isfinite(value) for value in values):
        raise ValueError('Неверный профиль слайсера: ' + key)
    return values


def is_temperature_test(path, header):
    return (b'; PC_CALIBRATED temp' in header or b'temperature_tower' in header.lower()
            or os.path.basename(path).lower().startswith(('pc-temp', 'pc-quadtemp', 'temperature_tower')))


def profile_snapshot(data, pressure, temperatures):
    """Freeze only settings for assigned spools. Never retain usage history or labels."""
    inventory = data['inventory']
    heads = tuple(inventory['heads'])
    assigned = set(heads) - {None}
    individual = bool(inventory.get('individualCalibration'))
    def select(item, use_calibration):
        result = {key: item[key] for key in ('material', 'hex') if key in item}
        if temperatures:
            for key in ('nozzleTemperature', 'bedTemperature'):
                if key in item:
                    result[key] = item[key]
        if pressure and use_calibration and 'pressureAdvance' in (item.get('calibration') or {}):
            result['pressureAdvance'] = item['calibration']['pressureAdvance']
        return result
    spools = {spool['id']: (spool['colorId'], select(spool, individual))
              for spool in inventory['spools'] if spool['id'] in assigned}
    linked = {color_id for color_id, _ in spools.values()}
    colors = {color['id']: select(color, not individual)
              for color in data['library']['entries'] if color['id'] in linked}
    return heads, spools, colors


# PROFILE_POLICIES


class PrintPlan(PressureAdvancePlan):
    def __init__(self, data, task, path, nozzle_max=300, bed_max=100, pressure=True, temperatures=True):
        self.pressure = pressure
        self.temperatures = temperatures
        self.heads, self.spools, self.colors = profile_snapshot(data, pressure, temperatures)
        self.nozzle_max, self.bed_max = nozzle_max, bed_max
        self.printing = False
        self.ended = False
        self.fresh_k = {}
        self.prime_offset = None
        metadata = {}
        self.used = []
        self.enabled = False
        self.bed_baseline = set()
        # Unconfigured libraries must not impose any new G-code requirements.
        keys = {'nozzleTemperature', 'bedTemperature', 'pressureAdvance'}
        self.potential = any(keys.intersection(spool) or keys.intersection(self.colors.get(color_id, {}))
                             for color_id, spool in self.spools.values())
        if not self.potential:
            return
        with open(path, 'rb') as source:
            size = os.fstat(source.fileno()).st_size
            prefix = source.read(min(size, 512 * 1024))
            if is_temperature_test(path, prefix[:4096]):
                self.temperatures = False
                if not any('pressureAdvance' in spool or 'pressureAdvance' in self.colors.get(color_id, {})
                           for color_id, spool in self.spools.values()):
                    return
            source.seek(max(0, size - 256 * 1024))
            footer = source.read().decode('utf-8', errors='replace')
        for line in footer.splitlines():
            match = re.fullmatch(r';\s*([^=]+?)\s*=\s*(.*?)\s*', line)
            if match:
                metadata[match.group(1).strip()] = match.group(2)
        weights = vector(metadata, 'filament used [g]')
        self.used = [index for index, weight in enumerate(weights) if weight > 0]
        if not self.used:
            raise ValueError('Не удалось определить используемые филаменты в G-code.')
        self.nozzle = vector(metadata, 'nozzle_temperature')
        self.initial = vector(metadata, 'nozzle_temperature_initial_layer')
        self.mapping(task)
        resolved = self.resolve(task)
        self.enabled = any(profile for profile in resolved.values())
        if not self.enabled:
            return
        if not re.search(rb'; generated by (?:Snapmaker Orca|OrcaSlicer) ', prefix[:4096]):
            raise ValueError('Профили поддерживают G-code Snapmaker Orca/OrcaSlicer с сохранёнными настройками. Исходный файл не изменён.')
        # Identify the last print-temperature wait before the first explicit purge.
        # Cleaning waits are never selected just because they have the same S value.
        position, candidate, first_extrusion = 0, None, False
        candidate_line, scan_active = '', self.mapping(task)[self.used[0]]
        for raw in prefix.splitlines(keepends=True):
            line = raw.decode('utf-8', errors='strict').rstrip('\r\n')
            body = command(line)
            tool = re.match(r'^T(\d+)(?:\s|$)', body, re.I)
            if tool:
                scan_active = self.physical(int(tool.group(1)), task, parameter(line, 'A', 1) == 0)
            if re.match(r'^M109(?:\s|$)', body, re.I):
                candidate = position
                candidate_line = line
                specified = parameter(line, 'T')
                candidate_head = scan_active if specified is None else self.physical(int(specified), task, parameter(line, 'A', 1) == 0)
            if re.match(r'^G[01](?:\s|$)', body, re.I) and (parameter(line, 'E', 0) or 0) > 0:
                first_extrusion = True
                self.prime_offset = candidate
                break
            if line.strip() == ';LAYER_CHANGE':
                break
            position += len(raw)
        if not first_extrusion or self.prime_offset is None:
            raise ValueError('Не удалось безопасно определить окончание очистки и начало печати. Нагрев не запущен.')
        expected = {values[index] for index in self.used if self.mapping(task)[index] == candidate_head for values in (self.nozzle, self.initial)}
        if parameter(candidate_line, 'S') not in expected:
            raise ValueError('Температура перед стартовой линией не совпадает с профилем слайсера. Автоматическая замена невозможна.')
        if any('bedTemperature' in profile for profile in resolved.values()):
            key = BED_KEYS.get(metadata.get('curr_bed_type'))
            if key is None:
                raise ValueError('Неизвестный тип стола в G-code. Оставьте температуру стола пустой или выберите поддерживаемую пластину в слайсере.')
            self.bed_baseline.update(vector(metadata, key))
            self.bed_baseline.update(vector(metadata, key + '_initial_layer'))
            self.bed_baseline.update(vector(metadata, 'first_layer_bed_temperature'))
        self.resolve(task)

    def mapping(self, task):
        table = task.get('extruder_map_table', [])
        if any(index >= len(table) or type(table[index]) is not int or table[index] not in range(4) or
               index >= len(self.nozzle) or index >= len(self.initial) for index in self.used):
            raise ValueError('Неизвестная карта головок U1 или неполные температуры слайсера.')
        return table

    def resolve(self, task):
        table = self.mapping(task)
        result = {}
        for head in {table[index] for index in self.used}:
            entry = self.spools.get(self.heads[head])
            profile = {}
            if entry:
                color_id, spool = entry
                color = self.colors.get(color_id, {})
                if self.temperatures:
                    for key, low, high in (('nozzleTemperature', 150, min(300, self.nozzle_max)), ('bedTemperature', 20, min(100, self.bed_max))):
                        source = spool if key in spool else color
                        if key in source:
                            profile[key] = numeric(source[key], low, high)
                calibration = spool if 'pressureAdvance' in spool else color
                if self.pressure and 'pressureAdvance' in calibration:
                    profile['pressureAdvance'] = numeric(calibration['pressureAdvance'], 0, 1)
                if profile and (spool['material'] != task['filament_type'][head] or
                                spool['hex'].lstrip('#').upper() != task['filament_color_rgba'][head][:6].upper() or
                                (color and (color['material'] != spool['material'] or color['hex'].upper() != spool['hex'].upper()))):
                    raise ValueError('Головка %d: привязанная катушка не совпадает с материалом/цветом принтера. Проверьте назначение катушки.' % (head + 1))
            result[head] = profile
        beds = {profile['bedTemperature'] for profile in result.values() if 'bedTemperature' in profile}
        if len(beds) > 1:
            raise ValueError('У используемых катушек разные температуры общего стола. Укажите одинаковую температуру или оставьте её пустой для слайсера.')
        return result

    def physical(self, logical, task, direct=False):
        if type(logical) is not int or logical < 0:
            raise ValueError('Неверный номер головки в G-code.')
        if direct:
            if logical not in range(4):
                raise ValueError('Неверный номер физической головки.')
            return logical
        table = self.mapping(task)
        if logical >= len(table) or table[logical] not in range(4):
            raise ValueError('Неизвестный номер головки в G-code.')
        return table[logical]

    def rewrite(self, line, position, task, active):
        if not self.enabled or self.ended:
            return line
        body = command(line)
        if re.match(r'^(?:PRINT_END|INNER_PRINT_END|END_PRINT)(?:\s|$)', body, re.I):
            self.ended = True
            return line
        if position == self.prime_offset:
            self.printing = True
        code = body.split(None, 1)[0].upper() if body else ''
        if code not in ('M104', 'M109', 'M140', 'M190', 'SET_PRESSURE_ADVANCE'):
            return line
        if not (self.pressure if code == 'SET_PRESSURE_ADVANCE' else self.temperatures):
            return line
        profiles = self.resolve(task)
        if code == 'SET_PRESSURE_ADVANCE':
            return self.rewrite_k(line, body, profiles, active) if self.printing else line
        target = parameter(line, 'S')
        if target is None or target <= 0:
            return line
        if code in ('M140', 'M190'):
            values = {profile['bedTemperature'] for profile in profiles.values() if 'bedTemperature' in profile}
            if values and target in self.bed_baseline:
                return replace_number(line, 'S', next(iter(values)))
        elif self.printing:
            logical = parameter(line, 'T')
            head = active if logical is None else self.physical(int(logical), task, parameter(line, 'A', 1) == 0)
            baseline = {values[index] for index in self.used if self.mapping(task)[index] == head for values in (self.nozzle, self.initial)}
            value = profiles.get(head, {}).get('nozzleTemperature')
            if value is not None and target in baseline:
                return replace_number(line, 'S', value)
        return line


class _Controls:
    """Typed fields for the existing guards. No user-provided G-code."""
    def __init__(self, data):
        self.data = data

    def get(self, name, default=None):
        value = self.data.get(name.lower(), default)
        if not isinstance(value, str):
            raise ValueError('Expected string')
        return value

    def get_int(self, name, default):
        value = self.data.get(name.lower(), default)
        if type(value) is not int:
            raise ValueError('Expected integer')
        return value

    def get_float(self, name, default):
        value = self.data.get(name.lower(), default)
        if type(value) not in (int,float) or not math.isfinite(value):
            raise ValueError('Expected finite number')
        return value

    error = ValueError

    def respond_info(self, message):
        raise ValueError(message)


def _apply_control(controller, fields):
    if not controller or not isinstance(fields,dict):
        raise ValueError('Unavailable')
    args = _Controls(fields)
    mode = args.get('mode')
    if mode != 'heat' and not getattr(controller, 'motion_enabled', True):
        raise ValueError('Motion control unavailable')
    if not re.fullmatch('[a-f0-9]{24}',args.get('job')) or args.get('job') != controller.job:
        raise ValueError('Job changed')
    if mode in ('print','travel'):
        required = {'mode','job','delta','previous'}
    elif mode == 'heat':
        required = {'mode','job','zone','head','from','locked','action'}
    elif mode in ('arm','boost'):
        required = {'mode','job','head','limit','temp'}
    elif mode == 'heads':
        required = {'mode','job','heads'}
        if 'turbo' in fields:
            if fields['turbo'] is not True:
                raise ValueError('Invalid turbo selection')
            required.add('turbo')
    elif mode == 'normal':
        required = {'mode','job'}
    else:
        raise ValueError('Unsupported adjustment')
    if mode in ('heads','arm','boost') and 'surfaces' in fields:
        if type(fields['surfaces']) is not int or fields['surfaces'] not in range(4):
            raise ValueError('Invalid boost surfaces')
        required.add('surfaces')
    if set(fields) != required:
        raise ValueError('Invalid fields')
    mutex = controller.gcode.get_mutex()
    if mutex.test() or controller.vsd.cmd_from_sd:
        # A long U1 preparation macro can own the command mutex for minutes.
        # Only queue a validated selection. No motion is changed in this callback.
        if mode == 'heads' and controller.vsd.cmd_from_sd:
            controller.arm_heads(fields, defer=True)
        elif mode == 'normal' and controller.queued_heads:
            controller.queued_heads = None
        else:
            raise ValueError('Printer busy')
        return dict(controller.status(), directControls=True)
    with mutex:
        if controller.vsd.cmd_from_sd or controller.job != args.get('job'):
            raise ValueError('Job changed')
        if mode=='heads':
            controller.arm_heads(fields)
        elif mode=='heat':
            if args.get('zone') not in ('bed','nozzle') or args.get('action') not in ('up','down','lock','unlock'):
                raise ValueError('Invalid heat adjustment')
            controller.change_heat(args)
        else:
            if mode in ('print','travel') and (controller.factors[mode]!=args.get_int('previous',-1)
                    or (mode=='print' and controller.boost)):
                raise ValueError('Speed changed')
            controller.adjust(args)
        return dict(controller.status(), directControls=True)


class ProfileController(PressureAdvanceController):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.data_file = config.get('data_file', '/userdata/bespok3d/var/lib/print-companion-accounting/filament-ui-data/current.json')
        self.plan = None
        self.status = {'version': 1, 'state': 'ready', 'message': '', 'heads': {}}
        self.pending = None
        self.split_speed = None
        self.direct_controls = False
        self.pressure_supported = False
        self.temperature_supported = False
        self.printer.register_event_handler('klippy:ready', self.connect)
        try:
            hooks=self.printer.lookup_object('webhooks')
            hooks.register_endpoint('control/print_companion', self.direct_adjust)
            self.direct_controls = True
        except Exception:
            logging.warning('Print Companion: direct controls unavailable')

    def direct_adjust(self, request):
        try:
            if self.printer.is_shutdown():
                raise ValueError('Not ready')
            status=_apply_control(self.split_speed, request.get_raw_parameters())
        except Exception:
            request.send({'state':'rejected'})
            return
        request.send({'state':'success','speed':status})

    def connect(self):
        self.vsd = self.printer.lookup_object('virtual_sdcard')
        self.gcode = self.printer.lookup_object('gcode')
        self.task = self.printer.lookup_object('print_task_config')
        self.toolhead = self.printer.lookup_object('toolhead')
        self.split_speed = SplitPrintSpeed.attach(self.printer, self.task, self.toolhead)
        self.bind()

    def get_status(self, eventtime=None):
        value = copy.deepcopy(self.status)
        value['capabilities'] = dict(pressureAdvance=self.pressure_supported,
                                     temperatures=self.temperature_supported,
                                     motion=bool(self.split_speed and self.split_speed.motion_enabled))
        if self.split_speed is not None:
            value['split_speed'] = dict(self.split_speed.status(), directControls=self.direct_controls)
        return value

    def prepare_file(self):
        if self.vsd.work_timer is not None:
            return
        if self.vsd.current_file is None:
            return
        # A spool can change during a pause without a new T command. Recheck
        # the active head on its first eligible move, keeping the other limits.
        if self.vsd.file_position != 0 and self.split_speed is not None:
            self.split_speed.checked_head = None
        if self.vsd.file_position == 0:
            if self.split_speed is not None:
                self.split_speed.start(self.vsd.current_file)
            self.plan, self.pending = None, None
            try:
                if os.path.exists(os.path.join(os.path.dirname(self.data_file), 'transaction.json')):
                    raise ValueError('Восстановление базы дополнения ещё не завершено.')
                with open(self.data_file, encoding='utf-8') as source:
                    raw = json.load(source)
                if raw.get('format') != 'u1-filament-data' or raw.get('version') != 1:
                    raise ValueError('Неизвестная версия базы профилей.')
                config = self.printer.lookup_object('configfile').get_status(0)['settings']
                maximum = min(config[name]['max_temp'] for name in ('extruder', 'extruder1', 'extruder2', 'extruder3'))
                self.plan = PrintPlan(raw['data'], self.task.get_status(), self.vsd.current_file.name,
                                      maximum, config['heater_bed']['max_temp'],
                                      pressure=self.pressure_supported, temperatures=self.temperature_supported)
                self.status = {'version': 1, 'state': 'prepared' if self.plan.enabled else 'ready', 'message': '',
                               'nativeCalibration': self.task.get_status().get('flow_calibrate') is True,
                               'heads': {str(head): value for head, value in self.plan.resolve(self.task.get_status()).items()} if self.plan.enabled else {}}
            except Exception as error:
                self.status = {'version': 1, 'state': 'error', 'message': str(error), 'heads': {}}
                raise self.printer.command_error('U1: ' + str(error))
        elif self.plan is None:
            self.status = {'version': 1, 'state': 'stock-recovery', 'message': 'Восстановление печати использует штатное сохранённое состояние U1.', 'heads': {}}
        return

    def active_head(self):
        name = self.toolhead.get_extruder().get_name()
        return int(name[8:] or 0)

    def process(self, line):
        result=self.profile_line(line)
        if self.split_speed is not None and self.split_speed.locks:
            return self.split_speed.locked_line(result)
        return result

    def profile_line(self, line):
        if self.split_speed is not None:
            line = self.split_speed.prepare(line)
        if self.plan is None or not self.plan.enabled or self.plan.ended:
            return line
        try:
            at_prime = self.vsd.file_position == self.plan.prime_offset
            if not at_prime and line.lstrip()[:1].upper() not in ('M','T','S','P','I','E'):
                return line
            code = command(line)
            interesting = at_prime or re.match(r'^(?:M104|M109|M140|M190|T\d+|SET_PRESSURE_ADVANCE|PRINT_END|INNER_PRINT_END|END_PRINT)(?:\s|$)', code, re.I)
            if not interesting:
                return line
            task = self.task.get_status()
            if at_prime or (self.plan.printing and re.match(r'^T\d+(?:\s|$)', code, re.I)):
                self.apply_k(task)
            result = self.plan.rewrite(line, self.vsd.file_position, task, self.active_head())
            if (self.split_speed is not None and self.split_speed.temperature_test and
                    re.match(r'^M(?:104|109|140|190)\s',code,re.I)):
                result=line
            self.status.update(state='active' if self.plan.printing and not self.plan.ended else ('finished' if self.plan.ended else 'prepared'),
                               nativeCalibration=task.get('flow_calibrate') is True,
                               heads={str(head): value for head, value in self.plan.resolve(task).items()})
            if result != line:
                self.gcode.respond_info('U1: ' + command(line) + ' → ' + command(result))
            return result
        except Exception as error:
            self.status.update(state='error', message=str(error))
            raise self.printer.command_error('U1: ' + str(error))
