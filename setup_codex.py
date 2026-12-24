"""Optional verified official CLI, installed only in this Apple Silicon project."""
import hashlib
import os
from pathlib import Path
import platform
import shutil
import tarfile
import tempfile
from setup_local import fetch
from qtrail.reasoner import BINARY,BINARY_SHA,_binary

URL="https://github.com/openai/codex/releases/download/rust-v0.180.0/codex-aarch64-apple-darwin.tar.gz"
ARCHIVE_SHA="831d567bcae971710c6f8ea876dc25c386d25b1f4c9149fad421e506ab5ade8a"


def main():
    if BINARY.exists():
        _binary()
        print("项目内 Codex 客户端校验通过。")
        return
    if platform.system()!="Darwin" or platform.machine()!="arm64":
        raise SystemExit("其他平台请使用官方 Codex CLI 并将其放入 PATH。")
    BINARY.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BINARY.parent) as tmp:
        archive=Path(tmp)/"codex.tar.gz"
        fetch(URL,archive,121714133,ARCHIVE_SHA)
        with tarfile.open(archive) as tar:
            members=[m for m in tar if m.isfile() and Path(m.name).name in ("codex","codex-aarch64-apple-darwin")]
            if len(members)!=1 or members[0].size!=302923248:
                raise SystemExit("客户端压缩包内容不符合预期。")
            binary=Path(tmp)/"codex"
            with tar.extractfile(members[0]) as src, binary.open("xb") as dest:
                shutil.copyfileobj(src,dest)
        h=hashlib.sha256()
        with binary.open("rb") as f:
            for chunk in iter(lambda:f.read(2**20),b""):h.update(chunk)
        if h.hexdigest()!=BINARY_SHA:raise SystemExit("客户端校验失败。")
        binary.chmod(0o755)
        os.link(binary,BINARY)
    print("已安装。可在本机终端执行 .inference/codex-cli/codex login 并通过官方页面登录。")


if __name__=="__main__":main()
