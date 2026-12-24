import unittest, threading, time
from types import SimpleNamespace
from unittest.mock import patch
import internet_speed as speed


class Tests(unittest.TestCase):
    def setUp(self):
        self.m = speed.Meter()
        self.store = SimpleNamespace(require_idle=lambda **kw:None, calibration_jobs=SimpleNamespace(active=False), filament_unload=SimpleNamespace(active=False))

    def action(self, action):
        return self.m.request(self.store, {'action':action, 'confirm':True})

    def wait(self):
        until = time.monotonic()+2
        while self.action('status')['running'] and time.monotonic()<until:
            time.sleep(.005)
        snapshot = self.action('status')
        self.assertFalse(snapshot['running'])
        return snapshot

    def test_idle_only(self):
        self.store.calibration_jobs.active = True
        with patch.object(speed,'transfer') as send:
            self.action('start')
            self.assertEqual(self.wait()['reason'],'busy')
            send.assert_not_called()

    def test_measure(self):
        with patch.object(speed,'transfer',side_effect=lambda up,size,guard,route:(21,40 if up else 200)) as send:
            self.assertEqual(self.action('status')['phase'],'idle')
            send.assert_not_called()
            self.action('start')
            d=self.wait()
            self.assertEqual([d['phase'],d['latency'],d['down'],d['up'],d['progress']],['done',21,200,40,100])
            self.assertLess(sum(c.args[1] for c in send.call_args_list),72000000)
            self.assertFalse(self.action('start')['running'])
            self.assertEqual(send.call_count,9)

    def test_refuse(self):
        with self.assertRaises(ValueError):self.m.request(self.store, {'action':'start'})
        with self.assertRaises(ValueError):self.action('other')

    def test_cancel_no_duplicate(self):
        event=threading.Event()
        def step(up,size,guard,route):
            event.wait(1)
            guard()
            return 10,10
        with patch.object(speed,'transfer',side_effect=step) as send:
            self.action('start')
            self.action('start')
            self.action('stop')
            event.set()
            self.assertEqual(self.wait()['reason'],'stopped')
            self.assertLessEqual(send.call_count,1)

    def test_busy_during_transfer(self):
        def step(up,size,guard,route):
            self.store.filament_unload.active=True
            return 11,44
        with patch.object(speed,'transfer',side_effect=step):
            self.action('start')
            self.assertEqual(self.wait()['reason'],'busy')

    def test_edge_retry(self):
        class Fake:
            def __init__(this, code, addr):
                this.returncode=code
                this.addr=addr
            def __enter__(this):return this
            def __exit__(this,*args):pass
            def communicate(this,timeout):
                data=b'000 0 0.02 4 0 0' if this.returncode else b'200 0 0.02 0.1 1024 0'
                return data+b' IP='+this.addr,b''
            def poll(this):return this.returncode
        dns=[(0,0,0,0,(x,443)) for x in ('127.0.0.1','1.1.1.1','1.0.0.1')]
        events=[]
        route=speed.Route(lambda **kw:events.append(kw))
        with patch.object(speed.socket,'getaddrinfo',return_value=dns),patch.object(speed.subprocess,'Popen',side_effect=[
          Fake(28,b'1.1.1.1'),Fake(0,b'1.0.0.1'),Fake(0,b'1.0.0.1')]) as proc:
            for _ in range(2):self.assertEqual(speed.transfer(False,1024,lambda:None,route)[0],20)
            for call in proc.call_args_list[1:]:
                self.assertIn('speed.cloudflare.com:443:1.0.0.1',call.args[0])
                self.assertNotIn('-k',call.args[0])
            self.assertEqual(events,[{'retrying':True,'retries':1},{'retrying':False}])

    def test_retry_budget(self):
        route=speed.Route(lambda **kw:None)
        with patch.object(speed.socket,'getaddrinfo',return_value=[]):
            with patch.object(speed,'attempt_transfer',side_effect=speed.Retry('timeout','',0)) as tr:
                with self.assertRaisesRegex(speed.Aborted,'timeout'):speed.transfer(False,1024,lambda:None,route)
                self.assertEqual(tr.call_count,5)
            route.remaining = 11000000
            with patch.object(speed,'attempt_transfer',side_effect=[speed.Retry('timeout','',10000000),(17,5)]) as tr:
                self.assertEqual(speed.transfer(True,10000000,lambda:None,route),(17,5))
                self.assertEqual(tr.call_args.args[1],1000000)
                self.assertEqual(route.remaining,0)
                with self.assertRaises(speed.Aborted):speed.transfer(True,1000000,lambda:None,route)

    def test_partial_connection_loss(self):
        fail=speed.Retry('timeout','',0)
        with patch.object(speed.socket,'getaddrinfo',return_value=[]),patch.object(speed,'attempt_transfer',side_effect=[
          fail,(21,1),fail,(22,130),(23,222),fail,speed.Retry('timeout','',500000),(23,24),(24,38),fail]):
            self.action('start')
            d=self.wait()
            self.assertEqual([d['phase'],d['latency'],d['down'],d['up'],d['retries']],['done',21,222,38,5])
            self.assertFalse(d['retrying'])

    def test_cloudflare_sizes(self):
        self.assertEqual(speed.sample_size(29.307248,25000000),25000000)
        self.assertEqual(speed.sample_size(15.3,10000000),10000000)
        self.assertEqual(speed.sample_size(.3,25000000),100000)
        with self.assertRaisesRegex(speed.Aborted,'blocked'):speed.parse(b'403 0 0.02 0.1 1 0',False,1024)

    def test_no_false_success(self):
        for raw in [b'500 0 0.1 1 100 0',b'200 0 0.1 1 99 0',b'200 0 0.1 0 100 0']:
            with self.assertRaises(ValueError):speed.parse(raw,False,100)
        self.assertEqual(speed.parse(b'200 0.01 0.02 2 0 10000000',True,10000000),(10,40))

if __name__=='__main__':unittest.main()
