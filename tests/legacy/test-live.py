import hashlib,hmac,json,unittest,time
from pathlib import Path
from unittest.mock import Mock,patch
from urllib.parse import urlencode
from tempfile import TemporaryDirectory
import telegram_live as live
from u1_telegram_control import TelegramControl

CFG = dict(controlEnabled=True, chatId='7', revision='one', botToken='test',controlLanguage='ru',controlSince=1)


def signed(user=7,when=1000,token='test'):
    fields = dict(query_id='abcd',auth_date=str(when),user=json.dumps({'id':user,'first_name':'A & B'}))
    check = '\n'.join(k+'='+fields[k] for k in sorted(fields))
    fields['hash'] = hmac.new(hmac.digest(b'WebAppData',token.encode(),'sha256'),check.encode(),'sha256').hexdigest()
    return urlencode(fields)


class Tests(unittest.TestCase):
    def setUp(self):
        cache=TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.sender=Mock(spec=['folder','config','call'],folder=Path(cache.name))
        self.sender.config.return_value=CFG
        self.bot=TelegramControl(self.sender,Mock(),moon=Mock())

    def test_signed_private_owner_only(self):
        self.assertTrue(live.verify(signed(),CFG,1005))
        for raw in (signed(8),signed(when=800),signed(when=1050),signed(token='other'),
                    signed()+'&user=7', signed().replace('abcd','efgh'),None,'','x'*8300):
            self.assertFalse(live.verify(raw,CFG,1005))
        self.assertFalse(live.verify(signed(),dict(CFG,controlEnabled=False),1005))

    def test_viewer_bound_to_current_config(self):
        self.bot._viewer=Mock()
        self.assertTrue(live.active(self.bot,CFG,self.bot._viewer))
        for patch in (dict(revision='two'),dict(chatId='8'),dict(botToken='other'),dict(controlEnabled=False)):
            self.sender.config.return_value=dict(CFG,**patch)
            self.assertFalse(live.active(self.bot,CFG,self.bot._viewer))

    def test_launch_buttons_only_in_private_chat(self):
        for lang in ('de','en','ru'):
            cfg=dict(CFG,controlLanguage=lang)
            for name in ('start','camera'):
                with patch('telegram_ui.companion_url',return_value='https://192.168.0.45/print-companion/#/u1-filaments'):
                    self.bot.dispatch(cfg,name)
                if name=='start':
                    link=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard'][0][0]
                    self.assertEqual(link['url'],'https://192.168.0.45/print-companion/#/u1-filaments')
                    self.assertNotIn('web_app',link)
                    main=self.sender.call.call_args_list[-2].args[2]['reply_markup']
                    self.assertFalse(main['resize_keyboard'])
                    self.assertTrue(main['is_persistent'])
                    self.assertIn(live.COPY[lang][0],main['keyboard'][1][0]['text'])
                    continue
                rows=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard']
                self.assertEqual(len(rows[0]),1)
                self.assertIn(live.COPY[lang][0],rows[0][0]['text'])
                self.assertEqual(rows[0][0]['style'],'success')
            self.bot.dispatch(cfg,'commands')
            self.assertIn('/stoplive',self.sender.call.call_args.args[2]['text'])
        self.bot.gallery.camera.snapshot.assert_not_called()
        with patch.object(live,'command') as cmd:
            for i,(author,kind) in enumerate([(9,'private'),(7,'group'),(7,'private')]):
                self.bot.handle({'update_id':i,'message':{'chat':{'id':7,'type':kind},'from':{'id':author},
                                'date':int(time.time()),'text':'/live'}},CFG)
            cmd.assert_called_once_with(self.bot,CFG,'live')


    def test_chat_clear_is_scoped_confirmed_and_single_use(self):
        import telegram_ui as ui
        self.sender.call.return_value={'message_id':104}
        self.assertIn(ui.CLEAR['ru'][0],[x['text'] for row in ui.main_keyboard(self.bot,CFG)['keyboard'] for x in row])
        self.bot.dispatch(CFG,'clear')
        data=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard'][0][1]['callback_data']
        self.sender.call.reset_mock()
        self.sender.call.return_value=True
        def press(n,who,prompt,value):
            self.bot.handle({'update_id':n,'callback_query':{'id':str(n),'from':{'id':who},'data':value,
                'message':{'chat':{'id':7,'type':'private'},'message_id':prompt}}},CFG)
        def bulk():
            return [x.args[2] for x in self.sender.call.call_args_list if x.args[1]=='deleteMessages']
        press(1,8,104,data)
        press(2,7,105,data)
        self.assertFalse(bulk())
        press(3,7,104,data)
        self.bot._cleanup.join(2)
        press(4,7,104,data)
        self.assertEqual([x['chat_id'] for x in bulk()],['7','7'])
        self.assertEqual(sorted(i for x in bulk() for i in x['message_ids']),list(range(1,104)))
        self.sender.call.return_value={'message_id':107}
        self.bot.dispatch(CFG,'clear')
        keep=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard'][0][0]['callback_data']
        press(5,7,107,keep)
        press(6,7,107,'wipe:'+keep[5:])
        self.assertEqual(len(bulk()),2)

    def test_companion_link(self):
        import telegram_ui as ui
        old={'type':'web_app','web_app':{'url':'https://192.168.0.45/print-companion/telegram.html'}}
        self.sender.call.side_effect=[old,True,{'type':'commands'}]
        self.assertTrue(ui.sync_button(self.bot,CFG))
        self.assertEqual(self.sender.call.call_args_list[1].args[2],{'chat_id':'7','menu_button':{'type':'commands'}})
        self.assertEqual(ui.shortcut(self.bot,CFG,'↗  Открыть Companion'),'companion')

    def test_cleanup_mixed_dates(self):
        import telegram_ui as ui
        deleted=set()
        def telegram(token,method,payload):
            ids=payload['message_ids'] if method=='deleteMessages' else [payload['message_id']]
            self.assertTrue(0<len(ids)<=100)
            self.assertEqual(sorted(ids),ids)
            if set(ids).intersection({97}) or min(ids)<=80:raise ui.DeleteRejected()
            deleted.update(ids)
            return True
        self.sender.call.side_effect=telegram
        ui.clear_recent(self.bot,CFG,105)
        self.assertEqual(deleted,set(range(81,106))-{97})
        self.assertLess(self.sender.call.call_count,35)

    def test_cleanup_does_not_retry_rate_limit(self):
        import telegram_ui as ui
        self.sender.call.side_effect=ValueError('wait')
        with self.assertRaises(ValueError):ui.clear_recent(self.bot,CFG,1200)
        self.assertEqual(self.sender.call.call_count,1)

    def test_http_errors(self):
        from u1_camera_telegram import TelegramPhotos
        from urllib.error import HTTPError
        import telegram_ui as ui
        for code in (400,429,500):
            with patch('urllib.request.urlopen',side_effect=HTTPError('test',code,'x',{},None)):
                with self.assertRaises(ValueError) as err:
                    TelegramPhotos.call(None,'dummy','deleteMessages',{'message_ids':[1]})
                self.assertEqual(isinstance(err.exception,ui.DeleteRejected),code==400)

    def test_old_stop_cannot_end_new_session(self):
        self.bot._live_handle='b'*20
        proc=self.bot._viewer=Mock()
        proc.poll.return_value=None
        live.command(self.bot,CFG,'stoplive','a'*20)
        proc.kill.assert_not_called()
        live.command(self.bot,CFG,'stoplive','b'*20)
        proc.kill.assert_called_once()

    def test_telemetry_filters_file_names(self):
        self.bot.moon.api.return_value={'status':{'print_stats':{'state':'printing','filename':'personal.gcode'},
            'toolhead':{'extruder':'extruder1'},'extruder1':{'temperature':212.2},'virtual_sdcard':{'progress':.555}}}
        self.assertEqual(json.loads(live.telemetry(self.bot)),dict(liveSeconds=1800,state='printing',nozzle=212,bed=None,percent=56))
        self.bot.moon.relay.assert_not_called()


if __name__=='__main__':unittest.main()
