"""Use a fake player. Never contact an actual printer, Codex or OpenAI."""
import io
import json
import runpy
import sys
import unittest
from unittest.mock import patch,Mock
from pathlib import Path
import advisor,media,proposals,contract,pc,codex_io

class Plans(unittest.TestCase):
    def test_gpt_key_is_not_exposed_in_request_text_or_reply(self):
        key = 'sk-' + 'x'*36
        body = dict(consent=True,key=key,model='example',question='status',status=False,control=False)
        client = Mock()
        client.return_value.request.return_value = {'status':'completed','output':[
            {'type':'message','content':[{'type':'output_text','text':key}]}]}
        with self.assertRaises(ValueError) as err:
            advisor.answer(body, client, None)
        self.assertNotIn(key, str(err.exception))
        self.assertNotIn(key, json.dumps(client.return_value.request.call_args.args[1]))
        with patch('advisor.capacity'), patch('advisor.subprocess.run') as child:
            child.return_value.stdout = b'{"answer":"ok"}'
            advisor.ask(body)
            self.assertNotIn(key, str(child.call_args.args))
            self.assertNotIn(key, str(child.call_args.kwargs['env']))

    def setUp(self):
        self.now=4
        self.state=dict(currentJob="abc",canPause=True,canResume=False,canCancel=True,filename="abc.gcode")
        self.moon=Mock()
        self.moon.relay.side_effect=self.dispatch
        self.changes=[]
        self.p=proposals.Proposals(self.moon,lambda:self.now)

    def dispatch(self,op,args,**options):
        self.assertIn("expires_at",options)
        if op=="print_player_state":return dict(self.state)
        if op=="night_state":return dict(revision="1",start="22:00",end="08:00",zone="UTC")
        if op.endswith("_prepare"):return {"token":"secret"}
        self.changes.append((op,args))
        return {"message":"checked"}

    def test_all_actions_require_fresh_confirmation(self):
        for act in contract.ACTIONS:
            self.state["canResume"] = act=="resume"
            plan=self.p.prepare("session",act,dict(self.state))
            self.assertNotIn("secret",json.dumps(plan))
            self.assertEqual(self.changes,[])
            body=dict(id=plan["id"],confirm=True)
            with self.assertRaises(ValueError):self.p.finish("other",body)
            with self.assertRaises(ValueError):self.p.finish("session",dict(body,confirm=1))
            self.p.finish("session",body)
            self.assertEqual(len(self.changes),1)
            with self.assertRaises(ValueError):self.p.finish("session",body)
            self.assertEqual(len(self.changes),1)
            self.changes.clear()

    def test_job_changed_during_request(self):
        with self.assertRaises(ValueError):
            self.p.prepare("x","cancel",dict(self.state,currentJob="another"))
        with self.assertRaises(ValueError):
            self.p.prepare("x","resume",self.state)
        self.assertEqual(self.changes,[])

    def test_cancel_expire_replace(self):
        first=self.p.prepare("a","pause",self.state)
        second=self.p.prepare("a","bed",self.state)
        with self.assertRaises(ValueError):
            self.p.finish("a",dict(id=first["id"],confirm=True))
        self.p.finish("a",dict(id=second["id"],confirm=False))
        with self.assertRaises(ValueError):
            self.p.finish("a",dict(id=second["id"],confirm=True))
        third=self.p.prepare("a","night_on",self.state)
        self.now+=21
        with self.assertRaises(ValueError):
            self.p.finish("a",dict(id=third["id"],confirm=True))
        self.assertEqual(self.changes,[])

    def test_no_retry_after_unknown_response(self):
        item=self.p.prepare("a","vibration",self.state)
        self.moon.relay.side_effect=TimeoutError()
        body=dict(id=item["id"],confirm=True)
        with self.assertRaises(TimeoutError):self.p.finish("a",body)
        with self.assertRaises(ValueError):self.p.finish("a",body)

    def test_heads(self):
        for key,heads in (("flow_1",[0]),("flow_4",[3]),("flow_all",[0,1,2,3])):
            self.p.prepare("a",key,self.state)
            self.assertEqual(self.moon.relay.call_args.args,("calibration_run_prepare",dict(heads=heads,saveResults=True)))

    def test_disallowed_payloads(self):
        for obj in (["pause"],{"action":"pause","answer":"a","extra":1},{"action":"gcode","answer":"test"}):
            with self.assertRaises(ValueError):contract.parse(json.dumps(obj))
        with self.assertRaises(ValueError):self.p.prepare("a","unknown",{})
        self.moon.relay.assert_not_called()

    def test_real_request_structure_stub_response(self):
        body=dict(consent=True,key="sk-"+"a"*20,model="example",question="pause",status=False,control=True)
        client=Mock()
        client.return_value.request.return_value={"status":"completed","output":[{"type":"message","content":[
            {"type":"output_text","text":json.dumps({"answer":"proposed","action":"pause"})}]}]}
        with patch("proposals.plans",self.p):
            reply=proposals.question("a",body,lambda p:advisor.answer(p,client,None))
        self.assertEqual(reply["plan"]["action"],"pause")
        self.assertEqual(self.changes,[])
        args=client.return_value.request.call_args.args[1]
        self.assertNotIn("abc.gcode",json.dumps(args))
        self.assertEqual(args["text"]["format"]["schema"],contract.SCHEMA)
        self.assertTrue(args["text"]["format"]["strict"])

    def test_pc_local_only(self):
        with patch("proposals.plans",self.p):
            for op in ("pc_prepare","pc_snapshot"):
                with self.assertRaises(ValueError):media.settings(None,op,{},headers={})
            pipe=io.BytesIO(b'{"control":true,"status":false}\n{"action":"pause"}\n{"confirm":false}\n')
            with patch.object(sys,"stdin",Mock(buffer=pipe)),patch("codex_io.send") as send:
                codex_io.session(lambda op,**args:media.settings(None,op,args))
            self.assertEqual(send.call_args_list[0].args,({"readings":None},))
            self.assertEqual(send.call_args_list[-1].args,({"cancelled":True},))
            self.assertEqual(self.changes,[])

    def test_pc_arguments(self):
        for ip in ("127.0.0.1","example.org","203.0.113.1","-F","10.0.0.2;"):
            with self.assertRaises(ValueError):pc.ssh(ip,True)
        cmd=pc.ssh("192.168.1.7",True)
        self.assertIn("StrictHostKeyChecking=yes",cmd)
        self.assertIn("127.0.0.1:18791:127.0.0.1:80",cmd)
        self.assertNotIn("-R",cmd)
        self.assertIn("lava@192.168.1.7",cmd)

    def test_pc_codex_sandbox(self):
        def fake(args,**kw):
            self.assertIn("--ephemeral",args)
            self.assertIn("read-only",args)
            self.assertNotIn("question",args)
            self.assertNotIn("OPENAI_API_KEY",kw["env"])
            Path(kw["cwd"],"reply.json").write_text('{"action":"pause","answer":"proposal"}')
        with patch("pc.codex_exe",return_value="mock"),patch("pc.subprocess.run",side_effect=fake):
            self.assertEqual(pc.consult("question",None,True)["action"],"pause")
            with self.assertRaises(ValueError):pc.consult("question",None,False)

if __name__=="__main__":
    unittest.main()
