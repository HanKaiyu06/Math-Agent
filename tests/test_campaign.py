import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from qtrail import campaign as c, collaborate, gateway, reasoner, research_ui
from qtrail.memory import Store
from qtrail.guard import Fault
from tests.http_flow import Client
from tests.test_alignment import Tiny

IDEA={"action":"derive","idea":"比较相等点集。","risk":"确认值域。","next":"检查对角线。"}
DATA=dict(op="begin",topic="free",problem="连续函数何时相等？",left="",right="",backend="manual",steps="2",minutes="3")


class Missions(TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.store=Store(self.t.name,Tiny())
        self.addCleanup(self.store.close)
        self.jobs=c.Campaigns(self.store)

    def test_resume_manual_stale_and_links(self):
        k=self.jobs.begin(c.new("free","研究连续映射",backend="manual",steps=1),False)
        s=self.jobs.get(k)
        self.assertEqual(s["status"],"waiting")
        rev=s["revision"]
        with self.assertRaises(Fault):self.jobs.start(k,rev,reply='{"action":"sorry"}',background=False)
        self.jobs.start(k,rev,reply=json.dumps(IDEA),background=False)
        s=self.jobs.get(k)
        self.assertEqual(s["status"],"limit")
        self.assertEqual(self.store.get(s["last_note"])["kind"],"open")
        with self.assertRaises(Fault):self.jobs.start(k,rev,extra=1,background=False)
        other=Store(self.t.name,Tiny())
        self.addCleanup(other.close)
        restored=c.Campaigns(other)
        restored.start(k,s["revision"],extra=1,guidance="请检查这个条件",background=False)
        s=restored.get(k)
        self.assertEqual(s["request"]["payload"]["guidance"],"请检查这个条件")
        self.assertEqual(len(s["request"]["payload"]["history"]),1)
        restored.start(k,s["revision"],reply=json.dumps({**IDEA,"action":"stop"}),background=False)
        done=restored.get(k)
        self.assertEqual(done["status"],"finished")
        self.assertEqual(len(other.neighbors(done["last_note"])),1)
        self.assertEqual(other.stats()["pending"],0)

    def test_interruption_does_not_auto_replay_or_downgrade(self):
        with patch.object(gateway,"ask",side_effect=Fault("连接未完成。")) as ask,patch.object(gateway,"local") as local:
            k=self.jobs.begin(c.new("free","连续函数",backend="codex",steps=1),False)
            s=self.jobs.get(k)
            self.assertEqual((s["status"],s["calls"],s["seq"]),("blocked",1,0))
            self.assertEqual(ask.call_count,1)
            with self.assertRaises(Fault):self.jobs.start(k,s["revision"],background=False)
            local.assert_not_called()
            s["status"]="running"
            c.save(self.store,s)
            restored=c.Campaigns(self.store)
            self.assertEqual(restored.get(k)["status"],"paused")
            restored.start(k,s["revision"],backend="manual",background=False)
            self.assertEqual(restored.get(k)["status"],"waiting")
            self.assertEqual(ask.call_count,1)

    def test_pre_action_search_and_privacy(self):
        self.store.add("seed","history","progress","旧题","前提","卡点","动作","私人旧结论","范围","来源")
        self.store.index()
        for shared in (False,True):
            with patch.object(gateway,"ask",return_value=IDEA) as ask:
                k=self.jobs.begin(c.new("free","连续函数",backend="codex",steps=1,shared=shared),False)
                data=ask.call_args.args[1]
                self.assertEqual("私人旧结论" in str(data),shared)
                self.assertNotIn(IDEA["idea"],str(data))
                self.assertEqual(c.records(self.store,k)[0]["kind"],"open")

    def test_pause_boundary_and_stop(self):
        event=threading.Event()
        wait=threading.Event()
        def choose(*args):
            event.set()
            wait.wait(2)
            return IDEA
        with patch.object(gateway,"ask",side_effect=choose):
            k=self.jobs.begin(c.new("free","连续函数",backend="codex",steps=3))
            self.assertTrue(event.wait(2))
            self.jobs.control(k,self.jobs.get(k)["revision"],"paused")
            wait.set()
            self.jobs.worker.join(3)
            self.assertEqual(self.jobs.get(k)["status"],"paused")
            self.assertEqual(self.jobs.get(k)["calls"],1)
            self.jobs.control(k,self.jobs.get(k)["revision"],"stopped")
            with self.assertRaises(Fault):self.jobs.start(k,self.jobs.get(k)["revision"])

    def test_budget_bounds_and_schema(self):
        for kwargs in (dict(steps=121),dict(minutes=500),dict(steps=0),dict(backend="api",steps=25),dict(backend="other")):
            with self.assertRaises(Fault):c.new("free","问题",**kwargs)
        for item in (dict(IDEA,verified=True),dict(IDEA,action="run_shell"),dict(IDEA,idea="x"*1201)):
            with self.assertRaises(Fault):gateway.validate(item,["derive"])

    def test_api_payload_mock_only(self):
        result={"status":"completed","output":[dict(type="message",role="assistant",status="completed",
                         content=[dict(type="output_text",text=json.dumps(IDEA))])]}
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fixture-credential","OPENAI_MODEL":"gpt-4.1-mini"}), \
             patch.object(gateway.responses,"post",return_value=json.dumps(result).encode()) as post:
            self.assertEqual(gateway.ask("api",{"problem":"a","actions":["derive"]}),IDEA)
            body=post.call_args.args[0]
            self.assertNotIn(b"fixture-credential",body)
            self.assertFalse(json.loads(body)["store"])
            self.assertTrue(json.loads(body)["text"]["format"]["strict"])

    def test_codex_cli_fixture(self):
        def invoke(args,**kw):
            self.assertNotIn("OPENAI_API_KEY",kw["env"])
            if args[1]=="login":return subprocess.CompletedProcess(args,0,b"Logged in using ChatGPT",b"")
            schema=json.loads(Path(kw["cwd"],"choice.json").read_text())
            self.assertEqual(schema["properties"]["action"]["enum"],["derive"])
            self.assertIn("--no-subagents",args)
            self.assertIn("read-only",args)
            self.assertIn("--ephemeral",args)
            return subprocess.CompletedProcess(args,0,json.dumps(IDEA).encode(),b"")
        with patch.object(reasoner,"_binary",return_value="/dummy"),patch.object(subprocess,"run",side_effect=invoke):
            self.assertEqual(gateway.ask("codex",{"problem":"数学问题","actions":["derive"]}),IDEA)

    def test_web_opt_in(self):
        app=Client()
        self.addCleanup(app.close)
        app.app.notebook=self.store
        self.assertEqual(app.get("/research")[0],200)
        with patch.object(gateway,"ask") as ask:
            self.assertEqual(app.post("/research",**dict(DATA,backend="codex",consent="yes"))[0],403)
            app.app.codex_enabled=True
            self.assertEqual(app.post("/research",**dict(DATA,backend="codex"))[0],403)
            self.assertEqual(app.post("/research",**dict(DATA,backend="api",consent="yes"))[0],403)
            self.assertEqual(app.request("POST","/research",dict(DATA,csrf="invalid"))[0],403)
            ask.assert_not_called()

    def test_real_loopback_exchange_and_archive(self):
        app=Client(tcp=True)
        self.addCleanup(app.close)
        app.app.notebook=self.store
        code,headers,_=app.post("/research",**dict(DATA,problem="<script>data</script>"))
        self.assertEqual(code,303)
        endpoint=headers["Location"]
        k=endpoint.rsplit("/",1)[-1]
        app.app.research.worker.join(3)
        port=app.server.server_port
        wire=collaborate.exchange(k,port)
        self.assertNotIn("csrf",wire)
        self.assertEqual(wire["status"],"waiting")
        self.assertEqual(app.get(endpoint)[0],200)
        self.assertNotIn(b"<script>",app.get(endpoint)[2])
        collaborate.exchange(k,port,wire["revision"],json.dumps(IDEA))
        app.app.research.worker.join(3)
        with self.assertRaises(Fault):collaborate.exchange(k,port,wire["revision"],json.dumps(IDEA))
        code,_,binary=app.get(endpoint+"/export")
        self.assertEqual(code,200)
        with ZipFile(io.BytesIO(binary)) as z:
            self.assertIsNone(z.testzip())
            record=json.loads(z.read("research.json"))
            self.assertEqual(len(record["steps"]),1)
            self.assertNotIn(app.csrf.encode(),z.read("research.json"))
        self.assertEqual(app.get("/research/../x")[0],404)

    def test_no_forged_proof(self):
        k=self.jobs.begin(c.new("free","题目",backend="manual",steps=1),False)
        s=self.jobs.get(k)
        self.jobs.start(k,s["revision"],reply=json.dumps(dict(IDEA,idea="Lean 已证明。")),background=False)
        row=c.records(self.store,k)[0]
        self.assertFalse(row["evidence"]["verified"])
        self.assertEqual(row["kind"],"open")

    def test_local_scan_is_finite(self):
        k=self.jobs.begin(c.new("erdos",steps=1),False)
        s=self.jobs.get(k)
        self.assertEqual(s["status"],"limit")
        self.assertEqual(s["bound"],500)
        self.assertEqual(s["verified_pairs"],[])
        self.assertTrue(c.records(self.store,k)[0]["evidence"]["cross_agrees"])

    def test_human_review_is_separate_and_retrievable(self):
        k=self.jobs.begin(c.new("free","用户研究题",backend="manual"),False)
        self.jobs.start(k,self.jobs.get(k)["revision"],reply=json.dumps(IDEA),background=False)
        s=self.jobs.get(k)
        self.assertEqual(s["status"],"waiting")
        nid=self.jobs.review(k,s["revision"],"failure","尝试缺少稠密性前提。")
        self.assertEqual(self.store.get(nid)["kind"],"failure")
        self.assertEqual(self.store.get(s["last_note"])["kind"],"open")
        updated=self.jobs.get(k)
        self.assertEqual(updated["status"],"paused")
        self.assertEqual(updated["diagnostic"],"尝试缺少稠密性前提。")
        self.jobs.start(k,updated["revision"],background=False)
        self.assertEqual(self.jobs.get(k)["request"]["matches"][0]["id"],nid)
