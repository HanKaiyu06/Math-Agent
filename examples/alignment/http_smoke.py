"""Real HTTP and both local models. Uses temporary notes, never a user's library."""
import http.client
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
from urllib.parse import urlencode
from contextlib import contextmanager

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from qtrail.memory import Store
from qtrail.web import Server


@contextmanager
def opened(folder):
    with Server(0) as server:
        server.app.notebook=Store(folder)
        host="127.0.0.1:"+str(server.server_port)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        def request(path="/align",data=None):
            c=http.client.HTTPConnection(host,timeout=100)
            try:
                if data is None:
                    c.request("GET",path)
                else:
                    c.request("POST",path,urlencode(data),{"Origin":"http://"+host,
                        "Content-Type":"application/x-www-form-urlencoded"})
                r=c.getresponse()
                body=r.read().decode()
                assert r.status in (200,303),(r.status,body[-750:])
                return body if r.status==200 else r.getheader("Location")
            finally:
                c.close()
        def submit(**fields):
            page=request()
            token=re.search('name="csrf" value="([a-f0-9]{64})"',page)[1]
            data=dict(csrf=token,state="",goal="",attempt="",diagnostic="",
                      frame="auto",confirm="",kind="",outcome="",ref="")
            data.update(fields)
            return request(data=data)
        try:
            yield request,submit,server.app.notebook
        finally:
            server.shutdown()
            thread.join(2)


def main():
    with tempfile.TemporaryDirectory() as folder:
        with opened(folder) as (get,submit,store):
            example="两串字符仅保存每种字符出现的次数，能恢复原来的顺序吗？"
            first=submit(problem=example,kind="failure",attempt="对比计数",outcome="交换两个不同字符不改变次数。")
            assert first=="/align/1" and example in get(first)
            first_a=json.loads(store.get(1)["evidence"])["alignment"]
            print("Automatic example",first_a["frame"],first_a["review"],flush=True)
            second=submit(problem=example,kind="progress",ref="1",
                          diagnostic="仅保留出现次数会丢失位置信息。",outcome="给字符增加下标，可以区分交换前后。")
            assert second=="/align/2" and "N000001" in get(second)
            second_a=json.loads(store.get(2)["evidence"])["alignment"]
            print("Prior failure label",second_a["failure_tag"],flush=True)
            assert second_a["inputs"]["failure"]=="仅保留出现次数会丢失位置信息。"
            assert "增加下标" not in str(second_a["inputs"])
            print("Before restart",store.stats(),flush=True)
        with opened(folder) as (get,submit,store):
            page=submit(problem="矩阵各行统计值相同，可否恢复每个条目？")
            assert all(s in page for s in ("N000001","N000002","实际向量输入","参考过",
                "给字符增加下标","下一轮研究提示词"))
            assert store.stats()["total"]==2 and store.stats()["pending"]==0
            assert len(list(Path(folder,"notes").glob("*.md")))==2
            print("After restart",store.stats(),flush=True)
            print("REAL_ALIGNMENT_HTTP_OK")


if __name__=="__main__":
    main()
