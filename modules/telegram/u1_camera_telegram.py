import urllib.error
"""Private Telegram settings and a durable, non-blocking final-photo outbox."""
import json
import re
import secrets
import threading
import time
import urllib.request
import uuid
from pathlib import Path


def write(path, value):
    temporary = path.with_suffix('.next')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    temporary.chmod(0o600); temporary.replace(path)


class TelegramPhotos:
    def __init__(self, folder, moon, autostart=True):
        self.folder = Path(folder)
        self.moon = moon
        self.lock = threading.RLock()
        self.available = lambda: True
        self.config_path = self.folder / 'telegram-private.json'
        self.queue_path = self.folder / 'telegram-outbox.json'
        try:
            recovered = self.queue()
            if any(row.get('state') == 'sending' for row in recovered):
                for row in recovered:
                    if row.get('state') == 'sending': row['state'] = 'uncertain'
                write(self.queue_path, recovered)
                value = self.config(); value['status'] = 'failed'; write(self.config_path, value)
        except Exception:
            pass
        if autostart:
            threading.Thread(target=self.run, name='u1-photo-telegram', daemon=True).start()

    def config(self):
        default = {'enabled': False, 'errorsEnabled': False, 'botToken': '', 'chatId': '', 'revision': '', 'status': 'off', 'controlEnabled': False, 'gptEnabled': False, 'controlLanguage': 'en', 'controlSince': 0}
        try:
            value = json.loads(self.config_path.read_text(encoding='utf-8'))
            return {**default, **value} if isinstance(value, dict) else default
        except (OSError, ValueError): return default

    def queue(self):
        try:
            value = json.loads(self.queue_path.read_text(encoding='utf-8'))
            return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []
        except (OSError, ValueError): return []

    def state(self):
        with self.lock:
            value = self.config()
            return {key: value.get(key) for key in ('enabled', 'errorsEnabled', 'chatId', 'status', 'updatedAt', 'controlEnabled', 'gptEnabled', 'controlLanguage')} | {'tokenStored': bool(value.get('botToken'))}

    def select_language(self, config, language):
        with self.lock:
            current = self.config()
            if (language not in ('en', 'de', 'ru') or not current.get('controlEnabled')
                    or current['revision'] != config['revision'] or current['chatId'] != config['chatId']):
                raise ValueError('Telegram settings changed')
            # Keep the binding revision and delivery queue intact for this chat.
            current.update(controlLanguage=language, languageChosen=True)
            write(self.config_path, current)
            return current

    def save(self, payload):
        with self.lock:
            value = self.config()
            token = payload.get('botToken', '').strip()
            if token:
                if not re.fullmatch(r'[0-9]{5,16}:[A-Za-z0-9_-]{20,128}', token): raise ValueError('Invalid bot token')
                value['botToken'] = token
            chat = str(payload.get('chatId', value.get('chatId', ''))).strip()
            if chat and not re.fullmatch(r'-?[1-9][0-9]{0,19}', chat): raise ValueError('Invalid chat ID')
            enabled = payload.get('enabled', False)
            if type(enabled) is not bool: raise ValueError('Invalid setting')
            errors = payload.get('errorsEnabled', value['errorsEnabled'])
            if type(errors) is not bool: raise ValueError('Invalid error notification setting')
            if (enabled or errors) and (not value.get('botToken') or not chat): raise ValueError('Connect a Telegram chat first')
            control = payload.get('controlEnabled', value.get('controlEnabled', False))
            gpt = payload.get('gptEnabled', value.get('gptEnabled', False))
            if type(control) is not bool: raise ValueError('Invalid control setting')
            if gpt is not False: raise ValueError('Invalid GPT setting')
            if (control or gpt) and (not value.get('botToken') or not chat.isdigit() or int(chat) < 1): raise ValueError('Control requires a private Telegram chat')
            language = payload.get('controlLanguage', value.get('controlLanguage', 'en'))
            if token or chat != value.get('chatId'):
                value.pop('languageChosen', None)
            elif value.get('languageChosen'):
                language = value['controlLanguage']
            if not isinstance(language, str) or not re.fullmatch(r'[A-Za-z]{2}(?:-[A-Za-z]{2})?', language): raise ValueError('Invalid language')
            if (control or gpt) and ((control and not value.get('controlEnabled')) or (gpt and not value.get('gptEnabled')) or token or chat != value.get('chatId')): value['controlSince'] = int(time.time())
            changed = errors != value['errorsEnabled'] or token or chat != value.get('chatId') or enabled != value.get('enabled') or control != value.get('controlEnabled') or gpt != value.get('gptEnabled') or language != value.get('controlLanguage')
            value.update(errorsEnabled=errors, controlEnabled=control, gptEnabled=gpt, controlLanguage=language)
            value.update(chatId=chat, enabled=enabled, caption=str(payload.get('caption', value.get('caption', 'Print Companion')))[:200])
            if changed: value.update(revision=str(uuid.uuid4()), status='ready' if enabled else 'off', updatedAt=time.time(), pair=None)
            write(self.config_path, value)
            return self.state()

    def send_panel(self, config, title, rows):
        import telegram_ui
        telegram_ui.send_panel(self, config, title, rows)

    def call(self, token, method, value=None, photo=None):
        url = 'https://api.telegram.org/bot' + token + '/' + method
        headers = {}
        if photo is None:
            body = json.dumps(value or {}).encode()
            headers['Content-Type'] = 'application/json'
        else:
            boundary = 'U1' + secrets.token_hex(16)
            chunks = []
            for name, field in value.items():
                chunks.append(('--' + boundary + '\r\nContent-Disposition: form-data; name="' + name + '"\r\n\r\n' + str(field) + '\r\n').encode())
            chunks += [('--' + boundary + '\r\nContent-Disposition: form-data; name="photo"; filename="U1-photo.jpg"\r\nContent-Type: image/jpeg\r\n\r\n').encode(), photo, ('\r\n--' + boundary + '--\r\n').encode()]
            body = b''.join(chunks); headers['Content-Type'] = 'multipart/form-data; boundary=' + boundary
        try:
            request = urllib.request.Request(url, data=body, headers=headers)
            with urllib.request.urlopen(request, timeout=15) as response: result = json.load(response)
            if result.get('ok') is not True: raise ValueError('Telegram request failed')
            return result.get('result')
        except urllib.error.HTTPError as error:
            error.close()
            if method in ('deleteMessages','deleteMessage') and error.code == 400:
                import telegram_ui
                raise telegram_ui.DeleteRejected() from None
            raise ValueError('Telegram request failed') from None
        except Exception:
            # Never propagate a provider URL or exception containing the bot token.
            raise ValueError('Telegram request failed') from None

    def pair(self):
        value = self.config()
        if not value.get('botToken'): raise ValueError('Save a bot token first')
        bot = self.call(value['botToken'], 'getMe')
        username = bot.get('username', '')
        if not re.fullmatch(r'[A-Za-z0-9_]{5,64}', username): raise ValueError('Invalid bot username')
        with self.lock:
            current = self.config()
            if current.get('botToken') != value['botToken']: raise ValueError('Settings changed')
            code = secrets.token_hex(12)
            current.update(pair={'code': code, 'expires': time.time() + 600}, controlEnabled=False, gptEnabled=False, revision=str(uuid.uuid4()))
            write(self.config_path, current)
        return {'url': 'https://t.me/' + username + '?start=u1photo_' + code}

    def connect(self):
        value = self.config(); pair = value.get('pair') or {}
        if pair.get('expires', 0) < time.time(): raise ValueError('Pairing expired')
        updates = self.call(value['botToken'], 'getUpdates', {'timeout': 0, 'limit': 100})
        for update in reversed(updates):
            message = update.get('message', {})
            if message.get('text') != '/start u1photo_' + pair['code'] or message.get('chat', {}).get('type') != 'private': continue
            with self.lock:
                current = self.config()
                if current.get('pair') != pair: raise ValueError('Pairing changed')
                if current['chatId'] != str(message['chat']['id']):
                    current.pop('languageChosen', None)
                current.update(chatId=str(message['chat']['id']), pair=None, revision=str(uuid.uuid4()), status='ready' if current.get('enabled') else 'off')
                write(self.config_path, current)
            return self.state()
        raise ValueError('Press Start in Telegram first')

    def enqueue(self, row):
        if row.get('source') != 'finish': return
        with self.lock:
            value = self.config()
            if not value.get('enabled'): return
            queue = self.queue()
            if any(item['id'] == row['id'] for item in queue): return
            queue.append({**row, 'state': 'waiting', 'revision': value['revision']})
            write(self.queue_path, queue[-100:])
            value.update(status='waiting', updatedAt=time.time()); write(self.config_path, value)

    def send(self, value, row):
        ident = str(uuid.UUID(row['id']))
        photo = (self.folder / 'photos' / (ident + '.jpg')).read_bytes()
        if not photo.startswith(b'\xff\xd8') or len(photo) > 4 * 1024 * 1024: raise ValueError('Invalid photo')
        caption = (value.get('caption', 'Print Companion') + '\n' + row.get('filename', ''))[:1000]
        self.call(value['botToken'], 'sendPhoto', {'chat_id': value['chatId'], 'caption': caption}, photo)

    def test(self, row, caption='Print Companion · Telegram'):
        value = self.config()
        if not value.get('botToken') or not value.get('chatId'): raise ValueError('Connect Telegram first')
        try:
            if row is None:
                self.call(value['botToken'], 'sendMessage', {'chat_id': value['chatId'], 'text': caption})
            else:
                self.send({**value, 'caption': caption}, row)
            status = 'sent'
        except Exception: status = 'failed'
        with self.lock:
            current = self.config()
            if current.get('revision') == value.get('revision'):
                current.update(status=status, updatedAt=time.time()); write(self.config_path, current)
        if status == 'failed': raise ValueError('Telegram request failed')
        return {'ok': True}

    def tick(self):
        if not self.available(): return
        with self.lock:
            value = self.config(); queue = self.queue()
            if not value.get('enabled') or not any(row['state'] == 'waiting' for row in queue): return
        jobs = self.moon('/server/history/list?limit=20&order=desc')['jobs']
        for row in queue:
            if row['state'] != 'waiting': continue
            expired = row.get('revision') != value['revision'] or time.time() - row['createdAt'] > 86400
            related = [job for job in jobs if job.get('filename') == row.get('filename') and job.get('start_time', float('inf')) <= row['createdAt'] and row['createdAt'] - 2 <= (job.get('end_time') or 0) <= row['createdAt'] + 1800]
            if not expired and not related: continue
            completed = not expired and related[0].get('status') == 'completed'
            with self.lock:
                current = self.config()
                if not self.available() or current['revision'] != value['revision'] or not current.get('enabled'): return
                latest = self.queue()
                saved = next((item for item in latest if item['id'] == row['id']), None)
                if saved is None or saved['state'] != 'waiting': continue
                saved['state'] = 'sending' if completed else 'skipped'
                write(self.queue_path, latest)
            if not completed: continue
            try: self.send(value, row); status = 'sent'
            except Exception: status = 'failed'
            with self.lock:
                latest = self.queue()
                for item in latest:
                    if item['id'] == row['id']: item['state'] = status
                write(self.queue_path, latest)
                current = self.config()
                if current['revision'] == value['revision']:
                    current.update(status=status, updatedAt=time.time()); write(self.config_path, current)

    def run(self, ready=None):
        while True:
            if ready is not None:
                ready.wait()
            try: self.tick()
            except Exception: pass
            time.sleep(3)
