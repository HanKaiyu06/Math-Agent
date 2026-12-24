"""Explicit one-turn bridge to an already open local task. No external network calls."""
import argparse
import http.client
import json
import re
import sys
from urllib.parse import urlencode
from .guard import Fault, require, unpack


def exchange(key,port=8765,revision=None,reply=None):
    require(re.fullmatch("[a-f0-9]{24}",key) and type(port) is int and 1024<=port<=65535)
    require((revision is None)==(reply is None),"提交时要一并提供当前修订号和回复。")
    def transmit(path,data=None):
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=12)
        try:
            headers={"Origin":"http://127.0.0.1:"+str(port),"Content-Type":"application/x-www-form-urlencoded"}
            conn.request("POST" if data else "GET",path,urlencode(data) if data else None,headers)
            answer=conn.getresponse()
            require(answer.status==(303 if data else 200),"本地任务状态发生变化或回复不符合要求。")
            if not data:return unpack(answer.read(32769),32768)
        finally:conn.close()
    path="/research/"+key+"/step"
    state=transmit(path)
    if reply is not None:
        require(state["status"]=="waiting" and type(revision) is int and state["revision"]==revision,
                "请重新读取等待中的任务。")
        transmit("/research",dict(op="reply",csrf=state["csrf"],id=key,revision=revision,reply=reply))
        state=transmit(path)
    state.pop("csrf",None)
    return state


def main(args):
    parser=argparse.ArgumentParser(prog="run.py --collaborate",allow_abbrev=False)
    parser.add_argument("id")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--revision",type=int)
    values=parser.parse_args(args)
    try:
        message=None
        if values.revision is not None:
            raw=sys.stdin.buffer.read(4101)
            require(0<len(raw)<=4100)
            message=raw.decode()
        print(json.dumps(exchange(values.id,values.port,values.revision,message),ensure_ascii=False,indent=2))
        return 0
    except (Fault,UnicodeError,OSError,http.client.HTTPException) as exc:
        print(str(exc) if isinstance(exc,Fault) else "请检查本机网页是否运行及输入编码。",file=sys.stderr)
        return 2
