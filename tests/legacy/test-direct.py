"""Exercise the actual packaged loopback API without a printer or Moonraker."""
import concurrent.futures
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, Mock
import uuid

import b3_moon
import direct_api as rpc
import u1_scheduler


class FakeStore:
    def __init__(self, path):
        self.journal = Path(path) / 'journal'
        self.calls = []
        self.grants = set()
        self.state = 'ready'

    def get(self, ns, key, default=None):
        if ns == rpc.GRANTS:
            return 1 if key in self.grants else None
        assert (ns, key) == ('b3_print_companion', 'u1_data_storage_v1')
        return {'state':self.state, 'version':1}

    def delete(self, ns, key):
        assert ns == rpc.GRANTS
        self.grants.remove(key)

    def handle(self, ident, request):
        self.calls.append((ident, request))
        return {'operation':request['operation'], 'id':ident}


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.broker = rpc.Dispatcher()
        cls.server = rpc.LocalServer(cls.broker, 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(2)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = self.broker.store = FakeStore(tmp.name)

    def post(self, mode, body, token='', **extra):
        host = 'printer.invalid:4430'
        headers = {'Host':host, 'Origin':'https://'+host, 'Content-Type':'application/json',
                   'X-Companion-Action':mode, 'X-Companion-Session':token, 'X-Companion-Scheme':'https'}
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            conn.request('POST','/',json.dumps(body),{**headers,**extra})
            reply = conn.getresponse()
            self.assertEqual(reply.getheader('Cache-Control'),'no-store')
            return reply.status, json.loads(reply.read())
        finally:
            conn.close()

    def authorize(self):
        challenge = self.post('challenge',{})[1]['challenge']
        self.store.grants.add(challenge)
        code, result = self.post('open',dict(challenge=challenge))
        self.assertEqual(code,200)
        self.assertFalse(self.store.grants)
        self.assertEqual(self.post('open',dict(challenge=challenge))[0],403)
        return result['token']

    def body(self, operation='print_player_state', **fields):
        return {**dict(operation=operation, payload={}, id=str(uuid.uuid4()), timeoutMs=1000), **fields}

    def test_require_proof_and_origin(self):
        self.assertEqual(self.server.server_address[0],'127.0.0.1')
        for h in [{'Origin':'http://printer.invalid:4430'}, {'Origin':'https://other.invalid'},
                  {'Sec-Fetch-Site':'cross-site'}, {'Content-Type':'text/plain'}]:
            self.assertEqual(self.post('challenge',{},**h)[0],403)
        challenge = self.post('challenge',{})[1]
        self.assertEqual(self.post('open',challenge)[0],403)
        self.assertEqual(self.post('call',self.body(),'bad'),(401,{'renew':True}))
        self.assertFalse(self.store.calls)

    def test_expired_session(self):
        token = self.authorize()
        self.server.access.live[token] = (time.monotonic()-1,'https://printer.invalid:4430')
        self.assertEqual(self.post('call',self.body(),token),(401,{'renew':True}))
        self.assertFalse(self.store.calls)

    def test_reject_invalid_calls(self):
        token = self.authorize()
        for change in [dict(operation='telegram_control'),dict(operation='script'),dict(b3VoiceLink='test'),
                       dict(id='bad'),dict(payload=[]),dict(timeoutMs=True),dict(timeoutMs=300001),
                       dict(payload={'bad':float('nan')})]:
            self.assertEqual(self.post('call',self.body(**change),token)[0],400,change)
        self.assertFalse(self.store.calls)

    def test_expired_queue_has_no_side_effects(self):
        token = self.authorize()
        body = self.body('inventory',timeoutMs=25)
        self.assertEqual(self.post('call',body,token)[0],503)
        self.broker.serve_for(.02)
        self.assertEqual(self.post('call',body,token)[1]['ok'],False)
        self.assertFalse(self.store.calls)

    def test_read_during_blocked_write_and_no_replay(self):
        token = self.authorize()
        body = self.body('inventory',timeoutMs=2000)
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            write = pool.submit(self.post,'call',body,token)
            deadline = time.monotonic()+1
            while self.broker.queue.empty() and time.monotonic()<deadline:
                time.sleep(.002)
            self.assertFalse(self.broker.queue.empty())
            self.assertTrue(self.post('call',self.body(),token)[1]['ok'])
            self.assertFalse(write.done())
            self.broker.serve_for(.02)
            self.assertTrue(write.result()[1]['ok'])
        self.assertFalse(self.post('call',body,token)[1]['ok'])
        self.assertEqual([r['operation'] for _,r in self.store.calls],['print_player_state','inventory'])

    def test_recovery_and_stale_deadline(self):
        req = dict(operation='inventory',payload={},expiresAt=time.time()+5)
        self.store.journal.touch()
        with self.assertRaises(ValueError): self.broker.execute('id',req)
        self.store.journal.unlink()
        self.store.state='recovering'
        with self.assertRaises(ValueError): self.broker.execute('id',req)
        self.store.state='ready'
        with self.assertRaises(ValueError): self.broker.execute('id',dict(req,expiresAt=time.time()-1))
        self.assertFalse(self.store.calls)

    def test_long_timeout_is_only_for_stock_power_recovery(self):
        token = self.authorize()
        with patch.object(self.broker,'call',return_value={}) as send:
            for operation, ms, code in [('recovery_resume',1800000,200),('recovery_resume',1800001,400),
                                        ('inventory',1800000,400)]:
                body = self.body(operation,timeoutMs=ms)
                self.assertEqual(self.post('call',body,token)[0],code)
            send.assert_called_once()
            self.assertEqual(send.call_args[0][2],1800)

    def test_print_display_does_not_depend_on_storage_during_commit(self):
        self.store.journal.touch()
        token=self.authorize()
        with patch.object(self.store,'get',side_effect=AssertionError('unexpected database access')):
            self.assertTrue(self.post('call',self.body(),token)[1]['ok'])

    def test_internal_relay_keeps_voice_expiry(self):
        broker=Mock(store=self.store)
        client=b3_moon.Moonraker()
        client.ident='test-link'
        client.api=Mock(side_effect=AssertionError('unexpected mailbox request'))
        expires=time.time()+3
        with patch.object(rpc,'dispatch',broker):
            client.relay('maintenance_state',{},expires_at=expires)
        ident, req, timeout = broker.call.call_args[0]
        self.assertRegex(ident,rpc.ID)
        self.assertTrue(0<timeout<=3)
        self.assertEqual(req['b3VoiceLink'],'test-link')
        self.assertEqual(req['expiresAt'],expires)
        client.api.assert_not_called()

    def test_display_reuses_snapshot_but_actions_check_again(self):
        state={'print_stats':dict(state='printing',filename='one.gcode'), 'webhooks':dict(state='ready'),
               'machine_state_manager':dict(main_state=1,action_code=0),'exception_manager':dict(exceptions=[]),
               'virtual_sdcard':dict(file_path='/test',file_position=5,file_size=10), 'purifier':dict(power_detected=True)}
        job=dict(status='in_progress',filename='one.gcode',job_id='1',start_time=10)
        reads=[]
        def api(path):
            reads.append(path)
            return {'jobs':[job]} if path.startswith('/server/history/') else {'status':state}
        control=Mock()
        player=u1_scheduler.TimedPause(api,self.store.journal.parent/'timer',control)
        data=player.player_state()
        self.assertTrue(data['canPause'])
        self.assertEqual(len(reads),2)
        job['job_id']='2'
        with self.assertRaises(ValueError):
            player.player_action(str(uuid.uuid4()),dict(action='pause',currentJob=data['currentJob']))
        self.assertEqual(len(reads),4)
        control.assert_not_called()


if __name__ == '__main__':
    unittest.main()
