"""Short-lived, private, read-only /gpt. No API credentials in the bot configuration."""
import threading
import time

from advisor import ask, validate

MESSAGES={
    'ru':('Откройте GPT в Companion по HTTPS и включите Telegram на час.',
          'Используйте /gpt вопрос, /gpt reset или /gpt off. Команды принтера доступны через /commands.',
          'История GPT очищена.', 'GPT отключён.', 'GPT занят или недоступен. Повторите позже.'),
    'en':('Open GPT in Companion over HTTPS and enable Telegram for one hour.',
          'Use /gpt question, /gpt reset or /gpt off. Printer controls are under /commands.',
          'GPT history cleared.', 'GPT disabled.', 'GPT busy or unavailable. Try again later.'),
    'de':('GPT in Companion über HTTPS öffnen und Telegram für eine Stunde einschalten.',
          'Nutze /gpt Frage, /gpt reset oder /gpt off. Druckersteuerung unter /commands.',
          'GPT-Verlauf gelöscht.', 'GPT ausgeschaltet.', 'GPT ist beschäftigt oder nicht erreichbar.')
}


class PrivateChat:
    def __init__(self):
        self.lock=threading.RLock()
        self.timer=None
        self.session=None
        self.busy=False

    def close(self, session=None):
        with self.lock:
            if session is not None and session is not self.session:
                return
            if self.timer:
                self.timer.cancel()
                self.timer=None
            if self.session:
                self.session.clear()
            self.session=None

    def current(self, cfg):
        s=self.session
        if s and (time.monotonic()>=s['expires'] or cfg.get('revision')!=s['revision']
                  or cfg.get('chatId')!=s['chat'] or not cfg.get('controlEnabled')):
            self.close()
        return self.session

    def settings(self, bot, action, payload):
        with self.lock:
            if action=='advisor_bot_stop':
                self.close()
                return {'seconds':0}
            if bot is None:
                raise ValueError('Telegram not installed')
            cfg=bot.sender.config()
            bot.authorize(cfg)
            if action=='advisor_bot_start':
                if set(payload)!={'key','model','status','consent'}:
                    raise ValueError('Invalid grant')
                validate(dict(payload,question='test'))
                self.close()
                self.session=dict(payload,chat=cfg['chatId'],revision=cfg['revision'],
                                  history=[],expires=time.monotonic()+3600)
                self.timer=threading.Timer(3600,self.close,(self.session,))
                self.timer.daemon=True
                self.timer.start()
            s=self.current(cfg)
            return {'seconds':max(0,int(s['expires']-time.monotonic())) if s else 0}

    def handle(self, bot, cfg, text):
        msg=MESSAGES.get(cfg.get('controlLanguage','en').split('-')[0],MESSAGES['en'])
        bot.authorize(cfg)
        command=(text or '').strip()
        with self.lock:
            s=self.current(cfg)
            if not s:
                response=msg[0]
            elif command.lower()=='off':
                self.close()
                response=msg[3]
            elif command.lower()=='reset':
                s['history']=[]
                response=msg[2]
            elif not command or len(command)>1500:
                response=msg[1]
            elif self.busy:
                response=msg[4]
            else:
                self.busy=True
                thread=threading.Thread(target=self.worker,args=(bot,cfg,s,command,msg[4]),daemon=True)
                try:
                    thread.start()
                except Exception:
                    self.busy=False
                    raise
                return
        bot.say(cfg,response)

    def worker(self,bot,cfg,s,text,error):
        try:
            with self.lock:
                if self.current(cfg) is not s or not bot.enabled('assistant'):
                    return
                history=s['history']
                payload={k:s[k] for k in ('key','model','status','consent')}
            bot.authorize(cfg)
            try:
                reply=ask(dict(payload,question=text,history=history))['answer']
            except Exception:
                reply=error
            with self.lock:
                if self.current(cfg) is not s or s['history'] is not history or not bot.enabled('assistant'):
                    return
                if reply!=error:
                    s['history']=(history+[dict(q=text,a=reply)])[-3:]
                delivered=s['history']
            for i in range(0,len(reply),3500):
                with self.lock:
                    if self.current(cfg) is not s or s['history'] is not delivered or not bot.enabled('assistant'):
                        return
                bot.say(cfg,reply[i:i+3500])
        except Exception:
            pass  # Lost binding or failed delivery. Never retry a paid request.
        finally:
            with self.lock:
                self.busy=False


chat=PrivateChat()
