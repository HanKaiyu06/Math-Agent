"""Server-rendered HTML. Escape every data field. No runtime JavaScript."""
from html import escape

from . import autolean, certificates, lab, leancheck, local_model, vault

STATUS = {"preset_rules": "预置规则自检 · 无模型自审", "model": "模型自审 · 尚未核验",
          "missing": "模型自审未完成"}
SECTIONS = [("/research", "研究工作台"), ("/", "Erdős #850"), ("/poly", "多项式"), ("/align", "难点对齐"), ("/records", "研究记录")]


def h(value):
    return escape(str(value), quote=True)


def frame(title, content, active="/"):
    nav = "".join(f'<a class="{"on" if path == active else ""}" href="{path}">{label}</a>'
                  for path, label in SECTIONS)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(title)} · Math Agent</title><link rel="stylesheet" href="/style.css"></head>
<body><header><div class="bar"><a class="brand" href="/"><b>∴</b> Math Agent</a>
<nav>{nav}</nav><span class="local">●　本机页面</span></div></header>
<main>{content}</main><footer>Math Agent　/　1.0.0　 ·　 本地研究工作台　 ·　 计算记录不授予证明状态</footer></body></html>'''


def error(text):
    return frame("操作未完成", f'<section><h1>操作未完成</h1><p>{h(text)}</p><a href="/records">查看保留的记录 →</a></section>')


def hidden(**values):
    return "".join(f'<input type="hidden" name="{h(k)}" value="{h(v)}">' for k, v in values.items())


def show_source(key):
    if key not in lab.SOURCES:
        return "本地代数工具与预置多项式案例"
    name, url = lab.SOURCES[key]
    return f'<a target="_blank" rel="noreferrer noopener" href="{h(url)}">{h(name)} ↗</a>'


def sources(poly=False):
    links = "".join("<li>"+show_source(k)+"</li>" for k in (["lean"] if poly else lab.SOURCES))
    extra = "" if poly else '''<p>Shorey–Tijdeman §9 研究正整数，使用 Baker 型显式猜想。
非零负数按绝对值取素因子时，(−4, 2) 是字面整数版的例子。涉及零的约定需另定。</p>
<aside><b>条件归约　/　待独立复核</b><p>暂取 OpenAI Theorem A，ε = 3/4，B = tow₆(3 × 10¹⁵)。
三项同素因子将给出 R = rad(n(n+1)(n+2)) ∣ (n−m)，故 R &lt; n。代入 1 + n(n+2) = (n+1)²，
若定理适用，则 (n+1)² ≤ max(B, R<sup>7/4</sup>)，只能推出 (n+1)² ≤ B。</p>
ATG → adelic comparison → Vojta → 有效 abc 的证明与适用性未审定。B 仅为符号，搜索无法覆盖此界。未解决 #850。</aside>'''
    return f'''<details><summary>来源与依赖{" · 条件性推导" if not poly else ""}</summary>
             {extra}<ul>{links}</ul><small>外链由浏览器在点击后打开。离线计算不访问来源站点。</small></details>'''


def route_info(route):
    return (f'<p>{h(route["idea"])}</p><dl>'+
            "".join(f'<dt>{label}</dt><dd>{h(route[key])}</dd>'
                    for key, label in (("assumptions", "假设"), ("gap", "缺口"), ("plan", "计划"))) +
            f'<dt>依据</dt><dd>{show_source(route["source"])}</dd></dl>')


def model_info(app):
    mode = "服务器允许手动启用 · 尚需逐轮同意" if app.enabled else "已关闭"
    return f'<details><summary>可选模型　/　{mode}</summary><p>{h(lab.MODEL_NOTICE)}</p><small>页面不接受密钥。模型候选只在 #850 首轮人工决定后可选。</small></details>'


def home(app, poly):
    if poly:
        title = "有理多项式检查"
        intro = "精确比较 Q[x] 上的系数，或在有限个有理点代入。"
        inputs = '''<label>左式<input name="left" value="(x+1)^3-x^3" maxlength="192" required></label>
<label>右式<input name="right" value="6*x+1" maxlength="192" required></label>
<label>样本点<input name="points" value="0 1 2" maxlength="280"></label>
<p>空格分隔，支持 −1/2（用半角减号）。留空则逐项比较系数。最多 12 个点，次数与指数最多 16。</p>'''
        side = '<article><span class="kicker">预置案例</span><h2>两点一样，第三点呢？</h2>'+route_info(lab.ROUTES["poly"])+'</article>'
        action, button = "/poly", "检查等式"
    else:
        title = "连续三项的素因子"
        intro = "能否找到不同的正整数 m &lt; n，让两组三个连续整数的素因子集合逐项相同？"
        options = "".join(f'<option value="{k}">{v["title"]}</option>' for k, v in lab.ROUTES.items() if k in lab.PRESETS)
        inputs = f'''<div class="cols"><label>搜索上限 N<input type="number" name="limit" min="2" max="10000" value="10000" required><small>2 – 10,000</small></label>
<label>独立复核 K<input type="number" name="cross" min="2" max="1500" value="1500" required><small>2 – min(N, 1,500)</small></label></div>
<label>首轮思路<select name="route">{options}</select></label>
<label>最多尝试几轮<select name="cap"><option value="1">1 轮</option><option value="2">2 轮</option><option value="3" selected>3 轮</option><option value="4">4 轮（离线最多 3 条路线）</option></select></label>
<small>每轮暂停，收到人工决定后才可继续。</small>'''
        side = '''<article class="illustration"><div class="split"><span class="kicker">签名示例</span><small>预置数据 · 非本次结果</small></div>
<h2>前两项相同，第三项分开</h2>
<div class="example"><i>起点</i><i>rad(t)</i><i>rad(t+1)</i><i>rad(t+2)</i>
<b>75</b><em>15</em><em>38</em><em>77</em>
<b>1215</b><em>15</em><em>38</em><em>1217</em></div>
<p>根数 rad(t) 是不同素因子的乘积。比较每一列，就能检查对应位置的素因子集合。</p></article>
<article><span class="kicker">本轮计划</span><ol class="steps"><li>计算 1 到 N+2 的根数并分组</li>
<li>检查逐项签名，执行所选路线</li><li>在 K 内独立试除并逐对核对</li><li>记录卡点，等待人工审查</li></ol></article>'''
        action, button = "/search", "开始有界搜索"
    choices = ("poly",) if poly else lab.PRESETS
    ideas = "".join(f'<details><summary>0{i}　{h(lab.ROUTES[k]["title"])}</summary>{route_info(lab.ROUTES[k])}</details>'
                    for i, k in enumerate(choices, 1))
    return frame(title, f'''<div class="heading"><span class="kicker">{"Q[x]　/　精确运算" if poly else "ERDŐS　 /　 #850　 /　 正整数版"}</span>
<h1>{title}</h1><p>{intro}</p></div>
<div class="grid"><section><div class="split"><h2>实验参数</h2><span class="pill">离线 · 规则驱动</span></div>
<form method="post" action="{action}">{hidden(csrf=app.token)}{inputs}<button class="wide">{button}　→</button></form>
<p class="fine">仅存本次服务内存，请在关闭前导出。在结果页可以让本地模型自主使用 Lean，也可单独运行固定模板。有限结果不证明一般结论。</p></section>
<div class="stack">{side}</div></div>
<section id="ideas"><div class="split"><h2>解题思路</h2><small>预置案例 · 非模型生成</small></div>{ideas}</section>
<section>{sources(poly)}{model_info(app) if not poly else ""}</section>''', action if poly else "/")


def pretty(value):
    return "<pre>"+h(lab.json_text(value))+"</pre>"


def auto_panel(d, csrf, locked, allow_codex=False):
    a = d.get("autolean")
    if not a:
        if locked:
            return ""
        choices = hidden(index=0)
        note = "目标来自本轮的有理数表达式。"
        if d["route"] != "poly":
            if not d["counterexamples"]:
                return ""
            options = []
            for i, row in enumerate(d["counterexamples"]):
                m,n = (row["m"],row["n"]) if isinstance(row,dict) else row
                options.append(f'<option value="{i}">({h(m)}, {h(n)})</option>')
            choices = '<label>选择一个数对<select name="index">'+"".join(options)+'</select></label>'
            note = "模型从两侧的素因子中挑选一个，试着排除所选数对。"
        control = ('<form method="post" action="/autolean">'+csrf+choices+
                   '<button class="wide">让模型自主使用 Lean</button></form>') if local_model.available() else (
                   '<p>找不到本地模型，请按 README 配置。仍可使用下方独立验证。</p>')
        control += ('<hr><h3>逐步协作</h3><p>先选定目标，再把结果页链接发到当前工作对话。'
                    '你也能逐步选策略。此按钮不会主动唤醒聊天。</p>'
                    '<form method="post" action="/guide">'+csrf+choices+
                    '<button class="sub">开始逐步协作</button></form>')
        if allow_codex:
            control += ('<hr><h3>独立 Codex 推理</h3><form method="post" action="/codex">'+csrf+choices+
                        '<label><input type="checkbox" name="consent" value="send" required> 允许把本轮数学目标、候选动作及 Lean 反馈发给 Codex。'
                        '最多 5 次推理，使用 ChatGPT 账户额度，不继承当前对话。</label>'
                        '<button class="sub">使用 Codex</button></form>')
        return f'''<article><span class="kicker">Qwen 1.5B　/　本地模式</span><h2>模型自主证明</h2>
<p>{note} 模型选择步骤，读取 Lean 反馈后自动修正。本地模式每轮启动一次，最多 {autolean.LIMIT} 次尝试，限时 {autolean.SECONDS} 秒。请等待结果页返回。</p>
{control}<small>同一轮只选一种推理方式。仅使用受限动作。一般猜想和人工意见由你独立审查。</small></article>'''
    steps = []
    for row in a["attempts"]:
        outcome = ("验证通过" if row["status"]=="checked" else "保留这一步，还需继续" if row["kept_prefix"] else
                   "未通过，撤回这一步" if row["status"]=="failed" else autolean.LABEL[row["status"]])
        steps.append(f'''<div class="summary"><b>{row["number"]}.　{h(row["action"])}</b><p>{h(outcome)}　·　{row["elapsed_s"]:.1f} 秒</p>
<details><summary>Lean 反馈与步骤输入</summary><p>退出码　{h(row["exit_code"])}</p><pre>{h(row["diagnostic"])}</pre>
<h3>送入本次推理的题目与反馈</h3><pre>{h(row["prompt"])}</pre><h3>本次尝试</h3><pre>{h(row["source"])}</pre></details></div>''')
    end = ('<aside class="ok">Lean 已接受证明。可在导出包中单独复验。</aside>'+
           '<details open><summary>最终证明及公理依赖</summary><pre>'+h(a["proof"])+'</pre>'+pretty(a["dependencies"])+'</details>'
           if a["status"]=="checked" else '<p>'+h(a["message"] or "本次没有取得完整证明，未判定命题真假。")+'</p>')
    title = "逐步协作" if a["backend"]=="chat" else "模型自主证明"
    state = "Lean 验证通过" if a["status"]=="checked" and a["backend"]=="chat" else autolean.LABEL[a["status"]]
    if a["status"]=="waiting" and not locked:
        options = "".join(f'<option value="{h(x)}">{h(x)}</option>' for x in a["request"]["actions"])
        end = ('<p>把该结果页链接发给工作对话，或在下方手动选择。完成后刷新即可看到最新记录。</p>'
               '<details><summary>当前目标和反馈</summary><pre>'+h(a["request"]["question"])+'</pre></details>'
               '<form method="post" action="/action">'+csrf+'<label>选择下一步<select name="action">'+options+
               '</select></label><button class="wide">交给 Lean 检查</button></form>')
    return f'''<article><div class="split"><h2>{title}</h2><span class="pill">{h(state)}</span></div>
<small>{h(a["model"])}　·　{len(steps)}/{a["limit"]} 次　·　{a.get("elapsed_s",0):.1f} 秒</small>
<p>{h(a["scope"])}</p><details><summary>固定命题</summary><pre>{h(a["target"])}</pre></details>
{"".join(steps)}{end}<small>{h(a["version"] or "尚未取得 Lean 版本")}</small></article>'''


def certificate_panel(d, csrf, locked):
    report = d["certificate"]
    state = report["status"]
    label = certificates.LABEL[state]
    if state == "checked":
        label = f'{len(report["statements"])} 条命题通过'
    button = ""
    if state == "not_run" and not locked:
        button = f'<form action="/certificate" method="post">{csrf}<button class="wide">用 Lean 验证本轮</button></form>'
    note = ""
    if state in ("missing","shim"):
        note = "<p>请检查本地工具链，并用 run.py --check 自检。重启会清空内存，请先导出。</p>"
    elif state == "checked":
        no_axioms = all(not dep["standard"] for dep in report["dependencies"].values())
        detail = "全部无公理依赖。" if no_axioms else "仅使用许可的标准公理，详见下方报告。"
        note = f'<aside class="ok">Lean 已检查所列证明。{detail}</aside>'
    elif state == "failed":
        note = "<p>自动证明没有通过。请检查具体输出，失败本身无法证明命题为假。</p>"
    elif state == "not_run" and locked:
        note = "<p>本轮已结束，源码尚未运行，可从导出包中取出单独检查。</p>"
    table = ""
    if d["route"] != "poly" and report["witnesses"]:
        items = ""
        for w in report["witnesses"]:
            i, p = w["offset"], w["prime"]
            a, b = w["m"]+i, w["n"]+i
            good, bad = (a,b) if w["left_remainder"] == 0 else (b,a)
            items += (f'<tr><td>{w["m"]}, {w["n"]}</td><td>{i+1}</td>'
                      f'<td>{p} ∣ {good}　{p} ∤ {bad}</td></tr>')
        table = ('<div class="scroll"><table><thead><tr><th>数对</th><th>第几项</th>'
                 '<th>整除关系</th></tr></thead><tbody>'+items+'</tbody></table></div>')
    details = ""
    if report["source"]:
        details = ('<details><summary>查看本轮 Lean 源码</summary><pre>'+h(report["source"])+'</pre></details>')
    if report["commands"]:
        details += ('<details><summary>版本、公理依赖与输出</summary><p>'+h(report["version"] or "未知版本")+
                    '</p>'+pretty(report["dependencies"])+pretty(report["commands"])+'</details>')
    return f'''<article><div class="split"><h2>独立验证 · 固定模板</h2><span class="pill">{h(label)}</span></div>
<p>{h(report["scope"])}</p>{button}{note}{table}{details}</article>'''


def lean_panel(d, csrf, locked):
    proof = d["lean"]
    items = ""
    for name, statement in proof["statements"].items():
        v = proof["dependencies"][name]
        state = "依赖未确认" if v is None else (
            "标准公理　"+(", ".join(v["standard"]) or "无")+"　 /　sorryAx　"+
            (", ".join(v["sorryAx"]) or "无")+"　 /　自定义或未知公理　"+(", ".join(v["custom_or_unknown"]) or "无"))
        items += f"<pre>{h(statement)}\n#print axioms {name}</pre><p>{h(state)}</p>"
    focus = d["preset"].get("lean")
    scope = (f"本轮相关小例为 {focus}。" if focus else "模型路线没有对应的 Lean 证明。")
    button = ""
    if not locked and proof["status"] == "not_run":
        button = f'<form action="/lean" method="post">{csrf}<button class="sub">运行固定 Lean 小例</button></form>'
    raw = pretty(proof["commands"]) if proof["commands"] else "<p>未启动 Lean 进程，无退出码和输出。</p>"
    return f'''<article><div class="split"><h2>Lean 4 固定小例</h2><span class="pill">{h(leancheck.LABEL[proof["status"]])}</span></div>
<p>{h(proof["scope"])} {scope} 每轮至多一次。</p>{button}<details><summary>准确命题、公理与执行记录</summary>
<p>计划执行 lean --version 和 lean Examples.lean。只有实际完成且依赖明确的小例才标为通过。</p>
{items}<b>版本　{h(proof["version"] or "未确认")}</b>{raw}</details></article>'''


def result(d):
    if d["model"]:
        p = d["model"]["proposal"]
        return (f'<h3>模型提议的受限工具 · {h(p["tool"])}({p["x"]}, {p["y"]})</h3>'
                +'<p>本轮没有扩大首轮范围。配对检查不包含独立枚举。模型陈述与下方工具结果分开记录。</p>'
                +pretty(d["model"]["result"]))
    row = d["trace"]["rounds"][0]
    c, r = row["candidate"], row["result"]
    if d["route"] == "poly":
        return f'<pre>{h(c["lhs"])} = {h(c["rhs"])}</pre><b>{h(vault.EVIDENCE[r["evidence"]])}</b>'+pretty(r)
    metrics = [("覆盖的配对",r["pairs_covered"]), ("前两项吻合",len(r["prefix_pairs"])), ("三项吻合", len(r["triple_pairs"]))]
    stats = "".join(f"<div><small>{label}</small><strong>{v:,}</strong></div>" for label, v in metrics)
    more = d["route"] == "gap"
    extra = "<th>R</th><th>差值</th><th>余数</th>" if more else ""
    rows = ""
    for x in d["comparisons"]:
        cells = f'<td>{x["radical"]}</td><td>{x["difference"]}</td><td>{x["remainder"]}</td>' if more else ""
        mismatch = next((str(i+1) for i, match in enumerate(x["match_by_offset"]) if not match), "无")
        rows += f'<tr><td>{x["m"]}, {x["n"]}</td><td>{h(tuple(x["left"]))}</td><td>{h(tuple(x["right"]))}</td><td>{mismatch}</td>{cells}</tr>'
    table = (f'<div class="scroll"><table><thead><tr><th>m, n</th><th>左签名</th><th>右签名</th><th>首个不符项</th>{extra}</tr></thead><tbody>{rows}</tbody></table></div>'
             if rows else "<p>此区间没有该路线的候选配对。</p>")
    which = "合并素因子相同的配对" if d["route"] == "union" else "前两项相同的配对"
    call = {"tool": "erdos850", "limit": c["limit"], "cross": c["cross"], "supplement": d["route"]}
    return f'''<div class="metrics">{stats}</div><p>1 ≤ m &lt; n ≤ {r["limit"]:,} · 按前两项分组，覆盖数包含提前排除的配对。未覆盖 n ≥ {r["first_uncovered_n"]:,}。</p>
<aside class="ok"><b>独立复核一致</b>　试除并逐对比较到 K = {r["cross_limit"]:,}，共 {r["direct_pairs"]:,} 对。核对了根数和两项、三项清单，不含附加推导。</aside>
<h3>{which}</h3>{table}<details><summary>输入、计划与工具调用</summary>
<p>筛根数 → 分组比较 → 独立试除 → 附加路线检查。工具只记录计算事实。</p>{pretty(call)}{pretty(r)}</details>'''


def audit_card(d):
    a = d["audit"]
    return f'''<article><div class="split"><h2>{"本地规则自检" if a["kind"] == "preset_rules" else "Agent 自审"}</h2><span class="pill">{STATUS[a["kind"]]}</span></div>
<p>{h(a["finding"])}</p><b>为何卡住</b><p>{h(a["blocker"])}</p><b>尚待解决</b><p>{h(a["question"])}</p>
<small>规则自检、模型意见或多模型一致均不能证明命题。</small></article>'''


def controls(app, book, csrf):
    d = book["turns"][-1]
    decision = d["human"]["decision"]
    notes = "".join(f'<p>评论 {i}　{h(s)}</p>' for i, s in enumerate(d["comments"],1))
    status = lab.DECISIONS[decision]
    body = f'<h2>人工审查</h2><p>{status}　{h(d["human"]["note"])}</p>{notes}'
    if book["stop"]:
        return body+f'<aside>已停止 · {h(book["stop"])}<br>{h(book.get("stop_note", ""))}</aside>'
    if decision == "pending":
        body += f'''<form method="post" action="/review">{csrf}
<label>审查意见<input name="note" maxlength="360" placeholder="核对证据，指出下一步应检查什么"></label>
<small>评论、保留或拒绝请填写意见。单行最多 360 字节，每轮最多 3 条评论。</small>
<div class="buttons"><button name="decision" value="comment" class="sub">仅评论</button>
<button name="decision" value="keep">保留</button><button name="decision" value="reject" class="sub">拒绝</button>
<button name="decision" value="stop" class="danger">停止</button></div></form>'''
    else:
        options = lab.available(book)
        if options:
            menu = "".join(f'<option value="{k}">{h(lab.ROUTES[k]["title"])}</option>' for k in options)
            body += f'''<form action="/next" method="post">{csrf}<label>下一条预置路线<select name="mode"><option value="auto">根据反馈选择（本地规则）</option>{menu}</select></label>
<button class="wide">带着摘要继续　→</button></form>'''
        else:
            body += "<p>预置路线已经用完。</p>"
        if app.enabled:
            body += f'''<details><summary>可选模型路线</summary><p>{h(lab.MODEL_NOTICE)}</p>
<form action="/next" method="post">{csrf}{hidden(mode="model")}
<label><input type="checkbox" name="consent" value="send" required> 同意发送本轮所列数据及可能的费用</label><button>请求模型路线和自审</button></form></details>'''
        body += f'<form action="/review" method="post">{csrf}{hidden(decision="stop",note="")}<button class="danger">停止研究</button></form>'
    return body


def show(app, key, book):
    turns = book["turns"]
    d = turns[-1]
    csrf = hidden(csrf=app.token, id=key, revision=book["revision"])
    poly = d["route"] == "poly"
    p = d["preset"]
    mode = ("模型候选 · 未经验证 · "+h(d["model"]["model"]) if d["model"] else "离线 · 预置路线")
    state = ("已停止 · "+book["stop"] if book["stop"] else
             ("待人工审查" if d["human"]["decision"] == "pending" else "等待选择下一轮"))
    feedback = "<details><summary>中断的请求</summary>"+pretty(book["events"])+"</details>" if book["events"] else ""
    for row in lab.summary(book):
        opinion = row["human"]
        feedback += f'''<div class="summary"><b>第 {row["round"]} 轮 · {h(row["title"])}</b>
<p>证据　{h(row["evidence"])}　·　不符记录 {row["counterexamples"]} 条</p>
<p>卡点　{h(row["blocker"])}</p><p>待查　{h(row["open_question"])}</p>
<p>证明记录　{h(autolean.LABEL[turns[row["round"]-1].get("autolean",{}).get("status","not_run")])}
　·　独立模板　{h(certificates.LABEL[turns[row["round"]-1]["certificate"]["status"]])}</p>
<p>人工　{lab.DECISIONS[opinion["decision"]]}　{h(opinion["note"])}　{h(" / ".join(row["comments"]))}</p></div>'''
    prior = "".join(f'<details><summary>第 {i} 轮　{h(t["preset"]["title"])} · {lab.DECISIONS[t["human"]["decision"]]}</summary>'
                    +pretty(t)+"</details>" for i,t in enumerate(turns,1))
    context = ("<details><summary>实际传入本轮的反馈摘要</summary>"+pretty(d["feedback_in"])+"</details>"
               if d["feedback_in"] else "")
    base = turns[0]["trace"]["rounds"][0]["candidate"]
    title = "多项式检查" if poly else f"Erdős #850　/　N={base['limit']}　K={base['cross']}"
    return frame(title, f'''<div class="split heading"><div><span class="kicker">{title}　/　第 {len(turns)} 轮 · 上限 {book["cap"]}</span>
<h1>{h(p["title"])}</h1><p>{mode}　 ·　{h(state)}</p></div><a class="button" href="/export/{key}">导出研究 ZIP　↓</a></div>
<div class="grid report"><div class="stack">
<article><span class="kicker">计算证据　/　非证明</span><h2>{h(d["fact"])}</h2>{result(d)}</article>
<article><h2>解题思路</h2><p>{mode}　/　{h(d["selection"])}</p>{route_info(p)}{context}</article>
<article><h2>失败汇总与未解决问题</h2><p>以下摘要保留每轮的证据和人工决定。继续时作为下一轮输入。局部不符只针对相应路线。</p>{feedback}<a class="button sub" href="/align/from/{key}">用本轮记录分析难点 →</a></article>
</div><div class="stack">{auto_panel(d,csrf,bool(book["stop"]),app.codex_enabled)}{certificate_panel(d,csrf,bool(book["stop"]))}{audit_card(d)}<article class="review">{controls(app,book,csrf)}</article>
{lean_panel(d,csrf,bool(book["stop"]))}</div></div>
<section><h2>完整研究记录</h2><p>{h(turns[0]["trace"]["problem"])}　·　时间为 UTC</p>{prior}</section>
<section>{sources(poly)}{model_info(app) if not poly else ""}</section>''', "/records")


def records(app):
    entries = ""
    for key, b in reversed(app.books.items()):
        d = b["turns"][-1]
        label = b["stop"] or lab.DECISIONS[d["human"]["decision"]]
        entries += f'''<article class="split"><div><span class="kicker">{h(d["created_utc"][:19])} UTC　/　{len(b["turns"])} 轮</span>
<h2><a href="/r/{key}">{h(d["preset"]["title"])}　→</a></h2>
<p>{h(label)} · {h(d["fact"])}</p></div><a href="/export/{key}">导出 ZIP ↓</a></article>'''
    return frame("研究记录", '''<div class="heading"><span class="kicker">本机内存</span><h1>研究记录</h1>
<p>仅保留最近建立的 10 次研究。关闭服务后清空，请及时导出 ZIP。</p></div>''' +
                 (entries or '<article>暂无记录。<a href="/">开始一次搜索 →</a></article>'), "/records")
