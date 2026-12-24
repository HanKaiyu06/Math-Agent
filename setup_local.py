"""Optional, explicit Apple Silicon setup for Qwen and llama.cpp. Never called by the server."""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import tempfile

from qtrail import local_model

MODEL = ("https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/"
         "f86cb2c1fa58255f8052cc32aeede1b7482d4361/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf")
ENGINE = ("https://github.com/ggml-org/llama.cpp/releases/download/"
          "b13681/llama-b13681-bin-macos-arm64.tar.gz")
ENGINE_SHA = "7394369cf68fb72757fe7308c6a0546b1f764e6f152010f68e0888e8ee02f1fd"


def fetch(url, dest, size, expected):
    subprocess.run(["/usr/bin/curl","-q","--fail","--location","--proto","=https",
                    "--max-time","900","--max-filesize",str(size),"--output",str(dest),url],check=True)
    h = hashlib.sha256()
    with dest.open("rb") as f:
        for block in iter(lambda:f.read(2**20),b""):
            h.update(block)
    if dest.stat().st_size != size or h.hexdigest() != expected:
        raise SystemExit("文件校验失败，已取消安装。")


def main():
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("此安装脚本只支持 Apple Silicon。")
    target = local_model.ROOT
    if target.exists():
        if local_model.available():
            local_model.check_install()
            print("已找到本地模型，权重校验通过。")
            return
        raise SystemExit("已有不完整的 .inference 目录。请先检查目录，安装器不会覆盖。")
    print("正在获取固定版本的本地模型与运行时，约 1.14 GB。仅写入当前项目。",flush=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        root = Path(directory)
        bundle = root/"inference"
        (bundle/"llama").mkdir(parents=True)
        fetch(ENGINE,root/"engine.tar.gz",17906490,ENGINE_SHA)
        subprocess.run(["/usr/bin/tar","-xzf",str(root/"engine.tar.gz"),
                        "--strip-components","1","-C",str(bundle/"llama")],check=True)
        fetch(MODEL,bundle/"qwen.gguf",1117320768,local_model.SHA)
        if not os.access(bundle/"llama"/"llama-completion",os.X_OK) or target.exists():
            raise SystemExit("运行时异常或路径已存在，已停止。")
        bundle.rename(target)
    print("安装完成。Lean 4 需单独配置。")


if __name__ == "__main__":
    main()
