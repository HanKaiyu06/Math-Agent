"""Follow rendered HTML forms with only HTMLParser and HTTP, without a JS runtime."""
from html.parser import HTMLParser
import io
import json
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from tests.http_flow import Client
from tests.test_web import AUDIT, propose
from qtrail import lab


class Page(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.forms, self.links = [], []
        self.active = self.select = None
        self.feed(data.decode())
        self.close()
        assert self.active is None and self.select is None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a":
            self.links.append(a["href"])
        if tag == "form":
            assert self.active is None and a.get("method") == "post"
            self.active = {"action":a["action"],"values":{},"buttons":[], "boxes":{}}
            self.forms.append(self.active)
        if not self.active:
            return
        fields = self.active["values"]
        if tag == "input":
            if a.get("type") == "checkbox":
                self.active["boxes"][a["name"]] = a["value"]
            else:
                fields[a["name"]] = a.get("value","")
        elif tag == "select":
            self.select = a["name"]
        elif tag == "option":
            if "selected" in a or self.select not in fields:
                fields[self.select] = a["value"]
        elif tag == "button":
            self.active["buttons"].append({a["name"]:a["value"]} if "name" in a else {})

    def handle_endtag(self, tag):
        if tag == "form":
            self.active = None
        if tag == "select":
            self.select = None

    def submit(self, client, endpoint, idx=0, select_button=None, tick=False, **values):
        form = [f for f in self.forms if f["action"] == endpoint][idx]
        params = form["values"].copy()
        assert set(values).issubset(params)
        params.update(values)
        if tick:
            params.update(form["boxes"])
        if select_button:
            button = next(b for b in form["buttons"] if b.get("decision") == select_button)
        else:
            button = form["buttons"][0]
        params.update(button)
        code, headers, data = client.request("POST", form["action"], params)
        assert code == 303, (code, data)
        code, _, data = client.get(headers["Location"])
        assert code == 200
        return Page(data)


class FormTests(TestCase):
    def setUp(self):
        self.c = Client()
        self.addCleanup(self.c.close)
        self.block = patch("http.client.HTTPSConnection", side_effect=AssertionError("network disabled"))
        self.block.start()
        self.addCleanup(self.block.stop)

    def test_defaults_from_html_review_then_export(self):
        home = Page(self.c.get("/")[2])
        record = home.submit(self.c, "/search")
        record = record.submit(self.c,"/review",select_button="comment",note="这只是模拟测试")
        record = record.submit(self.c,"/review",select_button="keep",note="逐项核对")
        record = record.submit(self.c,"/next")
        record = record.submit(self.c,"/review",select_button="stop")
        self.assertEqual(record.forms, [])
        link = next(x for x in record.links if x.startswith("/export/"))
        with ZipFile(io.BytesIO(self.c.get(link)[2])) as z:
            w = json.loads(z.read("workflow.json"))
            self.assertEqual(w["book"]["stop"], "人工停止")
            self.assertEqual(w["book"]["cap"],3)
            self.assertEqual(w["summary"][1]["route"],"gap")
            self.assertEqual(w["summary"][0]["comments"],["这只是模拟测试"])

    def test_poly_default_input_from_html(self):
        home = Page(self.c.get("/poly")[2])
        home.submit(self.c,"/poly")
        first = next(iter(self.c.app.books.values()))["turns"][0]
        self.assertEqual(first["counterexamples"],[{"x":"2","left":"19","right":"13"}])

    def test_real_model_form_mocked_transport_and_stale_feedback(self):
        self.c.app.enabled = True
        with patch.object(lab.responses, "configured"), patch.object(lab.responses, "post",
                 side_effect=[propose(), AUDIT]) as fake:
            page = Page(self.c.get("/")[2]).submit(self.c,"/search",limit="12",cross="10")
            self.assertFalse([f for f in page.forms if f["action"] == "/next"])
            approved = page.submit(self.c,"/review",select_button="reject",note="重查前缀")
            approved.submit(self.c,"/next",idx=1,tick=True)
            self.assertEqual(fake.call_count,2)
            self.assertEqual(json.loads(json.loads(fake.call_args_list[0].args[0])["input"])["N"],12)

    def test_failed_attempt_no_fake_turn_and_bounded_retries(self):
        self.c.app.enabled = True
        home = Page(self.c.get("/")[2])
        approved = home.submit(self.c,"/search",limit="8",cross="8").submit(
            self.c,"/review",select_button="keep",note="再审")
        form = [f for f in approved.forms if f["boxes"]][0]
        params = {**form["values"], **form["boxes"]}
        b = self.c.app.books[params["id"]]
        with patch.object(lab.responses, "configured"), patch.object(lab.responses, "post",
                   return_value=propose(tool="not_a_tool")) as fake:
            for expected in (400,409,400,400,429):
                if expected != 409:
                    params["revision"] = b["revision"]
                self.assertEqual(self.c.request("POST","/next",params)[0],expected)
            self.assertEqual(fake.call_count,3)
            self.assertEqual(len(b["turns"]),1)
            self.assertEqual(len(b["events"]),3)
