"""End-to-end checks use actual Lean if available. No external requests."""
from hashlib import sha256
from io import BytesIO
import json
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from qtrail import certificates as cert, lab, leancheck
from qtrail.guard import Fault
from tests.http_flow import Client


def case(n=10000, route="prefix"):
    return lab.begin(lab.search(n, min(n, 100), route))["turns"][0]


def poly(a, b, points=()):
    return lab.begin(lab.poly(a, b, list(points)))["turns"][0]


class CertificateTests(TestCase):
    def test_no_vacuous_success(self):
        d = case(2)
        with patch.object(leancheck, "_execute") as run:
            self.assertEqual(cert.run(d)["status"], "empty")
            run.assert_not_called()
        self.assertFalse(d["certificate"]["source"])

    def test_strict_reconstruction(self):
        d = case()
        d["certificate"]["source"] = "user input"
        d["counterexamples"][0]["m"] = "2 sorry"
        with self.assertRaises(Fault):
            cert.run(d)
        d["counterexamples"][0]["m"] = True
        with self.assertRaises(Fault):
            cert.run(d)
        d["counterexamples"][0]["m"] = 2
        with patch.object(leancheck, "binary", return_value=None):
            r = cert.run(d)
            self.assertEqual(r["status"], "missing")
            self.assertNotIn("user input", r["source"])
            self.assertEqual(len(r["statements"]), 6)
            self.assertEqual(r["commands"], [])

    def test_http_no_code_fields_or_replays(self):
        c = Client()
        self.addCleanup(c.close)
        code, headers, _ = c.post("/search", limit=48, cross=24, route="prefix", cap=3)
        self.assertEqual(code, 303)
        key = headers["Location"][3:]
        for name in ("code", "source", "path", "command", "proof"):
            self.assertEqual(c.post("/certificate", id=key, revision=0, **{name:"input"})[0], 400)
        with patch.object(leancheck, "binary", return_value=None):
            self.assertEqual(c.post("/certificate", id=key, revision=0)[0], 303)
            self.assertEqual(c.post("/certificate", id=key, revision=0)[0], 409)
            self.assertEqual(c.post("/certificate", id=key, revision=1)[0], 409)
        self.assertIn("未找到本地 Lean", c.get(headers["Location"])[2].decode())

    def test_poly_preserves_precedence_and_does_not_execute_text(self):
        r = poly("-x^2", "(-x)^2")["certificate"]
        self.assertIn("(-(_x ^ 2))", r["source"])
        self.assertIn("((-_x) ^ 2)", r["source"])
        self.assertIn("qtNotIdentity", r["statements"])
        with self.assertRaises(Fault):
            poly("x -- sorry", "0")
        with self.assertRaises(Fault):
            poly("x/(x-x)", "0")

    def test_model_tool_only(self):
        r = cert.prepare({"route":"model", "model":{"proposal":"axiom bad : False"},
                          "counterexamples":[[75,1215]]})
        self.assertIn("75 1215 2 7", r["source"])
        self.assertNotIn("axiom bad",r["source"])


@skipUnless(leancheck.binary() not in (None,"shim"), "real Lean 4 binary required")
class RealLeanTests(TestCase):
    def verify(self, doc, count):
        r = cert.run(doc)
        self.assertEqual(r["status"], "checked", r["commands"][-1])
        self.assertEqual(len(r["dependencies"]), count)
        for v in r["dependencies"].values():
            self.assertFalse(v["sorryAx"] or v["custom_or_unknown"])
        return r

    def test_prefix_http_export(self):
        c = Client()
        self.addCleanup(c.close)
        code, headers, _ = c.post("/search", limit=10000, cross=1500, route="prefix", cap=3)
        self.assertEqual(code, 303)
        url, key = headers["Location"], headers["Location"][3:]
        self.assertIn('action="/certificate"', c.get(url)[2].decode())
        self.assertEqual(c.post("/certificate", id=key, revision=0)[0], 303)
        self.assertIn("6 条命题通过", c.get(url)[2].decode())
        with ZipFile(BytesIO(c.get("/export/"+key)[2])) as z:
            r = json.loads(z.read("Trial-01-Certificate.json"))
            src = z.read("Trial-01-Certificate.lean")
            self.assertEqual(r["source_sha256"],sha256(src).hexdigest())
            self.assertIn(b"75 1215 2 7", src)
            self.assertEqual(r["status"], "checked")
            self.assertEqual(len(r["dependencies"]), 6)
            self.assertTrue(all(not any(v.values()) for v in r["dependencies"].values()))

    def test_other_routes(self):
        for name, n in (("gap", 6), ("union", 20)):
            self.verify(case(route=name), n)

    def test_bad_witness_and_sorry_rejected(self):
        d = case(1215)
        r = cert.prepare(d)
        bad = r["source"].replace("75 1215 2 7", "75 1215 2 2")
        self.assertNotEqual(bad,r["source"])
        failed = leancheck._execute(r,bad.encode(),"Certificate.lean",tuple(r["statements"]))
        self.assertEqual(failed["status"],"failed")
        self.assertNotEqual(failed["commands"][-1]["exit_code"],0)
        # Deliberately incomplete isolated fixture, never used in a research report.
        fake = b"theorem qtStub : False := by sorry\n#print axioms qtStub\n"
        stub = leancheck._execute(cert.prepare(d),fake,"Certificate.lean",("qtStub",))
        self.assertEqual(stub["status"],"untrusted")

    def test_identity(self):
        for a,b in (("(x+1)^2","x^2+2*x+1"), ("x/2+x/2","x"), ("-x^2","0-x*x")):
            r = self.verify(poly(a,b), 1)
            self.assertIn("qtIdentity",r["statements"])

    def test_counterexample_and_finite_points(self):
        r = self.verify(poly("(x+1)^3-x^3","6*x+1", ["0","1","2"]), 1)
        self.assertEqual(r["witnesses"],[{"x":"2"}])
        self.assertIn("qtNotIdentity", r["statements"])
        self.verify(poly("x^2","x"), 1)
        self.verify(poly("x^2","x",["-1/2"]), 1)
        r = self.verify(poly("x^2","x",["0","1"]), 2)
        self.assertNotIn("qtIdentity", r["statements"])
