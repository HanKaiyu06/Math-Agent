from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tempfile
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from qtrail import autolean as agent, lab, leancheck, local_model
from qtrail.guard import Fault
from tests.http_flow import Client


def square():
    return lab.poly("(x+1)^2","x^2+2*x+1",[])


class Guards(TestCase):
    def test_lean_missing_does_not_call_model(self):
        with patch.object(leancheck,"binary",return_value=None), patch.object(local_model,"choose") as choose:
            r = agent.run(square())
            self.assertEqual(r["status"],"missing")
            choose.assert_not_called()
            self.assertFalse(r["proof"])

    def test_untrusted_output_never_executed(self):
        with patch.object(leancheck,"binary",return_value="test"), patch.object(agent,"_check") as check:
            for action in ("sorry","change False","grind\naxiom extra : False",None):
                with patch.object(local_model,"choose",return_value=action):
                    r = agent.run(square())
                    self.assertEqual(r["status"],"model_error")
                    self.assertFalse(r["proof"])
            check.assert_not_called()

    def test_timeout_and_no_model(self):
        with patch.object(leancheck,"binary",return_value="test"), patch.object(agent,"_check") as check:
            with patch.object(local_model,"choose",side_effect=subprocess.TimeoutExpired("test",3)):
                self.assertEqual(agent.run(square())["status"],"timeout")
            with patch.object(local_model,"available",return_value=False):
                self.assertEqual(agent.run(square())["status"],"model_error")
            check.assert_not_called()

    def test_scope_and_bounds(self):
        self.assertEqual(agent._problem(lab.poly("x^2","x",["0","1"]),0)[0],"samples")
        self.assertEqual(agent._problem(lab.poly("x^2","x",[]),0)[0],"counterexample")
        for n in (0,6,False):
            with self.assertRaises(Fault):
                agent.run(square(),limit=n)
        with self.assertRaises(Fault):
            agent.run(square(),index=-1)
        with self.assertRaises(Fault):
            agent.run({"route":"model","counterexamples":[{"m":"x","n":3}]})

    def test_web_fields_guard_no_remote_fallback(self):
        c=Client()
        self.addCleanup(c.close)
        _,h,_ = c.post("/poly",left="x+0",right="x",points="")
        k=h["Location"][3:]
        for extras in ({"source":"sorry"},{"model":"other"},{"path":"test"},{"limit":20}):
            self.assertEqual(c.post("/autolean",id=k,revision=0,index=0,**extras)[0],400)
        self.assertEqual(c.post("/autolean",id=k,revision=0,index=1)[0],400)
        self.assertEqual(c.post("/autolean",id=k,revision=5,index=0)[0],409)
        with patch.object(local_model,"available",return_value=False), patch("qtrail.responses.post") as post:
            self.assertEqual(c.post("/autolean",id=k,revision=0,index=0)[0],303)
            post.assert_not_called()
        self.assertEqual(c.post("/autolean",id=k,revision=1,index=0)[0],409)
        with ZipFile(BytesIO(c.get("/export/"+k)[2])) as z:
            self.assertIn("Trial-01-Agent.json",z.namelist())
            self.assertNotIn("Trial-01-Agent.lean",z.namelist())


@skipUnless(leancheck.binary() not in (None,"shim"), "Lean 4 required")
class ActualLean(TestCase):
    def test_feedback_and_rollback(self):
        with patch.object(local_model,"choose",side_effect=[
                "introduce variable","reflexivity","polynomial normalization"]) as mock:
            a=agent.run(square())
        self.assertEqual(a["status"],"checked")
        t=a["attempts"]
        self.assertTrue(t[0]["kept_prefix"])
        self.assertFalse(t[1]["kept_prefix"])
        self.assertIn("intro x",a["proof"])
        self.assertNotIn("rfl",a["proof"])
        self.assertIn("failed",t[2]["prompt"])
        self.assertIn(t[1]["diagnostic"],mock.call_args_list[2].args[0])
        for row in t:
            self.assertIn(a["target"]+" := by",row["source"])
            self.assertEqual(sha256(row["source"].encode()).hexdigest(),row["source_sha256"])

    def test_no_fallback_on_budget_exhaustion(self):
        doc={"route":"model","counterexamples":[[75,1215]]}
        with patch.object(local_model,"choose",return_value="witness 0 3"):
            a=agent.run(doc,limit=1)
            self.assertEqual(a["status"],"exhausted")
            self.assertIsNone(a["proof"])
            self.assertEqual(a["attempts"][0]["exit_code"],1)
            repeated=agent.run(doc)
            self.assertEqual(repeated["status"],"model_error")
            self.assertEqual(len(repeated["attempts"]),1)

    def test_export_after_human_stop(self):
        c=Client()
        self.addCleanup(c.close)
        _,h,_=c.post("/search",limit=48,cross=24,route="prefix",cap=3)
        key=h["Location"][3:]
        with patch.object(local_model,"choose",return_value="witness 2 5"):
            self.assertEqual(c.post("/autolean",id=key,revision=0,index=0)[0],303)
        self.assertEqual(c.post("/review",id=key,revision=1,decision="stop",note="test")[0],303)
        self.assertEqual(c.post("/autolean",id=key,revision=2,index=0)[0],409)
        with ZipFile(BytesIO(c.get("/export/"+key)[2])) as z:
            a=json.loads(z.read("Trial-01-Agent.json"))
            self.assertEqual(a["status"],"checked")
            self.assertEqual(z.read("Trial-01-Agent.lean").decode(),a["proof"])
            self.assertEqual(json.loads(z.read("Trial-01-Certificate.json"))["status"],"not_run")


@skipUnless(local_model.available() and leancheck.binary() not in (None,"shim"), "local Qwen and Lean required")
class LocalEndToEnd(TestCase):
    def test_real_model_lean_and_replay(self):
        with patch("qtrail.responses.post",side_effect=AssertionError("unexpected remote model")):
            r=agent.run(square())
        self.assertEqual(r["status"],"checked")
        self.assertGreaterEqual(len(r["attempts"]),1)
        for prev,cur in zip(r["attempts"],r["attempts"][1:]):
            self.assertIn(prev["diagnostic"].splitlines()[0],cur["prompt"])
            self.assertNotIn(prev["action"],cur["allowed_actions"])
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,"Verify.lean").write_text(r["proof"],encoding="utf-8")
            done=subprocess.run([leancheck.binary(),"Verify.lean"],cwd=tmp,capture_output=True,timeout=10)
            self.assertEqual(done.returncode,0)
            self.assertEqual(leancheck.classify(done.stdout.decode(),"agentGoal"),r["dependencies"]["agentGoal"])
