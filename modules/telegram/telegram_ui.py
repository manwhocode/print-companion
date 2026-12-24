"""Telegram inline keyboard styling. Never format filenames as markup."""
import json, secrets, time, threading
from pathlib import Path
import telegram_live

LABELS = {
    'ru': ('Панель принтера','Статус','Фото','Пауза','Продолжить','Отмена печати','Пауза + стол ↓','Повтор печати','Файлы','Сушка','Свет и фото','Ещё','ТО выполнено'),
    'en': ('Printer dashboard','Status','Photo','Pause','Resume','Cancel print','Pause + bed ↓','Reprint','Files','Drying','Light & photo','More','Service done'),
    'de': ('Druckerübersicht','Status','Foto','Pause','Fortsetzen','Druck abbrechen','Pause + Bett ↓','Erneut drucken','Dateien','Trocknen','Licht & Foto','Mehr','Wartung erledigt')
}
NAMES = ('heading','status','photo','pause','resume','stop','pause_lower','repeat','files','drying','camera','more','record_maintenance')
ICONS = {'status':'◴','photo':'▣','pause':'Ⅱ','resume':'▷','stop':'■','repeat':'↻','files':'▤',
         'camera':'◉','drying':'♨','more':'•••','calibrate_vibration':'∿','calibrate_flow':'◒',
         'calibrate_bed':'▱','calibration_status':'◴','light_on':'☀','light_off':'☾'}
STYLES = {'live':'success','stop':'danger','stop_calibration':'danger','stop_drying':'danger',
          'status':'primary','photo':'primary','calibration_status':'primary'}


def language(config):
    lang = config.get('controlLanguage')
    return lang if lang in LABELS else 'en'


def decorate(actions, config, default):
    lang = language(config)
    short = dict(zip(NAMES, LABELS[lang]))
    result = []
    if default or any(cmd == 'module_status' and arg == 'camera' for _,cmd,arg in actions):
        result.append(('▶  '+telegram_live.COPY[lang][0], 'live', None))
    for label,cmd,arg in actions:
        if arg is None:
            label = short.get(cmd,label)
            if cmd in ICONS: label = ICONS[cmd]+'  '+label
        result.append((label,cmd,arg))
    return result


def keyboard(buttons, items, paired):
    rows, pair = [], []
    for button,(cmd,arg) in zip(buttons,items):
        if cmd in STYLES: button['style'] = STYLES[cmd]
        if not paired or cmd in ('live','start','companion','clear'):
            if pair: rows.append(pair)
            pair = []
            rows.append([button])
            continue
        pair.append(button)
        if len(pair)==2:
            if max(len(b['text']) for b in pair)>17: rows.extend([[b] for b in pair])
            else: rows.append(pair)
            pair = []
    if pair: rows.append(pair)
    return rows


def main_actions(bot,config):
    from u1_telegram_control import MENU_COMMANDS
    actions = [('↗  '+COMPANION[language(config)][0],'companion',None)]+decorate([(bot.text(config,label),cmd,None)
                     for cmd,label in MENU_COMMANDS+(('commands','commands'),)],config,True)+[(CLEAR[language(config)][0],'clear',None)]
    return [item for item in actions if bot.supports(*item[1:])]


def main_keyboard(bot,config):
    actions=main_actions(bot,config)
    rows=keyboard([{'text':name[:80]} for name,_,_ in actions],
                  [(cmd,None) for _,cmd,_ in actions],True)
    return {'keyboard':rows,'resize_keyboard':False,'is_persistent':True,'one_time_keyboard':False}


def shortcut(bot,config,text):
    if config.get('controlEnabled') is True:
        for label,cmd,_ in main_actions(bot,config):
            if text == label[:80]: return cmd
    return None


def show(bot,config,heading,rows,default=False):
    if not default:
        bot.say(config,heading or LABELS[language(config)][0],rows)
        return
    bot.authorize(config)
    if not config.get('controlEnabled'): return
    title = heading or LABELS[language(config)][0]
    bot.sender.call(config['botToken'],'sendMessage',{
        'chat_id':config['chatId'],'text':'◈  Print Companion   ·   '+title,
        'reply_markup':main_keyboard(bot,config)})
    companion(bot, config, panel=True)


def send_panel(sender, config, title, rows):
    # Telegram keeps one copy of this public header. Never use a camera photo here.
    payload = {'chat_id':config['chatId'], 'caption':title, 'reply_markup':{'inline_keyboard':rows}}
    revision, file_id = getattr(sender, '_panel', (None, None))
    if revision == config['revision'] and file_id:
        try:
            sender.call(config['botToken'], 'sendPhoto', dict(payload, photo=file_id))
            return
        except ValueError:
            sender._panel = None, None
            raise
    payload['reply_markup'] = json.dumps(payload['reply_markup'])
    image = Path(__file__).with_name('telegram-panel.jpg').read_bytes()
    result = sender.call(config['botToken'],'sendPhoto',payload,photo=image)
    if isinstance(result,dict) and result.get('photo'):
        sender._panel = config['revision'],result['photo'][-1].get('file_id')


COMPANION = {
    'ru': ('Открыть Companion', 'Открой ссылку в сети принтера.', 'Не удалось определить адрес U1. Проверь Wi-Fi и повтори /companion.'),
    'en': ('Open Companion', 'Open this link on the printer’s network.', 'U1 address unavailable. Check Wi-Fi and retry /companion.'),
    'de': ('Companion öffnen', 'Öffne den Link im Netzwerk des Druckers.', 'U1-Adresse nicht verfügbar. WLAN prüfen und /companion erneut senden.')
}


def companion_url():
    import ipaddress, socket
    # Ask the OS which local interface it would use. No datagram is sent.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(('192.0.2.1', 9))
        ip = ipaddress.IPv4Address(sock.getsockname()[0])
    if not any(ip in ipaddress.ip_network(net) for net in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12','100.64.0.0/10')):
        raise ValueError('No LAN address')
    return 'https://'+str(ip)+'/print-companion/#/u1-filaments'


def companion(bot, config, panel=False):
    if config.get('controlEnabled') is not True: return
    bot.authorize(config)
    label, note, error = COMPANION[language(config)]
    try:
        url=companion_url()
    except (OSError,ValueError):
        bot.say(config,error)
        return
    rows=[[{'text':'↗  '+label,'style':'success','url':url}]]
    if panel and hasattr(bot.sender,'send_panel'):
        try:
            bot.sender.send_panel(config,note,rows)
            return
        except (OSError,ValueError):
            bot.authorize(config)
    try:
        bot.sender.call(config['botToken'],'sendMessage',{
            'chat_id':config['chatId'],'text':note,'reply_markup':{'inline_keyboard':rows}})
    except ValueError:
        bot.say(config,label+'\n'+url+'\n\n'+note)


CLEAR = {
    'ru': ('🗑 Очистить чат', 'Удалить ваши сообщения и ответы бота, включая фото, в этом чате за последние 48 часов? До 1000 последних сообщений. Отменить удаление нельзя.', 'Удалить', 'Отмена', 'Очистка отменена.', 'Запрос устарел. Нажмите «Очистить чат» ещё раз.', 'Telegram не подтвердил полную очистку. Часть сообщений могла остаться.'),
    'en': ('🗑 Clear chat', 'Delete your messages and bot replies including photos from this chat over the last 48 hours? Up to 1,000 recent messages. This cannot be undone.', 'Delete', 'Cancel', 'Cancelled.', 'Request expired. Tap Clear chat again.', 'Telegram did not confirm the entire cleanup. Some messages may remain.'),
    'de': ('🗑 Chat leeren', 'Deine Nachrichten und Bot-Antworten samt Fotos der letzten 48 Stunden in diesem Chat löschen? Bis zu 1000 Nachrichten. Das lässt sich nicht rückgängig machen.', 'Löschen', 'Abbrechen', 'Abgebrochen.', 'Anfrage abgelaufen. Tippe erneut auf Chat leeren.', 'Telegram hat die Löschung nicht vollständig bestätigt. Einige Nachrichten sind möglicherweise noch da.')
}

def ask_clear(bot, cfg):
    bot.authorize(cfg)
    if getattr(bot,'_cleanup',None) and bot._cleanup.is_alive():return
    text = CLEAR[language(cfg)]
    nonce = secrets.token_hex(12)
    buttons = [[{'text':text[3],'callback_data':'keep:'+nonce},
                {'text':text[2],'style':'danger','callback_data':'wipe:'+nonce}]]
    bot._clear_request = None
    reply = bot.sender.call(cfg['botToken'],'sendMessage',{'chat_id':cfg['chatId'],
        'text':text[1],'reply_markup':{'inline_keyboard':buttons}})
    mid = reply['message_id']
    if type(mid) is int and mid>0:
        bot._clear_request=(nonce,mid,cfg['revision'],cfg['chatId'],time.monotonic()+60)

def clear_reply(bot,cfg,data,message):
    bot.authorize(cfg)
    pending=getattr(bot,'_clear_request',None)
    text=CLEAR[language(cfg)]
    mid=message.get('message_id')
    if (not pending or pending[:4]!=(data[5:],mid,cfg['revision'],cfg['chatId'])
            or time.monotonic()>pending[4]):
        bot.say(cfg,text[5])
        return
    bot._clear_request=None
    def finish(label):
        bot.authorize(cfg)
        bot.sender.call(cfg['botToken'],'editMessageText',{'chat_id':cfg['chatId'],
            'message_id':mid,'text':label,'reply_markup':{'inline_keyboard':[]}})
    if data.startswith('keep:'):
        finish(text[4])
        return
    if not data.startswith('wipe:'):return
    def work():
        try:
            clear_recent(bot,cfg,mid)
        except ValueError:
            try:finish(text[6])
            except ValueError:pass
    # Keep the control loop responsive to print commands while clearing.
    bot._cleanup=threading.Thread(target=work,daemon=True,name='tg-clear')
    bot._cleanup.start()


class DeleteRejected(ValueError):
    """Telegram rejected a message or batch (HTTP 400), not a transport failure."""


def clear_recent(bot,cfg,mid):
    # The private chat and prompt were authenticated in handle() and clear_reply().
    # Never include newer messages, even when a print alert arrives mid-cleanup.
    if type(mid) is not int or mid<=0:raise ValueError()
    def request(method,**fields):
        bot.authorize(cfg)
        result=bot.sender.call(cfg['botToken'],method,dict(chat_id=cfg['chatId'],**fields))
        if result is not True:raise ValueError()
    skipped=0
    def remove(lo,hi):
        nonlocal skipped
        if skipped>=5:return
        try:
            if lo==hi:
                request('deleteMessage',message_id=lo)
            else:
                request('deleteMessages',message_ids=list(range(lo,hi+1)))
            skipped=0
        except DeleteRejected:
            if lo==hi:
                skipped+=1
                return
            half=(lo+hi)//2
            remove(half+1,hi)
            remove(lo,half)
    top=mid-1
    floor=max(1,mid-1000)
    width=8
    while top>=floor and skipped<5:
        first=max(floor,top-width+1)
        remove(first,top)
        top=first-1
        width=100
    request('deleteMessage',message_id=mid)


_link_status={'linked': False, 'verified': False}

def link_status():
    return dict(_link_status)


def sync_button(bot,cfg):
    # The persistent input button cannot open a regular URL. Only retire our
    # previous Web App registrations. The chat card uses an ordinary URL.
    bot.authorize(cfg)
    chat={'chat_id':cfg['chatId']}
    def read():
        return bot.sender.call(cfg['botToken'],'getChatMenuButton',chat)
    current=read()
    if current.get('type')!='web_app':
        return current.get('type') in ('commands','default')
    url=current.get('web_app',{}).get('url','')
    if not (url.endswith('/print-companion/telegram.html') or
            url.startswith(telegram_live.ORIGIN+'/mini/')):
        return False
    bot.authorize(cfg)
    bot.sender.call(cfg['botToken'],'setChatMenuButton',dict(chat,menu_button={'type':'commands'}))
    return read().get('type')=='commands'


def restore_chat_menu(bot, ready=None):
    previous=None
    while True:
        if ready is not None:
            ready.wait()
        try:
            cfg=bot.sender.config()
            if not bot.active(cfg):
                previous=None
                _link_status.update(linked=False,verified=False)
            elif cfg['revision']!=previous:
                _link_status.update(linked=True,verified=False)
                if sync_button(bot,cfg):
                    _link_status.update(verified=True)
                    previous=cfg['revision']
        except Exception:
            _link_status.update(verified=False)
            previous=None
        time.sleep(60)
