import http.client
from pathlib import Path
import json
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import media
from pc_features import Features
from telegram_alerts import Alerts
from u1_camera_telegram import TelegramPhotos
import u1_camera
from u1_telegram_control import TelegramControl
from u1_telegram_menu import dispatch

TOKEN = "123456:" + "A" * 36


class MediaTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.gallery = u1_camera.CameraGallery(Mock(), Path(cache.name) / "camera")
        self.gallery.camera.snapshot.return_value = b"\xff\xd8sample\xff\xd9"
        self.services = Features(self.gallery.folder.parent)
        self.services.installed.update(('camera', 'telegram', 'voice', 'assistant'))
        self.services.gallery = self.gallery
        self.sender = self.services.telegram = TelegramPhotos(self.gallery.folder, Mock(), autostart=False)
        self.sender.call = Mock()
        self.sender.save(dict(botToken=TOKEN, chatId="7", errorsEnabled=True))
        self.alerts = Alerts(self.services)
        self.row = dict(source="u1", jobId="13", time=time.time(), code="0001-0531-0000-0007",
                        message="Offline demo", filename="demo.gcode")
        self.server = None

    def send(self, action, method="GET", body=None, **extra):
        if not self.server:
            self.server = u1_camera.serve(self.gallery, port=0, services=self.services)
            self.addCleanup(self.server.server_close)
            self.addCleanup(self.server.shutdown)
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            headers = dict(self.headers, **extra)
            conn.request(method, "/?action=" + action, json.dumps(body) if body else None, headers)
            reply = conn.getresponse()
            return reply.status, reply.read(), reply.headers
        finally:
            conn.close()

    def login(self, scheme="https"):
        self.headers = {"X-Companion-Scheme":scheme, "Origin":scheme + "://example.invalid",
                        "Host":"example.invalid", "Content-Type":"application/json"}
        grant = media.sessions.issue()
        ticket = {"X-Companion-Ticket": grant["ticket"]}
        status, _, headers = self.send("session","POST",**ticket)
        self.assertEqual(status,204)
        self.assertEqual(headers["X-Companion-Proof"],grant["proof"])
        self.assertEqual(self.send("session","POST",**ticket)[0],403)
        self.headers["Cookie"] = headers["Set-Cookie"].split(";")[0]
        self.assertIn("HttpOnly",headers["Set-Cookie"])
        self.assertEqual("; Secure" in headers["Set-Cookie"],scheme=="https")

    def test_read_requires_session(self):
        self.headers = {}
        self.assertEqual(self.send("snapshot")[0],403)
        self.login("http")
        self.assertEqual(self.send("snapshot")[1],self.gallery.camera.snapshot())
        self.assertEqual(self.send("telegram_state")[0],403)
        self.assertEqual(self.send("telegram_settings","POST",{},**{"X-U1-Camera-Token":self.gallery.token})[0],403)
        with patch("media.time.monotonic",return_value=time.monotonic()+901):
            self.assertEqual(self.send("snapshot")[0],403)

    def test_readonly_advisor_private(self):
        self.login("http")
        csrf = {"X-U1-Camera-Token":self.gallery.token}
        body = {"question":"test"}
        with patch("advisor.ask",return_value={"answer":"ok"}) as ask:
            self.assertEqual(self.send("advisor_ask","POST",body,**csrf)[0],403)
            self.login()
            self.assertEqual(self.send("advisor_ask","POST",body)[0],403)
            self.assertEqual(self.send("advisor_ask","POST",body,Origin="https://other.invalid",**csrf)[0],403)
            ask.assert_not_called()
            self.assertEqual(self.send("advisor_ask","POST",body,**csrf)[0],200)
            ask.assert_called_once_with(body)

    def test_lower_privilege_frontend(self):
        self.login()
        status, body, _ = self.send("telegram_state")
        self.assertEqual(status,200)
        self.assertNotIn(TOKEN,body.decode())
        csrf = {"X-U1-Camera-Token":json.loads(body)["token"]}
        self.assertEqual(self.send("telegram_settings","POST",{"enabled":True})[0],403)
        self.assertEqual(self.send("telegram_settings","POST",{"enabled":True},Origin="https://other.invalid",**csrf)[0],403)
        self.assertEqual(self.send("telegram_settings","POST",{"enabled":True},**csrf)[0],200)
        self.assertTrue(self.gallery.settings()["finishPhoto"])
        self.assertTrue(self.sender.config()["enabled"])
        self.assertEqual(self.send("finish","POST",{"after":0},**csrf)[0],403)
        self.assertEqual(self.send("telegram_settings","POST",{"gptEnabled":True},**csrf)[0],503)
        self.assertFalse(self.sender.config()["gptEnabled"])

    def test_dashboard_sends_static_banner_and_reuses_telegram_file(self):
        self.sender.save(dict(controlEnabled=True))
        self.sender.call.return_value={'photo':[{'file_id':'banner'}]}
        bot=TelegramControl(self.sender,self.gallery,moon=Mock())
        cfg=self.sender.config()
        bot.menu(cfg)
        call=self.sender.call.call_args
        self.assertEqual(call.args[1],'sendPhoto')
        self.assertTrue(call.kwargs['photo'].startswith(b'\xff\xd8'))
        rows=json.loads(call.args[2]['reply_markup'])['inline_keyboard']
        self.assertEqual(rows[0][0]['style'],'success')
        bot.menu(cfg)
        self.assertEqual(self.sender.call.call_args.args[2]['photo'],'banner')
        self.assertEqual(self.sender.call.call_args.args[2]['reply_markup']['inline_keyboard'],rows)
        self.gallery.camera.snapshot.assert_not_called()
        self.sender.call.side_effect=[{},ValueError(),{}]
        bot.menu(cfg)
        self.assertEqual(self.sender.call.call_args_list[-2].args[1],'sendPhoto')
        self.assertEqual(self.sender.call.call_args.args[1],'sendMessage')

    def test_command_menu_advertises_only_available_providers(self):
        bot = TelegramControl(self.sender, self.gallery, enabled=lambda name: name != "assistant")
        cfg = self.sender.save(dict(controlEnabled=True))
        self.assertIn("controlEnabled", cfg)
        config = self.sender.config()
        bot.show_commands(config)
        text = self.sender.call.call_args.args[2]["text"]
        self.assertIn("/commands",text)
        self.assertIn("Alexa",text)
        self.assertIn("eight digits",text)
        self.assertNotIn("/gpt",text)
        TelegramControl(self.sender, self.gallery, enabled=lambda name: name != "voice").show_commands(config)
        assistant_menu = self.sender.call.call_args.args[2]["text"]
        self.assertIn("/gpt reset", assistant_menu)
        self.assertNotIn("Alexa", assistant_menu)
        self.assertTrue(dispatch(bot,config,"calibrations",None))

    def test_language_buttons_persist_without_rebinding(self):
        self.sender.save(dict(controlEnabled=True,enabled=True,controlLanguage="en"))
        bot = TelegramControl(self.sender, self.gallery, moon=Mock())
        cfg = self.sender.config()
        bot.dispatch(cfg, "language")
        keys = self.sender.call.call_args.args[2]["reply_markup"]["inline_keyboard"]
        self.assertEqual([row[0]["text"] for row in keys[:3]], ["English", "Deutsch", "Русский"])
        chat = {"id":7, "type":"private"}
        bot.propose(cfg, "bed_calibration_start", {}, "test")
        bot.handle({"update_id":1, "callback_query":{"id":"a", "message":{"chat":chat}, "from":{"id":7},
            "data":keys[2][0]["callback_data"]}}, cfg)
        self.assertIsNone(bot.state()["pending"])
        self.assertEqual(self.sender.config()["controlLanguage"], "ru")
        self.sender.save(dict(enabled=True,controlLanguage="en"))
        latest = self.sender.config()
        self.assertEqual(latest["controlLanguage"], "ru")
        for key in ("chatId","botToken","controlEnabled","enabled","errorsEnabled","revision","controlSince"):
            self.assertEqual(latest[key],cfg[key])
        # The next update can arrive in the same getUpdates batch.
        bot.handle({"update_id":2, "message":{"chat":chat, "from":{"id":7}, "date":int(time.time()),"text":"/calibrations"}}, cfg)
        self.assertEqual(self.sender.call.call_args.args[2]["text"],"Калибровки")
        for lang,title in [("de","Kalibrierungen"),("en","Calibrations")]:
            bot.dispatch(self.sender.config(), "language", lang)
            bot.dispatch(self.sender.config(), "calibrations")
            self.assertEqual(self.sender.call.call_args.args[2]["text"],title)
        bot.moon.relay.assert_not_called()
        self.sender.save(dict(chatId="9",controlLanguage="de"))
        with self.assertRaises(ValueError): self.sender.select_language(cfg,"ru")
        self.assertEqual(self.sender.config()["controlLanguage"],"de")

    def test_bot_calibration_confirmation_and_status(self):
        from u1_telegram_control import apply_control
        self.sender.save(dict(controlEnabled=True))
        cfg = self.sender.config()
        moon = Mock()
        bot = TelegramControl(self.sender, self.gallery, moon=moon)
        bot.dispatch(cfg, "commands")
        text = self.sender.call.call_args.args[2]["text"]
        for name in ("language","calibrations","calibration_status","stop_calibration","calibrate_flow","calibrate_bed","calibrate_vibration"):
            self.assertIn("/"+name, text)
        for arg in (None, "0", "5", "2 junk"):
            bot.dispatch(cfg, "calibrate_flow", arg)
            self.assertIsNone(bot.state()["pending"])
        moon.relay.assert_not_called()
        for cmd,arg,op,fields in [
                ("calibrate_vibration",None,"vibration_calibration",{}),
                ("calibrate_bed",None,"bed_calibration",{}),
                ("calibrate_flow","all","calibration_run",dict(heads=[0,1,2,3],saveResults=True)),
                *(("calibrate_flow",str(h),"calibration_run",dict(heads=[h-1],saveResults=True)) for h in range(1,5))]:
            moon.reset_mock()
            moon.relay.return_value={"token":"plan"}
            bot.dispatch(cfg,cmd,arg)
            self.assertEqual(moon.relay.call_count,1)
            self.assertEqual(moon.relay.call_args.args,(op+"_prepare",fields))
            pending=bot.state()["pending"]
            self.assertLessEqual(pending["expires"],time.time()+25)
            bot.confirm(cfg,"ok:"+pending["nonce"])
            self.assertEqual(moon.relay.call_count,2)
            action,request=moon.relay.call_args.args
            self.assertEqual(action,"telegram_control")
            self.assertEqual(request["operation"],op+"_start")
            self.assertEqual(request["payload"],dict(confirmed=True,token="plan"))
            store=Mock(folder=self.sender.folder.parent)
            apply_control(store,"id",request)
            store.handle.assert_called_once_with("id",dict(operation=op+"_start",payload=request["payload"]))
            bot.confirm(cfg,"ok:"+pending["nonce"])
            self.assertEqual(moon.relay.call_count,2)
        moon.relay.return_value=dict(kind="vibration",state="completed",token="private")
        bot.dispatch(cfg,"calibration_status")
        msg=self.sender.call.call_args.args[2]["text"]
        self.assertIn("Completed",msg)
        self.assertNotIn("private",msg)
        bot.dispatch(cfg,"stop_calibration")
        self.assertIsNone(bot.state()["pending"])

    def test_vibration_cancel_timeout_and_stop_guard(self):
        self.sender.save(dict(controlEnabled=True))
        cfg=self.sender.config()
        moon=Mock()
        bot=TelegramControl(self.sender,self.gallery,moon=moon,clock=lambda:100)
        moon.relay.return_value=dict(token="mock")
        for prefix,now in [("no:",100),("ok:",126)]:
            bot.dispatch(cfg,"calibrate_vibration")
            bot.clock=lambda now=now:now
            bot.confirm(cfg,prefix+bot.state()["pending"]["nonce"])
        moon.relay.return_value=dict(id="one",state="calibrating")
        bot.dispatch(cfg,"stop_calibration")
        nonce=bot.state()["pending"]["nonce"]
        moon.relay.return_value=dict(id="two",state="calibrating")
        bot.confirm(cfg,"ok:"+nonce)
        self.assertFalse(any(c.args[0]=="telegram_control" for c in moon.relay.call_args_list))

    def test_voice_settings_require_tls_and_do_not_disclose_key(self):
        self.login("http")
        csrf = {"X-U1-Camera-Token":self.gallery.token}
        self.assertEqual(self.send("voice_public_state","POST",{"check":True},**csrf)[0],403)
        self.login()
        import voice
        with patch.object(voice,"configure",return_value={"linked":False}) as configure:
            status, body, _ = self.send("voice_public_state","POST",{"check":True},**csrf)
            self.assertEqual((status,json.loads(body)),(200,{"linked":False}))
            configure.assert_called_once_with("voice_public_state", {"check":True})

    def test_notifications_only_in_secure_session(self):
        csrf = {"X-U1-Camera-Token":self.gallery.token}
        self.login("http")
        for action in ('voice_notify_command','voice_notify_state'):
            self.assertEqual(self.send(action,"POST",{"check":True},**csrf)[0],403)
        self.login()
        with patch("announcements.handle",return_value={'devices':[]}) as notify:
            self.assertEqual(self.send('voice_notify_state','POST',{'check':True},**csrf)[0],200)
            notify.assert_called_once_with('voice_notify_state',{'check':True})

    def test_live_error_photo_once(self):
        self.alerts.observe([{**self.row,"source":"observed"},self.row])
        self.assertEqual(self.alerts.pending.qsize(),1)
        self.alerts.deliver(*self.alerts.pending.get_nowait())
        self.sender.call.assert_called_once()
        token, action, message, data = self.sender.call.call_args.args
        self.assertEqual((token,action,message["chat_id"]),(TOKEN,"sendPhoto","7"))
        self.assertIn(self.row["code"],message["caption"])
        self.assertEqual(data,self.gallery.camera.snapshot())
        self.assertEqual(self.sender.queue(),[])

    def test_text_fallback_if_no_frame(self):
        self.gallery.capture = Mock(side_effect=OSError())
        self.alerts.observe([self.row])
        self.alerts.deliver(*self.alerts.pending.get_nowait())
        self.assertEqual(self.sender.call.call_args.args[1],"sendMessage")
        self.assertIn(self.row["message"],self.sender.call.call_args.args[2]["text"])

    def test_revoke_or_rebind(self):
        self.alerts.observe([self.row])
        self.sender.save(dict(chatId="9"))
        self.alerts.deliver(*self.alerts.pending.get_nowait())
        self.sender.call.assert_not_called()
        self.gallery.camera.snapshot.assert_not_called()

    def test_skip_old_imported_disabled(self):
        self.alerts.observe([{**self.row,"source":"history"}, {**self.row,"time":time.time()-200}])
        self.sender.save(dict(errorsEnabled=False))
        self.alerts.observe([self.row])
        self.assertTrue(self.alerts.pending.empty())


if __name__ == "__main__":
    unittest.main()
