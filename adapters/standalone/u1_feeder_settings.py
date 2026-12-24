from pc_storage import atomic

def rewrite(data, swap12, swap34, preload_left=None, preload_right=None):
    if type(swap12) is not bool or type(swap34) is not bool:
        raise ValueError('Переключатели должны быть галочками.')
    current = inspect(data)
    source, found = entries(data)
    left = (0, 1) if swap12 else (1, 0)
    right = (3, 2) if swap34 else (2, 3)
    sequence = left + ((1, 0) if swap34 else (0, 1))
    desired = {(SECTIONS[0], 'filament_ch_1'): str(left[0]), (SECTIONS[0], 'filament_ch_2'): str(left[1]),
               (SECTIONS[1], 'filament_ch_1'): str(right[0]), (SECTIONS[1], 'filament_ch_2'): str(right[1]),
               (SECTIONS[2], 'variable_channel_sequence'): ','.join(map(str, sequence))}
    preload = {'preloadLeft': preload_left, 'preloadRight': preload_right}
    for field, length in preload.items():
        if length is None:
            continue
        if current[field] is None:
            raise ValueError('В printer.cfg отсутствует поле ' + PRELOAD + ' для этого податчика.')
        desired[(PRELOAD_FIELDS[field], PRELOAD)] = str(preload_value(length))
    edits = []
    for key, replacement in desired.items():
        value, begin, end = found[key]
        # Preserve the original formatting for unchanged values.
        parse = float if key[1] == PRELOAD else ast.literal_eval
        if parse(value) != parse(replacement):
            edits.append((begin, end, replacement))
    if not edits:
        return data
    for begin, end, replacement in sorted(edits, reverse=True):
        source = source[:begin] + replacement + source[end:]
    result = (b'\xef\xbb\xbf' if data.startswith(b'\xef\xbb\xbf') else b'') + source.encode('utf-8')
    after = inspect(result)
    if (after['swap12'] != swap12 or after['swap34'] != swap34 or
            any(after[field] != (current[field] if length is None else length) for field, length in preload.items())):
        raise ValueError('Проверка подготовленного printer.cfg не пройдена.')
    return result


def writable(path):
    try:
        info = path.lstat()
        if path.name != "printer.cfg" or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return False
        if os.name == 'posix':
            parent = path.parent.stat()
            group = parent.st_gid if parent.st_mode & stat.S_ISGID else os.getegid()
            if (not os.geteuid() or info.st_uid != os.geteuid() or info.st_gid != group
                    or info.st_mode & 0o7002 or not info.st_mode & stat.S_IWUSR):
                return False
        return os.access(path, os.W_OK) and os.access(path.parent, os.W_OK | os.X_OK)
    except OSError:
        return False


def write_checked(path, target, original):
    if not writable(path) or path.read_bytes() != original:
        raise PermissionError("printer.cfg changed or is read-only")
    atomic(path, target, stat.S_IMODE(path.stat().st_mode))

class FeederSettings:
    def __init__(self, api, folder, config='/home/lava/printer_data/config/printer.cfg'):
        self.api = api
        self.folder = Path(folder)
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.config = Path(config)
        self.instance = uuid.uuid4().hex

    def active(self):
        cfg = self.api('/printer/objects/query?configfile')['status']['configfile']['config']
        text = ''
        for section in SECTIONS:
            settings = cfg[section]
            text += '[' + section + ']\n' + ''.join(
                key + ': ' + str(settings[key]) + '\n'
                for key in KEYS[section] if key != PRELOAD or key in settings)
        return inspect(text.encode())

    def state(self):
        data = self.config.read_bytes()
        disk = inspect(data)
        try:
            running = self.active()
        except (KeyError, ValueError, OSError):
            running = None
        fields = ('swap12', 'swap34', *PRELOAD_FIELDS)
        active = {'active' + key[0].upper() + key[1:]: running[key] if running else None for key in fields}
        return {**disk, **active, 'canWrite': writable(self.config), 'factoryPreload': PRELOAD_FACTORY, 'minPreload': PRELOAD_MIN, 'maxPreload': PRELOAD_MAX,
                'pendingRestart': running is None or any(disk[key] != running[key] for key in fields)}

    def require_safe(self):
        if not writable(self.config):
            raise PermissionError("printer.cfg is read-only for Print Companion")
        names = 'webhooks&print_stats&idle_timeout&machine_state_manager&exception_manager&heater_bed&extruder&extruder1&extruder2&extruder3'
        status = self.api('/printer/objects/query?' + names)['status']
        machine = status.get('machine_state_manager', {})
        if (status.get('webhooks', {}).get('state') != 'ready' or status.get('print_stats', {}).get('state') not in ('standby', 'complete', 'cancelled') or
                status.get('idle_timeout', {}).get('state') not in ('Idle', 'Ready') or machine.get('main_state') not in (0, 'IDLE') or
                machine.get('action_code') not in (0, 'IDLE') or status.get('exception_manager', {}).get('exceptions', [True])):
            raise ValueError('Настройки применяются только на свободном принтере без ошибок.')
        if any(status.get(name, {}).get('target') != 0 for name in ('heater_bed', 'extruder', 'extruder1', 'extruder2', 'extruder3')):
            raise ValueError('Сначала выключите нагрев стола и всех головок.')
        self.active()

    def prepare(self, payload):
        self.require_safe()
        data = self.config.read_bytes()
        if sha(data) != payload.get('hash'):
            raise ValueError('printer.cfg изменился. Обновите настройки.')
        changes = {'swap12': payload.get('swap12'), 'swap34': payload.get('swap34'),
                   'preload_left': payload.get('preloadLeft'), 'preload_right': payload.get('preloadRight')}
        target = rewrite(data, **changes)
        ident = str(uuid.uuid4())
        plan = {'instance': self.instance, 'created': time.time(), 'before': sha(data), 'after': sha(target),
                'changes': changes}
        atomic(self.folder / (ident + '.plan'), json.dumps(plan).encode())
        return {'previewId': ident}

    def apply(self, payload):
        ident = payload.get('previewId', '')
        if not isinstance(ident, str) or not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', ident):
            raise ValueError('Неверный предпросмотр настроек.')
        plan = json.loads((self.folder / (ident + '.plan')).read_text())
        if plan['instance'] != self.instance or not 0 <= time.time() - plan['created'] <= 60:
            raise ValueError('Подтверждение устарело. Обновите настройки и повторите сохранение.')
        self.require_safe()
        data = self.config.read_bytes()
        if sha(data) != plan['before']:
            raise ValueError('printer.cfg изменился после подтверждения. Запись отменена.')
        target = rewrite(data, **plan['changes'])
        if sha(target) != plan['after']:
            raise ValueError('Контрольная сумма новых настроек не совпала.')
        if data == target:
            return {**self.state(), 'backup': ''}
        backup = time.strftime('%Y%m%d-%H%M%S') + '-' + ident + '.printer.cfg'
        atomic(self.folder / backup, data)
        self.require_safe()
        if self.config.read_bytes() != data:
            raise ValueError('printer.cfg изменился перед записью. Сохранение отменено.')
        write_checked(self.config, target, data)
        if self.config.read_bytes() != target:
            raise ValueError('Принтер не подтвердил сохранение printer.cfg.')
        # No deferred restart or reboot; restart is a separate explicit UI action.
        return {**self.state(), 'backup': backup}

    def restart_check(self, payload):
        self.require_safe()
        value = self.state()
        if value['hash'] != payload.get('hash'):
            raise ValueError('printer.cfg изменился. Обновите настройки перед перезапуском.')
        return value
