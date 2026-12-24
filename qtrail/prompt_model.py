"""Use the installed local inference engine only for choosing vetted text labels."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from . import local_model as lm
from .guard import Fault, require, unsecret

DIR=Path(__file__).with_name("prompts")


def template(name):
    return (DIR/name).read_text(encoding="utf-8").strip()


def version():
    h=hashlib.sha256()
    for file in sorted(DIR.iterdir()):
        if file.suffix in (".txt",".json"):
            h.update(file.name.encode())
            h.update(file.read_bytes())
    return h.hexdigest()


def choose(name, payload, options, timeout=22):
    lm.check_install()
    require(0<len(options)<=16 and all(re.fullmatch("[a-z_\u4e00-\u9fff]{1,28}",s) for s in options))
    data=json.dumps(payload,ensure_ascii=False,separators=(",",":"))
    unsecret(data)
    data=data.replace("<",r"\u003c").replace(">",r"\u003e")
    prompt=("<|im_start|>system\n"+template(name)+"<|im_end|>\n<|im_start|>user\n"+data+
            "<|im_end|>\n<|im_start|>assistant\n")
    require(len(prompt.encode())<=7600,"提示词输入过长。请缩短当前问题或尝试记录。")
    grammar="root ::= "+" | ".join(json.dumps(v,ensure_ascii=False) for v in options)
    with tempfile.TemporaryDirectory(prefix="math-align-") as d:
        Path(d,"prompt.txt").write_text(prompt,encoding="utf8")
        args=[str(lm.ENGINE),"-m",str(lm.WEIGHTS),"--offline","--device","none","-ngl","0",
              "--fit","off","-t","4","-c","4096","-n","32","--no-conversation",
              "--no-display-prompt","--no-escape","--no-warmup","--simple-io","--temp","0",
              "--seed","42","--grammar",grammar,"-f","prompt.txt"]
        try:
            r=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,cwd=d,
                             env={"HOME":d,"PATH":os.defpath,"LANG":"C"},timeout=timeout)
        except (OSError,subprocess.TimeoutExpired):
            raise Fault("本地模型未完成分类，已停止。") from None
    require(r.returncode==0 and len(r.stdout)<=256,"本地模型执行失败。")
    answer=r.stdout.decode("utf8","replace").strip().removesuffix("[end of text]").strip()
    require(answer in options,"分类不在允许集合内。")
    return answer
