"""Real HTTP bytes, including the same parser, handler, forms and ZIP as the browser."""
import http.client
import io
import json
import os
import re
import socket
import threading
from urllib.parse import urlencode
from zipfile import ZipFile

from qtrail import web


class Client:
    def __init__(self, enabled=False, tcp=False):
        self.server = web.Server(0 if tcp else 8765, enabled=enabled, bind=tcp)
        self.host = "127.0.0.1:"+str(self.server.server_address[1])
        self.origin = "http://"+self.host
        self.app = self.server.app
        self.tcp = tcp
        if tcp:
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
        self.csrf = self.app.token

    def close(self):
        if self.tcp:
            self.server.shutdown()
            self.thread.join(2)
        self.server.server_close()

    def request(self, method, path, data=None, headers=None):
        conn = http.client.HTTPConnection(self.host, timeout=5)
        if not self.tcp:
            left, right = socket.socketpair()
            left.settimeout(5)
            right.settimeout(5)
            conn.sock = left
            thread = threading.Thread(target=self.server.process_request,
                                      args=(right, ("127.0.0.1", 12345)), daemon=True)
            thread.start()
        try:
            params = {"Host": self.host, "Sec-Fetch-Site": "same-origin"}
            if method == "POST":
                params.update({"Origin": self.origin, "Content-Type": "application/x-www-form-urlencoded"})
            params.update(headers or {})
            body = urlencode(data).encode() if type(data) is dict else data
            try:
                conn.request(method, path, body=body, headers=params)
            except BrokenPipeError:
                # The server may reject the length or origin before the body is sent.
                # A complete HTTP error response is still required below.
                pass
            reply = conn.getresponse()
            return reply.status, dict(reply.getheaders()), reply.read()
        finally:
            conn.close()
            if not self.tcp:
                thread.join(5)
                assert not thread.is_alive()

    def get(self, path):
        return self.request("GET", path)

    def post(self, endpoint, **kwargs):
        return self.request("POST", endpoint, {"csrf": self.csrf, **kwargs})


def exercise(client):
    transport = "TCP on "+client.host if client.tcp else "socketpair, HTTP/1.1 request, actual Handler, no TCP listener"
    print("Transport:", transport)
    code, headers, raw = client.get("/")
    assert code == 200 and b'action="/search"' in raw
    client.csrf = re.search(r'name="csrf" value="([a-f0-9]{64})"', raw.decode())[1]
    print("GET /", code, headers["Content-Type"], "CSRF field present")
    code, headers, body = client.post("/search", limit=10000, cross=1500, route="prefix", cap=3)
    assert code == 303, body
    link = headers["Location"]
    key = link[3:]
    print("POST /search N=10000 K=1500 first=prefix cap=3", code)
    def current():
        code, _, result = client.get(link)
        assert code == 200
        rev = re.search(r'name="revision" value="(\d+)"', result.decode())
        return result.decode(), int(rev[1]) if rev else None

    def change(path, **data):
        _, rev = current()
        code, _, body = client.post(path, id=key, revision=rev, **data)
        print("POST", path, data, "->", code)
        assert code == 303, body
    page, _ = current()
    assert "49,995,000" in page and "独立复核一致" in page and "待人工审查" in page
    print("GET record 200: 49,995,000 covered, cross-check agrees, pending")
    change("/lean")
    assert "未找到本地 Lean" in current()[0]
    print("Lean unavailable:", json.dumps(client.app.get(key)["turns"][0]["lean"], ensure_ascii=False))
    change("/review", decision="comment", note="测试评论，检查第三项")
    change("/review", decision="keep", note="自动测试模拟人工保留，未作真实人工验收")
    change("/next", mode="auto")
    assert "差值整除" in current()[0] and "测试评论" in current()[0]
    change("/review", decision="reject", note="自动测试模拟拒绝，缺少一般论证")
    change("/next", mode="auto")
    assert "检验合并" in current()[0]
    change("/review", decision="stop", note="测试停止，非真实人工验收")
    text, rev = current()
    assert "已停止" in text and rev is None
    status, headers, raw = client.get("/export/"+key)
    assert status == 200 and headers["Content-Type"] == "application/zip"
    with ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        result = json.loads(z.read("workflow.json"))
        assert len(result["summary"]) == 3 and result["book"]["stop"] == "人工停止"
        assert result["book"]["turns"][2]["feedback_in"] == result["summary"][:2]
        print("GET /export/<id>",status,headers["Content-Type"],"CRC OK, entries",len(z.namelist()))
        print("Summary from ZIP:",json.dumps(result["summary"],ensure_ascii=False,indent=2))
    status, _, _ = client.post("/next",id=key,revision=client.app.get(key)["revision"],mode="auto")
    print("POST /next after stop",status)
    assert status == 409
    for method, path, data, extra, want in [
        ("POST","/search",dict(limit=10001,cross=1,route="gap",cap=2),{},400),
        ("POST","/search",dict(limit=5,cross=10,route="gap",cap=2),{},400),
        ("POST","/lean",dict(id=key,revision=0,source="bad"),{},409),
        ("POST","/poly",dict(left="1/0",right="0",points=""),{},400),
        ("POST","/search",dict(),{"Origin":"https://foreign.invalid"},403),
        ("GET","/records",None,{"Host":"localhost.invalid"},403),
        ("GET","/../README.md",None,{},404)]:
        if method == "POST":
            data["csrf"] = client.csrf
        code, _, _ = client.request(method,path,data,extra)
        print(method, path, "error case",code)
        assert code == want
    status, headers, _ = client.post("/poly",left="-x",right="0-x",points="-1/2 0 1/2")
    assert status == 303 and "仅所列样本吻合" in client.get(headers["Location"])[2].decode()
    print("POST /poly points=-1/2 0 1/2",status,"finite match")
    print("HTTP_FLOW_OK")
    return raw


if __name__ == "__main__":
    # Deliberately force the missing-Lean path; actual discovery is tested separately.
    os.environ["PATH"] = ""
    try:
        client = Client(tcp=True)
    except OSError as exc:
        print("Loopback TCP bind unavailable:", repr(exc))
        client = Client()
    try:
        exercise(client)
    finally:
        client.close()
