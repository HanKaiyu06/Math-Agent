"""Parser and process fixtures are synthetic. They never run a fake executable."""
from pathlib import Path
import subprocess
import tempfile
from unittest import TestCase
from unittest.mock import patch

from qtrail import leancheck as lean


def message(deps=None):
    return "\n".join("'"+n+"' "+("depends on axioms: ["+deps+"]" if deps and n == "qtThird"
                     else "does not depend on any axioms") for n in lean.NAMES)+"\n"


def process(out="", status=0, err=""):
    return subprocess.CompletedProcess([], status, out.encode(), err.encode())


class LeanTest(TestCase):
    def simulated(self, response, version=None):
        with patch.object(lean, "binary", return_value="/fixture/lean"), \
             patch.object(lean.subprocess, "run", side_effect=[
                 version or process("Lean (version 4.20.0, synthetic fixture)"), response]) as run:
            result = lean.run()
            self.assertEqual(run.call_args_list[0].args[0], ["/fixture/lean","--version"])
            if run.call_count == 2:
                self.assertEqual(run.call_args.args[0], ["/fixture/lean","Examples.lean"])
                self.assertFalse(run.call_args.kwargs["shell"])
                self.assertNotIn("OPENAI_API_KEY", run.call_args.kwargs["env"])
                self.assertEqual(run.call_args.kwargs["timeout"], 5)
            return result

    def test_no_lean_no_claim(self):
        with patch.object(lean, "binary", return_value=None), patch.object(lean.subprocess, "run") as run:
            r = lean.run()
            run.assert_not_called()
        self.assertEqual(r["status"], "missing")
        self.assertEqual(r["commands"], [])
        self.assertIsNone(r["version"])
        self.assertTrue(all(x is None for x in r["dependencies"].values()))
        self.assertIn("1217", r["statements"]["qtThird"])
        self.assertEqual(lean.empty()["status"], "not_run")

    def test_modify_source_refuses_before_running(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"Examples.lean"
            f.write_text("theorem wrong : False := by sorry")
            with patch.object(lean,"SOURCE",f), patch.object(lean.subprocess,"run") as run:
                self.assertEqual(lean.run()["status"],"source_mismatch")
                run.assert_not_called()

    def test_reports_need_actual_declarations_and_all_prints(self):
        with patch.object(lean, "binary", return_value="shim"):
            self.assertEqual(lean.run()["status"], "shim")
        for text in ["", message().splitlines()[0], message()+message(),
                     message().replace("qtCube","another"), message("a, ") ]:
            self.assertNotEqual(self.simulated(process(text))["status"],"checked")
        self.assertEqual(self.simulated(process(message()),process("Lean 3"))["status"],"unknown")
        self.assertEqual(self.simulated(process(message(),1))["status"], "failed")

    def test_standard_custom_sorry_and_raw_records(self):
        r = self.simulated(process(message("propext, Classical.choice,\n Quot.sound")))
        self.assertEqual(r["status"], "checked")
        self.assertEqual(set(r["dependencies"]["qtThird"]["standard"]),lean.STANDARD)
        self.assertEqual(r["commands"][-1]["exit_code"],0)
        for dep in ("My.assumption", "sorryAx", "Lean.ofReduceBool", "propext, myAx, sorryAx"):
            report = self.simulated(process(message(dep)))
            self.assertEqual(report["status"],"untrusted")
            self.assertIn(dep,report["commands"][1]["stdout"])
        d = report["dependencies"]["qtThird"]
        self.assertEqual(d["custom_or_unknown"], ["myAx"])
        self.assertEqual(d["sorryAx"], ["sorryAx"])
        self.assertEqual(d["standard"], ["propext"])

    def test_timeout_oversize_and_warnings(self):
        for value in (subprocess.TimeoutExpired(["lean"], 5, output=b"partial"),):
            r = self.simulated(value)
            self.assertEqual(r["status"], "timeout")
            self.assertIsNone(r["commands"][1]["exit_code"])
            self.assertEqual(r["commands"][1]["stdout"],"partial")
        self.assertEqual(self.simulated(process("x"*8200))["status"],"oversize")
        self.assertEqual(self.simulated(process(message()+"warning: uses sorry"))["status"],"unknown")
        self.assertEqual(self.simulated(process(message(),err="warning"))["status"],"unknown")
