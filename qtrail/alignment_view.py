"""Local research workbench. No generated HTML, code or navigation from a model."""
import json
from .alignment import FRAMES, VIEWS, research_prompt, transfer_prompt
from .memory import KINDS, LINKS
from .views import frame, h, hidden

STATUS={"Equivalent":"等价","Necessary":"必要","Sufficient":"充分","Conditional":"有待核对","Analogy":"类比"}
EXAMPLE="矩阵的每行只保存一个元素频数表。两矩阵的这些表相同，可否推出每个条目相同？"


def option(key,title,selected):
    pick=" selected" if key==selected else ""
    return f'<option value="{h(key)}"{pick}>{h(title)}</option>'


def form(token,previous=None):
    native=previous["native"] if previous else {"problem":EXAMPLE}
    current=previous["frame"] if previous and previous["source"]=="manual" else "auto"
    options=option("auto","自动识别",current)+"".join(option(k,v["name"],current) for k,v in FRAMES.items())
    confirmed=next((v["id"] for v in previous["views"] if v["declared"]),"") if previous else ""
    choices=option("","未确认任何额外条件",confirmed)+"".join(
        option(k,v[0]+" · "+v[2],confirmed) for k,v in VIEWS.items())
    def field(name,label,placeholder):
        required=" required" if name=="problem" else ""
        return f'<label>{label}<input name="{name}" value="{h(native.get(name,""))}" placeholder="{h(placeholder)}"{required}></label>'
    return f'''<section><div class="kicker">01　/　研究现场</div><h2>哪一步还推不出来？</h2>
    <form method="post" action="/align" autocomplete="off">{hidden(csrf=token)}
    {field("problem","原题","保留量词与定义域，限 900 UTF-8 字节")}
    {field("state","已知条件","选填 · 只写可靠的条件或上一步结果")}
    {field("goal","当前目标","选填 · 例如证明每一列的值都相同")}
    <details{" open" if native.get("attempt") or native.get("diagnostic") else ""}><summary>上次尝试和失败诊断</summary>
    {field("attempt","已经试过的步骤","选填 · 记录一次具体尝试")}
    {field("diagnostic","本轮开始前已知的失败原因","选填 · 没有依据时留空")}</details>
    <details{" open" if current!="auto" else ""}><summary>手动调整结构和前提</summary>
    <label>结构<select name="frame">{options}</select></label>
    <label>我已核对下列前提和目标<select name="confirm">{choices}</select></label>
    <small>仅在手动选择对应结构后声明。模型不会自动确认数学前提。</small></details>
    <details><summary>把这次尝试存入本地笔记</summary>
    <label>处理方式<select name="kind"><option value="">只检索，不保存笔记</option>
    <option value="open">待解</option><option value="progress">有推进</option><option value="failure">失败</option></select></label>
    {field("outcome","本次结果与原因","推进和失败必填 · 不进入本次向量")}
    <label>曾参考的笔记编号<input type="number" name="ref" min="1" max="999999999" placeholder="选填 · 例如 2"></label>
    <small>保存后在 .research 中保留明文和本地向量。只搜索已标记为有推进或失败的记录。</small></details>
    <button class="wide">分析难点并检索经验</button><p class="fine">本机计算 · 预览不写入题面 · 仅保存时建立笔记</p>
    </form></section>'''


def history(store):
    notes=store.list(12) if store is not None else []
    body="".join(f'<p><a href="/align/{n["id"]}">N{n["id"]:06d} · {KINDS[n["kind"]]}　{h(n["title"])}</a></p>'
                 for n in notes)
    return '<section><div class="kicker">本地笔记</div><h2>最近保存</h2>'+(
        body or '<p>还没有笔记。可以先保存一条失败记录，再查询另一个问题，查看是否遇到了同一种障碍。</p>')+'</section>'


def linked(n):
    return f'<a href="/align/{n["id"]}">N{n["id"]:06d} · {h(n["title"])}</a>'


def references(matches):
    html='<section><div class="kicker">03　/　历史检索</div><h2>先前经验</h2>'
    for group,rows in matches.items():
        html+=f'<h3>{KINDS[group]} · {len(rows)} 条</h3>'
        if not rows:
            html+='<p>暂无可比较的已索引笔记。</p>'
        for n in rows:
            html+=f'<p>{linked(n)}　{n["score"]:.3f}</p><p>{h(n["outcome"])}</p><small>{h(n["scope"])}</small>'
            for adj in n["neighbors"]:
                html+=f'<p>↳ {LINKS[adj["rel"]]}　{linked(adj)}</p>'
    return html+'<small>分数是加权余弦相似度。邻居只沿已记录的关系展开一跳。</small></section>'


def render_result(bundle):
    a=bundle["alignment"]
    vote=FRAMES[a["model_vote"]]["name"] if a["model_vote"] else "未调用"
    header=f'''<section><div class="split"><span class="kicker">02　/　结构与卡点</span><span class="pill">{h(a["status"])}</span></div>
    <h2>{h(a["name"])}</h2><p>{h(a["abstract"])}</p><b>{h(a["gap"] or "保留原始表述")}</b>
    <aside><b>下一步检查</b><p>{h(a["next_check"])}</p></aside>
    <p>模型提议　{h(vote)}　·　复核　{h(a["review"] or "未执行")}</p>'''
    if a["model_vote"] and a["model_vote"]!=a["frame"]:
        header+='<p>存在判断分歧。请检查候选与原题的对应关系，必要时手动修正。</p>'
    if a["failure_tag"]:
        header+=f'<p>上次失败的候选归因　{h(a["failure_tag"])}。仍以原始记录为准。</p>'
    header+='<h3>可考虑的数学语言</h3><small>以下规则只在各自的适用范围内成立。这里未进行 Lean 核验。</small>'
    for v in a["views"]:
        condition="用户已声明" if v["declared"] else "需要确认"
        header+=f'''<details><summary>{h(v["field"])}　·　{STATUS[v["status"]]}</summary>
        <p>{condition}　{h(v["requires"])}</p><p>{h(v["rule"])}</p></details>'''
    header+='<h3>实际向量输入</h3>'
    for key,label in (("gap","难点"),("structure","结构"),("failure","先前失败")):
        header+=f'<p><b>{label}</b>　{h(a["inputs"].get(key,"未提供，跳过该通道"))}</p>'
    header+='<details><summary>完整分类记录与提示词版本</summary><pre>'+h(json.dumps(a,ensure_ascii=False,indent=2))+'</pre></details></section>'
    prepared=transfer_prompt(a,bundle["matches"])
    extraction=research_prompt(a["native"])
    return header+references(bundle["matches"])+'''<section><h2>下一轮研究提示词</h2>
    <p>第一段只含本题与事前记录。第二段使用页面上已生成的向量输入和召回笔记。复制前请检查私人内容，应用不会自动发送。</p>
    <details><summary>提取难点 · 无检索结果</summary><pre>'''+h(extraction)+'''</pre></details>
    <details><summary>经验迁移 · 有检索结果</summary><pre>'''+h(prepared)+'</pre></details></section>'


def page(token,store=None,bundle=None,draft=None):
    prev=bundle["alignment"] if bundle else draft
    title='''<div class="heading"><div class="kicker">研究笔记　 /　 本地检索</div><h1>难点对齐</h1>
    <p>保留原题，比较已知与目标之间缺少的关系。检索建议需要回到原题逐项核对。</p></div>'''
    intro='''<section class="illustration"><div class="kicker">示例　 /　 从记录恢复对象</div>
    <h2>频数表一样，矩阵一定一样吗？</h2><p>把一行里的两个元素对调。频数表没有变，指定位置上的数却可能变了。</p>
    <p>可以把这个困难写成一个可检验的问题。观测 f 相同的两个对象，目标 g 也一定相同吗？若没有线性前提，就不能直接套用核包含判据。</p></section>
    <section><h2>比对哪些信息？</h2><p>难点占 60%，结构占 25%，已有失败诊断占 15%。缺少失败诊断时，前两项按比例重新分配权重。</p>
    <p>推进与失败分栏展示。你可以先预览，再纠正结构、补充结果并保存。</p></section>'''
    if draft:
        title+='<aside>已带入最近一轮的简要信息，长字段会截短。请核对已知条件、目标与诊断后再运行。尚未保存笔记。</aside>'
        intro='<section><h2>本轮记录</h2><p>可以修改本轮信息。上一轮的诊断只用来描述当前起点，记录为推进或失败时，请另填本轮结果。</p></section>'
    left=form(token,prev)+history(store)
    body=title+'<div class="grid align"><div class="stack">'+left+'</div><div class="stack">'+(
         render_result(bundle) if bundle else intro)+'</div></div>'
    return frame("难点对齐",body,"/align")


def note(store,nid):
    n=store.get(nid)
    info=json.loads(n["evidence"]).get("alignment") if n["run"]=="alignment" else None
    body=f'<p><a href="/align">← 继续分析</a></p><section><div class="kicker">N{nid:06d}　/　{KINDS[n["kind"]]}</div>'
    body+='<h2>'+h(info["native"]["problem"] if info else n["title"])+'</h2>'
    for key,label in (("structure","结构"),("gap","难点"),("move","尝试"),("outcome","结果"),("scope","范围"),("basis","依据")):
        body+=f'<p><b>{label}</b>　{h(n[key])}</p>'
    if info:
        body+='<details><summary>保存时的分类、诊断与检索输入</summary><pre>'+h(json.dumps(info,ensure_ascii=False,indent=2))+'</pre></details>'
    for adj in store.neighbors(nid,12):
        body+=f'<p>{LINKS[adj["rel"]]}　{linked(adj)}</p>'
    return frame("本地笔记",body+"</section>","/align")


def from_turn(turn):
    """Copy only the last observed state into an editable draft. Do not save it."""
    from .memory import clip
    from .experience import diagnose
    spec=turn["preset"]
    candidate=turn["trace"]["rounds"][0]["candidate"]
    problem=("比较有理多项式 "+candidate["lhs"]+" 与 "+candidate["rhs"] if turn["route"]=="poly"
             else "Erdős #850 · "+spec["title"]+"。"+spec["idea"])
    draft={"problem":clip(problem,900),"state":clip(turn["fact"],380),
           "goal":clip(turn["audit"]["question"],320),"attempt":clip(spec["idea"],340)}
    lean=turn.get("autolean")
    if lean and lean.get("attempts"):
        step=lean["attempts"][-1]
        label,reason=diagnose(lean["kind"],lean["target"],step)
        draft["problem"]=clip(lean["target"],900)
        draft["attempt"]=clip(step["action"],340)
        draft["state"]=clip(lean["scope"],380)
        draft["goal"]=clip(lean["target"],320)
        if label in ("failure","incident"):
            draft["diagnostic"]=clip(reason,420)
        else:
            draft["state"]=clip(reason,380)
    return {"native":draft,"source":"draft","views":[]}
