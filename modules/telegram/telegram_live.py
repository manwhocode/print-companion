"""Temporary viewer with a dedicated light switch for the paired private Telegram chat."""
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import subprocess
import threading
import time
from urllib.parse import parse_qsl

ORIGIN = "https://u1-companion-live.print-companion-u1.workers.dev"
HOME = Path(__file__).resolve().parent
NODE = HOME.parent / "alexa" / "node"
if HOME.parent.parent.name == 'print-companion-telegram':
    NODE = HOME.parents[2] / 'print-companion-voice/files/alexa/node'
COPY = {
    "ru": ("Онлайн-камера", "Открыть камеру", "Откройте в течение 5 минут. Просмотр до 30 минут через зашифрованное соединение.", "Завершить просмотр", "Трансляция закрыта.", "Нет связи с видеосервером. Попробуйте /live позже."),
    "de": ("Live-Kamera", "Kamera öffnen", "Innerhalb von 5 Minuten öffnen. Bis zu 30 Minuten verschlüsselte Übertragung.", "Übertragung beenden", "Übertragung beendet.", "Kameraserver nicht erreichbar. Später /live versuchen."),
    "en": ("Live camera", "Open camera", "Open within 5 minutes to watch for up to 30 minutes over an encrypted connection.", "End stream", "Stream closed.", "Camera relay unavailable. Try /live later.")
}


def verify(raw, cfg, now):
    if not isinstance(raw, str) or not 1 <= len(raw) <= 8192:
        return False
    try:
        pairs = parse_qsl(raw, strict_parsing=True, keep_blank_values=True, max_num_fields=24)
        fields = dict(pairs)
        if len(pairs) != len(fields) or any('\n' in k+v or '\r' in k+v for k,v in pairs):
            return False
        digest = fields.pop('hash')
        check = '\n'.join(k+'='+fields[k] for k in sorted(fields))
        key = hmac.digest(b'WebAppData', cfg['botToken'].encode(), 'sha256')
        if not hmac.compare_digest(hmac.new(key, check.encode(), 'sha256').hexdigest(), digest):
            return False
        user = json.loads(fields['user'])
        return (cfg.get('controlEnabled') is True and -15 <= now-int(fields['auth_date']) <= 120
                and type(user['id']) is int and str(user['id']) == cfg['chatId'] and not user.get('is_bot'))
    except (KeyError, ValueError, TypeError, IndexError):
        return False


def active(bot, cfg, proc):
    current = bot.sender.config()
    return (getattr(bot, '_viewer', None) is proc and current.get('controlEnabled') is True
            and all(current.get(k) == cfg[k] for k in ('revision','botToken','chatId','controlSince')))


def close(bot):
    with bot.lock:
        proc = getattr(bot, '_viewer', None)
        bot._viewer = None
        if proc and proc.poll() is None:
            proc.kill()


def push(proc, data):
    proc.stdin.write(len(data).to_bytes(4, 'big') + data)
    proc.stdin.flush()


def telemetry(bot):
    try:
        path = '/printer/objects/query?led%20cavity_led&print_stats=state&virtual_sdcard=progress&heater_bed=temperature&toolhead=extruder&' + '&'.join(
            name+'=temperature' for name in ('extruder', 'extruder1', 'extruder2', 'extruder3'))
        values = bot.moon.api(path)['status']
        state = values['print_stats']['state']
        extruder = values.get('toolhead',{}).get('extruder','extruder')
        def temp(name):
            value = values.get(name,{}).get('temperature')
            return round(value) if type(value) in (float,int) and -20 < value < 600 else None
        progress = values.get('virtual_sdcard',{}).get('progress')
        extras = {'liveSeconds':1800}
        try:
            white = values['led cavity_led']['color_data'][0][3]
            if type(white) in (float,int) and 0 <= white <= 1:
                extras['light'] = white > 0
        except (KeyError,IndexError,TypeError):
            pass
        return json.dumps(dict(**extras,
            state=state if state in ('printing','paused','complete','standby','cancelled','error') else None,
            percent=round(progress*100) if state in ('printing','paused','complete') and type(progress) in (float,int) and 0<=progress<=1 else None,
            nozzle=temp(extruder), bed=temp('heater_bed')),separators=(',',':')).encode()
    except Exception:
        return b'{}'


def serve(bot, cfg, proc, secret, lang, url):
    title, label, info, stop, _, failed = COPY[lang]
    offered = authorized = False
    last = None
    updated = next_light = 0
    deadline = time.monotonic() + 310
    try:
        with proc:
            try:
                push(proc, json.dumps([url, secret]).encode())
                while time.monotonic() < deadline:
                    line = proc.stdout.readline(16384)
                    if not line or not active(bot, cfg, proc): break
                    event = json.loads(line)
                    if event == 'ready' and not offered:
                        link = url+'/?lang='+lang+'#k='+secret
                        buttons = [[{'text': '▶  '+label, 'style': 'success', 'web_app': {'url': link}}],
                                   [{'text': stop, 'callback_data': 'end:'+hashlib.sha256(bytes.fromhex(secret)).hexdigest()[:20]}]]
                        bot.sender.call(cfg['botToken'], 'sendMessage', {
                            'chat_id': cfg['chatId'], 'protect_content': True,
                            'text': '◉  U1   /   '+title+'\n\n'+info,
                            'reply_markup': {'inline_keyboard': buttons}})
                        offered = True
                    elif isinstance(event, dict) and offered and not authorized:
                        if not verify(event.get('auth'), cfg, time.time()): break
                        authorized = True
                        deadline = time.monotonic()+1800
                        push(proc, b'ok')
                    elif authorized and event in ('frame','light:on','light:off'):
                        now = time.monotonic()
                        if now >= deadline: break
                        if event != 'frame' and now >= next_light:
                            next_light = now + 1
                            bot.authorize(cfg)
                            if not active(bot,cfg,proc): break
                            try:
                                bot.gallery.change('light',{'enabled':event=='light:on'})
                            except (OSError,ValueError,RuntimeError):
                                pass
                            updated = 0
                        frame = bot.gallery.camera.snapshot()
                        if time.monotonic() >= updated:
                            stats = telemetry(bot)
                            updated = time.monotonic()+5
                        if time.monotonic() >= deadline or not active(bot, cfg, proc): break
                        if not frame or len(frame) > 4194304 or not frame.startswith(b'\xff\xd8') or not frame.endswith(b'\xff\xd9'):
                            frame = b''
                            last = None
                        else:
                            digest = hashlib.sha256(frame).digest()
                            if last == digest: frame = b'='
                            last = digest
                        push(proc, stats + b'\n' + frame)
                    else:
                        break
            finally:
                if proc.poll() is None: proc.kill()
    except Exception:
        # Never log WebApp data, credentials, or the private invitation.
        pass
    finally:
        with bot.lock:
            notify = not offered and active(bot, cfg, proc)
            if getattr(bot, '_viewer', None) is proc: bot._viewer = None
        if notify:
            try: bot.say(cfg, failed)
            except Exception: pass


def command(bot, cfg, action, handle=None):
    if cfg.get('controlEnabled') is not True: return
    bot.authorize(cfg)
    lang = cfg.get('controlLanguage')
    if lang not in COPY: lang = 'en'
    with bot.lock:
        if action == 'stoplive' and handle and handle != getattr(bot, '_live_handle', None):
            return
        close(bot)
        if action == 'stoplive':
            bot.say(cfg, COPY[lang][4])
            return
        secret = secrets.token_hex(32)
        try:
            proc = subprocess.Popen([str(NODE), '--max-old-space-size=32', str(HOME/'live.cjs')],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
        except OSError:
            bot.say(cfg, COPY[lang][5])
            return
        bot._viewer = proc
        bot._live_handle = hashlib.sha256(bytes.fromhex(secret)).hexdigest()[:20]
        threading.Thread(target=serve, args=(bot,cfg,proc,secret,lang,ORIGIN),
                         name='telegram-viewer',daemon=True).start()
