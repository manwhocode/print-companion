"""Offline checks for the packaged optional functions."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch, Mock

import advisor
import b3_openai
import u1_feeder_settings as feeder

payload = dict(model="offline", question="Status?", key="sk-"+"a"*32, consent=True, status=False)
reply = {"status":"completed","output":[{"type":"reasoning"},{"type":"message","content":[{"type":"output_text","text":"idle"}]}]}


class Advisor(unittest.TestCase):
    def test_explicit_access_only(self):
        for change in ({"consent":False},{"consent":1},{"model":""},{"key":"short"},{"status":1},
                       {"url":"http://example.invalid"},{"question":"x"*1501}):
            with self.assertRaises(ValueError):
                advisor.validate({**payload,**change})

    def test_no_printer_query_by_default(self):
        read, client = Mock(), Mock()
        client.return_value.request.return_value = reply
        self.assertEqual(advisor.answer(payload,client,read),{"answer":"idle"})
        read.assert_not_called()
        method, body = client.return_value.request.call_args.args
        self.assertEqual(method,"responses")
        self.assertNotIn(payload["key"],json.dumps(body))
        self.assertFalse(body["store"])
        self.assertNotIn("tools",body)

    def test_limit_fields(self):
        state = {"display_status":{"progress":.4},"print_stats":{"state":"paused","filename":"private.gcode"},
                 **{h:{"temperature":26.4} for h in ("heater_bed","extruder","extruder1","extruder2","extruder3")}}
        read, client = Mock(return_value={"status":state}), Mock()
        client.return_value.request.return_value = reply
        advisor.answer({**payload,"status":True},client,read)
        text = client.return_value.request.call_args.args[1]["input"]
        self.assertNotIn("private",text)
        self.assertEqual(json.loads(text)["U1"]["progress"],.4)
        self.assertTrue(read.call_args.args[0].startswith("/printer/objects/query?"))

    def test_only_completed_text(self):
        for bad in (dict(reply,status="incomplete"),dict(reply,output=[{"type":"function_call"}])):
            client = Mock()
            client.return_value.request.return_value = bad
            with self.assertRaises(ValueError):
                advisor.answer(payload,client,Mock())

    def test_secret_on_stdin_only(self):
        with patch("advisor.capacity"), patch("advisor.subprocess.run") as run:
            run.return_value.stdout = b'{"answer":"ok"}'
            advisor.ask(payload)
            self.assertNotIn(payload["key"],repr(run.call_args.args))
            self.assertEqual(json.loads(run.call_args.kwargs["input"]),payload)
            self.assertLess(run.call_args.kwargs["timeout"],35)
            with advisor._lock, self.assertRaises(ValueError):
                advisor.ask(payload)
            run.assert_called_once()

    def test_api_endpoint(self):
        opener = Mock()
        opener.open.return_value = Mock(__enter__=lambda _:Mock(read=lambda n:b'{}'),__exit__=lambda *_:None)
        b3_openai.OpenAIClient(payload["key"],opener).request("responses",{})
        self.assertEqual(opener.open.call_args.args[0].full_url,"https://api.openai.com/v1/responses")
        self.assertIsNone(b3_openai.NoRedirect().redirect_request(None,None,None,None,None,None))

    def test_low_memory_refuses_spawn(self):
        with patch("advisor.sys.platform","linux"), patch("advisor.os.geteuid",return_value=1000,create=True), \
             patch("advisor.os.getuid",return_value=1000,create=True), \
             patch("advisor.Path.read_text",return_value="MemAvailable: 8192 kB"),patch("advisor.subprocess.run") as run:
            with self.assertRaises(ValueError):
                advisor.ask(payload)
            run.assert_not_called()


class Feeders(unittest.TestCase):
    def test_readonly_and_changed_permissions(self):
        fx = runpy.run_path("test-u1-feeder-settings.py")
        with tempfile.TemporaryDirectory() as root:
            path = Path(root,"printer.cfg")
            path.write_bytes(fx["SAMPLE"])
            obj = feeder.FeederSettings(fx["Api"](), Path(root,"store"), path)
            plan = obj.prepare(dict(hash=obj.state()["hash"],swap12=False,swap34=True))
            with patch("u1_feeder_settings.os.access",return_value=False):
                self.assertFalse(obj.state()["canWrite"])
                with self.assertRaises(PermissionError):
                    obj.apply(plan)
            self.assertEqual(path.read_bytes(),fx["SAMPLE"])

    def test_hardlink_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root,"printer.cfg")
            path.write_bytes(b"test")
            os.link(path,path.with_name("copy.cfg"))
            self.assertFalse(feeder.writable(path))


if __name__ == "__main__":
    unittest.main()
