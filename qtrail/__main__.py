"""Command line entry point. No file discovery, environment dumps or request logs."""
import argparse
import os
import re
import sys

from . import responses
from .guard import Fault, bounded, require
from .study import action, case850, demo, inspect, live, review, start
from .vault import REVIEWS, Vault, facts, read_vault


class Arguments(argparse.ArgumentParser):
    def _parse_optional(self, arg_string):
        # argparse recognizes negative integers but treats -1/2 as an option.
        if re.fullmatch(r"-[0-9]{1,9}/[0-9]{1,9}", arg_string):
            return None
        return super()._parse_optional(arg_string)

    def error(self, message):
        raise Fault("参数不正确，请使用 --help 查看格式")


def parser():
    root = Arguments(prog="python3 -m qtrail", description="短周期数学研究记录 · Erdős #850 与 Q[x]")
    modes = root.add_subparsers(dest="mode", required=True)
    for name, help_text in (("erdos850", "离线枚举正整数三项签名并独立复核"),
                            ("demo", "三个预设检查，完全离线"),
                            ("check", "离线检查自定义等式"),
                            ("ask", "向 OpenAI 发送问题，逐轮人工审查，可能产生费用"),
                            ("replay", "离线重算研究目录中的工具记录"),
                            ("review", "向新快照添加一条人工审查记录")):
        p = modes.add_parser(name, help=help_text, description=help_text, allow_abbrev=False)
        if name != "replay":
            p.add_argument("--out", required=True, help="新的输出目录，父目录应存在")
        if name == "erdos850":
            p.add_argument("--limit", type=int, required=True, help="主搜索 N，2 至 10000")
            p.add_argument("--cross", type=int, required=True, help="独立复核上限，2 至 min(N,1500)")
        if name == "check":
            p.add_argument("--lhs", required=True)
            p.add_argument("--rhs", required=True)
            p.add_argument("--points", nargs="+", help="有理点，不传则比较系数")
            p.add_argument("--problem", default="给定等式在 Q[x] 上是否成立？")
            p.add_argument("--idea", default="直接比较输入等式的左右两边。")
            p.add_argument("--assume", action="append", help="可重复 1 至 4 次")
            p.add_argument("--open-question", default="计算对象与原问题是否一致？请独立核验推导。")
        if name == "ask":
            p.add_argument("problem")
            p.add_argument("--rounds", default=2, type=int)
            p.add_argument("--model")
        if name in ("review", "replay"):
            p.add_argument("vault", help="含 session.json 的研究目录")
        if name == "review":
            p.add_argument("--round", required=True, type=int)
            p.add_argument("--decision", required=True,
                           choices=("keep", "reject", "human_proof_reported"))
            p.add_argument("--reviewer", required=True)
            p.add_argument("--note", required=True)
    return root


def prompt(label, cap):
    print(label, flush=True)
    line = sys.stdin.buffer.readline(cap+2)
    require(len(line) <= cap+1, "审查输入过长")
    try:
        return line.decode("utf-8").rstrip("\n").strip()
    except UnicodeError:
        raise Fault("审查输入需使用 UTF-8") from None


def ask_human(item, number, limit):
    c = item["candidate"]
    print(f"\n第 {number}/{limit} 轮 · 以下是未经核验的模型候选")
    print(c["idea"])
    for s in c["assumptions"]:
        print("假设　" + s)
    print(c["lhs"] + " = " + c["rhs"])
    print(facts(item["result"]))
    print("待查　" + c["open_question"])
    print("计算仅针对所列式子。请独立检查定义域、量词和推导。")
    options = "keep 保留并停下，reject 否决并停下，回车留待审查。"
    if number < limit:
        options += " next 会把本轮记录及你的意见发给 OpenAI，可能再次计费。"
    decision = prompt(options, 12)
    if not decision:
        return None
    require(decision in ("keep", "reject", "next") and
            (decision != "next" or number < limit), "指令无效或轮次已满，已停止")
    note = prompt("请写一行审查意见。留空将停止并保留待审查状态。", 1024)
    return (decision, note) if note else None


def run(args):
    if args.mode == "ask":
        responses.configured()
        model = args.model or os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
        start(args.problem, "openai", args.rounds, model)
        print("即将向 OpenAI 发送问题，可能产生费用。仅 next 和非空意见允许下一次请求。", flush=True)
        vault = Vault(args.out)
        trace = live(args.problem, model, args.rounds, responses.propose, ask_human, vault.write)
    else:
        if args.mode == "erdos850":
            trace = case850(args.limit, args.cross)
        elif args.mode == "demo":
            trace = demo()
        elif args.mode == "check":
            trace = start(args.problem, "local", 1)
            candidate = action(args.idea, args.assume or ["x 为任意有理数。"],
                               args.lhs, args.rhs, args.points or [], args.open_question)
            trace["rounds"].append(inspect(candidate))
            trace["stop"] = "single_check"
        else:
            trace = read_vault(args.vault)
            if args.mode == "review":
                require(1 <= args.round <= len(trace["rounds"]), "记录中没有该轮次")
                review(trace["rounds"][args.round-1], args.decision, args.note, args.reviewer)
        if args.mode != "replay":
            Vault(args.out).write(trace)
    if args.mode == "replay":
        print(f"离线重算一致，共 {len(trace['rounds'])} 轮。仅核对计算与记录结构，未认证作者或证明。")
    for i, item in enumerate(trace["rounds"], 1):
        c, result = item["candidate"], item["result"]
        if c["tool"] == "erdos850":
            print(f"R{i:02}  Erdős #850  [finite_search]  "+REVIEWS[item["review"]["decision"]])
            print(facts(result))
            continue
        print(f"R{i:02}  {c['lhs']} = {c['rhs']}  [{result['evidence']}]  "
              + REVIEWS[item["review"]["decision"]])
        if args.mode == "check" or result.get("first_difference"):
            print(facts(result))
    print("自动证明状态为 none，形式化证明未实现。")
    if args.mode != "replay":
        print("研究地图　" + bounded(args.out, 4096) + "/Index.md")


def main(argv=None):
    try:
        argv = sys.argv[1:] if argv is None else argv
        require(len(argv) <= 64 and sum(len(a.encode("utf-8")) for a in argv) <= 16384,
                "命令行参数超过 64 个或 16 KiB")
        args = parser().parse_args(argv)
        if args.mode != "replay":
            bounded(args.out, 4096)
        run(args)
        return 0
    except Fault as exc:
        print(f"错误　{exc}", file=sys.stderr)
    except (OSError, UnicodeError):
        print("错误　无法读写，请检查路径、权限与终端编码", file=sys.stderr)
    except KeyboardInterrupt:
        print("操作中止", file=sys.stderr)
        return 130
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
