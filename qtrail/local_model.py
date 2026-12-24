"""Pinned local Qwen inference. Only closed-vocabulary actions can reach the checker."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from functools import lru_cache

from .guard import require, unsecret

ROOT = Path(__file__).resolve().parent.parent / ".inference"
WEIGHTS = ROOT / "qwen.gguf"
ENGINE = ROOT / "llama" / "llama-completion"
SHA = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"
MODEL = "Qwen2.5-Coder-1.5B-Instruct · Q4_K_M"
BUILD = "llama.cpp b13681 · CPU"
SYSTEM = ("You are a Lean 4 proof assistant. Return only the next action to prove the fixed goal. "
          "Use the Lean diagnostics, if any. No explanations or Markdown.")


def available():
    return WEIGHTS.is_file() and ENGINE.is_file() and os.access(ENGINE, os.X_OK)


@lru_cache(maxsize=1)
def _verify(inode, size, mtime_ns):
    h = hashlib.sha256()
    with WEIGHTS.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)
    return h.hexdigest() == SHA


def check_install():
    require(available(), "本地模型未安装。请先按 README 配置模型。")
    st = WEIGHTS.stat()
    require(_verify(st.st_ino, st.st_size, st.st_mtime_ns), "本地模型文件校验失败。")


def render(question):
    return ("<|im_start|>system\n"+SYSTEM+"<|im_end|>\n<|im_start|>user\n"+
            question+"<|im_end|>\n<|im_start|>assistant\n")


def choose(question, actions, timeout):
    check_install()
    require(1 <= len(actions) <= 128 and all(a.isascii() and a.isprintable() and
            0 < len(a) < 100 for a in actions))
    unsecret(question)
    prompt = render(question)
    require(len(prompt.encode()) <= 5800, "题目超出本地模型上下文限制。")
    grammar = "root ::= " + " | ".join(json.dumps(a) for a in actions)
    with tempfile.TemporaryDirectory(prefix="qtrail-infer-") as temp:
        Path(temp, "question.txt").write_text(prompt, encoding="utf-8")
        args = [str(ENGINE), "-m", str(WEIGHTS), "--offline", "--device", "none",
                "-ngl", "0", "--fit", "off", "-t", "4", "-c", "4096", "-n", "48",
                "--no-conversation", "--no-display-prompt", "--no-escape", "--no-warmup",
                "--simple-io", "--temp", "0", "--seed", "42", "--grammar", grammar,
                "-f", "question.txt"]
        p = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           cwd=temp, timeout=timeout, shell=False, check=False,
                           env={"HOME":temp, "PATH":os.defpath, "LANG":"C"})
    require(p.returncode == 0, "本地模型启动或推理失败。")
    require(len(p.stdout) <= 512, "模型输出过长。")
    raw = p.stdout.decode("utf-8", "replace").strip().removesuffix("[end of text]").strip()
    require(raw in actions, "模型输出不在本轮动作集合内。")
    return raw
