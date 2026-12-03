"""Authenticated loopback adapter to the existing Companion AI singleton."""
import hashlib
import hmac
import json
from pathlib import Path
import time
import urllib.request

FOLDER = Path('/userdata/u1-addons/filament-ui-data/camera')


def authorize_binding(binding, control=False, folder=FOLDER):
    try: config = json.loads((Path(folder) / 'telegram-private.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): raise PermissionError('Telegram GPT unavailable') from None
    if config.get('gptEnabled') is not True or config.get('revision') != binding.get('revision') or str(config.get('chatId')) != str(binding.get('chatId')):
        raise PermissionError('Telegram GPT disabled or changed')
    if not str(config.get('chatId', '')).isdigit() or not config.get('botToken') or (control and config.get('controlEnabled') is not True):
        raise PermissionError('Telegram GPT permission denied')
    return config


def handle_request(app, headers, data, folder=FOLDER):
    from u1_ai.storage import read, ident
    try: key = json.loads((Path(folder) / 'telegram-ai.key').read_text(encoding='utf-8'))
    except (OSError, ValueError): raise PermissionError('Telegram GPT unavailable') from None
    if not isinstance(key, str) or not hmac.compare_digest(key, headers.get('X-U1-Telegram-Key', '')):
        raise PermissionError('Telegram GPT authentication failed')
    action = data.get('action')
    binding = {'revision': data.get('revision'), 'chatId': data.get('chatId')}
    config = authorize_binding(binding, action == 'confirm', folder)
    owner = hashlib.sha256(('telegram:' + config['botToken'] + ':' + config['chatId']).encode()).hexdigest()
    if action == 'state':
        settings = app.settings.get()
        return {'available': bool(settings.get('enabled') and settings.get('consent') and settings.get('model')), 'model': settings.get('model', ''), 'forceConfirmation': True}
    if action == 'chat':
        app.gateway.enabled()
        text = data.get('text')
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4096 or config['botToken'] in text: raise ValueError('Invalid Telegram GPT message')
        return app.agent.submit('chat', {'text': text, 'chat': ident(data.get('chat')), '_forceConfirmation': True, '_telegramBinding': binding}, owner)
    if action in ('confirm', 'reject'):
        action_id = ident(data.get('id'))
        row = read(app.root / 'actions' / (action_id + '.json'), {})
        if row.get('owner') != owner: raise PermissionError('Wrong Telegram action owner')
        if action == 'reject': return app.gateway.reject(action_id, owner)
        return app.agent.submit('confirm', {'id': action_id, 'confirmed': True, '_telegramBinding': binding}, owner)
    if action == 'job':
        row = read(app.root / 'jobs' / (ident(data.get('job')) + '.json'), {})
        if row.get('owner') != owner: raise PermissionError('Wrong Telegram job owner')
        result = {'state': row.get('state')}
        if row.get('state') == 'completed':
            raw_result = row.get('result')
            details = raw_result if isinstance(raw_result, dict) else {}
            if row.get('kind') == 'confirm' and row.get('actionId'):
                action_row = read(app.root / 'actions' / (ident(row['actionId']) + '.json'), {})
                if action_row.get('owner') != owner: raise PermissionError('Wrong Telegram action owner')
                result['confirmedTool'] = action_row.get('tool')
                if action_row.get('tool') == 'take_photo':
                    photo = details
                    result['photo'] = {key: photo.get(key) for key in ('id','filename','createdAt','source')}
            message = details.get('message') or {}
            if not isinstance(message, dict): message = {}
            parts = str(message.get('content', '')).split('\n\n')
            hidden = ('Принтер ещё не получил команду.', 'Действие не подготовлено:', 'Достигнут лимит шагов помощника.', 'Ответ ограничен размером.', 'Ответ не содержит текста.')
            result['text'] = '\n\n'.join(part for part in parts if not part.startswith(hidden))
            result['actionError'] = any(part.startswith('Действие не подготовлено:') for part in parts)
            result['actions'] = []
            for proposal in message.get('proposals', []):
                action_row = read(app.root / 'actions' / (ident(proposal.get('actionId')) + '.json'), {})
                if action_row.get('owner') != owner or action_row.get('state') != 'pending' or action_row.get('expires', 0) <= time.time(): continue
                result['actions'].append({key: action_row.get(key) for key in ('id', 'tool', 'filename', 'parameters', 'expires')})
        return result
    raise ValueError('Unknown Telegram GPT operation')


class Bridge:
    def __init__(self, folder): self.folder = Path(folder)

    def request(self, action, config, **payload):
        key = json.loads((self.folder / 'telegram-ai.key').read_text(encoding='utf-8'))
        body = {'action': action, 'revision': config['revision'], 'chatId': config['chatId'], **payload}
        request = urllib.request.Request('http://127.0.0.1:4547/u1-telegram/ai', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'X-U1-Telegram-Key': key})
        try:
            with urllib.request.urlopen(request, timeout=10) as response: result = json.load(response)
            if result.get('ok') is not True: raise ValueError('Telegram GPT unavailable')
            return result['value']
        except Exception: raise ValueError('Telegram GPT unavailable') from None

    def wait(self, job, config):
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            result = self.request('job', config, job=job)
            if result.get('state') == 'completed': return result
            if result.get('state') not in ('running', 'queued'): raise ValueError('Telegram GPT result unavailable')
            time.sleep(.8)
        raise ValueError('Telegram GPT response timed out')
