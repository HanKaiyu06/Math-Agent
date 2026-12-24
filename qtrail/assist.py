"""Read the active guided request or submit a single allowed action on this machine."""
import argparse
import http.client
import json
import re
import sys
from urllib.parse import urlencode

from .guard import require, unpack, Fault


def exchange(key, revision=None, action=None, port=8765):
    require(type(key) is str and re.fullmatch("[a-f0-9]{24}",key),"记录编号无效。")
    require(type(port) is int and 1024 <= port <= 65535)
    require((revision is None)==(action is None),"提交时必须同时提供动作和修订号。")

    def call(path, fields=None):
        con=http.client.HTTPConnection("127.0.0.1",port,timeout=18)
        try:
            headers={"Origin":f"http://127.0.0.1:{port}","Content-Type":"application/x-www-form-urlencoded"}
            con.request("GET" if fields is None else "POST",path,
                        None if fields is None else urlencode(fields),headers)
            reply=con.getresponse()
            require(reply.status==(200 if fields is None else 303),"无法读取或更新这条记录，请检查会话状态。")
            if fields is None:
                return unpack(reply.read(32769),32768)
        finally:
            con.close()

    state=call("/assist/"+key)
    if action is not None:
        require(state["status"]=="waiting" and type(revision) is int and revision==state["revision"],
                "状态已变化或已结束，请先读取最新记录。")
        require(action in state["request"]["actions"],"动作不在当前允许列表内。")
        call("/action",{"id":key,"revision":revision,"action":action,"csrf":state["csrf"]})
        state=call("/assist/"+key)
    state.pop("csrf",None)
    return state


def main(argv):
    parser=argparse.ArgumentParser(prog="run.py --assist",allow_abbrev=False)
    parser.add_argument("id")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--revision",type=int)
    parser.add_argument("--action")
    args=parser.parse_args(argv)
    try:
        state=exchange(args.id,args.revision,args.action,args.port)
    except (OSError,http.client.HTTPException,Fault) as e:
        print(str(e) if isinstance(e,Fault) else "本地会话服务不可用。",file=sys.stderr)
        return 2
    print(json.dumps(state,ensure_ascii=False,indent=2))
    return 0
