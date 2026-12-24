"""Loopback research desk. Native forms only, no third-party content."""
import io
import json
import os
import secrets
import zipfile

from . import campaign as c, gateway, leancheck, local_model
from .embedding import WEIGHTS
from .memory import KINDS, clip
from .guard import require, fields
from .views import h, hidden, frame


def button(text,value,cls=""):
    return f'<button class="{cls}" name="op" value="{value}">{h(text)}</button>'


def banner(app):
    server=app.campaigns()
    count=app.store().stats()
    enabled=app.codex_enabled
    api=app.enabled and bool(os.getenv("OPENAI_API_KEY","").strip())
    if enabled and not app.login_note:
        app.login_note=gateway.status()
    login=(app.login_note.replace("还需测试推理连接。","") if "codex" in app.probes else app.login_note) if enabled else "未启用。请用随包的订阅启动器。"
    def probe(mode):
        text=app.probes.get(mode)
        btn="测试订阅连接" if mode=="codex" else "测试 API · 单独计费"
        msg=('<aside class="'+('ok' if text[0] else '')+'">'+h(text[1])+'</aside>') if text else ""
        return msg+'<form action="/research" method="post">'+hidden(csrf=app.token,backend=mode)+button(btn,"probe","sub")+'</form>'
    code=probe("codex") if enabled else ""
    api_note="API 未开启。无需在网页填写密钥。" if not api else "已从环境读取密钥。模型为 "+h(gateway.api_model())+"。"
    checks=[("本地模型",local_model.available()),("Lean 4",leancheck.binary() not in (None,"shim")),("嵌入模型",WEIGHTS.is_file())]
    badges=''.join(f'<span class="device"><i class="{"yes" if ok else "no"}"></i>{n}　{"已安装" if ok else "缺失"}</span>' for n,ok in checks)
    return f'''<section class="connect"><div class="split"><div class="kicker">模型连接</div><span class="pill">本机服务</span></div>
    <h2>ChatGPT 订阅</h2><p>{h(login)}</p>{code}
    <small>测试会向所选服务发送一道加法题。订阅通过官方 Codex 客户端使用，不读取或显示登录凭据。</small>
    <details><summary>OpenAI API · 单独计费</summary><p>{api_note}</p>{probe("api") if api else ""}</details>
    <div class="devices">{badges}</div></section>
    <section><div class="split"><h2>研究记忆</h2><a href="/align">检索笔记 ↗</a></div>
    <div class="statline"><div><b>{count["total"]}</b>笔记</div><div><b>{count["counts"].get("failure",0)}</b>失败</div>
    <div><b>{count["counts"].get("progress",0)}</b>推进</div><div><b>{count["pending"]}</b>待索引</div></div>
    <p>每步自动存入本机。向量检索使用行动前的状态，结论只供下一步参考。</p>
    {('<form action="/research" method="post">'+hidden(csrf=app.token)+button("补算待索引笔记","index","sub")+'</form>') if count["pending"] else ""}
    </section>'''


def home(app):
    cs=app.campaigns()
    existing=cs.recent()
    api=app.enabled and bool(os.getenv("OPENAI_API_KEY","").strip())
    modes="".join(f'<option value="{k}"{" disabled" if ((k=="api" and not api) or (k=="codex" and not app.codex_enabled)) else ""}>{h(name)}</option>'
                  for k,name in gateway.NAMES.items())
    cards=""
    for r in existing:
        s=cs.get(r["id"])
        cards+=f'''<a class="recordrow" href="/research/{s["id"]}"><div><small>{c.TOPICS[s["topic"]]}　·　{h(gateway.NAMES[s["backend"]])}　·　第 {s["seq"]} 步</small>
        <b>{h(clip(s["problem"],160))}</b></div><span class="pill">{c.STATE[s["status"]]}</span></a>'''
    if not cards:
        cards="<p>新任务会保存在这里。关闭网页不会停止正在运行的本机任务。</p>"
    box=f'''<section class="create"><div class="kicker">新建任务</div><h2>选择一个研究起点</h2>
    <form method="post" action="/research" autocomplete="off">{hidden(csrf=app.token)}
    <div class="topics">
    <label><input type="radio" name="topic" value="poly" checked><b>多项式</b><small>Lean 验证</small></label>
    <label><input type="radio" name="topic" value="erdos"><b>Erdős #850</b><small>分段搜索</small></label>
    <label><input type="radio" name="topic" value="free"><b>自由问题</b><small>研究对话</small></label></div>
    <div class="task-poly"><div class="cols"><label>等式左侧<input name="left" maxlength="192" value="(x+1)^2"></label>
    <label>等式右侧<input name="right" maxlength="192" value="x^2+2*x+1"></label></div>
    <small>有理数上的恒等式。若不成立，尝试寻找并核验反例。</small></div>
    <div class="task-erdos"><p>{h(c.QUESTION)}</p><small>依次计算五个范围，再逐对交给 Lean 检查。每个目标最多五次策略尝试。</small></div>
    <div class="task-free"><label>题目或当前卡点<textarea name="problem" rows="4" maxlength="900">两个连续函数在子集 S 上相等，什么时候可以推出处处相等？</textarea></label>
    <small>限 900 UTF-8 字节。本地模式提供最多三个结构候选，订阅或对话协作可给出自由推导。自由推导不授予证明状态。</small></div>
    <label>推理方式<select name="backend">{modes}</select></label>
    <div class="cols"><label>最多步数<input name="steps" type="number" min="1" max="120" value="12" required></label>
    <label>运行分钟数<input name="minutes" type="number" min="1" max="480" value="30" required></label></div>
    <p class="task-help">订阅和 API 各自最多 24 步，每步至多一次外部请求。连接失败即暂停，不会自动换服务。</p>
    <div class="remote-note"><label class="ack"><input name="consent" type="checkbox" value="yes"> 仅当我选择联网模式时，同意在上述预算内发送本题、补充、该任务历史和工具反馈。API 模式单独计费。</label>
    <label class="ack"><input name="shared" type="checkbox" value="yes"> 另允许发送检索到的历史笔记摘要和相邻记录。默认只在本机查看。</label></div>
    {button("开始研究　→","begin","wide")}</form></section>'''
    body=f'''<div class="desk"><div class="heading"><div class="kicker">MATH AGENT　 /　 1.0</div>
    <h1>研究工作台</h1><p>提出问题，逐步验证，把每次尝试留给下一轮。</p></div>
    <div class="grid deskgrid">{box}<div class="stack">{banner(app)}</div></div>
    <section><div class="split"><h2>最近任务</h2><small>按最近更新排序 · 最多 14 条</small></div>{cards}</section></div>'''
    return frame("研究工作台",body,"/research")


def show_turn(row):
    choice=row["decision"]
    req=row["request"]
    matches=""
    for ref in req["matches"]:
        neighbors="".join(f'<a href="/align/{n["id"]}">N{n["id"]:06d}</a> ' for n in ref["adjacent"])
        matches+=f'''<p><a href="/align/{ref["id"]}">N{ref["id"]:06d}</a> · {KINDS[ref["kind"]]} · {ref["score"]:.3f}　{h(ref["outcome"])}</p>
        <small>关联笔记　{neighbors or "无"}</small>'''
    remark=""
    if req["matches"] and not req["payload"]["memory"]:
        remark="仅本机显示，未发送给外部模型。"
    if req["warning"]:remark=req["warning"]
    reasoning=""
    if row["backend"] in ("manual","codex","api") and req["tool"]!="scan":
        reasoning=f'<p><b>本步建议</b>　{h(choice["idea"])}</p><p><b>条件与风险</b>　{h(choice["risk"])}</p><p><b>后续检查</b>　{h(choice["next"])}</p>'
    note=row["note"]
    return f'''<article class="turn"><div class="split"><span class="kicker">第 {row["seq"]:02d} 步　/　{h(row["basis"])}</span>
    <a class="pill" href="/align/{note}">N{note:06d} ↗</a></div><h3>{h(choice["action"])}　·　{KINDS[row["kind"]]}</h3>
    {reasoning}<p>{h(row["outcome"])}</p><small>{h(row["scope"])}</small>
    <details><summary>检索记录 · {len(req["matches"])} 条</summary><p>{h(remark)}</p>{matches}
    <pre>{h(json.dumps(req["inputs"],ensure_ascii=False,indent=2))}</pre></details>
    <details><summary>工具证据与实际输入</summary><pre>{h(json.dumps(row["evidence"],ensure_ascii=False,indent=2))}</pre>
    <pre>{h(json.dumps(req["payload"],ensure_ascii=False,indent=2))}</pre></details></article>'''


def detail(app,key):
    cs=app.campaigns()
    s=cs.get(key)
    rev=s["revision"]
    token=hidden(csrf=app.token,id=key,revision=rev)
    status=s["status"]
    kind=s["topic"]
    backend=s["backend"]
    def form(body):
        return '<form action="/research" method="post">'+token+body+'</form>'
    controls=""
    reply=""
    if status=="running":
        controls=form('<div class="buttons">'+button("暂停","pause","sub")+button("停止","stop","danger")+'</div>')
        controls+='<p><small>页面每 4 秒更新。正在执行的步骤可能需要一点时间才能停止。</small></p>'
        if cs.signal and cs.active==key:controls+="<aside>正在结束当前步骤。</aside>"
    elif status not in c.END:
        if status=="waiting" and s["request"]:
            p=s["request"]["payload"]
            direct=""
            if kind!="free":
                direct=form('<label>直接选择一个动作<select name="reply">'+''.join(f'<option value="{h(a)}">{h(a)}</option>' for a in p["actions"])+'</select></label>'+button("执行所选动作","reply","sub"))
            reply=f'''<section><h2>与当前对话协作</h2>
            <p>把本页链接发给能操作本机的工作对话，或将下方提示词复制到 ChatGPT。提示词包含检索摘要，复制前请核对。</p>
            <details><summary>查看可复制的完整提示词</summary><textarea readonly rows="9">{h(gateway.handoff(p))}</textarea></details>'''
            reply+=form('<label>粘贴模型返回的 JSON<textarea rows="4" name="reply" required placeholder="可直接粘贴包含四个字段的回复"></textarea></label>'+button("提交回复并继续","reply","wide"))+direct+'</section>'
        consent=""
        if backend in gateway.REMOTE:
            consent='<label class="ack"><input type="checkbox" name="consent" value="yes" required> 同意继续向 '+h(gateway.NAMES[backend])+' 发送本任务信息'+("及历史笔记摘要" if s["shared"] else "，不附历史库摘要")+'。请求计入预算。</label>'
        budget='<label>增加步数<select name="extra"><option value="0">沿用剩余预算</option><option value="1">再加 1 步</option><option value="5">再加 5 步</option><option value="12">再加 12 步</option></select></label>'
        if status=="limit" or (backend in gateway.REMOTE and s["calls"]>=s["steps"]):
            budget=budget.replace('value="1"','value="1" selected')
        controls=form('<label>补充条件或继续追问<input name="guidance" maxlength="300" placeholder="选填 · 仅影响后续步骤"></label>'+budget+consent+button("继续研究","resume","wide"))
        controls+=form('<div class="buttons">'+(button("改为对话协作","manual","sub") if backend!="manual" else "")+
                       (button("改为本地","local","sub") if backend!="local" else "")+button("停止任务","stop","danger")+'</div>')
    progress=""
    if kind=="erdos":
        progress=f'<p>搜索边界　{int(s["bound"]):,}<br>Lean 排除　{len(s["verified_pairs"])} 对<br>等待检查　{len(s["pending"])} 对<br>未能核验　{len(s["unverified_pairs"])} 对</p>'
    if s["message"]:
        progress+='<aside>'+h(s["message"])+'</aside>'
    if s.get("reviews"):
        controls+='<section><h2>人工复核</h2>'+''.join('<p><a href="/align/'+str(r["note"])+'">第 '+str(r["seq"])+' 步 · '+KINDS[r["kind"]]+'</a>　'+h(r["text"])+'</p>' for r in s["reviews"][-5:])+'</section>'
    if kind=="free" and status!="running" and s["seq"]>0 and s.get("reviewed")!=s["seq"]:
        controls+='<section><h2>复核最近一步</h2><p>确认后才会加入可检索的经验库。已有建议保持待核对状态。</p>'+form(
            '<label>复核结论<select name="kind"><option value="failure">失败</option><option value="progress">推进</option></select></label>'
            '<label>原因与适用条件<input name="note" required maxlength="600"></label>'+button("保存复核","assess","sub"))+'</section>'
    rows=c.records(cs.store,key,18)
    cards="".join(show_turn(t) for t in rows)
    if not cards:
        cards='<section><h2>等待第一步</h2><p>只显示已完成的操作。模型建议、计算和 Lean 核验会分别标注。</p></section>'
    controls=f'''<section class="runstate"><div class="split"><h2>任务状态</h2><span class="pill">{c.STATE[status]}</span></div>
    <p>{h(gateway.NAMES[backend])}　{h(s["api_model"])}</p>
    <progress value="{s["seq"]}" max="{s["steps"]}"></progress><div class="split"><b>{s["seq"]} / {s["steps"]} 步</b>
    <small>{s["calls"]} 次外部请求</small></div><p>已用 {s["spent"]:.1f} 秒　/　预算 {s["minutes"]} 分钟</p>{progress}{controls}</section>'''
    if s["instructions"]:
        controls+='<section><h2>补充记录</h2>'+''.join('<p>第 '+str(r["after"])+' 步后　'+h(r["text"])+'</p>' for r in s["instructions"][-5:])+'</section>'
    body=f'''<div class="desk"><div class="split"><a href="/research">← 研究工作台</a><a href="/research/{key}/export">导出研究记录 ↓</a></div>
    <div class="heading"><div class="kicker">{c.TOPICS[kind]}</div><h1 class="question">{h(s["problem"])}</h1></div>
    <div class="grid rungrid"><div class="stack">{controls}</div><div class="stack">{reply}<div class="split"><h2>研究过程</h2>
    <small>最新在前　·　显示最近 18 步</small></div>{cards}</div></div></div>'''
    page=frame("任务详情",body,"/research")
    return page.replace("</head>",'<meta http-equiv="refresh" content="4"></head>') if status=="running" else page


def export(store,key):
    state=c.load(store,key)
    data=c.records(store,key)[::-1]
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("research.json",json.dumps({"state":state,"steps":data},ensure_ascii=False,indent=2))
        summary=["# Math Agent · 研究记录","    "+state["problem"],"任务状态　"+c.STATE[state["status"]]]
        for row in data:
            summary+=["## 第 %d 步"%row["seq"],"    "+row["outcome"],"    "+row["scope"]]
            e=row["evidence"]
            if e.get("status")=="checked" and e.get("proof"):
                z.writestr("check-%03d.lean"%row["seq"],e["proof"])
        z.writestr("summary.md","\n\n".join(summary)+"\n")
    return out.getvalue()


def post(app,p):
    from .web import insist,decimal
    token=p.pop("csrf","")
    insist(token.isascii() and secrets.compare_digest(token,app.token),403)
    op=p.pop("op","")
    cs=app.campaigns()
    def remote(backend):
        insist((backend=="codex" and app.codex_enabled) or (backend=="api" and app.enabled),403)
        if backend=="api":gateway.responses.configured()
    if op=="probe":
        fields(p,("backend",))
        backend=p["backend"]
        remote(backend)
        insist(cs.active is None,503)
        app.probes[backend]=app.job(lambda:gateway.probe(backend),52)
        return "/research"
    if op=="index":
        fields(p,())
        insist(cs.active is None,503)
        require(app.job(lambda:cs.store.index(24),35),"请先检查嵌入模型的安装。")
        return "/research"
    if op=="begin":
        consent=p.pop("consent","")
        shared=p.pop("shared","")
        fields(p,("topic","problem","left","right","backend","steps","minutes"))
        backend=p["backend"]
        if backend in gateway.REMOTE:
            remote(backend)
            insist(consent=="yes",403)
        p["problem"]=" ".join(p["problem"].splitlines())
        p["steps"]=decimal(p["steps"],1,c.CAP)
        p["minutes"]=decimal(p["minutes"],1,480)
        key=cs.begin(c.new(**p,shared=shared=="yes" and backend in gateway.REMOTE))
        return "/research/"+key
    key=p.pop("id","")
    rev=decimal(p.pop("revision",""),0,99999)
    s=cs.get(key)
    if op=="assess":
        fields(p,("kind","note"))
        cs.review(key,rev,p["kind"],p["note"])
    elif op in ("pause","stop"):
        fields(p,())
        cs.control(key,rev,"paused" if op=="pause" else "stopped")
    elif op=="resume":
        consent=p.pop("consent","")
        fields(p,("guidance","extra"))
        if s["backend"] in gateway.REMOTE:
            remote(s["backend"])
            insist(consent=="yes",403)
        cs.start(key,rev,guidance=p["guidance"],extra=decimal(p["extra"],0,12))
    elif op=="reply":
        fields(p,("reply",))
        require(p["reply"].strip(),"请提供模型回复。")
        cs.start(key,rev,reply=p["reply"])
    elif op in ("local","manual"):
        fields(p,())
        cs.start(key,rev,backend=op,extra=1 if s["status"]=="limit" else 0)
    else:
        raise Fault("未知操作。")
    return "/research/"+key
