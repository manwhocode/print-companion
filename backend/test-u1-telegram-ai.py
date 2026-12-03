import importlib.util,json,tempfile,unittest,uuid,time
import hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from u1_telegram_ai import handle_request,authorize_binding
from u1_ai.storage import atomic,read
from u1_ai.agent import Agent
spec=importlib.util.spec_from_file_location('ai_fixtures',Path(__file__).with_name('test-u1-ai.py'))
fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)
spec=importlib.util.spec_from_file_location('telegram_fixtures',Path(__file__).with_name('test-u1-telegram-control.py'))
tg=importlib.util.module_from_spec(spec);spec.loader.exec_module(tg)

class BridgeTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.config={'gptEnabled':True,'controlEnabled':True,'revision':'r1','botToken':'test-bot-token','chatId':'7'}
  atomic(self.root/'telegram-private.json',self.config);atomic(self.root/'telegram-ai.key','secret')
  self.app=SimpleNamespace(agent=Mock(),gateway=Mock(),settings=Mock(),root=self.root)
  self.headers={'X-U1-Telegram-Key':'secret'};self.data={'action':'chat','revision':'r1','chatId':'7','text':'hello','chat':str(uuid.uuid4())}
 def call(self,**changes):return handle_request(self.app,self.headers,{**self.data,**changes},self.root)
 def test_secret_binding_and_owner_are_required(self):
  with self.assertRaises(PermissionError):handle_request(self.app,{},self.data,self.root)
  with self.assertRaises(PermissionError):self.call(revision='old')
  atomic(self.root/'jobs'/(self.data['chat']+'.json'),{'owner':'someone-else','state':'completed'})
  with self.assertRaises(PermissionError):self.call(action='job',job=self.data['chat'])
  self.app.agent.submit.assert_not_called()
 def test_chat_forces_confirmation_and_keeps_same_connection(self):
  self.call();kind,payload,owner=self.app.agent.submit.call_args.args
  self.assertEqual(kind,'chat');self.assertTrue(payload['_forceConfirmation']);self.assertEqual(payload['_telegramBinding']['revision'],'r1')
  self.assertNotIn(self.config['botToken'],json.dumps(payload));self.assertEqual(len(owner),64)
 def test_revocation_and_read_only_block_confirmation(self):
  self.config['controlEnabled']=False;atomic(self.root/'telegram-private.json',self.config)
  with self.assertRaises(PermissionError):self.call(action='confirm',id=str(uuid.uuid4()))
  self.config['gptEnabled']=False;atomic(self.root/'telegram-private.json',self.config)
  with self.assertRaises(PermissionError):self.call()
  self.app.agent.submit.assert_not_called()
 def test_confirmation_accepts_native_ok_string_result(self):
  owner=hashlib.sha256(('telegram:'+self.config['botToken']+':7').encode()).hexdigest()
  action=str(uuid.uuid4());job=str(uuid.uuid4())
  atomic(self.root/'actions'/(action+'.json'),{'owner':owner,'tool':'set_cover_fan'})
  atomic(self.root/'jobs'/(job+'.json'),{'owner':owner,'state':'completed','kind':'confirm','actionId':action,'result':'ok'})
  result=self.call(action='job',job=job)
  self.assertEqual(result['confirmedTool'],'set_cover_fan');self.assertEqual(result['text'],'')

class ConfirmationTest(fixtures.Tests):
 # Run only this regression, using the existing realistic gateway fixture.
 def test_telegram_never_auto_executes_with_browser_autoconfirm_enabled(self):
  self.enable('control');self.settings.change({'revision':self.settings.get()['revision'],'requireConfirmation':False})
  responses=[{'output':[{'type':'function_call','name':'pause_print','arguments':'{}','call_id':'a'}]}, {'output':[{'type':'message','content':[{'type':'output_text','text':'Ready for confirmation'}]}]}]
  class Client:
   def response(*args):return responses.pop(0)
  agent=Agent(self.settings,self.gateway,self.root,lambda key:Client())
  result=agent.chat('pause',self.chat,'owner',force_confirmation=True)
  self.assertTrue(result['message']['proposals'])
  self.assertEqual([row[0] for row in self.moon.calls],['print_player_state'])
  self.assertFalse(self.settings.get()['requireConfirmation'])

class BotTests(tg.Tests):
 def test_plain_text_is_gpt_only_and_actions_wait_for_click(self):
  self.sender.cfg['gptEnabled']=True;fake=Mock()
  fake.request.return_value={'job':'fake-job'}
  fake.wait.return_value={'text':'/stop is a command, not executed here.','actions':[{'id':str(uuid.uuid4()),'tool':'pause_print','expires':1090}]}
  self.bot.ai=fake
  self.handle(self.message(1,'hello'))
  deadline=time.monotonic()+2
  while self.bot.gpt_busy and time.monotonic()<deadline:time.sleep(.01)
  self.assertFalse(self.bot.gpt_busy);self.assertEqual(self.moon.actions,[])
  self.assertEqual(fake.request.call_args.args[0],'chat')
  pending=self.bot.state()['gptActions'];self.assertEqual(len(pending),1)
  nonce=next(iter(pending));fake.wait.return_value={'actions':[]}
  self.handle(self.callback(2,'ga:'+nonce))
  while self.bot.gpt_busy and time.monotonic()<deadline:time.sleep(.01)
  self.handle(self.callback(3,'ga:'+nonce))
  self.assertEqual(sum(call.args[0]=='confirm' for call in fake.request.call_args_list),1)

if __name__=='__main__':
 suite=unittest.TestLoader().loadTestsFromTestCase(BridgeTests)
 suite.addTest(ConfirmationTest('test_telegram_never_auto_executes_with_browser_autoconfirm_enabled'))
 suite.addTest(BotTests('test_plain_text_is_gpt_only_and_actions_wait_for_click'))
 result=unittest.TextTestRunner().run(suite);raise SystemExit(not result.wasSuccessful())
