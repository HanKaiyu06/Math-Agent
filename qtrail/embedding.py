"""Offline semantic encoder. Authenticated loopback only."""
import atexit
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import socket
import secrets
import subprocess
import tempfile
import threading
import time

from .guard import Fault, require, unsecret

ROOT = Path(__file__).resolve().parent.parent/".inference"
WEIGHTS = ROOT/"embedding.gguf"
SERVER = ROOT/"llama"/"llama-server"
SHA = "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"
ID = "Qwen3-Embedding-0.6B-Q8_0:last:1024:"+SHA
DIM = 1024


def normalized(v):
    require(len(v)==DIM and all(type(x) in (int,float) and math.isfinite(x) for x in v),
            "嵌入维数或数值异常")
    n=math.sqrt(sum(x*x for x in v))
    require(math.isfinite(n) and n>0, "无法归一化向量")
    return [x/n for x in v]


class Encoder:
    model=ID
    def __init__(self):
        self.proc=self.tmp=None
        self.lock=threading.RLock()
        self.checked=None
        atexit.register(self.close)

    def close(self):
        with self.lock:
            if self.proc is not None:
                if self.proc.poll() is None:
                    self.proc.terminate()
                    try: self.proc.wait(3)
                    except subprocess.TimeoutExpired:
                        self.proc.kill()
                        self.proc.wait()
                self.proc=None
            if self.tmp:
                self.tmp.cleanup()
                self.tmp=None

    def _request(self,path,data=None):
        c=http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        try:
            c.request("GET" if data is None else "POST",path,
                      None if data is None else json.dumps(data,ensure_ascii=False).encode(),
                      {"Content-Type":"application/json","Authorization":"Bearer "+self.key})
            r=c.getresponse()
            raw=r.read(2_000_000)
            if r.status!=200: return None
            return json.loads(raw)
        finally:
            c.close()

    def start(self):
        if self.proc is not None and self.proc.poll() is None: return
        self.close()
        require(SERVER.is_file() and WEIGHTS.is_file(),"嵌入模型未安装，笔记将等待索引。")
        st=WEIGHTS.stat()
        key=(st.st_size,st.st_mtime_ns,st.st_ino)
        if key!=self.checked:
            sha=hashlib.sha256()
            with WEIGHTS.open("rb") as f:
                for block in iter(lambda:f.read(2**20),b""): sha.update(block)
            require(sha.hexdigest()==SHA,"嵌入权重校验失败")
            self.checked=key
        self.tmp=tempfile.TemporaryDirectory(prefix="ma-emb-",dir="/tmp")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            self.port=sock.getsockname()[1]
        self.key=secrets.token_hex(32)
        keyfile=Path(self.tmp.name)/"key"
        keyfile.write_text(self.key)
        keyfile.chmod(0o600)
        cmd=[str(SERVER),"-m",str(WEIGHTS),"--host","127.0.0.1","--port",str(self.port),"--api-key-file",str(keyfile),"--offline","--device","none",
             "--fit","off","-ngl","0","-t","4","--no-ui","--no-slots","--no-warmup",
             "--embedding","--pooling","last","-c","4096","-b","2048","-ub","2048","-np","1"]
        self.proc=subprocess.Popen(cmd,cwd=self.tmp.name,stdin=subprocess.DEVNULL,
                 stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False,
                 env={"HOME":self.tmp.name,"LANG":"C","PATH":os.defpath})
        until=time.monotonic()+15
        while self.proc.poll() is None and time.monotonic()<until:
            try:
                if self._request("/health") and self.proc.poll() is None: return
            except (OSError,http.client.HTTPException): pass
            time.sleep(0.08)
        self.close()
        raise Fault("本地嵌入服务未就绪。笔记保留，稍后可补算。")

    def __call__(self,texts):
        if not texts:return []
        require(len(texts)<=32)
        for t in texts:
            require(type(t) is str and 0<len(t.encode())<=1536,"嵌入文本超限")
            unsecret(t)
        with self.lock:
            try:
                self.start()
                out=[]
                for k in range(0,len(texts),4):
                    rows=texts[k:k+4]
                    data=self._request("/v1/embeddings",{"input":rows,"encoding_format":"float"})
                    require(data and len(data.get("data",[]))==len(rows),"本地编码失败，笔记仍然保留。")
                    ordered=sorted(data["data"],key=lambda row:row["index"])
                    require([r["index"] for r in ordered]==list(range(len(rows))))
                    out.extend(normalized(r["embedding"]) for r in ordered)
                return out
            except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError) as e:
                self.close()
                if isinstance(e,Fault):raise
                raise Fault("本地编码失败，索引可重试。") from None
