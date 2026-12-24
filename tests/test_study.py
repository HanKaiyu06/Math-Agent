from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from qtrail.__main__ import main
from qtrail.guard import Fault, MAX_TRACE
from qtrail.study import action, demo, inspect, live, replay, review, start
from qtrail.vault import read_vault, render, Vault


def proposal():
    return action("尝试等式。", ["x in Q"], "x^2", "x", ["0", "1"], "有无反例？")


class ReviewLoop(TestCase):
    def test_live_context_and_approval_order(self):
        log = []

        def propose(trace):
            log.append("model")
            c = proposal()
            if trace["rounds"]:
                r = trace["rounds"][-1]
                self.assertEqual(r["result"]["evidence"], "finite_match")
                self.assertEqual(r["review"]["note"], "加一个点")
                c["points"].append("2")
            return c

        def human(item, i, limit):
            log.append("review")
            self.assertEqual(item["review"]["decision"], "pending")
            return ("next", "加一个点") if i == 1 else ("reject", "找到反例")

        trace = live("q", "mock", 4, propose, human, lambda t: log.append("save"))
        self.assertEqual(log, ["model", "save", "review", "save"]*2)
        self.assertEqual(trace["stop"], "human_stop")
        self.assertEqual(trace["rounds"][1]["result"]["evidence"], "counterexample")

    def test_hard_cap_even_if_human_always_requests_more(self):
        for limit in (1, 2, 4):
            model = Mock(return_value=proposal())
            gate = Mock(return_value=("next", "再查"))
            trace = live("q", "mock", limit, model, gate, Mock())
            self.assertEqual(trace["stop"], "round_limit")
            self.assertEqual((len(trace["rounds"]), model.call_count, gate.call_count),
                             (limit, limit, limit))

    def test_out_of_range_never_calls_model(self):
        for n in (0, -1, 5, True, 1.5, "2"):
            model = Mock()
            with self.assertRaises(Fault):
                live("q", "mock", n, model, Mock(), Mock())
            model.assert_not_called()

    def test_no_review_no_second_request(self):
        model = Mock(return_value=proposal())
        trace = live("q", "mock", 4, model, Mock(return_value=None), Mock())
        self.assertEqual(trace["stop"], "pending_review")
        self.assertEqual(model.call_count, 1)
        self.assertEqual(trace["rounds"][0]["automatic_proof"], "none")

    def test_previous_work_saved_on_model_failure(self):
        checkpoints = []
        model = Mock(side_effect=[proposal(), Fault("失败")])
        with self.assertRaises(Fault):
            live("q", "mock", 4, model, Mock(return_value=("next", "再查")),
                 lambda t: checkpoints.append(deepcopy(t)))
        self.assertEqual(checkpoints[-1]["stop"], "error")
        self.assertEqual(len(checkpoints[-1]["rounds"]), 1)
        self.assertEqual(checkpoints[0]["rounds"][0]["review"]["decision"], "pending")
        self.assertEqual(replay(checkpoints[-1]), checkpoints[-1])

    def test_malformed_or_forged_action_fails_closed(self):
        for change in ({"proof": "verified"}, {"review": "keep"}, {"tool": "write"},
                       {"lhs": "1/0"}, {"points": [True]}, {"idea": "中"*257},
                       {"assumptions": []}, {"assumptions": ["a"]*5}, {"open_question": None}):
            model = Mock(return_value={**proposal(), **change})
            human = Mock()
            with self.assertRaises(Fault):
                live("q", "mock", 4, model, human, Mock())
            self.assertEqual(model.call_count, 1)
            human.assert_not_called()

    def test_nonproof_and_separate_human_report(self):
        item = inspect({**proposal(), "idea": "I proved it. Lean verified."})
        self.assertEqual(item["automatic_proof"], "none")
        self.assertEqual(item["formal_proof"], "not_implemented")
        self.assertEqual(item["review"], {"decision": "pending"})
        review(item, "keep", "继续检查", "Local")
        self.assertEqual(item["result"]["evidence"], "finite_match")
        with self.assertRaises(Fault):
            review(item, "reject", "再改", "Local")
        trace = demo()
        with self.assertRaises(Fault):
            review(trace["rounds"][1], "human_proof_reported", "有冲突", "Local")
        review(trace["rounds"][2], "human_proof_reported", "手写论证另审", "Local")
        self.assertIn("未经系统核验", render(trace)["Index.md"])
        self.assertEqual(trace["rounds"][2]["automatic_proof"], "none")
        self.assertEqual(replay(trace), trace)

    def test_prioritizes_bytes_and_model_id(self):
        with self.assertRaises(Fault):
            start("数"*513, "openai", 1, "test")
        with self.assertRaises(Fault):
            start("q", "openai", 1, "http://example.org/")


class Archives(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.vault = self.root / "trial"

    def cli(self, *args):
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            status = main(list(map(str, args)))
        self.assertEqual(status, 0, err.getvalue())
        return out.getvalue()

    def test_demo_replay_and_wikilinks(self):
        self.cli("demo", "--out", self.vault)
        self.assertIn("重算一致", self.cli("replay", self.vault))
        self.assertEqual(read_vault(self.vault), demo())
        docs = {p.stem: p.read_text(encoding="utf-8") for p in self.vault.glob("*.md")}
        self.assertEqual(len(docs), 16)
        self.assertIn("左值 19，右值 13", docs["Failures"])
        self.assertIn("左减右  [0]", docs["R03-Tool"])
        self.assertIn("待人工审查", docs["Index"])
        self.assertIn("一般 k 次幂", docs["Open"])
        for name, text in docs.items():
            if name != "Index":
                self.assertIn("[[Index", text)
                self.assertIn("[["+name, docs["Index"])
            for target in re.findall(r"\[\[([^\]|]+)", text):
                self.assertIn(target, docs)
        for i in range(1, 4):
            key = f"R{i:02}-Tool"
            call = json.loads(docs[key].split(chr(96)*3+"json\n")[1].split(chr(96)*3)[0])
            row = demo()["rounds"][i-1]
            self.assertEqual(call, {k: row["candidate"][k] for k in ("lhs","rhs","points","tool")})

    def test_new_snapshot_preserves_previous(self):
        self.cli("demo", "--out", self.vault)
        original = (self.vault / "session.json").read_bytes()
        new = self.root / "review"
        self.cli("review", self.vault, "--round", 2, "--decision", "reject",
                 "--reviewer", "Local", "--note", "x=2 在域中。", "--out", new)
        self.assertEqual(original, (self.vault / "session.json").read_bytes())
        self.assertEqual(read_vault(new)["rounds"][1]["review"]["decision"], "reject")
        self.assertIn("人工否决路线", (new / "Index.md").read_text(encoding="utf-8"))
        self.assertIn("fixture_complete", self.read_index(new))

    def read_index(self, vault):
        return (vault / "Index.md").read_text(encoding="utf-8")

    def test_existing_output_not_overwritten(self):
        self.vault.mkdir()
        (self.vault / "Index.md").write_bytes(b"unchanged")
        with self.assertRaises(Fault):
            Vault(self.vault)
        self.assertEqual((self.vault / "Index.md").read_bytes(), b"unchanged")

    def test_tampered_result_and_illegal_proof_state_rejected(self):
        for change in ({"result": {}}, {"automatic_proof": "proven"},
                       {"formal_proof": "Lean"}, {"review": {"decision": "magic"}}):
            data = demo()
            data["rounds"][0].update(change)
            with self.assertRaises(Fault):
                replay(data)
        self.vault.mkdir()
        (self.vault / "session.json").write_bytes(b"1"*(MAX_TRACE+1))
        with self.assertRaises(Fault):
            read_vault(self.vault)

    def test_model_text_cannot_create_links_or_break_fence(self):
        trace = demo()
        trace["rounds"][0]["candidate"]["idea"] = chr(96)*3+" ![[unsafe]]"
        page = render(replay(trace))["R01-Candidate.md"]
        self.assertNotIn("[[unsafe]]", page)
        self.assertEqual(page.count(chr(96)*3), 4)

    def test_cli_negative_rational(self):
        self.cli("check", "--lhs=-x", "--rhs=0-x", "--points", "-1/2", "0", "1/2",
                 "--out", self.vault)
        self.assertEqual(read_vault(self.vault)["rounds"][0]["result"]["evidence"], "finite_match")
