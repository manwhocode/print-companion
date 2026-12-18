import telegram_ui, telegram_live
"""Private-chat command menu using Companion's checked, expiring control relay."""
import hashlib
import json
from pathlib import Path
import secrets
import threading
import time
import uuid
from u1_camera_telegram import write

MESSAGES = json.loads(Path(__file__).with_name('u1_telegram_control_messages.json').read_text(encoding='utf-8'))
QUERY = '/printer/objects/query?webhooks&print_stats&virtual_sdcard&heater_bed&extruder&extruder1&extruder2&extruder3&exception_manager'

CAMERA_COMMANDS = {'camera', 'photo', 'light_on', 'light_off', 'finish_on', 'finish_off', 'live', 'stoplive'}
MENU_COMMANDS = (
    ('status', 'status'), ('photo', 'photo'), ('pause', 'pause'), ('resume', 'resume'),
    ('stop', 'stop'), ('pause_lower', 'lower'), ('repeat', 'repeat'), ('files', 'files'),
    ('calibrations', 'calibrations'), ('drying', 'drying'), ('camera', 'camera'), ('more', 'more'),
    ('language', 'language'),
)
TELEGRAM_COMMANDS = MENU_COMMANDS + (
    ('calibrate_bed', 'ai_calibrate_bed'), ('calibrate_vibration', 'vibration'),
    ('calibrate_flow', 'flow'), ('calibration_status', 'cal_status'), ('stop_calibration', 'stop_flow'),
    ('light_on', 'light_on'), ('light_off', 'light_off'), ('night_on', 'night_on'), ('night_off', 'night_off'),
)
ALEXA_COMMAND_EXAMPLES = (
    'commands', 'status', 'time left', 'errors', 'maintenance',
    'pause print', 'resume print', 'cancel print', 'reprint last', 'lower bed',
    'pause five minutes', 'cancel timer', 'print favorite <model>', 'night on', 'night off',
    'calibrate bed', 'calibrate flow on head <one to four>', 'calibrate flow for all heads',
    'calibrate vibration',
    'my pairing code is <eight digits>',
    'yes / no', 'stop',
)


def apply_control(store, ident, request):
    try: value = json.loads((store.folder / 'camera/telegram-private.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): raise ValueError('Telegram control is disabled') from None
    if value.get('controlEnabled') is not True or value.get('revision') != request.get('revision') or not str(value.get('chatId', '')).isdigit():
        raise ValueError('Telegram control is disabled or changed')
    operation = request.get('operation'); payload = request.get('payload', {})
    if not isinstance(payload, dict) or operation not in ('print_player_action', 'print_player_start', 'magnet_action', 'night_configure','bed_calibration_start','vibration_calibration_start','calibration_run_start','calibration_run_stop','dryer_action','maintenance_change','recovery_resume'):
        raise ValueError('Unsupported Telegram action')
    if operation == 'print_player_action' and payload.get('action') not in ('pause', 'resume', 'cancel'): raise ValueError('Unsupported player action')
    if operation == 'magnet_action' and payload.get('action') != 'pause': raise ValueError('Unsupported magnet action')
    if operation == 'night_configure' and payload.get('mode') not in ('on', 'off'): raise ValueError('Unsupported night mode')
    if operation == 'dryer_action' and payload.get('action') not in ('start','pause','resume','cancel'): raise ValueError('Unsupported dryer action')
    if operation == 'maintenance_change' and (payload.get('action') != 'service' or payload.get('confirmed') is not True): raise ValueError('Unsupported maintenance action')
    return store.handle(ident, {'operation': operation, 'payload': payload})


class TelegramControl:
    def __init__(self, sender, gallery, moon=None, clock=time.time, ai=None, enabled=lambda name: True):
        if moon is None:
            from b3_moon import Moonraker
            moon = Moonraker()
        self.sender, self.gallery, self.moon, self.clock = sender, gallery, moon, clock
        self.enabled = enabled
        self.path = sender.folder / 'telegram-control.json'
        self.lock = threading.RLock()

    def state(self):
        try:
            value = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(value, dict) or type(value.get('offset')) is not int or not isinstance(value.get('ledger'), list) or not isinstance(value.get('menus'), dict):
                raise ValueError('Invalid command ledger')
            return value
        except FileNotFoundError: return {'offset': 0, 'ledger': [], 'menus': {}, 'pending': None}
        except (OSError, ValueError): raise ValueError('Telegram command ledger unavailable') from None

    def modules_changed(self, name):
        if not self.enabled(name):
            telegram_live.close(self)
        if name == 'telegram':
            with self.lock:
                state = self.state()
                state.update(pending=None, menus={}, resumeAfter=int(self.clock()))
                write(self.path, state)

    def supports(self, cmd, arg=None):
        if cmd in CAMERA_COMMANDS or (cmd == 'module_status' and arg == 'camera'):
            return self.gallery is not None and self.enabled('camera')
        if cmd == 'module_status':
            cmd = arg
        if cmd in ('calibrations', 'calibration_status', 'calibration_run_state', 'stop_calibration',
                   'calibrate_flow', 'calibrate_bed', 'calibrate_selected', 'calibrate_vibration'):
            return self.enabled('calibration')
        if cmd in ('drying', 'dryer_state', 'dry_profiles', 'dry_profile', 'pause_drying', 'resume_drying', 'stop_drying'):
            return self.enabled('drying')
        if cmd in ('night_on', 'night_off'):
            return self.enabled('night')
        if cmd in ('maintenance_state', 'record_maintenance'):
            return self.enabled('maintenance')
        if cmd == 'recover':
            return self.enabled('recovery')
        return True

    def active(self, config):
        return self.enabled('telegram') and config.get('controlEnabled') is True and config.get('botToken') and str(config.get('chatId', '')).isdigit() and int(config['chatId']) > 0

    def text(self, config, key):
        lang = config.get('controlLanguage', 'en')
        return MESSAGES.get(lang, MESSAGES.get(lang.split('-')[0], MESSAGES['en'])).get(key, MESSAGES['en'][key])

    def say(self, config, text, buttons=None):
        self.authorize(config)
        payload = {'chat_id': config['chatId'], 'text': text[:4000]}
        if buttons: payload['reply_markup'] = {'inline_keyboard': buttons}
        self.sender.call(config['botToken'], 'sendMessage', payload)

    def relay(self, operation, payload, ident=None):
        return self.moon.relay(operation, payload, request_id=ident, timeout=5, expires_at=self.clock() + 8)

    def authorize(self, config):
        latest = self.sender.config()
        if not self.active(latest) or latest['revision'] != config['revision']: raise ValueError('Telegram control disabled')

    def execute(self, config, operation, payload, ident=None):
        self.authorize(config)
        if config.get('controlEnabled') is not True: raise ValueError('Telegram printer control disabled')
        return self.relay('telegram_control', {'revision': config['revision'], 'operation': operation, 'payload': payload}, ident or str(uuid.uuid4()))

    @staticmethod
    def fixed_menu(actions):
        # Older versions stamped every keyboard with a three-minute deadline.
        # Only selections tied to a snapshot (files, profiles, etc.) need one.
        return bool(actions) and all(
            cmd not in ('print', 'dry_profile') and
            (arg is None or cmd in ('module_status', 'calibrate_selected', 'language'))
            for cmd, arg in actions)

    def menu(self, config, actions=None, heading=None, columns=1):
        default = actions is None
        if actions is None:
            keys = MENU_COMMANDS + (('commands', 'commands'),)
            actions = [(('✅ ' if command.endswith('_on') else '❌ ' if command.endswith('_off') else '') + self.text(config, label), command, None) for command, label in keys]
        actions = [item for item in telegram_ui.decorate(actions, config, default) if self.supports(*item[1:])]
        items = [[command, value] for _, command, value in actions]
        fixed = self.fixed_menu(items)
        with self.lock:
            state = self.state()
            now = self.clock()
            stable, recent = {}, {}
            nonce = None
            for key, entry in state['menus'].items():
                if entry.get('revision') != config['revision']: continue
                if self.fixed_menu(entry['actions']):
                    stable[key] = entry
                    if entry['actions'] == items: nonce = key
                elif entry.get('expires', 0) > now:
                    recent[key] = entry
            if nonce is None:
                nonce = secrets.token_hex(6)
                entry = {'revision': config['revision'], 'actions': items}
                if fixed:
                    stable[nonce] = entry
                else:
                    entry['expires'] = now + 180
                    recent[nonce] = entry
            state['menus'] = dict(list(stable.items())[-24:] + list(recent.items())[-10:])
            write(self.path, state)
        buttons = [{'text': label[:80], 'callback_data': 'm:' + nonce + ':' + str(index)}
                   for index, (label, _, _) in enumerate(actions)]
        rows = telegram_ui.keyboard(buttons, items, default or columns == 2)
        telegram_ui.show(self, config, heading, rows, default)

    def show_commands(self, config):
        commands = [('commands', 'commands')]
        if config.get('controlEnabled') is True:
            commands.extend(pair for pair in TELEGRAM_COMMANDS if self.supports(pair[0]))
        telegram = ['/' + name + ' · ' + self.text(config, label) for name, label in commands]
        if config.get('controlEnabled') is True:
            telegram.append('/clear · '+telegram_ui.CLEAR[telegram_ui.language(config)][0])
            telegram.append('/companion · '+telegram_ui.COMPANION[telegram_ui.language(config)][0])
            if self.enabled('assistant'):
                telegram.extend(('/gpt · GPT','/gpt reset · GPT ↺','/gpt off · GPT ⏻'))
            if self.supports('live'):
                live = telegram_live.COPY[telegram_ui.language(config)]
                telegram.extend(('/live · '+live[0], '/stoplive · '+live[3]))
        alexa = ['“Alexa, open printer helper”', *ALEXA_COMMAND_EXAMPLES]
        appendix = '\n\nAlexa (English)\n' + '\n'.join(alexa) if self.enabled('voice') else ''
        self.say(config, 'Telegram\n' + '\n'.join(telegram) + appendix)

    def status(self, config):
        status = self.moon.api(QUERY)['status']; stats = status.get('print_stats', {})
        name = stats.get('state', 'unknown')
        state = self.text(config, name if name in ('printing', 'paused', 'standby', 'complete', 'cancelled', 'error') else 'unknown')
        progress = round(status.get('virtual_sdcard', {}).get('progress', 0) * 100, 1)
        lines = ['Print Companion', state + ' · ' + str(progress) + '%', stats.get('filename', '')]
        for label, key in [(self.text(config, 'bed'), 'heater_bed')] + [('T' + str(head + 1), 'extruder' + (str(head) if head else '')) for head in range(4)]:
            value = status.get(key, {})
            lines.append('%s %.1f / %.1f °C' % (label, value.get('temperature', 0), value.get('target', 0)))
        errors = status.get('exception_manager', {}).get('exceptions', [])
        lines.append(self.text(config, 'errors') + ': ' + str(len(errors)))
        self.say(config, '\n'.join(line for line in lines if line))

    def propose(self, config, operation, payload, question, ttl=45, guard=None):
        nonce = secrets.token_hex(8)
        with self.lock:
            state = self.state(); state['pending'] = {'nonce': nonce, 'revision': config['revision'], 'expires': self.clock() + ttl,
                'operation': operation, 'payload': payload, 'requestId': str(uuid.uuid4()), 'guard':guard}
            write(self.path, state)
        self.say(config, question, [[{'text': self.text(config, 'confirm'), 'callback_data': 'ok:' + nonce}, {'text': self.text(config, 'cancel'), 'callback_data': 'no:' + nonce}]])

    def confirm(self, config, data):
        with self.lock:
            state = self.state(); pending = state.get('pending') or {}
            if pending.get('nonce') != data.split(':', 1)[1] or pending.get('revision') != config['revision'] or pending.get('expires', 0) <= self.clock():
                self.say(config, self.text(config, 'expired')); return
            state['pending'] = None; write(self.path, state)
        if data.startswith('no:'):
            self.say(config, self.text(config, 'cancel')); return
        latest = self.sender.config()
        if not self.active(latest) or latest['revision'] != config['revision']: return
        if pending.get('guard'):
            guard = pending['guard']; current = self.relay(guard['operation'], {})
            if any(current.get(key) != value for key,value in guard['fields'].items()):
                self.say(config,self.text(config,'expired')); return
        self.execute(config, pending['operation'], pending['payload'], pending['requestId'])
        if pending['operation'] in ('print_player_action','print_player_start','magnet_action','recovery_resume'):self.status(config)
        else:self.say(config,self.text(config,'accepted'))

    def dispatch(self, config, command, argument=None):
        if not self.enabled('telegram'): return
        if not self.supports(command, argument):
            self.say(config, self.text(config, 'blocked'))
            return
        if command == 'commands':
            self.show_commands(config)
            return
        if config.get('controlEnabled') is not True and command not in ('start', 'help', 'menu'):
            self.say(config, self.text(config, 'blocked')); return
        if command == 'clear':
            telegram_ui.ask_clear(self,config)
            return
        if command in ('companion','app'):
            telegram_ui.companion(self,config)
            return
        if command in ('live', 'stoplive'):
            telegram_live.command(self, config, command)
            return
        if command == 'language':
            languages = {'en': 'English', 'de': 'Deutsch', 'ru': 'Русский'}
            choice = str(argument or '').strip().lower()
            if choice not in languages:
                self.menu(config, [(label, 'language', code) for code, label in languages.items()]
                          + [(self.text(config, 'back'), 'start', None)], self.text(config, 'language'))
                return
            config = self.sender.select_language(config, choice)
            with self.lock:
                state = self.state()
                state.update(pending=None, menus={}, gptActions={})
                write(self.path, state)
            self.menu(config, heading='🌐 ' + languages[choice] + ' · Print Companion')
            return
        from u1_telegram_menu import dispatch as menu_dispatch
        if menu_dispatch(self,config,command,argument): return
        if command in ('start', 'help', 'menu'): self.menu(config)
        elif command == 'status': self.status(config)
        elif command == 'photo':
            row = self.gallery.change('capture', {})
            self.authorize(config)
            self.sender.send({**config, 'caption': self.text(config, 'camera')}, row)
        elif command in ('light_on', 'light_off'):
            self.authorize(config)
            self.gallery.change('light', {'enabled': command == 'light_on'})
            self.say(config, ('✅ ' if command == 'light_on' else '❌ ') + self.text(config, 'light'))
        elif command in ('night_on', 'night_off'):
            state = self.relay('night_state', {})
            payload = {key: state[key] for key in ('revision', 'start', 'end', 'zone')}
            payload['mode'] = 'on' if command == 'night_on' else 'off'
            self.execute(config, 'night_configure', payload)
            self.say(config, ('✅ ' if command == 'night_on' else '❌ ') + self.text(config, 'night'))
        elif command in ('pause', 'resume', 'stop'):
            state = self.relay('print_player_state', {})
            allowed = {'pause': 'canPause', 'resume': 'canResume', 'stop': 'canCancel'}[command]
            if not state.get(allowed) or not state.get('currentJob'): raise ValueError('Unavailable')
            payload = {'action': 'cancel' if command == 'stop' else command, 'currentJob': state['currentJob'], 'confirmed': command != 'pause'}
            if command == 'pause':
                self.execute(config, 'print_player_action', payload); self.status(config)
            else: self.propose(config, 'print_player_action', payload, self.text(config, 'qresume' if command == 'resume' else 'qstop'))
        elif command == 'pause_lower':
            state = self.relay('magnet_state', {})
            if not state.get('runtimeJob') or not state.get('token'): raise ValueError('Unavailable')
            self.propose(config, 'magnet_action', {'action': 'pause', 'job': state['runtimeJob'], 'token': state['token'], 'confirmed': True}, self.text(config, 'qlower'))
        elif command in ('repeat', 'print'):
            if command == 'repeat':
                jobs = self.moon.api('/server/history/list?limit=1&order=desc').get('jobs', [])
                if not jobs: raise ValueError('No previous print')
                argument = jobs[0]['filename']
            if not isinstance(argument, str) or not argument or len(argument) > 512: raise ValueError('Invalid file')
            plan = self.relay('print_player_prepare', {'filename': argument, 'mapping': [0, 1, 2, 3], 'bedLevel': True, 'flowCalibration': False})
            self.propose(config, 'print_player_start', {'token': plan['token'], 'confirmed': True}, argument + '\n\n' + self.text(config, 'qstart'))
        elif command == 'files':
            offset = max(0, min(10000, int(argument or 0)))
            files = self.moon.api('/server/files/list?root=gcodes')
            files = sorted([row for row in files if isinstance(row.get('path'), str) and row['path'].lower().endswith(('.gcode', '.gco', '.g'))], key=lambda row: row.get('modified', 0), reverse=True)
            actions = [(Path(row['path']).name, 'print', row['path']) for row in files[offset:offset + 8]]
            if offset: actions.append(('←', 'files', max(0, offset - 8)))
            if offset + 8 < len(files): actions.append(('→', 'files', offset + 8))
            if not actions: raise ValueError('No files')
            self.menu(config, actions, self.text(config, 'files'))
        else: self.menu(config)

    def handle(self, update, config):
        callback = update.get('callback_query')
        message = callback.get('message', {}) if callback else update.get('message', {})
        author = callback.get('from', {}) if callback else message.get('from', {})
        chat = message.get('chat', {})
        if chat.get('type') != 'private' or str(chat.get('id')) != config['chatId'] or str(author.get('id')) != config['chatId'] or author.get('is_bot'):
            return
        if not callback and (message.get('date', 0) < max(int(config.get('controlSince', 0)), int(self.clock()) - 60) or message.get('forward_origin') or message.get('forward_date') or message.get('via_bot')): return
        with self.lock:
            state = self.state(); ledger = [row for row in state.get('ledger', []) if self.clock() - row['time'] < 86400]
            if any(row['id'] == update['update_id'] for row in ledger): return
            if sum(self.clock() - row['time'] < 60 for row in ledger) >= 20: return
            ledger.append({'id': update['update_id'], 'time': self.clock()}); state['ledger'] = ledger[-500:]; write(self.path, state)
        latest = self.sender.config()
        if not self.active(latest) or latest['revision'] != config['revision']: return
        config = latest
        try:
            if callback:
                try: self.sender.call(config['botToken'], 'answerCallbackQuery', {'callback_query_id': callback['id']})
                except Exception: pass
                data = callback.get('data', '')
                if data.startswith(('ok:', 'no:')): self.confirm(config, data); return
                if data.startswith(('wipe:','keep:')):
                    telegram_ui.clear_reply(self,config,data,message)
                    return
                if data.startswith('end:') and len(data) == 24:
                    telegram_live.command(self, config, 'stoplive', data[4:])
                    return
                parts = data.split(':')
                if len(parts) != 3 or parts[0] != 'm' or not parts[2].isdecimal(): return
                _, nonce, index = parts
                menu = self.state()['menus'].get(nonce)
                if (not menu or menu.get('revision') != config['revision'] or
                        (not self.fixed_menu(menu['actions']) and menu.get('expires', 0) <= self.clock())):
                    self.menu(config)
                    return
                if int(index) >= len(menu['actions']): return
                command, argument = menu['actions'][int(index)]
            else:
                text = message.get('text', '')
                if not text.startswith('/'):
                    shortcut = telegram_ui.shortcut(self, config, text)
                    if shortcut:
                        self.dispatch(config, shortcut)
                        return
                    self.menu(config)
                    return
                parts = text[1:].split(None, 1); command = parts[0].split('@')[0].lower(); argument = parts[1] if len(parts) > 1 else None
                if command == 'gpt' and self.enabled('assistant'):
                    from pc_bot_chat import chat as private_chat
                    private_chat.handle(self, config, argument)
                    return
                if command == 'print': self.menu(config); return
            self.dispatch(config, command, argument)
        except Exception:
            try: self.say(config, self.text(config, 'blocked') + '\n' + self.text(config, 'unknown'))
            except Exception: pass

    def poll(self):
        config = self.sender.config()
        if not self.active(config): return
        binding = hashlib.sha256((config['botToken'] + ':' + config['chatId'] + ':' + str(config.get('controlSince', 0))).encode()).hexdigest()
        with self.lock:
            state = self.state()
            if state.get('binding') != binding:
                state = {'binding': binding, 'offset': 0, 'ledger': [], 'menus': {}, 'pending': None}; write(self.path, state)
        updates = self.sender.call(config['botToken'], 'getUpdates', {'offset': state['offset'], 'timeout': 3, 'limit': 20, 'allowed_updates': ['message', 'callback_query']})
        for update in updates:
            latest = self.sender.config()
            if not self.active(latest) or latest['revision'] != config['revision']: return
            ident = update.get('update_id')
            if type(ident) is not int or ident < state['offset']: continue
            with self.lock:
                state = self.state(); state['offset'] = ident + 1; write(self.path, state)
            if update.get('message', {}).get('date', 0) <= state.get('resumeAfter', -1) and not update.get('callback_query'):
                continue
            self.handle(update, config)

    def run(self, ready=None):
        while True:
            if ready is not None:
                ready.wait()
            try:
                if self.enabled('telegram'): self.poll()
            except Exception: pass
            time.sleep(2)
