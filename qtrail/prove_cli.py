"""Unattended local proving from a pair or two expressions, without a web session."""
import argparse
import json
import sys
from . import autolean, erdos850, lab, reasoner
from .guard import Fault


def main(argv):
    parser = argparse.ArgumentParser(prog="run.py --prove", allow_abbrev=False)
    parser.add_argument("--backend",choices=tuple(reasoner.SOURCES),default="local",
                        help="local 本机推理，chat 从终端接收动作，codex 使用 ChatGPT 登录及额度")
    parser.add_argument("--pair",nargs=2,type=int,metavar=("M","N"))
    parser.add_argument("--lhs")
    parser.add_argument("--rhs")
    parser.add_argument("--points",nargs="*",default=[])
    parser.add_argument("--limit",type=int,default=autolean.LIMIT)
    parser.add_argument("--json",action="store_true",help="输出完整的机器可读报告")
    args = parser.parse_args(argv)
    try:
        if args.pair:
            if args.lhs is not None or args.rhs is not None or args.points:
                parser.error("--pair 与多项式参数互斥")
            row = erdos850.compare(*args.pair)
            d = {"route":"pair","counterexamples":[row]}
        else:
            if (args.lhs is None) != (args.rhs is None):
                parser.error("请同时填写 --lhs 和 --rhs")
            a,b = ("(x+1)^2","x^2+2*x+1") if args.lhs is None else (args.lhs,args.rhs)
            d = lab.poly(a,b,args.points)
        report = autolean.run(d,limit=args.limit,backend=args.backend)
    except Fault as exc:
        print(str(exc),file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report,ensure_ascii=False,indent=2))
    else:
        print(report["model"], "·", report["engine"])
        print(report["scope"])
        for row in report["attempts"]:
            state = "保留步骤" if row["kept_prefix"] else autolean.LABEL[row["status"]]
            print(f'{row["number"]}. {row["action"]}   {state}   exit={row["exit_code"]}')
            if row["diagnostic"]:
                print("  "+row["diagnostic"].splitlines()[0][:220])
        print(autolean.LABEL[report["status"]],report["message"])
        if report["proof"]:
            print(report["proof"])
    return 0 if report["status"]=="checked" else 1
