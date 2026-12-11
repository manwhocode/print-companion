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

MENU_COMMANDS = (
    ('status', 'status'), ('photo', 'photo'), ('pause', 'pause'), ('resume', 'resume'),
    ('stop', 'stop'), ('pause_lower', 'lower'), ('repeat', 'repeat'), ('files', 'files'),
    ('calibrations', 'calibrations'), ('drying', 'drying'), ('camera', 'camera'), ('more', 'more'),
)
TELEGRAM_COMMANDS = MENU_COMMANDS + (
    ('light_on', 'light_on'), ('light_off', 'light_off'), ('night_on', 'night_on'), ('night_off', 'night_off'),
)
ALEXA_COMMAND_EXAMPLES = (
    'commands', 'status', 'time left', 'errors', 'maintenance',
    'pause print', 'resume print', 'cancel print', 'reprint last', 'lower bed',
    'pause five minutes', 'cancel timer', 'print favorite <model>', 'night on', 'night off',
    'calibrate bed', 'calibrate flow on head <one to four>', 'calibrate flow for all heads',
    'calibrate vibration',
    'link code <six digits>',
    'yes / no', 'stop',
)


def apply_control(store, ident, request):
    try: value = json.loads((store.folder / 'camera/telegram-private.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): raise ValueError('Telegram control is disabled') from None
    if value.get('controlEnabled') is not True or value.get('revision') != request.get('revision') or not str(value.get('chatId', '')).isdigit():
        raise ValueError('Telegram control is disabled or changed')
    operation = request.get('operation'); payload = request.get('payload', {})
    if not isinstance(payload, dict) or operation not in ('print_player_action', 'print_player_start', 'magnet_action', 'night_configure','bed_calibration_start','calibration_run_start','calibration_run_stop','dryer_action','maintenance_change','recovery_resume'):
        raise ValueError('Unsupported Telegram action')
    if operation == 'print_player_action' and payload.get('action') not in ('pause', 'resume', 'cancel'): raise ValueError('Unsupported player action')
    if operation == 'magnet_action' and payload.get('action') != 'pause': raise ValueError('Unsupported magnet action')
    if operation == 'night_configure' and payload.get('mode') not in ('on', 'off'): raise ValueError('Unsupported night mode')
    if operation == 'dryer_action' and payload.get('action') not in ('start','pause','resume','cancel'): raise ValueError('Unsupported dryer action')
    if operation == 'maintenance_change' and (payload.get('action') != 'service' or payload.get('confirmed') is not True): raise ValueError('Unsupported maintenance action')
    return store.handle(ident, {'operation': operation, 'payload': payload})


class TelegramControl:
    def __init__(self, sender, gallery, moon=None, clock=time.time, ai=None):
        if moon is None:
            from u1_ai.gateway import Moonraker
            moon = Moonraker()
        self.sender, self.gallery, self.moon, self.clock = sender, gallery, moon, clock
        self.path = sender.folder / 'telegram-control.json'
        self.lock = threading.RLock()
        from u1_telegram_ai import Bridge
        self.ai = ai or Bridge(sender.folder)
        self.gpt_busy = False

    def state(self):
        try:
            value = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(value, dict) or type(value.get('offset')) is not int or not isinstance(value.get('ledger'), list) or not isinstance(value.get('menus'), dict):
                raise ValueError('Invalid command ledger')
            return value
        except FileNotFoundError: return {'offset': 0, 'ledger': [], 'menus': {}, 'pending': None}
        except (OSError, ValueError): raise ValueError('Telegram command ledger unavailable') from None

    def active(self, config):
        return (config.get('controlEnabled') is True or config.get('gptEnabled') is True) and config.get('botToken') and str(config.get('chatId', '')).isdigit() and int(config['chatId']) > 0

    def text(self, config, key):
        lang = config.get('controlLanguage', 'en')
        return MESSAGES.get(lang, MESSAGES.get(lang.split('-')[0], MESSAGES['en']))[key]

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

    def menu(self, config, actions=None, heading=None, columns=1):
        default = actions is None
        if actions is None:
            keys = MENU_COMMANDS + (('gpt', 'gpt'), ('newchat', 'newchat'), ('commands', 'commands'))
            actions = [(('✅ ' if command.endswith('_on') else '❌ ' if command.endswith('_off') else '') + self.text(config, label), command, None) for command, label in keys]
        nonce = secrets.token_hex(6)
        with self.lock:
            state = self.state()
            menus = {key: value for key, value in state.get('menus', {}).items() if value.get('expires', 0) > self.clock()}
            menus[nonce] = {'revision': config['revision'], 'expires': self.clock() + 180, 'actions': [[command, value] for _, command, value in actions]}
            state['menus'] = dict(list(menus.items())[-10:]); write(self.path, state)
        rows = [[{'text': label[:80], 'callback_data': 'm:' + nonce + ':' + str(index)}] for index, (label, _, _) in enumerate(actions)]
        if default or columns == 2: rows = [sum(rows[index:index + 2], []) for index in range(0, len(rows), 2)]
        self.say(config, heading or 'Print Companion\n/start /status /photo /pause /resume /stop\n/pause_lower /repeat /files\n/calibrations /drying /camera /more\n/gpt /newchat /commands', rows)

    def show_commands(self, config):
        commands = [('commands', 'commands')]
        if config.get('controlEnabled') is True:
            commands.extend(TELEGRAM_COMMANDS)
        if config.get('gptEnabled') is True:
            commands.extend((('gpt', 'gpt'), ('newchat', 'newchat')))
        telegram = ['/' + name + ' · ' + self.text(config, label) for name, label in commands]
        alexa = ['“Alexa, open printer helper”', *ALEXA_COMMAND_EXAMPLES]
        self.say(config, 'Telegram\n' + '\n'.join(telegram) + '\n\nAlexa (English)\n' + '\n'.join(alexa))

    def gpt_action(self, config, action):
        tool = action.get('tool')
        catalog = MESSAGES.get(config.get('controlLanguage', 'en'), MESSAGES['en'])
        label = catalog.get('ai_' + str(tool))
        if not label: self.say(config, self.text(config, 'blocked')); return
        nonce = secrets.token_hex(8)
        question = label + ('\n' + action['filename'] if action.get('filename') else '')
        parameters = {key: value for key, value in (action.get('parameters') or {}).items() if key != 'filename'}
        if parameters: question += '\n' + json.dumps(parameters, ensure_ascii=False)
        safety = 'qbed' if tool == 'calibrate_bed' else 'qfilament' if tool == 'calibrate_filament' else 'qdrying' if tool in ('start_drying','resume_drying') else 'qmaintenance' if tool == 'record_maintenance' else 'qstart' if tool in ('start_print', 'schedule_print') else 'qresume' if tool == 'resume_print' else 'qstop' if tool == 'cancel_print' else 'qlower' if tool in ('pause_lower', 'set_layer_pauses') else 'qrestore' if tool == 'restore_print' else None
        if safety: question += '\n\n' + self.text(config, safety)
        with self.lock:
            state = self.state()
            pending = {key: value for key, value in state.get('gptActions', {}).items() if value.get('expires', 0) > self.clock()}
            pending[nonce] = {'id': action['id'], 'revision': config['revision'], 'expires': min(self.clock() + 90, action.get('expires', self.clock() + 90))}
            state['gptActions'] = pending; write(self.path, state)
        self.say(config, question, [[{'text': self.text(config, 'confirm'), 'callback_data': 'ga:' + nonce}, {'text': self.text(config, 'cancel'), 'callback_data': 'gr:' + nonce}]])

    def gpt(self, config, text=None, confirmation=None):
        self.authorize(config)
        if config.get('gptEnabled') is not True: self.say(config, self.text(config, 'gpt_unavailable')); return
        with self.lock:
            if self.gpt_busy: self.say(config, self.text(config, 'gpt_busy')); return
            state = self.state()
            if not state.get('gptChat'): state['gptChat'] = str(uuid.uuid4())
            chat = state['gptChat']; write(self.path, state)
            self.gpt_busy = True
        def run():
            try:
                self.authorize(config)
                job = self.ai.request('confirm', config, id=confirmation) if confirmation else self.ai.request('chat', config, chat=chat, text=text)
                result = self.ai.wait(job['job'], config)
                self.authorize(config)
                if confirmation:
                    tool = result.get('confirmedTool')
                    if tool == 'take_photo' and result.get('photo'):
                        self.sender.send({**config, 'caption':self.text(config,'camera')},result['photo'])
                    else:
                        label = MESSAGES.get(config.get('controlLanguage','en'),MESSAGES['en']).get('ai_'+str(tool),'')
                        self.say(config,label+'\n'+self.text(config,'accepted'))
                    if tool in ('start_print','pause_print','resume_print','cancel_print','pause_lower','restore_print'):self.status(config)
                    return
                answer = str(result.get('text') or '')[:40000]
                for offset in range(0, len(answer), 3500):
                    self.authorize(config); self.say(config, answer[offset:offset + 3500])
                    if offset + 3500 < len(answer): time.sleep(1)
                if result.get('actionError'): self.say(config, self.text(config, 'blocked'))
                if result.get('actions') and config.get('controlEnabled') is not True:
                    self.say(config, self.text(config, 'blocked')); return
                for action in result.get('actions', [])[:8]: self.gpt_action(config, action)
            except Exception:
                try: self.say(config, self.text(config, 'unknown' if confirmation else 'gpt_unavailable'))
                except Exception: pass
            finally:
                with self.lock: self.gpt_busy = False
        threading.Thread(target=run, name='u1-telegram-gpt', daemon=True).start()

    def confirm_gpt(self, config, data):
        if config.get('gptEnabled') is not True or config.get('controlEnabled') is not True: self.say(config, self.text(config, 'blocked')); return
        with self.lock:
            if self.gpt_busy: self.say(config, self.text(config, 'gpt_busy')); return
            state = self.state(); pending = state.get('gptActions', {}).get(data.split(':', 1)[1])
            if not pending or pending['revision'] != config['revision'] or pending['expires'] <= self.clock():
                self.say(config, self.text(config, 'expired')); return
            del state['gptActions'][data.split(':', 1)[1]]; write(self.path, state)
        if data.startswith('gr:'):
            self.ai.request('reject', config, id=pending['id']); self.say(config, self.text(config, 'cancel'))
        else: self.gpt(config, confirmation=pending['id'])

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
        if command == 'commands':
            self.show_commands(config)
            return
        if command in ('gpt', 'newchat'):
            if command == 'gpt':
                if argument: self.gpt(config, str(argument)[:4096])
                else: self.say(config, self.text(config, 'gpt_hint'))
            elif self.gpt_busy: self.say(config, self.text(config, 'gpt_busy'))
            else:
                with self.lock:
                    state = self.state(); state.update(gptChat=str(uuid.uuid4()), gptActions={}); write(self.path, state)
                self.say(config, self.text(config, 'newchat'))
            return
        if config.get('controlEnabled') is not True and command not in ('start', 'help', 'menu'):
            self.say(config, self.text(config, 'blocked')); return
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
        try:
            if callback:
                try: self.sender.call(config['botToken'], 'answerCallbackQuery', {'callback_query_id': callback['id']})
                except Exception: pass
                data = callback.get('data', '')
                if data.startswith(('ga:', 'gr:')): self.confirm_gpt(config, data); return
                if data.startswith(('ok:', 'no:')): self.confirm(config, data); return
                _, nonce, index = data.split(':')
                menu = self.state().get('menus', {}).get(nonce, {})
                if menu.get('revision') != config['revision'] or menu.get('expires', 0) < self.clock():
                    self.say(config, self.text(config, 'expired')); return
                if not index.isdigit() or int(index) >= len(menu.get('actions', [])): return
                command, argument = menu['actions'][int(index)]
            else:
                text = message.get('text', '')
                if not text.startswith('/'):
                    if config.get('gptEnabled'): self.gpt(config, text)
                    else: self.menu(config)
                    return
                parts = text[1:].split(None, 1); command = parts[0].split('@')[0].lower(); argument = parts[1] if len(parts) > 1 else None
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
            self.handle(update, config)

    def run(self):
        while True:
            try: self.poll()
            except Exception: pass
            time.sleep(2)
