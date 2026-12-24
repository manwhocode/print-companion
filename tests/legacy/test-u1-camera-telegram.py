import json,tempfile,time,unittest,uuid
from pathlib import Path
from unittest.mock import Mock
from u1_camera_telegram import TelegramPhotos,write

TOKEN='123456:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'

class TelegramTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name);(self.folder/'photos').mkdir()
        self.now=time.time()
        self.row={'id':str(uuid.uuid4()),'filename':'model.gcode','createdAt':self.now,'source':'finish'}
        (self.folder/'photos'/(self.row['id']+'.jpg')).write_bytes(b'\xff\xd8image\xff\xd9')
        self.jobs=[]
        self.sender=TelegramPhotos(self.folder,lambda _: {'jobs':self.jobs},autostart=False)
        self.sender.call=Mock(return_value={})
    def enable(self,chat='1234'):
        self.sender.save({'botToken':TOKEN,'chatId':chat,'enabled':True,'caption':'Print completed'})
    def complete(self,status='completed'):
        self.jobs=[{'filename':'model.gcode','start_time':self.now-60,'end_time':self.now+1,'status':status}]
    def test_secret_is_write_only_and_empty_token_preserves_it(self):
        self.enable();self.sender.save({'botToken':'','enabled':True,'chatId':'1234'})
        self.assertTrue(self.sender.state()['tokenStored'])
        self.assertNotIn(TOKEN,json.dumps(self.sender.state()))
        self.assertEqual(self.sender.config()['botToken'],TOKEN)
    def test_manual_disabled_and_unfinished_jobs_never_send(self):
        self.sender.enqueue(self.row);self.sender.tick();self.sender.call.assert_not_called()
        self.enable();self.sender.enqueue({**self.row,'source':'manual'})
        self.assertEqual(self.sender.queue(),[])
        self.sender.enqueue(self.row);self.sender.tick();self.sender.call.assert_not_called()
    def test_completion_sends_once_and_keeps_photo(self):
        self.enable();self.sender.enqueue(self.row);self.complete()
        self.sender.tick();self.sender.tick()
        self.assertEqual(self.sender.call.call_count,1)
        args=self.sender.call.call_args.args
        self.assertEqual(args[1],'sendPhoto');self.assertEqual(args[2]['chat_id'],'1234')
        self.assertEqual(args[3],b'\xff\xd8image\xff\xd9')
        self.assertEqual(self.sender.queue()[0]['state'],'sent')
        self.assertTrue((self.folder/'photos'/(self.row['id']+'.jpg')).exists())
    def test_cancelled_and_later_reprints_do_not_send(self):
        self.enable();self.sender.enqueue(self.row);self.complete('cancelled');self.sender.tick()
        self.sender.call.assert_not_called();self.assertEqual(self.sender.queue()[0]['state'],'skipped')
        self.sender.enqueue({**self.row,'id':str(uuid.uuid4())})
        self.complete();self.jobs[0]['start_time']=self.now+1;self.sender.tick()
        self.sender.call.assert_not_called()
    def test_recipient_change_invalidates_queued_photos(self):
        self.enable();self.sender.enqueue(self.row);self.enable('9999');self.complete();self.sender.tick()
        self.sender.call.assert_not_called()
    def test_failure_does_not_repeat_and_crash_recovery_does_not_duplicate(self):
        self.enable();self.sender.enqueue(self.row);self.complete()
        self.sender.call.side_effect=OSError('offline')
        self.sender.tick();self.sender.tick()
        self.assertEqual(self.sender.call.call_count,1);self.assertEqual(self.sender.state()['status'],'failed')
        write(self.sender.queue_path,[{**self.row,'state':'sending','revision':self.sender.config()['revision']}])
        recovered=TelegramPhotos(self.folder,lambda _: {'jobs':self.jobs},autostart=False)
        recovered.call=Mock();recovered.tick();recovered.call.assert_not_called()
        self.assertEqual(recovered.queue()[0]['state'],'uncertain')
    def test_pairing_accepts_only_matching_private_start(self):
        self.enable();self.sender.call=Mock(return_value={'username':'printer_test_bot'})
        url=self.sender.pair()['url'];code=self.sender.config()['pair']['code']
        self.assertIn('u1photo_'+code,url)
        self.sender.call.return_value=[{'message':{'text':'/start wrong','chat':{'id':888,'type':'private'}}}]
        with self.assertRaises(ValueError):self.sender.connect()
        self.assertEqual(self.sender.config()['chatId'],'1234')
        self.sender.call.return_value=[{'message':{'text':'/start u1photo_'+code,'chat':{'id':777,'type':'private'}}}]
        self.assertEqual(self.sender.connect()['chatId'],'777')

if __name__=='__main__':unittest.main()
