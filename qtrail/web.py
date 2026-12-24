"""Loopback-only, server-rendered notebook. Start with python3 -B -S -m qtrail.web."""
import argparse
from collections import OrderedDict, deque
from concurrent.futures import Future, TimeoutError as FutureTimeout
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import secrets
import socket
import sys
import threading
import time
from urllib.parse import parse_qsl

from . import autolean, certificates, lab, leancheck, reasoner, responses, views
from .guard import Fault, fields, pack, require, unsecret

HOST = "127.0.0.1"
MAX_BODY = 8192
MAX_BOOKS = 10
STYLE = Path(__file__).with_name("style.css").read_bytes()


class HttpFault(Exception):
    def __init__(self, code):
        self.code = code


def insist(test, code):
    if not test:
        raise HttpFault(code)


def decimal(value, low, high):
    require(re.fullmatch("[1-9][0-9]{0,4}|0", value) is not None and low <= int(value) <= high,
            f"请输入 {low} 至 {high} 的十进制整数")
    return int(value)


def form_data(body):
    try:
        raw = body.decode("ascii")
        require(not re.search("%(?![a-fA-F0-9]{2})", raw), "表单编码无效")
        entries = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, errors="strict",
                            max_num_fields=11)
    except (ValueError, UnicodeError):
        raise Fault("表单编码无效") from None
    params = dict(entries)
    require(len(params) == len(entries), "拒绝重复字段")
    return params


class Lab:
    def __init__(self, enabled=False):
        self.token = secrets.token_hex(32)
        self.enabled = enabled
        self.codex_enabled = False
        self.books = OrderedDict()
        self.requests = deque()
        self.posts = deque()
        self.model_attempts = 0
        self.lock = threading.Lock()
        self.notebook = None
        self.research = None
        self.probes = {}
        self.login_note = ""

    def campaigns(self):
        from .campaign import Campaigns
        if self.research is None:
            self.research=Campaigns(self.store())
        return self.research

    def store(self):
        from .memory import Store
        if self.notebook is None:
            self.notebook = Store()
        return self.notebook

    def align(self, params):
        from . import alignment, alignment_view
        token = params.pop("csrf", "")
        insist(token.isascii() and secrets.compare_digest(token, self.token), 403)
        fields(params, (*alignment.LIMITS, "frame", "confirm", "kind", "outcome", "ref"))
        ref=params.pop("ref")
        require(not ref or re.fullmatch("[1-9][0-9]{0,8}",ref),"笔记编号无效。")
        kind,outcome=params.pop("kind"),params.pop("outcome")
        require(kind in ("","progress","failure","open"))
        require(kind or not (outcome or ref),"请先选择保存类型。")
        if kind in ("progress","failure") or outcome:
            alignment.bounded(outcome,900)
        store=self.store()
        def preview():
            result=alignment.analyze(store,**params)
            return {"alignment":result,"matches":alignment.recall(store,result["inputs"])}
        found=self.job(preview,85)
        if kind:
            nid=alignment.archive(store,found["alignment"],kind,outcome,int(ref or 0))
            return nid,None
        return None,alignment_view.page(self.token,store,found)

    def rate(self, post=False):
        now = time.monotonic()
        queue, cap = (self.posts, 16) if post else (self.requests, 100)
        while queue and queue[0] <= now-60:
            queue.popleft()
        insist(len(queue) < cap, 429)
        queue.append(now)

    def job(self, task, seconds):
        # A timed-out worker has no reference to the writable session. Never queue more.
        insist(self.lock.acquire(False), 503)
        f = Future()

        def run_one():
            try:
                outcome = task()
            except Exception as exc:
                self.lock.release()
                f.set_exception(exc)
            else:
                self.lock.release()
                f.set_result(outcome)
        threading.Thread(target=run_one, daemon=True).start()
        try:
            return f.result(timeout=seconds)
        except FutureTimeout:
            raise HttpFault(504) from None

    def get(self, key):
        insist(bool(re.fullmatch("[0-9a-f]{24}", key)) and key in self.books, 404)
        return self.books[key]

    def commit(self, book):
        key = secrets.token_hex(12)
        self.books[key] = book
        if len(self.books) > MAX_BOOKS:
            self.books.popitem(last=False)
        return key

    def change(self, path, params):
        token = params.pop("csrf", "")
        insist(token.isascii() and secrets.compare_digest(token, self.token), 403)
        if path == "/search":
            fields(params, ("limit", "cross", "route", "cap"))
            n = decimal(params["limit"], 2, 10000)
            k = decimal(params["cross"], 2, min(n, 1500))
            cap = decimal(params["cap"], 1, 4)
            doc = self.job(lambda: lab.search(n, k, params["route"]), 3)
            return self.commit(lab.begin(doc, cap))
        if path == "/poly":
            fields(params, ("left", "right", "points"))
            require(len(params["points"]) <= 280 and params["points"].isascii(), "样本输入无效")
            points = params["points"].split()
            doc = self.job(lambda: lab.poly(params["left"], params["right"], points), 3)
            return self.commit(lab.begin(doc))
        key = params.pop("id", "")
        book = self.get(key)
        insist(params.pop("revision", "") == str(book["revision"]), 409)
        insist(not book["stop"], 409)
        current = book["turns"][-1]
        if path == "/review":
            fields(params, ("decision", "note"))
            lab.human(book, params["decision"], params["note"].strip(), self.enabled)
        elif path == "/guide":
            fields(params, ("index",))
            insist("autolean" not in current, 409)
            index = decimal(params["index"],0,127)
            current["autolean"] = autolean.guide(current,index)
        elif path == "/action":
            fields(params, ("action",))
            a = current.get("autolean",{})
            insist(a.get("status")=="waiting" and a.get("backend")=="chat",409)
            snapshot=deepcopy(current)
            current["autolean"]=self.job(lambda: autolean.guide(snapshot,a["index"],params["action"]),15)
        elif path == "/codex":
            fields(params, ("index","consent"))
            insist(self.codex_enabled and params["consent"]=="send",403)
            insist("autolean" not in current,409)
            index=decimal(params["index"],0,127)
            snapshot=deepcopy(current)
            current["autolean"]=self.job(lambda: autolean.run(snapshot,index,backend="codex"),
                                          reasoner.SOURCES["codex"].total+4)
        elif path == "/autolean":
            fields(params, ("index",))
            insist("autolean" not in current, 409)
            index = decimal(params["index"], 0, 127)
            snapshot = deepcopy(current)
            current["autolean"] = self.job(lambda: autolean.run(snapshot, index), autolean.SECONDS+4)
        elif path == "/certificate":
            fields(params, ())
            insist(current["certificate"]["status"] == "not_run", 409)
            current["certificate"] = self.job(lambda: certificates.run(current), 15)
        elif path == "/lean":
            fields(params, ())
            insist(current["lean"]["status"] == "not_run", 409)
            current["lean"] = self.job(leancheck.run, 9)
        elif path == "/next":
            mode = params.get("mode")
            remote = mode == "model"
            fields(params, ("mode", "consent") if remote else ("mode",))
            require(current["human"]["decision"] in ("keep", "reject"), "请先完成人工审查")
            require(len(book["turns"]) < book["cap"], "已到轮数上限")
            if remote:
                insist(self.enabled and params["consent"] == "send", 403)
                insist(self.model_attempts < 6 and book["attempts"] < 3, 429)
                responses.configured()
                self.model_attempts += 1
                book["attempts"] += 1
                book["revision"] += 1  # consume this confirmation even if transport fails
            copy = deepcopy(book)
            try:
                new = self.job(lambda: lab.next_turn(copy, mode), 65 if remote else 3)
            except (Fault, HttpFault):
                if remote:
                    book["events"].append({"after_round": len(book["turns"]),
                                           "attempt": book["attempts"],
                                           "status": "提案请求失败、超时或未通过校验。未加入新路线。"})
                raise
            book["turns"].append(new)
        else:
            raise HttpFault(404)
        if (book["stop"] or current is not book["turns"][-1]) and current.get("autolean",{}).get("status")=="waiting":
            current["autolean"].pop("request",None)
            current["autolean"]["status"]="closed"
        book["revision"] += 1
        return key


class HeaderBudget:
    def __init__(self, stream):
        self.stream = stream
        self.left = 16384

    def readline(self, size):
        raw = self.stream.readline(min(self.left+1, size))
        self.left -= len(raw)
        insist(self.left >= 0, 431)
        return raw

    def __getattr__(self, key):
        return getattr(self.stream, key)


class Handler(BaseHTTPRequestHandler):
    server_version = "MathAgent"
    sys_version = ""
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, b"Request rejected", "text/plain")

    def handle(self):
        self.requestline = ""
        self.request_version = "HTTP/1.0"
        self.command = ""
        self.close_connection = True
        self.connection.settimeout(3)
        self.rfile = HeaderBudget(self.rfile)

        def end_slow_input():
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        self.watch = threading.Timer(5, end_slow_input)
        self.watch.daemon = True
        self.watch.start()
        try:
            self.handle_one_request()
        except HttpFault as ex:
            self.problem(ex.code)
        except Fault as ex:
            self.problem(400, str(ex))
        except (TimeoutError, ConnectionError, BrokenPipeError):
            pass
        except Exception:
            self.problem(500)
        finally:
            self.watch.cancel()

    def parse_request(self):
        self.requestline = ""
        self.request_version = "HTTP/1.0"
        self.command = ""
        self.server.app.rate()
        return super().parse_request()

    def problem(self, code, detail=""):
        messages = {403: "请求来源或授权无效。", 404: "页面或记录不存在，可能已过期。",
                    409: "记录已更新或已停止，请重新打开记录。", 413: "请求过大。",
                    415: "仅接受网页表单。", 429: "已达到请求上限。", 503: "仍有工作在执行。",
                    504: "本次操作超时，未提交结果。"}
        try:
            self.reply(code, views.error(detail or messages.get(code, "操作未完成，请检查输入。")).encode())
        except OSError:
            pass

    def reply(self, code, data, mime="text/html; charset=utf-8", headers=()):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def validate(self, post):
        app = self.server.app
        host = f"{HOST}:{self.server.server_address[1]}"
        insist(self.client_address[0] == HOST and self.headers.get_all("Host") == [host], 403)
        insist(not self.headers.get_all("Transfer-Encoding") and not self.headers.get_all("Expect"), 400)
        insist(self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none"), 403)
        insist(self.path.isascii() and len(self.path) <= 128 and self.raw_requestline.split()[1] == self.path.encode("ascii"), 400)
        origins = self.headers.get_all("Origin", [])
        insist(origins == ["http://"+host] or (not post and not origins), 403)
        if post:
            app.rate(True)
            insist(self.path in ("/research", "/align", "/search", "/poly", "/review", "/lean", "/certificate", "/autolean", "/guide", "/action", "/codex", "/next"), 404)
            insist(self.headers.get_all("Content-Type") == ["application/x-www-form-urlencoded"], 415)
            lengths = self.headers.get_all("Content-Length", [])
            insist(len(lengths) == 1 and re.fullmatch("[0-9]{1,6}", lengths[0]), 400)
            length = int(lengths[0])
            insist(0 < length <= (16384 if self.path=="/research" else MAX_BODY), 413)
            body = self.rfile.read(length)
            insist(len(body) == length, 400)
        else:
            insist(not self.headers.get_all("Content-Length"), 400)
            body = b""
        self.watch.cancel()
        return app, body

    def do_POST(self):
        app, raw = self.validate(True)
        if self.path=="/research":
            from . import research_ui
            dest=research_ui.post(app,form_data(raw))
            return self.reply(303,b"",headers=[("Location",dest)])
        if self.path=="/align":
            nid,body=app.align(form_data(raw))
            if nid:
                return self.reply(303,b"",headers=[("Location","/align/"+str(nid))])
            unsecret(body)
            return self.reply(200,body.encode())
        key = app.change(self.path, form_data(raw))
        self.reply(303, b"", headers=[("Location", "/r/"+key)])

    def do_GET(self):
        app, _ = self.validate(False)
        if self.path == "/style.css":
            return self.reply(200, STYLE, "text/css; charset=utf-8")
        if self.path == "/favicon.ico":
            return self.reply(204, b"")
        if self.path in ("/", "/poly"):
            body = views.home(app, self.path == "/poly")
        elif self.path=="/research":
            from . import research_ui
            body=research_ui.home(app)
        elif re.fullmatch(r"/research/[0-9a-f]{24}",self.path):
            from . import research_ui
            body=research_ui.detail(app,self.path[10:])
        elif re.fullmatch(r"/research/[0-9a-f]{24}/step",self.path):
            from . import gateway
            state=app.campaigns().get(self.path[10:-5])
            insist(state["backend"]=="manual",409)
            wire={k:state[k] for k in ("status","revision","seq","message","last")}
            if state["status"]=="waiting" and state["request"]:
                wire.update(csrf=app.token,request=state["request"]["payload"],instructions=gateway.PROMPT)
            return self.reply(200,pack(wire,32768),"application/json; charset=utf-8")
        elif re.fullmatch(r"/research/[0-9a-f]{24}/export",self.path):
            from . import research_ui
            value=research_ui.export(app.campaigns().store,self.path[10:-7])
            return self.reply(200,value,"application/zip",[("Content-Disposition",'attachment; filename="Math-Agent-Research.zip"')])
        elif re.fullmatch(r"/align/from/[0-9a-f]{24}",self.path):
            from . import alignment_view
            draft=alignment_view.from_turn(app.get(self.path[12:])["turns"][-1])
            body=alignment_view.page(app.token,app.store(),draft=draft)
        elif self.path=="/align":
            from . import alignment_view
            body=alignment_view.page(app.token,app.store())
        elif re.fullmatch(r"/align/[1-9][0-9]{0,8}",self.path):
            from . import alignment_view
            body=alignment_view.note(app.store(),int(self.path[7:]))
        elif self.path == "/records":
            body = views.records(app)
        elif self.path.startswith("/r/"):
            key = self.path[3:]
            body = views.show(app, key, app.get(key))
        elif self.path.startswith("/assist/"):
            book=app.get(self.path[8:])
            a=book["turns"][-1].get("autolean",{})
            insist(a.get("backend")=="chat",409)
            state={"status":a["status"],"revision":book["revision"],"target":a["target"],
                   "scope":a["scope"],"attempts":len(a["attempts"]),"proof":a["proof"],
                   "dependencies":a["dependencies"]}
            if a["status"]=="waiting" and not book["stop"]:
                state.update(csrf=app.token,request=a["request"])
            if a["attempts"]:
                state["latest_feedback"]=a["attempts"][-1]["diagnostic"]
            return self.reply(200,pack(state,32768),"application/json; charset=utf-8")
        elif self.path.startswith("/export/"):
            book = deepcopy(app.get(self.path[8:]))
            binary = app.job(lambda: lab.export(book), 3)
            return self.reply(200, binary, "application/zip",
                              [("Content-Disposition", 'attachment; filename="Math-Agent-Study.zip"')])
        else:
            raise HttpFault(404)
        unsecret(body)
        self.reply(200, body.encode())


class Server(HTTPServer):
    request_queue_size = 5
    allow_reuse_address = False

    def __init__(self, port, enabled=False, bind=True):
        require(type(port) is int and (port == 0 or 1024 <= port <= 65535), "端口范围为 1024 至 65535")
        self.app = Lab(enabled)
        super().__init__((HOST, port), Handler, bind_and_activate=bind)

    def server_close(self):
        try:
            super().server_close()
        finally:
            if self.app.research is not None and self.app.research.active:
                self.app.research.signal="paused"
                if self.app.research.worker:self.app.research.worker.join(2)
            if self.app.notebook is not None:
                self.app.notebook.close()

    def handle_error(self, request, client_address):
        pass


def main():
    parser = argparse.ArgumentParser(description="Math Agent · 本地研究工作台", allow_abbrev=False)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--enable-model", action="store_true", help="允许用户主动确认后发送模型请求")
    parser.add_argument("--enable-codex",action="store_true",help="启用订阅入口，须显式授权任务预算")
    parser.add_argument("--open",action="store_true",help="在浏览器打开本机工作台")
    args = parser.parse_args()
    try:
        with Server(args.port, args.enable_model) as server:
            server.app.codex_enabled = args.enable_codex
            print(f"Math Agent  http://127.0.0.1:{server.server_address[1]}/research   Ctrl+C 停止", flush=True)
            if args.open:
                import webbrowser
                webbrowser.open(f"http://127.0.0.1:{server.server_address[1]}/research")
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, Fault) as exc:
        print("无法启动本地服务。请检查端口和当前环境的监听权限。", type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
