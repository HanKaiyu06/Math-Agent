"""Optional pinned local embedding weights for Apple Silicon after setup_local.py."""
import hashlib
import os
from pathlib import Path
import tempfile
from setup_local import fetch
from qtrail.embedding import SHA, WEIGHTS, SERVER

URL = ("https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/"
       "370f27d7550e0def9b39c1f16d3fbaa13aa67728/Qwen3-Embedding-0.6B-Q8_0.gguf")
SIZE = 639150592


def main():
    if not SERVER.is_file() or not os.access(SERVER,os.X_OK):
        raise SystemExit("请先运行 setup_local.py 安装本地运行时。")
    if WEIGHTS.exists():
        h=hashlib.sha256()
        with WEIGHTS.open("rb") as f:
            for chunk in iter(lambda:f.read(2**20),b""):
                h.update(chunk)
        if WEIGHTS.stat().st_size!=SIZE or h.hexdigest()!=SHA:
            raise SystemExit("已有文件校验失败，未覆盖。")
        print("嵌入模型校验通过。")
        return
    with tempfile.TemporaryDirectory(dir=WEIGHTS.parent) as directory:
        path=Path(directory)/"embedding.gguf"
        fetch(URL,path,SIZE,SHA)
        os.link(path,WEIGHTS)
    print("嵌入模型安装完成。")


if __name__=="__main__":
    main()
