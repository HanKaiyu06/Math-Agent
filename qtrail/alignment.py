"""Conservative, local, pre-action bottleneck representation and recall."""
import argparse
import json
import sys
from . import local_model, prompt_model as pm
from .guard import Fault, bounded, fields, pack, require, unpack, unsecret
from .memory import Store, clip, digest, _dot

FRAMES = json.loads(pm.template("frames.json"))
VIEWS = json.loads(pm.template("views.json"))
SIGNALS = json.loads(pm.template("signals.json"))
WEIGHTS = {"gap": .60, "structure": .25, "failure": .15}
FAILURES = ["缺少前提", "信息丢失", "量词不当", "方向错误", "反例", "归纳不闭合", "运行异常", "原因未明"]
LIMITS = dict(problem=900, state=380, goal=320, attempt=340, diagnostic=420)


def clean(**values):
    for k, v in values.items():
        if k == "problem" or v != "":
            bounded(v, LIMITS[k])
    return {k:v for k,v in values.items() if v}


def shortlist(store, native):
    # Only observations available at decision time. Never feed the new outcome back.
    text = " ".join(native[k] for k in ("goal","problem","state") if native.get(k))
    keys = list(SIGNALS)
    anchors = store.vectors([FRAMES[k]["anchor"] for k in keys])
    vec = store.vectors([clip(text, 1500)],persist=False)[0]
    rows = []
    for k,v in zip(keys,anchors):
        sim = _dot(vec,v)
        signal = all(any(cue in text for cue in group) for group in SIGNALS[k])
        rows.append(dict(frame=k, cosine=round(sim,5), signal=signal,
                         score=round(sim + (.12 if signal else 0),5)))
    return sorted(rows, key=lambda x:-x["score"])[:3]


def projections(frame, confirm, tentative):
    if confirm:
        require(confirm in FRAMES[frame]["views"], "确认的条件与当前结构不匹配。请先选择对应结构。")
    rows = []
    for key in FRAMES[frame]["views"]:
        field, relation, assumption, claim = VIEWS[key]
        declared = key == confirm
        status = "Analogy" if tentative else relation if declared else "Conditional"
        rows.append(dict(id=key, field=field, status=status, requires=assumption,
                         declared=declared, rule=claim, relation_if_applicable=relation, verified=False))
    return rows


def analyze(store, problem, state="", goal="", attempt="", diagnostic="", frame="auto", confirm=""):
    native = clean(problem=problem,state=state,goal=goal,attempt=attempt,diagnostic=diagnostic)
    require(frame=="auto" or frame in FRAMES)
    require(not confirm or frame not in ("auto","unknown"),"要声明条件，请手动选择对应的结构。")
    auto = frame=="auto"
    ranking, model_vote, review = [], None, None
    if auto:
        ranking = shortlist(store,native)
        top = ranking[0]
        if top["cosine"] < (.35 if top["signal"] else .55):
            frame = "unknown"
        else:
            opts = {FRAMES[r["frame"]]["name"]:r["frame"] for r in ranking}
            opts["暂不对齐"] = "unknown"
            interest = {x:FRAMES[k]["anchor"] for x,k in opts.items()}
            extra = {k:v for k,v in native.items() if k!="problem"}
            question = {"问题":problem}
            if extra:
                question["先前记录"] = extra
            vote = pm.choose("01_extract.txt",{**question,"候选":interest},list(opts))
            model_vote = opts[vote]
            frame = top["frame"] if model_vote!="unknown" else "unknown"
            if frame!="unknown":
                review = pm.choose("02_review.txt",{**question,"候选":FRAMES[frame]["structure"]},
                                   ["相符","类比","拒绝"])
                if review == "拒绝":
                    frame = "unknown"
    tentative = auto and frame!="unknown" and (model_vote!=frame or review!="相符")
    views = projections(frame,confirm,tentative)
    spec = FRAMES[frame]
    failure_tag = None
    if diagnostic and auto:
        failure_tag = pm.choose("03_failure.txt",{"旧尝试":attempt,"诊断":diagnostic,"类别":FAILURES},FAILURES)
    # A tentative schema is a recall hypothesis. No conditional theorem enters the key.
    raw = " ".join(x for x in (state or problem,goal) if x)
    key = dict(gap=clip(spec["gap"] or goal or problem,1100),
               structure=clip(" ".join(x for x in (spec["structure"], raw) if x),1100))
    if confirm:
        key["structure"] = clip(VIEWS[confirm][2]+"。"+key["structure"],1100)
    if diagnostic:
        key["failure"] = diagnostic
    return dict(native=native, frame=frame, name=spec["name"], source="auto" if auto else "manual",
                status="未对齐" if frame=="unknown" else "仅类比" if tentative else "候选结构",
                abstract=spec["structure"], gap=spec["gap"], next_check=spec["test"], views=views,
                ranking=ranking, model_vote=model_vote, review=review, failure_tag=failure_tag,
                inputs=key, verified=False, prompt_sha=pm.version(), encoder=store.model,
                model=local_model.MODEL if model_vote is not None or failure_tag else None)


def score(a,b):
    shared = {k:v for k,v in WEIGHTS.items() if k in a and k in b}
    require("gap" in shared and "structure" in shared)
    total = sum(shared.values())
    parts = {k:_dot(a[k],b[k]) for k in shared}
    return sum(shared[k]*sim for k,sim in parts.items())/total, parts


def embed(store,key,persist=False):
    return dict(zip(key,store.vectors(list(key.values()),persist=persist)))


def recall(store, query, k=3, omit=None):
    require(1<=k<=8)
    return store.search(query["structure"],query["gap"],k=k,failure=query.get("failure",""),
                        scorer=score,exclude_id=omit)


def archive(store, result, kind, outcome="", ref=0):
    require(kind in {"open","progress","failure"})
    require(type(ref) is int and 0<=ref<=999999999)
    if kind!="open" or outcome:
        bounded(outcome,900)
    native, inputs = result["native"],result["inputs"]
    event = digest(pack([result,kind,outcome,ref]).decode())
    if ref:
        store.get(ref)
    embed(store,inputs,persist=True)
    return store.add(event,"alignment",kind,native["problem"],inputs["structure"],inputs["gap"],
                     native.get("attempt","未提供尝试"),outcome or "仍待研究",
                     result["status"]+" · "+result["name"]+"。适用条件须另查。","用户记录 · 未经形式验证",
                     evidence={"alignment":result},links=[(ref,"ref")] if ref else [],
                     prior_failure=inputs.get("failure",""))


def research_prompt(native):
    """No retrieved notes or new results in the extraction call."""
    request_id=digest(pack(native).decode())[:16]
    return (pm.template("research.txt")+"\n\n本次只做检索前的整理。请令 transfer 为空数组。"
            "在输出最外层增加字段 input_id，逐字复制输入里的编号。\n"+
            json.dumps({"input_id":request_id,"native":native},ensure_ascii=False))


def transfer_prompt(result,found):
    context={"native":result["native"],"frozen_inputs":result["inputs"],"references":found}
    return pm.template("transfer.txt")+"\n\n"+json.dumps(context,ensure_ascii=False,indent=2)


def from_proposal(store,native,raw):
    # Bounds and provenance checks only. No model claim can confer proof status.
    data=unpack(raw,16384)
    require(type(data) is dict and data.get("verified") is False and data.get("transfer")==[],
            "提议必须未核验，且未使用检索笔记。")
    require(data.get("input_id")==digest(pack(native).decode())[:16],"提议与原题编号不一致。")
    unsecret(pack(data).decode())
    values=data.get("embedding")
    fields(values,WEIGHTS)
    for k,v in values.items():
        if k=="failure" and v is None: continue
        bounded(v,480)
        require(len(v)<=120,"每个向量文本限 120 字。")
    require(values["failure"] is None or native.get("diagnostic"),"没有先前诊断，不能构造失败向量。")
    result=analyze(store,**native,frame="unknown")
    result.update(source="proposal",status="外部提议 · 待核对",name="自定义难点",
                  abstract=values["structure"],gap=values["gap"],proposal=data,
                  inputs={k:clip(v,480) for k,v in values.items() if v is not None})
    return result


def run(store, *, kind="", outcome="", ref=0, proposal=None, **kwargs):
    require(kind or not (outcome or ref),"填写结果或关联编号时，请先选保存类型。")
    if proposal is None:
        result = analyze(store,**kwargs)
    else:
        require(kwargs.pop("frame","auto")=="auto" and not kwargs.pop("confirm",""),
                "导入提议时不能声明数学视角。")
        result = from_proposal(store,clean(**kwargs),proposal)
    # Retrieval runs before any write, including when this is the first recorded example.
    found = recall(store,result["inputs"])
    nid = archive(store,result,kind,outcome,ref) if kind else None
    return dict(alignment=result, matches=found, note_id=nid)


def main(argv):
    p=argparse.ArgumentParser(description="本地数学结构对齐和研究笔记检索")
    for field in LIMITS:
        p.add_argument("--"+field,required=field=="problem",default="")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--prompt",action="store_true",help="生成不含历史答案的研究提示词")
    mode.add_argument("--proposal-stdin",action="store_true",help="从标准输入读取待核对的 JSON 提议")
    p.add_argument("--transfer",action="store_true",help="检索后输出只读的经验迁移提示词")
    p.add_argument("--frame",choices=["auto",*FRAMES],default="auto")
    p.add_argument("--confirm",choices=list(VIEWS),default="")
    p.add_argument("--save",dest="kind",choices=["progress","failure","open"],default="")
    p.add_argument("--outcome",default="")
    p.add_argument("--ref",type=int,default=0)
    args=p.parse_args(argv)
    settings=vars(args)
    emit=settings.pop("prompt")
    use_proposal=settings.pop("proposal_stdin")
    transfer=settings.pop("transfer")
    store=None
    try:
        if emit:
            require(not any((transfer,args.kind,args.ref,args.outcome,args.confirm,args.frame!="auto")),
                    "提取阶段只接受原题与事前信息。")
            print(research_prompt(clean(**{k:settings[k] for k in LIMITS})))
            return 0
        if use_proposal:
            settings["proposal"]=sys.stdin.buffer.read(16385)
        store=Store()
        result=run(store,**settings)
        if transfer:
            result["transfer_prompt"]=transfer_prompt(result["alignment"],result["matches"])
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    except Fault as e:
        print(str(e),file=sys.stderr)
        return 2
    finally:
        if store is not None: store.close()
