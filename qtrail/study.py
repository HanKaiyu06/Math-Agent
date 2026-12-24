"""A trace is data, never an instruction to resume a model session."""
import re

from . import erdos850
from .algebra import check
from .guard import MAX_ACTION, bounded, budget, fields, pack, require

ACTION_FIELDS = ("idea", "assumptions", "tool", "lhs", "rhs", "points", "open_question")
STOP = {"fixture_complete", "single_check", "pending_review", "human_stop",
        "round_limit", "error", "interrupted"}
CONFLICT = {"counterexample", "coefficient_mismatch"}


def model_name(value):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]*", bounded(value, 96)),
            "模型名格式错误")
    return value


def start(problem, source, limit, model=None):
    require(source in ("demo", "local", "openai", "erdos850"))
    if source == "openai":
        model_name(model)
    else:
        require(model is None)
    return {"format": "qtrail-1", "source": source, "model": model,
            "problem": bounded(problem, 1536), "limit": budget(limit),
            "stop": "pending_review", "rounds": []}


def action(idea, assumptions, lhs, rhs, points, open_question):
    return {"idea": idea, "assumptions": assumptions, "lhs": lhs, "rhs": rhs,
            "tool": "samples" if points else "identity", "points": points,
            "open_question": open_question}


def inspect(candidate):
    fields(candidate, ACTION_FIELDS)
    bounded(candidate["idea"], 768)
    bounded(candidate["open_question"], 384)
    assumptions = candidate["assumptions"]
    require(type(assumptions) is list and 1 <= len(assumptions) <= 4,
            "需要 1 至 4 条假设")
    for item in assumptions:
        bounded(item, 240)
    pack(candidate, MAX_ACTION)
    result = check(candidate["tool"], candidate["lhs"], candidate["rhs"], candidate["points"])
    return record(candidate, result)


def record(candidate, result):
    return {"candidate": candidate, "result": result, "review": {"decision": "pending"},
            "automatic_proof": "none", "formal_proof": "not_implemented"}


def case850(limit, cross):
    trace = start("Erdős #850 正整数版 · 是否存在 m < n，使连续三项的素因子集合逐项相同？",
                  "erdos850", 1)
    trace["rounds"] = [record(erdos850.candidate(limit, cross), erdos850.search(limit, cross))]
    trace["stop"] = "single_check"
    return trace


def review(item, decision, note, reviewer):
    require(item["review"]["decision"] == "pending", "此轮已有审查记录")
    require(decision in ("keep", "reject", "next", "human_proof_reported"),
            "不支持的人工决定")
    if decision == "human_proof_reported":
        require(item["result"]["evidence"] != "finite_search",
                "有限搜索只能审查计算，请将一般性证明另行审阅")
        require(item["result"]["evidence"] not in CONFLICT,
                "已有表达式冲突，请先修订候选和适用域")
    item["review"] = {"decision": decision, "note": bounded(note, 1024),
                      "reviewer": bounded(reviewer, 96)}


def replay(saved):
    """Rebuild each check from bounded inputs, then compare the entire record."""
    fields(saved, ("format", "source", "model", "problem", "limit", "stop", "rounds"))
    trace = start(saved["problem"], saved["source"], saved["limit"], saved["model"])
    rows = saved["rounds"]
    require(saved["stop"] in tuple(STOP) and type(rows) is list and
            1 <= len(rows) <= trace["limit"], "归档轮次或停止原因错误")
    trace["stop"] = saved["stop"]
    for row in rows:
        fields(row, ("candidate", "result", "review", "automatic_proof", "formal_proof"))
        if trace["source"] == "erdos850":
            c = row["candidate"]
            require(type(c) is dict and "limit" in c and "cross" in c and len(rows) == 1)
            original = case850(c["limit"], c["cross"])
            require(trace["problem"] == original["problem"] and trace["limit"] == 1
                    and trace["stop"] == "single_check", "案例元数据异常")
            item = original["rounds"][0]
        else:
            item = inspect(row["candidate"])
        decision = row["review"]
        require(type(decision) is dict and "decision" in decision)
        if decision["decision"] != "pending":
            fields(decision, ("decision", "note", "reviewer"))
            review(item, decision["decision"], decision["note"], decision["reviewer"])
        trace["rounds"].append(item)
    require(pack(trace) == pack(saved), "重算不一致，拒绝使用该记录")
    return trace


def live(problem, model, limit, propose, ask_human, save):
    """One model call and one bounded computation per explicit review cycle."""
    trace = start(problem, "openai", limit, model)
    try:
        for i in range(trace["limit"]):
            candidate = propose(trace)
            item = inspect(candidate)
            trace["rounds"].append(item)
            trace["stop"] = "pending_review"
            save(trace)  # A pending checkpoint survives a closed terminal.
            answer = ask_human(item, i+1, trace["limit"])
            if answer is None:
                break
            decision, note = answer
            require(decision in ("next", "keep", "reject"), "无效的审查指令")
            review(item, decision, note, "本地终端操作者")
            if decision != "next":
                trace["stop"] = "human_stop"
            elif i+1 == trace["limit"]:
                trace["stop"] = "round_limit"
            else:
                trace["stop"] = "interrupted"  # Until the next checkpoint.
            save(trace)
            if decision != "next":
                break
    except (ValueError, KeyboardInterrupt) as exc:
        if trace["rounds"]:
            trace["stop"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "error"
            save(trace)
        raise
    return trace


def demo():
    trace = start("在 Q 上，(x+1)^3 - x^3 可以化成什么多项式？", "demo", 3)
    lhs = "(x+1)^3-x^3"
    assumptions = ["x 取任意有理数，所有运算都在 Q 中进行。"]
    routes = [
        action("由 x=0 和 x=1 的值拟合直线，猜测差为 6x+1。", assumptions,
               lhs, "6*x+1", ["0", "1"], "为什么两点吻合还不能确定原式是一次多项式？"),
        action("保留直线猜想，追加拟合时未用过的点。", assumptions,
               lhs, "6*x+1", ["0", "1", "2"], "展开立方后，直线猜想漏掉了什么项？"),
        action("按二项式展开，三次项消去，留下二次项、一次项和常数。", assumptions,
               lhs, "3*x^2+3*x+1", [], "请独立核对展开的每个系数。一般 k 次幂怎样处理？")
    ]
    trace["rounds"] = [inspect(candidate) for candidate in routes]
    trace["stop"] = "fixture_complete"
    return trace
