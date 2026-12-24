from contextlib import closing
import json
import tempfile
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from qtrail import alignment as al, alignment_view, lab
from qtrail.guard import Fault
from qtrail.memory import Store
from tests.http_flow import Client


class Tiny:
    model="unit-test"
    def __call__(self,texts):
        return [[1.0]+[0.0]*1023 for t in texts]


class AlignmentTests(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=Store(tmp.name,Tiny())
        self.addCleanup(self.s.close)

    def test_all_catalogues(self):
        self.assertEqual(set(al.FRAMES)-{"unknown"},set(al.SIGNALS))
        self.assertEqual(set(al.VIEWS),{v for f in al.FRAMES.values() for v in f["views"]})
        for key in al.FRAMES:
            for v in al.projections(key,"",False):
                self.assertEqual(v["status"],"Conditional")
                self.assertFalse(v["verified"])

    def test_explicit_condition_only(self):
        a=al.analyze(self.s,"f,g 未必线性，也没有连续性。",frame="fibers")
        self.assertTrue(all(not v["declared"] for v in a["views"]))
        self.assertNotIn("ker",str(a["inputs"]))
        with self.assertRaises(Fault):
            al.analyze(self.s,"问题",frame="uniform",confirm="kernel")
        with self.assertRaises(Fault):
            al.analyze(self.s,"问题",frame="auto",confirm="bounded")
        b=al.analyze(self.s,"相同域上的线性分解",frame="fibers",confirm="kernel")
        self.assertEqual([v["status"] for v in b["views"]],["Conditional","Equivalent","Conditional","Conditional"])
        self.assertFalse(b["verified"])

    def test_unknown_and_reject(self):
        with patch.object(al.pm,"choose",side_effect=["信息与纤维","拒绝"]):
            a=al.analyze(self.s,"两个纤维相同能恢复吗？")
        self.assertEqual((a["frame"],a["views"]),("unknown",[]))
        self.assertEqual(a["native"]["problem"],a["inputs"]["gap"])

    def test_disagreement_or_analogy_no_certification(self):
        with patch.object(al.pm,"choose",side_effect=["信息与纤维","类比"]):
            a=al.analyze(self.s,"两个观测相同能恢复对象吗？")
        self.assertEqual(a["status"],"仅类比")
        self.assertEqual({v["status"] for v in a["views"]},{"Analogy"})

    def test_no_leak_and_prompt_separation(self):
        with patch.object(al.pm,"choose",side_effect=["信息与纤维","相符","原因未明"]) as call:
            d=al.run(self.s,problem="观测相同，目标能恢复吗？",diagnostic="之前尝试无结果",
                     kind="progress",outcome="新答案不能泄漏")
            self.assertNotIn("新答案",str(call.call_args_list))
        self.assertNotIn("新答案",str(d["alignment"]["inputs"]))
        self.assertIn("新答案",self.s.get(d["note_id"])["outcome"])
        self.assertFalse(d["matches"]["progress"])
        self.assertEqual(d["alignment"]["inputs"]["failure"],"之前尝试无结果")

    def test_missing_failure_channel(self):
        q={"gap":[1],"structure":[0],"failure":[1]}
        v,parts=al.score(q,{"gap":[1],"structure":[1]})
        self.assertAlmostEqual(v,.6/.85)
        self.assertNotIn("failure",parts)
        self.assertAlmostEqual(al.score(q,q)[0],.75)

    def test_storage_idempotence_neighbor_and_recall(self):
        values=dict(problem="测试",frame="fibers",diagnostic="条件不足")
        x=al.run(self.s,**values,kind="failure",outcome="失败记录")["note_id"]
        y=al.run(self.s,**values,kind="progress",outcome="推进记录",ref=x)["note_id"]
        self.assertEqual(al.run(self.s,**values,kind="progress",outcome="推进记录",ref=x)["note_id"],y)
        with closing(Store(self.s.root,Tiny())) as s:
            r=al.run(s,**values)["matches"]
            self.assertEqual(r["failure"][0]["neighbors"][0]["id"],y)
            self.assertAlmostEqual(r["progress"][0]["failure_cos"],1)
            self.assertIn("[[N000001]]",(s.notes/"N000002.md").read_text())
            self.assertEqual(s.stats()["total"],2)
            self.assertEqual(s.stats()["pending"],0)
            self.assertIsNone(al.run(s,problem="另题",frame="finite")["matches"]["progress"][0]["failure_cos"])

    def test_validation(self):
        for bad in ("", "x"*901,"sk-"+"e"*31,"a\nb"):
            with self.assertRaises(Fault):
                al.analyze(self.s,bad,frame="unknown")
        with self.assertRaises(Fault):
            al.run(self.s,problem="题目",frame="finite",kind="failure",outcome="")
        self.assertEqual(self.s.stats()["total"],0)

    def test_http_real_routes_mock_vectors(self):
        client=Client()
        self.addCleanup(client.close)
        client.app.notebook=self.s
        self.assertEqual(client.get("/align")[0],200)
        key=client.app.commit(lab.begin(lab.poly("x","x",[])))
        self.assertEqual(client.get("/align/from/"+key)[0],200)
        self.assertEqual(client.request("POST","/align",{"csrf":"bad"})[0],403)
        fields=dict(problem="<b>unsafe</b>",state="",goal="",attempt="",diagnostic="",
                    frame="fibers",confirm="",kind="",outcome="",ref="")
        result=client.post("/align",**fields)
        self.assertEqual(result[0],200)
        self.assertNotIn(b"<b>unsafe</b>",result[2])
        self.assertIn(b"&lt;b&gt;unsafe&lt;/b&gt;",result[2])
        self.assertEqual(self.s.stats()["total"],0)
        fields.update(kind="failure",outcome="不能由此推出")
        status,headers,_=client.post("/align",**fields)
        self.assertEqual(status,303)
        self.assertEqual(client.get(headers["Location"])[0],200)
        self.assertEqual(self.s.stats()["total"],1)

    def test_existing_lean_context(self):
        turn=lab.begin(lab.poly("x","x",[]))["turns"][0]
        turn["autolean"]=json.loads((Path(__file__).resolve().parents[1]/"examples/agent/Square.json").read_text())
        draft=alignment_view.from_turn(turn)["native"]
        self.assertEqual(draft["problem"],turn["autolean"]["target"])
        self.assertNotIn("diagnostic",draft)

    def test_import_scoped_embedding_only(self):
        raw=(Path(__file__).resolve().parents[1]/"examples/alignment/proposal.json").read_bytes()
        native={"problem":"两个连续函数在子集 S 上相等，如何推出它们处处相等？"}
        result=al.run(self.s,**native,proposal=raw)["alignment"]
        self.assertEqual(set(result["inputs"]),{"gap","structure"})
        self.assertFalse(result["verified"])
        self.assertNotIn("Hausdorff",str(result["inputs"]))
        self.assertNotIn("Hausdorff",al.research_prompt(native))
        self.assertIn("frozen_inputs",al.transfer_prompt(result,{}))
        with self.assertRaises(Fault):
            al.run(self.s,problem="另一道题",proposal=raw)
        for extra in ({"verified":True},{"transfer":[{"note_id":1}]},
                      {"embedding":{"gap":"缺口","structure":"结构","failure":"捏造"}}):
            with self.assertRaises(Fault):
                al.run(self.s,**native,proposal=al.pack({**json.loads(raw),**extra}))

    def test_no_signal_low_similarity_abstains(self):
        with patch.object(al,"shortlist",return_value=[{"frame":"cancel","signal":False,"cosine":.49}]), \
             patch.object(al.pm,"choose",side_effect=AssertionError):
            result=al.analyze(self.s,"请介绍一下这个项目。")
        self.assertEqual(result["frame"],"unknown")
        self.assertFalse(result["verified"])

    def test_manual_inputs_keep_normalized_whitespace(self):
        d=al.run(self.s,problem="f(x)   = g(x)",frame="unknown",kind="failure",outcome="暂时没有推进")
        self.assertEqual(self.s.stats()["pending"],0)
        self.assertEqual(d["alignment"]["native"]["problem"],"f(x)   = g(x)")
