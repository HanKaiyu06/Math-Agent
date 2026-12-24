"""In-memory Responses API fixtures only. Any attempted socket connection fails."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from qtrail import responses as api
from qtrail.__main__ import main
from qtrail.guard import Fault, MAX_ACTION, MAX_REQUEST, MAX_RESPONSE
from qtrail.study import action, start
from qtrail.vault import read_vault

DUMMY = "fixture-" + "5"*24


def sample():
    return action("比较系数", ["x in Q"], "(x+1)^2", "x^2+2*x+1", [], "检查定义域")


def envelope(candidate):
    content = {"type": "output_text", "text": json.dumps(candidate, ensure_ascii=False)}
    return {"status": "completed", "output": [{"type": "reasoning"},
            {"type": "message", "status": "completed", "role": "assistant", "content": [content]}]}


def binary(value):
    return json.dumps(value).encode("utf-8")


class TransportTests(TestCase):
    def setUp(self):
        for isolated in (patch.dict(os.environ, {"OPENAI_API_KEY": DUMMY}, clear=True),
                         patch("socket.create_connection", side_effect=AssertionError("network disabled")),
                         patch("socket.getaddrinfo", side_effect=AssertionError("DNS disabled"))):
            isolated.start()
            self.addCleanup(isolated.stop)
        client = patch.object(api.http.client, "HTTPSConnection")
        self.https = client.start()
        self.addCleanup(client.stop)
        self.connection = self.https.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = binary(envelope(sample()))
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)/"run"

    def run_cli(self, stdin=b"", *extra, problem="q"):
        with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(stdin))), \
             redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            code = main(["ask", problem, "--out", str(self.out), *extra])
        text = err.getvalue() + out.getvalue()
        self.assertNotIn(DUMMY, text)
        if self.out.exists():
            for file in self.out.iterdir():
                self.assertNotIn(DUMMY.encode(), file.read_bytes())
        return code, text

    def test_missing_key_before_network_or_directory(self):
        os.environ.pop("OPENAI_API_KEY")
        code, message = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("未设置 OPENAI_API_KEY", message)
        self.https.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_https_structure_and_pending_eof(self):
        code, _ = self.run_cli(b"", "--model", "test-model")
        self.assertEqual(code, 0)
        self.https.assert_called_once_with("api.openai.com", timeout=30)
        args, kwargs = self.connection.request.call_args
        self.assertEqual(args, ("POST", "/v1/responses"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer "+DUMMY)
        self.assertNotIn(DUMMY.encode(), kwargs["body"])
        data = json.loads(kwargs["body"])
        self.assertFalse(data["store"])
        self.assertEqual(data["model"], "test-model")
        self.assertTrue(data["text"]["format"]["strict"])
        self.assertEqual(data["text"]["format"]["type"], "json_schema")
        self.assertEqual(data["max_output_tokens"], 1200)
        self.response.read.assert_called_once_with(MAX_RESPONSE+1)
        self.connection.close.assert_called_once()
        self.assertEqual(read_vault(self.out)["stop"], "pending_review")

    def test_two_rounds_with_human_feedback_and_config(self):
        os.environ["OPENAI_MODEL"] = "configured-model"
        code, _ = self.run_cli(b"next\nplease-check\nkeep\nreviewed\n", "--rounds", "2")
        self.assertEqual(code, 0)
        self.assertEqual(self.connection.request.call_count, 2)
        second = json.loads(self.connection.request.call_args.kwargs["body"])
        self.assertEqual(second["model"], "configured-model")
        history = json.loads(second["input"])["history"]
        self.assertEqual(history[0]["review"]["note"], "please-check")
        self.assertEqual(history[0]["result"]["evidence"], "coefficient_match")
        self.assertEqual(read_vault(self.out)["stop"], "human_stop")

    def test_no_feedback_no_more_calls(self):
        code, _ = self.run_cli(b"next\n\n")
        self.assertEqual(code, 0)
        self.assertEqual(self.connection.request.call_count, 1)
        self.assertEqual(read_vault(self.out)["stop"], "pending_review")

    def test_refusal_incomplete_and_duplicate_json(self):
        for status in ("failed", "incomplete", "cancelled"):
            with self.assertRaises(Fault):
                api.extract(binary({**envelope(sample()), "status": status}))
        for part in ({"type": "refusal"}, {"type": "output_text", "text": '{"k":1,"k":2}'},
                     {"type": "output_text", "text": " "*MAX_ACTION+"{}"}):
            data = envelope(sample())
            data["output"][-1]["content"] = [part]
            with self.assertRaises(Fault):
                api.extract(binary(data))
        data = envelope(sample())
        data["output"] *= 2
        with self.assertRaises(Fault):
            api.extract(binary(data))

    def test_malicious_model_cannot_forge_or_echo_credentials(self):
        self.response.read.return_value = binary(envelope({**sample(), "idea": DUMMY}))
        code, _ = self.run_cli()
        self.assertEqual(code, 2)
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertEqual(self.connection.request.call_count, 1)

    def test_input_cannot_contain_key_or_exceed_caps(self):
        for problem in (DUMMY, "界"*513, "q\rxx"):
            self.assertEqual(self.run_cli(problem=problem)[0], 2)
        self.assertEqual(self.run_cli(b"", "--rounds", "5")[0], 2)
        self.assertEqual(self.run_cli(b"", "--model", DUMMY)[0], 2)
        trace = start("q", "openai", 4, "test")
        trace["rounds"].append({"huge": "z"*MAX_REQUEST})
        with self.assertRaises(Fault):
            api.propose(trace)
        self.https.assert_not_called()

    def test_http_error_no_redirect_or_body(self):
        self.response.status = 307
        self.response.read.return_value = DUMMY.encode()
        self.assertEqual(self.run_cli()[0], 2)
        self.response.read.assert_not_called()
        self.assertEqual(self.https.call_count, 1)

    def test_network_error_redacted_no_retry(self):
        self.connection.request.side_effect = OSError(DUMMY)
        self.assertEqual(self.run_cli()[0], 2)
        self.assertEqual(self.connection.request.call_count, 1)
        self.connection.close.assert_called_once()

    def test_oversized_response_rejected(self):
        self.response.read.return_value = b" "*(MAX_RESPONSE+1)
        self.assertEqual(self.run_cli()[0], 2)
        self.response.read.assert_called_once_with(MAX_RESPONSE+1)
        self.assertEqual(self.https.call_count, 1)

    def test_failure_on_second_call_preserves_first_checkpoint(self):
        self.response.read.side_effect = [binary(envelope(sample())), b"broken"]
        code, _ = self.run_cli(b"next\nrecheck\n")
        self.assertEqual(code, 2)
        saved = read_vault(self.out)
        self.assertEqual(saved["stop"], "error")
        self.assertEqual(len(saved["rounds"]), 1)
        self.assertEqual(saved["rounds"][0]["review"]["note"], "recheck")

    def test_reject_oversized_or_secret_feedback(self):
        code, _ = self.run_cli(b"next\n"+DUMMY.encode()+b"\n")
        self.assertEqual(code, 2)
        self.assertEqual(read_vault(self.out)["rounds"][0]["review"]["decision"], "pending")
        self.assertEqual(self.connection.request.call_count, 1)
        self.out = self.out.parent/"try2"
        code, _ = self.run_cli(b"next\n"+b"m"*1025+b"\n")
        self.assertEqual(code, 2)
        self.assertEqual(self.connection.request.call_count, 2)

    def test_all_offline_commands_skip_transport_even_with_a_key(self):
        cases = [["demo"], ["erdos850", "--limit", "50", "--cross", "25"],
                 ["check", "--lhs=1/3", "--rhs=2/6"]]
        with redirect_stdout(io.StringIO()):
            for i, args in enumerate(cases):
                path = str(self.out.parent / str(i))
                self.assertEqual(main(args + ["--out", path]), 0)
                self.assertEqual(main(["replay", path]), 0)
                self.assertEqual(main(["review", path, "--round", "1", "--decision", "keep",
                                       "--note", "sample", "--reviewer", "tester", "--out", path+"-review"]), 0)
        self.https.assert_not_called()
