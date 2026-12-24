"""Render a self-contained, flat Obsidian vault with a replayable JSON trace."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import erdos850
from .guard import MAX_TRACE, pack, require, unpack, unsecret
from .study import CONFLICT, replay

EVIDENCE = {"finite_search": "有限区间枚举",
            "coefficient_match": "两边系数相同", "coefficient_mismatch": "两边系数不同",
            "finite_match": "仅所列样本吻合", "counterexample": "找到表达式反例"}
REVIEWS = {"pending": "待人工审查", "keep": "人工保留候选", "reject": "人工否决路线",
           "next": "人工要求下一轮", "human_proof_reported": "人工提交了证明陈述（未经系统核验）"}
BOUNDARY = ("证据只针对录入的两个表达式。请另核对原问题、量词、假设和定义域。"
            "样例吻合不能推出恒等式，工具和模型均不授予证明状态。"
            "人工意见只作记录。形式化证明未实现，未运行 Lean。")
FENCE = chr(96) * 3


def block(value):
    # Text fields have no line breaks. Treat Markdown supplied by a model as data.
    text = value.replace(chr(96), r"\u0060").replace("[[", r"\u005b\u005b")
    return f"{FENCE}text\n{text}\n{FENCE}"


def tool_json(c):
    keys = ("tool", "limit", "cross") if c["tool"] == "erdos850" else ("tool", "lhs", "rhs", "points")
    call = {k: c[k] for k in keys}
    return FENCE + "json\n" + json.dumps(call, ensure_ascii=False, indent=2) + "\n" + FENCE


def facts(result):
    """For Markdown and for the interactive review prompt."""
    if result["evidence"] == "finite_search":
        return erdos850.describe(result)
    lines = [EVIDENCE[result["evidence"]]]
    if "rows" in result:
        lines += ["", "| x | 左值 | 右值 | 相等 |", "|---:|---:|---:|:---:|"]
        for r in result["rows"]:
            equal = "是" if r["left"] == r["right"] else "否"
            lines.append(f'| {r["x"]} | {r["left"]} | {r["right"]} | {equal} |')
        row = result["first_difference"]
        if row:
            lines += ["", f'首个不符点 x = {row["x"]}，左值 {row["left"]}，右值 {row["right"]}。']
    else:
        lines += ["", "系数按常数项、一次项、二次项依次排列，缺失的高次项系数为零。", ""]
        for key, label in (("left", "左边"), ("right", "右边"), ("left_minus_right", "左减右")):
            lines.append(f"- {label}  [{', '.join(result[key])}]")
    return "\n".join(lines)


def render(trace):
    docs = {}
    is850 = trace["source"] == "erdos850"
    boundary = BOUNDARY if not is850 else (
        "本记录限于正整数和指定区间。有限搜索与条件归约均不能证明一般结论。"
        "人工意见只作记录。形式化证明未实现，未运行 Lean。")
    index = ["# QTrail · 研究地图", block(trace["problem"]),
             "[[Problem|问题]] · [[Failures|失败路线]] · [[Open|未解决问题]]",
             f"来源 {trace['source']}　／　轮次 {len(trace['rounds'])} / {trace['limit']}　／　停止原因 {trace['stop']}",
             boundary]
    table = ["| 候选 | 前提 | 计算证据 | 审查 |", "|---|---|---|---|"]
    problem = ["# 研究问题", "[[Index|研究地图]] · [[Open|未解决问题]]", block(trace["problem"]),
               "工具的固定计算域为 Q[x]，自然语言假设不会自动变成计算约束。"]
    if is850:
        index.insert(3, "[[Sources|来源与依赖]] · [[Reduction|条件归约（待核验）]]")
        for note in ("Sources", "Reduction"):
            docs[note] = [(Path(__file__).with_name("notes") / (note+".md")).read_text(encoding="utf-8").strip()]
        problem[-1] = ("记 P(t) 为 t 的不同素因子集合，rad(t) 为其元素的乘积，空积取 1。"
                       "由唯一分解，比较根数等价于比较集合。按顺序比较 "
                       "S(t) = (rad(t), rad(t+1), rad(t+2))，不可改成只比较并集。")
        problem.append("若把非零负数的素因子集解释为绝对值的素因子集，"
                       "则 (−4, 2) 的两组三项均对应 ({2}, {3}, {2})。"
                       "这只适用于相应的有符号解释。涉及 0 需要另定约定。详见 [[Sources]]。")
        problem.append("计算独立于 [[Reduction]]。请先检查 [[R01-Tool]]，再通过 review 命令生成带有 [[R01-Review]] 的新快照。")
    if trace["model"]:
        problem += ["## 请求的模型", block(trace["model"])]
    failures = ["# 失败路线", "[[Index|研究地图]] · [[Problem|研究问题]]",
                "以下记录包括表达式冲突和人工否决。判断反例前要确认样本确实在原命题定义域内。"]
    questions = ["# 未解决问题", "[[Index|研究地图]] · [[Problem|研究问题]]",
                 "每轮提出的问题保留原文，后续进展请对照相应的计算和审查记录。"]
    for i, item in enumerate(trace["rounds"], 1):
        key = f"R{i:02d}"
        cand, result, human = item["candidate"], item["result"], item["review"]
        evidence, decision = result["evidence"], human["decision"]
        pages = [f"{key}-{suffix}" for suffix in ("Candidate", "Assumptions", "Tool", "Review")]
        c, a, t, r = pages
        table.append(f"| [[{c}]] | [[{a}]] | [[{t}]] · {EVIDENCE[evidence]} | [[{r}]] · {REVIEWS[decision]} |")
        problem.append(f"- [[{c}]] · [[{a}]]")
        trail = ["[[Index]]", "[[Problem]]", "[[Open]]", "[[Failures]]"]

        def page(name, title, parts):
            links = trail + [f"[[{p}]]" for p in pages if p != name]
            docs[name] = [f"# {key} · {title}", " · ".join(links)] + parts

        if is850:
            target = "S(m) = S(n)，1 ≤ m < n ≤ " + str(cand["limit"])
            index.insert(2, f"主搜索上限 {cand['limit']} · 两项命中 {len(result['prefix_pairs'])} 对 · "
                            f"三项命中 {len(result['triple_pairs'])} 对 · 独立复核至 {cand['cross']}")
            failures[2] = "以下各对的前两项吻合，第三项不同。两项条件无法单独确定三项命中。"
            failed = [pair for pair in result["prefix_pairs"] if pair not in result["triple_pairs"]]
            if failed:
                rows = ["| m | n | 左签名 | 右签名 |", "|---:|---:|---|---|"]
                for m, n in failed:
                    rows.append(f"| {m} | {n} | {erdos850.signature(m)} | {erdos850.signature(n)} |")
                failures.extend(["[[R01-Tool]] · [[R01-Review]]", "\n".join(rows)])
            questions += ["请核验 [[Reduction]] 中的阈值与 [[Sources]] 中列出的依赖。"]
        else:
            target = cand["lhs"] + " = " + cand["rhs"]
        page(c, "候选推导", ["以下为候选原文，未作证明认定。", block(cand["idea"]),
                          "## 待检查的等式", block(target),
                          f"证据见 [[{t}]]，适用性需结合 [[{a}]] 与 [[{r}]] 判断。"])
        page(a, "假设", ["以下条件由提议者给出，请逐条审查。"] +
             [block(s) for s in cand["assumptions"]])
        output = facts(result)
        if is850:
            output = output.replace("\n", "  \n")
        page(t, "精确计算", ["## 调用", tool_json(cand), "## 本地结果", output,
                          "## 解释范围", boundary,
                          "可用 replay 命令在离线状态下重算本目录的 session.json。"])
        if is850:
            docs[t] += ["## 离线重现（换用新目录）",
                        block(f"python3 -B -S -m qtrail erdos850 --limit {cand['limit']} --cross {cand['cross']} --out fresh850"),
                        "区间外空白与依赖问题见 [[Open]] 和 [[Reduction]]。"]
        review_parts = [f"**{REVIEWS[decision]}**", "请检查原题与等式是否对应、样本是否在域内、推导有无遗漏。"]
        if is850:
            review_parts[1] = """- [ ] 核对正整数定义域和闭区间端点，特别是 N+1、N+2 的根数。
- [ ] 检查分桶保留了全部更小的下标，核对 [[Failures]] 中的第三项差异。
- [ ] 对照 [[R01-Tool]] 中的两个上限，明确哪些配对没有逐对复核。
- [ ] 将 [[Reduction]] 中的数学假设另行核验。保留实验不表示接受该推导。

请用 review 命令另存决定和意见。手工勾选只供阅读，不会改变 session.json。"""
        if decision != "pending":
            review_parts += ["## 审查人（自报）", block(human["reviewer"]),
                             "## 人工记录", block(human["note"])]
        page(r, "人工审查", review_parts + [boundary])
        questions += [f"## [[{c}]] · [[{t}]] · [[{r}]]", block(cand["open_question"])]
        if evidence in CONFLICT or decision == "reject":
            failures += [f"## [[{c}]] · [[{a}]] · [[{t}]] · [[{r}]]",
                         block(target), facts(result), REVIEWS[decision]]
    if len(failures) == 3 and is850:
        failures[2] = "该区间内未记录前两项吻合而第三项不符的配对。"
    elif len(failures) == 3:
        failures.append("暂无冲突或被否决的候选。这不表示问题已经解决。")
    docs.update(Index=index + ["\n".join(table), "原始记录与重算输入保存在同目录的 session.json。"],
                Problem=problem, Failures=failures, Open=questions)
    return {name+".md": "\n\n".join(parts)+"\n" for name, parts in docs.items()}


def read_vault(folder):
    path = Path(folder) / "session.json"
    require(path.is_file() and not path.is_symlink(), "找不到常规 session.json 文件")
    with path.open("rb") as f:
        raw = f.read(MAX_TRACE+1)
    return replay(unpack(raw, MAX_TRACE))


class Vault:
    """Reserve a new directory once. Only code-generated names are used inside."""
    def __init__(self, path):
        self.path = Path(path)
        unsecret(str(self.path))
        require(not self.path.exists() and not self.path.is_symlink(),
                "输出目录已存在，请另选一个新目录")
        self.path.mkdir(mode=0o700)

    def write(self, trace):
        payload = pack(trace)
        files = {"session.json": payload+b"\n"}
        require(len(payload) < MAX_TRACE, "归档超出上限")
        for name, text in render(trace).items():
            unsecret(text)
            files[name] = text.encode("utf-8")
        # Per-file atomic replacement. The JSON record is authoritative.
        for name, data in files.items():
            with NamedTemporaryFile(dir=self.path, delete=False) as f:
                f.write(data)
            Path(f.name).replace(self.path / name)
