import asyncio
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import types
import unittest
import uuid
from unittest.mock import patch

from tornado.httpserver import HTTPServer
from tornado.netutil import bind_sockets
from tornado.web import Application
from tornado.websocket import WebSocketHandler, websocket_connect

import voice
from u1_recovery import atomic


class LinkTests(unittest.TestCase):
    def test_public_status_excludes_secrets_and_expired_code(self):
        from u1_public_voice import public_state
        state = public_state(dict(self.cfg, code='45678901', expires=time.time()-60))
        self.assertTrue(state['linked'])
        self.assertFalse(state['pending'])
        for secret in (self.key, self.cfg['userHash'], '45678901'):
            self.assertNotIn(secret, json.dumps(state))
        self.assertNotIn('key', state)

    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)
        if os.name == "nt":
            stub = types.SimpleNamespace(flock=lambda *a:None, LOCK_EX=1, LOCK_NB=2)
            ctx = patch.dict(sys.modules, {"fcntl":stub})
            ctx.start()
            self.addCleanup(ctx.stop)
        self.key = "d" * 64
        self.cfg = dict(key=self.key, broker=voice.PUBLIC_BROKER, skillId=voice.PUBLIC_SKILL,
                        userHash=hashlib.sha256(b"local-test").hexdigest(),enabled=True)
        atomic(self.root / "config.json", self.cfg)

    def message(self, locale="en-US", name="StatusIntent"):
        app = {"applicationId":voice.PUBLIC_SKILL}
        return dict(id=str(uuid.uuid4()),deadline=int(time.time()*1000)+4700,envelope={
            "session":{"sessionId":"fixture", "application":app},
            "context":{"System":{"user":{"userId":"local-test"},"application":app}},
            "request":{"type":"IntentRequest","requestId":str(uuid.uuid4()),
                       "timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       "locale":locale, "intent":{"name":name}}})

    def test_expired_unknown_and_revoked(self):
        msg = self.message()
        with patch.object(voice.VoiceMoon,"api") as api:
            for deadline in (False,0,int(time.time()*1000)+20000):
                self.assertIsNone(voice.dispatch(json.dumps(dict(msg,deadline=deadline)),self.key,self.root))
            self.assertIsNone(voice.dispatch(json.dumps(msg),"a"*64,self.root))
            msg["envelope"]["context"]["System"]["user"]["userId"]="wrong-user"
            voice.dispatch(json.dumps(msg),self.key,self.root)
            api.assert_not_called()
        moon = voice.VoiceMoon(self.key,time.time()+4,self.root)
        atomic(self.root / "config.json",dict(self.cfg,enabled=False))
        with self.assertRaises(PermissionError):
            moon.relay("print_player_action",dict(action="pause"))
        self.assertIsNone(voice.dispatch(json.dumps(self.message()),self.key,self.root))

    def test_disable_and_broker_restriction(self):
        with patch("u1_public_voice.broker_request") as call:
            with self.assertRaises(ValueError):
                voice.configure("voice_public_start",{"broker":"https://unused.invalid"},self.root)
            call.assert_not_called()
            call.return_value = {"state":"disconnected"}
            self.assertFalse(voice.configure("voice_public_disconnect",{},self.root)["linked"])
            self.assertIsNone(voice.linked_key(self.root))

    def test_real_local_socket_and_english_german_status(self):
        async def run():
            replies = []
            messages = [self.message(),self.message("de-DE")]
            messages.append(messages[0])
            class Broker(WebSocketHandler):
                def select_subprotocol(self, protocols):
                    return "u1-voice" if "u1-voice" in protocols else None

                def open(self):
                    self.write_message(json.dumps(messages[0]))

                def on_message(self, body):
                    replies.append(json.loads(body))
                    if len(replies) == len(messages):
                        self.close()
                    else:
                        self.write_message(json.dumps(messages[len(replies)]))

            sockets = bind_sockets(0,address="127.0.0.1")
            server = HTTPServer(Application([("/socket", Broker)]))
            server.add_sockets(sockets)
            try:
                url = "ws://127.0.0.1:%s/socket" % sockets[0].getsockname()[1]
                ws = await websocket_connect(url,subprotocols=["u1-voice","token."+self.key])
                status = {"status":{"print_stats":{"state":"printing"}, "virtual_sdcard":{"progress":0.42}}}
                with patch.object(voice.VoiceMoon,"api",return_value=status) as api:
                    await asyncio.wait_for(voice.serve(ws,self.key,self.root),5)
                    self.assertEqual(api.call_count,2)
                self.assertEqual([r["id"] for r in replies],[m["id"] for m in messages])
                spoken = [r["result"]["response"]["outputSpeech"]["text"] for r in replies]
                self.assertNotEqual(spoken[0],spoken[1])
                self.assertEqual(spoken[0],spoken[2])
                self.assertTrue(all("42" in s for s in spoken))
            finally:
                server.stop()
                await server.close_all_connections()
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
