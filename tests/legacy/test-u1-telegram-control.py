import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
from u1_telegram_control import TelegramControl,apply_control,MESSAGES,QUERY

class Sender:
    def __init__(self,folder):
        self.folder=folder;self.cfg={'botToken':'test','chatId':'7','revision':'r1','controlEnabled':True,'controlSince':990,'controlLanguage':'en'}
        self.call=Mock(return_value={});self.send=Mock()
    def config(self):return copy.deepcopy(self.cfg)

class Moon:
    def __init__(self):self.actions=[];self.reads=[];self.player={'canPause':True,'canResume':True,'canCancel':True,'currentJob':'job1'}
    def api(self,path):
        if path==QUERY:return {'status':{'print_stats':{'state':'printing','filename':'test.gcode'},'virtual_sdcard':{'progress':.5}}}
        if path.startswith('/server/files/list'):return [{'path':'test.gcode','modified':1}]
        if path.startswith('/server/history/list'):return {'jobs':[{'filename':'test.gcode'}]}
        return {}
    def relay(self,operation,payload,**kwargs):
        if operation=='telegram_control':self.actions.append((payload,kwargs));return {}
        self.reads.append(operation)
        if operation=='print_player_state':return self.player
        if operation=='print_player_prepare':return {'token':'plan1'}
        return {}

class Tests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        p=patch('telegram_ui.companion_url',return_value='https://192.0.2.1/print-companion/#/u1-filaments')
        p.start()
        self.addCleanup(p.stop)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.sender=Sender(Path(self.temp.name));self.moon=Moon();self.gallery=Mock();self.now=1000
        self.bot=TelegramControl(self.sender,self.gallery,self.moon,clock=lambda:self.now)
    def message(self,ident,text,date=1000,chat=7,author=7):
        return {'update_id':ident,'message':{'chat':{'id':chat,'type':'private'},'from':{'id':author},'date':date,'text':text}}
    def callback(self,ident,data):
        return {'update_id':ident,'callback_query':{'id':str(ident),'from':{'id':7},'message':{'chat':{'id':7,'type':'private'}},'data':data}}
    def handle(self,update):self.bot.handle(update,self.sender.config())
    def test_foreign_chat_sender_and_old_messages_never_execute(self):
        for update in (self.message(1,'/pause',chat=8),self.message(2,'/pause',author=8),self.message(3,'/pause',date=900)):
            self.handle(update)
        self.assertEqual(self.moon.actions,[]);self.sender.call.assert_not_called()
    def test_command_list_is_read_only_and_available_from_the_menu(self):
        self.handle(self.message(1, '/start'))
        keyboard = self.sender.call.call_args_list[-2].args[2]['reply_markup']['keyboard']
        commands_button = next(button for row in keyboard for button in row
                               if button['text'] == 'Command list')
        self.handle(self.message(2,commands_button['text']))
        from_menu = self.sender.call.call_args.args[2]['text']
        self.handle(self.message(3, '/commands'))
        self.assertEqual(self.sender.call.call_args.args[2]['text'], from_menu)
        self.assertIn('/status', from_menu)
        self.assertIn('Alexa (English)', from_menu)
        for voice_command in ('calibrate vibration', 'calibrate flow on head <one to four>',
                              'calibrate flow for all heads', 'my pairing code is <eight digits>', 'yes / no', 'stop'):
            self.assertIn(voice_command, from_menu.split('Alexa (English)\n', 1)[1].splitlines())
        self.assertIn('pause print', from_menu)
        self.assertEqual(self.moon.reads, [])
        self.assertEqual(self.moon.actions, [])
    def test_disabled_controls_do_not_process_messages(self):
        self.sender.cfg.update(controlEnabled=False, gptEnabled=True, controlLanguage='ru')
        self.handle(self.message(1, '/commands'))
        self.sender.call.assert_not_called()
    def test_pause_uses_checked_worker_gate_and_is_deduplicated(self):
        update=self.message(1,'/pause');self.handle(update);self.handle(update)
        self.assertEqual(len(self.moon.actions),1)
        payload,kwargs=self.moon.actions[0]
        self.assertEqual(payload['operation'],'print_player_action');self.assertEqual(payload['payload']['currentJob'],'job1')
        self.assertEqual(payload['revision'],'r1');self.assertGreater(kwargs['expires_at'],self.now)
    def test_stop_requires_confirmation_and_double_click_is_consumed(self):
        self.handle(self.message(1,'/stop'));self.assertEqual(self.moon.actions,[])
        nonce=self.bot.state()['pending']['nonce']
        self.handle(self.callback(2,'ok:'+nonce));self.handle(self.callback(3,'ok:'+nonce))
        self.assertEqual(len(self.moon.actions),1);self.assertEqual(self.moon.actions[0][0]['payload']['action'],'cancel')
    def test_expired_confirmation_and_disabled_access_do_not_execute(self):
        self.handle(self.message(1,'/resume'));nonce=self.bot.state()['pending']['nonce']
        self.now=1046;self.handle(self.callback(2,'ok:'+nonce));self.assertEqual(self.moon.actions,[])
        self.now=1000;self.handle(self.message(3,'/resume'));nonce=self.bot.state()['pending']['nonce']
        self.sender.cfg['controlEnabled']=False;self.handle(self.callback(4,'ok:'+nonce));self.assertEqual(self.moon.actions,[])
    def test_old_keyboard_survives_restart_and_file_menu_churn(self):
        self.sender.cfg['controlLanguage']='ru'
        self.bot.menu(self.sender.config(),[('Калибровки','calibrations',None)],heading='Print Companion')
        rows=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard']
        self.assertTrue(all(len(row)==1 or max(len(btn['text']) for btn in row)<=17 for row in rows))
        button=next(btn['callback_data'] for row in rows for btn in row if btn['text']=='Калибровки')
        state=self.bot.state()
        state['menus'][button.split(':')[1]]['expires']=self.now+180
        self.bot.path.write_text(json.dumps(state),encoding='utf-8')
        self.now+=38*60
        self.bot=TelegramControl(self.sender,self.gallery,self.moon,clock=lambda:self.now)
        for _ in range(12): self.bot.dispatch(self.sender.config(),'files')
        self.handle(self.callback(2,button))
        self.assertEqual(self.sender.call.call_args.args[2]['text'],'Калибровки')
        back=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard'][-1][-1]['callback_data']
        self.now+=86400
        self.handle(self.callback(3,back))
        self.assertTrue(self.sender.call.call_args_list[-2].args[2]['reply_markup']['is_persistent'])
        menus = self.bot.state()['menus']
        self.assertIn(button.split(':')[1],menus)
        self.assertEqual(len(menus),3)
        self.assertTrue(all(self.bot.fixed_menu(v['actions']) for v in menus.values()))
        self.assertFalse(self.moon.actions or self.moon.reads)

    def test_stale_snapshot_or_changed_binding_only_shows_new_menu(self):
        for n,(cmd,arg) in enumerate([('print','old.gcode'),('dry_profile',{'key':'old'}),('pause',None)]):
            self.bot.menu(self.sender.config(),[('test',cmd,arg)])
            data=self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard'][0][0]['callback_data']
            self.now+=181
            if cmd=='pause': self.sender.cfg['revision']='r2'
            self.handle(self.callback(n+1,data))
            self.assertTrue(self.sender.call.call_args_list[-2].args[2]['reply_markup']['is_persistent'])
            self.assertIsNone(self.bot.state()['pending'])
        self.assertFalse(self.moon.actions or self.moon.reads)

    def test_files_are_selected_then_prepared_then_confirmed(self):
        self.handle(self.message(1,'/files'));nonce=next(iter(self.bot.state()['menus']))
        self.handle(self.callback(2,'m:'+nonce+':0'));self.assertEqual(self.moon.actions,[])
        self.assertIn('print_player_prepare',self.moon.reads)
        nonce=self.bot.state()['pending']['nonce'];self.handle(self.callback(3,'ok:'+nonce))
        self.assertEqual(self.moon.actions[0][0]['operation'],'print_player_start')
        self.assertEqual(self.moon.actions[0][0]['payload']['token'],'plan1')
    def test_access_revoked_during_preflight_prevents_write(self):
        original=self.moon.relay
        def relay(operation,payload,**kwargs):
            result=original(operation,payload,**kwargs)
            if operation=='print_player_state':self.sender.cfg['controlEnabled']=False
            return result
        self.moon.relay=relay;self.handle(self.message(1,'/pause'));self.assertEqual(self.moon.actions,[])
    def test_poller_persists_offset_before_dispatch(self):
        self.sender.call=Mock(side_effect=lambda token,method,value: [self.message(50,'/pause')] if method=='getUpdates' else {})
        self.bot.poll();self.assertEqual(self.bot.state()['offset'],51);self.assertEqual(len(self.moon.actions),1)
        self.bot.poll();self.assertEqual(len(self.moon.actions),1)
    def test_catalog_has_all_21_locales_and_no_russian_in_english_or_german(self):
        self.assertEqual(len(MESSAGES),21)
        for lang in ('en','de'):
            self.assertFalse(any('\u0400'<=c<='\u04ff' for c in ''.join(MESSAGES[lang].values())))
    def test_corrupted_ledger_fails_closed_instead_of_replaying(self):
        self.bot.path.write_text('{invalid')
        with self.assertRaises(ValueError):self.bot.poll()
        self.assertEqual(self.moon.actions,[]);self.sender.call.assert_not_called()
    def test_worker_rechecks_authorization_and_rejects_raw_commands(self):
        folder=Path(self.temp.name);(folder/'camera').mkdir()
        path=folder/'camera/telegram-private.json';path.write_text(json.dumps(self.sender.cfg))
        store=Mock(folder=folder);store.handle.return_value={'ok':True}
        request={'revision':'r1','operation':'print_player_action','payload':{'action':'pause','currentJob':'job1'}}
        self.assertEqual(apply_control(store,'id',request),{'ok':True})
        path.write_text(json.dumps({**self.sender.cfg,'controlEnabled':False}))
        with self.assertRaises(ValueError):apply_control(store,'id',request)
        path.write_text(json.dumps(self.sender.cfg))
        with self.assertRaises(ValueError):apply_control(store,'id',{**request,'operation':'gcode_script'})
        with self.assertRaises(ValueError):apply_control(store,'id',{**request,'revision':'old'})
        self.assertEqual(store.handle.call_count,1)

if __name__=='__main__':unittest.main()
