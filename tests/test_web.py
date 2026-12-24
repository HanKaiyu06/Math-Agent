import io
import json
import os
import re
from time import sleep
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from qtrail import web, lab, study, leancheck
from qtrail.guard import Fault
from tests.http_flow import Client


def response(**obj):
    return json.dumps({"status":"completed","output":[{"type":"message","role":"assistant",
        "status":"completed","content":[{"type":"output_text","text":json.dumps(obj)}]}]}).encode()


def propose(**changes):
    p = {"title":"模型模拟候选", "source":"st", "idea":"检查单对", "assumptions":"正整数",
         "gap":"仅有限区间", "plan":"比较三项", "tool":"compare_pair", "x":2, "y":8}
    return response(**{**p, **changes})


AUDIT = response(finding="第三项不同",blocker="缺一般推导",question="检查其他配对？")


class Web(TestCase):
    def setUp(self):
        for guard in (patch.dict(os.environ, {}, clear=True),
                      patch("http.client.HTTPSConnection",side_effect=AssertionError("external request disabled"))):
            guard.start()
            self.addCleanup(guard.stop)
        self.c = Client()
        self.addCleanup(self.c.close)

    def begin(self, route="prefix", cap=3, n=48, k=24):
        code, headers, body = self.c.post("/search",limit=n,cross=k,cap=cap,route=route)
        self.assertEqual(code,303,body)
        self.link = headers["Location"]
        self.key = self.link[3:]
        self.b = self.c.app.books[self.key]
        return self.view()

    def view(self):
        code, _, raw = self.c.get(self.link)
        self.assertEqual(code,200)
        return raw.decode()

    def action(self, endpoint, expected=303, **args):
        code, _, raw = self.c.post(endpoint,id=self.key,revision=self.b["revision"],**args)
        self.assertEqual(code,expected,raw)
        return raw

    def test_loopback_host_origin_csrf_security_headers(self):
        self.assertEqual(self.c.server.server_address[0],"127.0.0.1")
        code, headers, text = self.c.get("/")
        self.assertEqual(code,200)
        self.assertIn("default-src 'none'",headers["Content-Security-Policy"])
        self.assertIn("离线 · 规则驱动",text.decode())
        self.assertIn("费用取决于服务商",text.decode())
        self.assertNotIn(b'<script',text)
        self.assertEqual(self.c.get("/style.css")[0],200)
        self.assertEqual(self.c.get("/poly")[0],200)
        for hdrs in ({"Origin":"null"},{"Origin":"http://elsewhere.invalid"},
                      {"Host":"localhost:8765"},{"Sec-Fetch-Site":"cross-site"}):
            self.assertEqual(self.c.request("POST","/search",{"csrf":self.c.csrf},hdrs)[0],403)
        self.assertEqual(self.c.post("/search",csrf="other")[0],403)
        self.assertEqual(self.c.request("POST","/search",b"x=3",{"Content-Type":"application/json"})[0],415)
        self.assertEqual(self.c.request("POST","/search",b"x"*8193)[0],413)

    def test_request_validation_and_no_paths(self):
        for path in ("/assets/../README.md","/export/../../x","//r/123","/style.css?x=1","/lean"):
            self.assertIn(self.c.get(path)[0],(400,404))
        for bad in [b"x=3&x=4",b"x=%gg",b"x=%FF",b"bad",b"a=b&"*30]:
            self.assertEqual(self.c.request("POST","/search",bad)[0],400)
        for change in [{"limit":"3e2"},{"cross":"-1"},{"cap":"5"},{"route":"model"},
                       {"route":"__dict__"},{"cross":1510},{"output":"not-allowed"}]:
            data = {"limit":5000,"cross":50,"cap":3,"route":"gap"}
            self.assertEqual(self.c.post("/search",**{**data,**change})[0],400)
        self.assertFalse(self.c.app.books)

    def test_rate_limit_all_and_mutation(self):
        for _ in range(16):
            self.assertEqual(self.c.post("/poly",csrf="bad")[0],403)
        self.assertEqual(self.c.post("/poly")[0],429)
        for _ in range(83):
            self.assertEqual(self.c.get("/favicon.ico")[0],204)
        self.assertEqual(self.c.get("/")[0],429)

    def test_budget_deadline_and_busy(self):
        with self.assertRaises(web.HttpFault) as a:
            self.c.app.job(lambda:sleep(.1),.005)
        self.assertEqual(a.exception.code,504)
        with self.assertRaises(web.HttpFault) as b:
            self.c.app.job(lambda:None,.1)
        self.assertEqual(b.exception.code,503)

    def test_poly_negative_sample_and_equalities(self):
        for pts, marker in [("-1/2 0 1/2","仅所列样本吻合"),("","两边系数相同")]:
            code, hdr, _ = self.c.post("/poly",left="-x",right="0-x",points=pts)
            self.assertEqual(code,303)
            self.assertIn(marker,self.c.get(hdr["Location"])[2].decode())
        for invalid in ["x/0","__import__('x')","foo()","0^0","x^17"]:
            self.assertEqual(self.c.post("/poly",left=invalid,right="0",points="")[0],400)

    def test_lean_fixed_only_and_status_display(self):
        before = self.begin()
        self.assertIn("未运行",before)
        self.assertNotIn("固定小例检查通过",before)
        self.assertIn("#print axioms qtThird",before)
        with patch.object(leancheck, "binary", return_value=None):
            self.action("/lean",400,source="invalid")
            self.action("/lean",400,path="invalid")
            self.action("/lean")
        now = self.view()
        self.assertIn("未找到本地 Lean",now)
        self.assertNotIn("固定小例检查通过",now)
        self.action("/lean",409)
        self.assertEqual(self.b["turns"][0]["lean"]["commands"],[])

    def test_pending_comment_escape_stale_and_stop(self):
        page = self.begin()
        self.assertIn("预置规则自检 · 无模型自审",page)
        self.assertIn("独立复核一致",page)
        self.assertIn("待人工审查",page)
        self.action("/next",400,mode="auto")
        self.action("/review",decision="comment",note="<script>test</script>")
        self.assertNotIn("<script>",self.view())
        self.assertIn("&lt;script&gt;",self.view())
        self.assertEqual(self.c.post("/review",id=self.key,revision=0,decision="keep",note="a")[0],409)
        self.action("/review",decision="stop",note="暂停")
        self.assertIn("人工停止",self.view())
        self.action("/next",409,mode="auto")
        self.assertEqual(len(self.b["turns"]),1)

    def test_offline_multiple_routes_export_summary(self):
        self.begin()
        for which, decision in [("gap","keep"),("union","reject")]:
            self.action("/review",decision=decision,note="独立核验")
            self.action("/next",mode="auto")
            self.assertEqual(self.b["turns"][-1]["route"],which)
        self.assertIn("实际传入本轮的反馈摘要",self.view())
        self.assertIn("失败汇总",self.view())
        self.action("/review",decision="keep",note="仅限区间")
        self.assertIn("已达轮数上限",self.view())
        self.assertIn(self.link,self.c.get("/records")[2].decode())
        code, _, payload = self.c.get("/export/"+self.key)
        self.assertEqual(code,200)
        with ZipFile(io.BytesIO(payload)) as z:
            self.assertIsNone(z.testzip())
            doc = json.loads(z.read("workflow.json"))
            self.assertEqual(doc["book"]["turns"][-1]["feedback_in"],doc["summary"][:2])
            self.assertEqual(study.replay(json.loads(z.read("session.json")))["source"],"erdos850")
            self.assertEqual(json.loads(z.read("Trial-03.json"))["route"],"union")
            self.assertIn("第 3 轮", z.read("Feedback.md").decode())
            self.assertNotIn("固定小例检查通过",z.read("Trial-01.md").decode())
            for f in z.namelist():
                self.assertNotIn("/",f)
                if f.endswith(".md"):
                    for dest in re.findall(r"\[\[([^\]|]+)", z.read(f).decode()):
                        self.assertIn(dest+".md",z.namelist())

    def test_human_rejection_changes_offline_choice_and_exhaustion(self):
        self.begin(cap=4)
        self.action("/review",decision="reject",note="换路线")
        self.action("/next",mode="auto")
        self.assertEqual(self.b["turns"][1]["route"],"union")
        self.action("/review",decision="keep",note="注意位置")
        self.action("/next",400,mode="union")
        self.action("/next",mode="gap")
        self.action("/review",decision="keep",note="停止")
        self.assertEqual(self.b["stop"],"预置路线已用完")

    def test_web_model_disabled_consent_missing_key(self):
        self.begin()
        self.action("/review",decision="keep",note="ok")
        with patch.object(lab.responses,"post") as transport:
            self.action("/next",403,mode="model",consent="send")
            self.c.app.enabled=True
            self.action("/next",403,mode="model",consent="no")
            self.assertIn("未设置 OPENAI_API_KEY",self.action("/next",400,mode="model",consent="send").decode())
            transport.assert_not_called()

    def test_mock_model_two_rounds_self_audit_feedback_and_stop(self):
        self.c.app.enabled=True
        self.begin(cap=4)
        self.action("/review",decision="comment",note="独立看一下第三项")
        self.action("/review",decision="reject",note="换一条路线")
        with patch.object(lab.responses,"configured"), patch.object(lab.responses,"post",side_effect=[
                propose(),AUDIT,propose(tool="scan_prefix",x=10,y=40),AUDIT]) as transport:
            self.action("/next",mode="model",consent="send")
            self.assertIn("模型自审 · 尚未核验",self.view())
            self.assertIn("第三项不同",self.view())
            self.action("/review",decision="keep",note="再看子区间")
            self.action("/next",mode="model",consent="send")
            self.action("/review",decision="stop",note="结束测试")
            self.action("/next",409,mode="model",consent="send")
            self.assertEqual(transport.call_count,4)
            requests = [json.loads(c.args[0]) for c in transport.call_args_list]
            self.assertTrue(all(r["store"] is False for r in requests))
            context = [json.loads(r["input"]) for r in requests]
            self.assertEqual(context[0]["prior_feedback"][0]["comments"],["独立看一下第三项"])
            self.assertEqual(context[1]["evidence"]["match_by_offset"],[True,True,False])
            self.assertEqual(context[2]["prior_feedback"][1]["blocker"],"缺一般推导")
            self.assertEqual(context[2]["prior_feedback"][1]["human"]["note"],"再看子区间")
            self.assertEqual(context[3]["evidence"]["limit"],40)
            self.assertEqual(len(self.b["turns"]),3)

    def test_model_rejected_before_untrusted_dispatch(self):
        trace = study.case850(48,24)
        for bad in [{"tool":"shell"},{"path":"x"},{"tool":"lean"},{"x":True},{"x":1,"y":49},
                    {"tool":"scan_prefix","x":25,"y":45},{"source":"unlisted"},
                    {"assumptions":"\n"},{"idea":"a"*421},{"proof":"claimed"}]:
            with patch.object(lab.responses, "post", return_value=propose(**bad)) as post, \
                    self.assertRaises(Fault):
                lab.propose(trace,[])
            self.assertEqual(post.call_count,1)

    def test_mock_failed_audit_preserves_evidence_not_self_review(self):
        self.begin()
        self.c.app.enabled=True
        self.action("/review",decision="keep",note="测试")
        with patch.object(lab.responses,"configured"), patch.object(lab.responses,"post",
               side_effect=[propose(),response(finding="ok",tool="unexpected")]):
            self.action("/next",mode="model",consent="send")
        self.assertIn("模型自审未完成",self.view())
        self.assertNotIn("模型自审 · 尚未核验",self.view())
        self.assertEqual(self.b["turns"][-1]["model"]["result"]["right"], [2,3,10])
