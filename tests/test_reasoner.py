import io
import json
import os
from pathlib import Path
import subprocess
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from qtrail import assist, autolean as agent, lab, leancheck, reasoner
from qtrail.guard import Fault
from tests.http_flow import Client


class ReasonerTests(TestCase):
    def test_exact_reply_only(self):
        self.assertEqual(reasoner._read_action(b'{"action":"simplify"}',["simplify"]),"simplify")
        for bad in (b'{"action":"sorry"}',b'{"action":"x","proof":"test"}',
                    b'{"action":"x","action":"x"}',b'{"action":true}',b'x',b'{"action":"x"}[]'):
            with self.assertRaises(Fault):
                reasoner._read_action(bad,["x"])

    def test_no_implicit_api_key_or_alternate_provider(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fixture","CODEX_API_KEY":"fixture",
                                   "OPENAI_BASE_URL":"fixture","OTHER_DATA":"private"}):
            self.assertFalse({"OPENAI_API_KEY","CODEX_API_KEY","OPENAI_BASE_URL","OTHER_DATA"} &
                             set(reasoner._env()))
        for msg in (b"Not logged in",b"Logged in using an API key"):
            with patch.object(reasoner,"_binary",return_value="/fake/codex"), \
                 patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,b"",msg)) as cli:
                with self.assertRaises(Fault):
                    reasoner.codex("example",["simplify"],15)
                self.assertEqual(cli.call_count,1)
                self.assertEqual(cli.call_args.args[0][1:],["login","status"])

    def test_cli_schema_and_isolation(self):
        def fixture(argv,**kw):
            self.assertFalse(kw["shell"])
            if argv[1]=="login":
                return subprocess.CompletedProcess(argv,0,b"",b"Logged in using ChatGPT")
            self.assertEqual(argv[1],"exec")
            self.assertTrue({"--no-subagents","--no-read-memories","--ephemeral","read-only"} <= set(argv))
            self.assertEqual(argv[argv.index("--web-search")+1],"disabled")
            schema=json.loads((Path(kw["cwd"])/"choice.json").read_bytes())
            self.assertEqual(schema["properties"]["action"]["enum"],["simplify","reflexivity"])
            self.assertEqual(set(json.loads(kw["input"])),{"math","task","actions"})
            return subprocess.CompletedProcess(argv,0,b'{"action":"simplify"}\n',b"")
        with patch.object(reasoner,"_binary",return_value="/fake/codex"), patch.object(subprocess,"run",side_effect=fixture):
            self.assertEqual(reasoner.codex("fixed",["simplify","reflexivity"],10),"simplify")

    def test_permission_error_does_not_fallback(self):
        doc=lab.poly("x+0","x",[])
        err=b"failed to initialize in-process app-server client: Operation not permitted (os error 1)"
        with patch.object(leancheck,"binary",return_value="fixture"), \
             patch.object(reasoner,"codex",side_effect=Fault(reasoner._error(err))), \
             patch.object(reasoner.local_model,"choose") as local, patch.object(agent,"_check") as check:
            r=agent.run(doc,backend="codex")
            self.assertIn("初始化",r["message"])
            self.assertIsNone(r["proof"])
            self.assertEqual(r["status"],"model_error")
            local.assert_not_called()
            check.assert_not_called()

    def test_only_loopback_record_ids(self):
        for key in ("http://external.invalid","../fake","z"*24,"a"*25):
            with self.assertRaises(Fault):
                assist.exchange(key)

    def test_web_opt_in_and_closed_sessions(self):
        c=Client()
        self.addCleanup(c.close)
        _,h,_=c.post("/poly",left="x+1",right="1+x",points="")
        k=h["Location"][3:]
        with patch.object(reasoner,"codex") as remote:
            self.assertEqual(c.post("/codex",id=k,revision=0,consent="send",index=0)[0],403)
            c.app.codex_enabled=True
            self.assertEqual(c.post("/codex",id=k,revision=0,consent="no",index=0)[0],403)
            remote.assert_not_called()
        with patch.object(leancheck,"binary",return_value="fixture"):
            self.assertEqual(c.post("/guide",id=k,revision=0,index=0)[0],303)
            self.assertEqual(c.post("/action",id=k,revision=1,action="sorry")[0],400)
            self.assertEqual(c.post("/action",id=k,revision=1,action="simplify",source="x")[0],400)
            self.assertEqual(c.post("/review",id=k,revision=1,decision="stop",note="end")[0],303)
            self.assertEqual(c.post("/action",id=k,revision=2,action="simplify")[0],409)
            state=json.loads(c.get("/assist/"+k)[2])
            self.assertEqual(state["status"],"closed")
            self.assertNotIn("csrf",state)

    @skipUnless(leancheck.binary() not in (None,"shim"),"Lean 4 required")
    def test_http_live_step_review_and_export(self):
        c=Client(tcp=True)
        self.addCleanup(c.close)
        port=c.server.server_address[1]
        _,h,_=c.post("/poly",left="(x+3)*(x-3)",right="x^2-9",points="")
        k=h["Location"][3:]
        self.assertEqual(c.post("/guide",id=k,revision=0,index=0)[0],303)
        state=assist.exchange(k,port=port)
        self.assertNotIn("csrf",state)
        self.assertIn("introduce variable",state["request"]["actions"])
        s=assist.exchange(k,1,"introduce variable",port)
        self.assertIn("unsolved goals",s["request"]["question"])
        with self.assertRaises(Fault):
            assist.exchange(k,1,"polynomial normalization",port)
        s=assist.exchange(k,2,"polynomial normalization",port)
        self.assertEqual(s["status"],"checked")
        self.assertIn("intro x\n  grind",s["proof"])
        self.assertFalse(s["dependencies"]["agentGoal"]["sorryAx"])
        with ZipFile(io.BytesIO(c.get("/export/"+k)[2])) as z:
            report=json.loads(z.read("Trial-01-Agent.json"))
            self.assertEqual(report["backend"],"chat")
            self.assertEqual(z.read("Trial-01-Agent.lean").decode(),s["proof"])
            self.assertNotIn(c.csrf,str(report))
