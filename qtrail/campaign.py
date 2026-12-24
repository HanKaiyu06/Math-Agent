"""Bounded research sessions. The model cannot provide a theorem, a path, or executable code."""
from datetime import datetime,timezone
import json
import re
import secrets
import threading
import subprocess
import time

from . import alignment, autolean, embedding, local_model, erdos850 as erdos, experience, gateway, lab
from .guard import Fault, bounded, require, pack, unpack
from .memory import clip

TOPICS={"poly":"多项式 · Lean","erdos":"Erdős #850 · 分段实验","free":"自由问题 · 研究对话"}
QUESTION="Erdős #850 正整数情形。是否存在 1 ≤ m < n，使连续三项对应的素因子集合分别相同？本实验最多检查 n ≤ 10000。"
STATE={"running":"运行中","waiting":"等待你的回复","paused":"已暂停","blocked":"需要处理","stopped":"已停止",
       "checked":"Lean 核验通过","bounded":"有限实验完成","limit":"已到预算","finished":"本轮探索结束"}
END={"stopped","checked","bounded","finished"}
CAP=120
REMOTE_CAP=24
STOPS=(500,1500,3000,5000,10000)
SQL="""
CREATE TABLE IF NOT EXISTS campaigns(id TEXT PRIMARY KEY, rev INTEGER, touched INTEGER, state BLOB);
CREATE TABLE IF NOT EXISTS turns(campaign TEXT, seq INTEGER, record BLOB, PRIMARY KEY(campaign,seq));
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def inputs(topic,problem,left,right):
    require(topic in TOPICS)
    if topic=="poly":
        left,right=bounded(left,192),bounded(right,192)
        lab.poly(left,right,[])
        return f"对所有有理数 x，是否有 {left} = {right}？",left,right
    if topic=="erdos":
        return QUESTION,"",""
    return bounded(problem,900),"",""


def new(topic,problem="",left="",right="",backend="local",steps=12,minutes=30,shared=False):
    title,left,right=inputs(topic,problem,left,right)
    require(backend in gateway.NAMES and type(shared) is bool)
    require(type(steps) is int and 1<=steps<=CAP and type(minutes) is int and 1<=minutes<=480)
    if backend in gateway.REMOTE:
        require(steps<=REMOTE_CAP,"联网模式单个任务最多 24 步。")
    return dict(id=secrets.token_hex(12),revision=0,created=now(),topic=topic,problem=title,left=left,right=right,
                backend=backend,steps=steps,minutes=minutes,shared=shared,spent=0,calls=0,seq=0,
                status="paused",message="",last="",last_note=0,diagnostic="",advice="",instructions=[],
                bound=0,pending=[],verified_pairs=[],unverified_pairs=[],lean=None,request=None,
                previous=[],selected=[],preflight=None,avoid=[],error="",api_model=gateway.api_model() if backend=="api" else "")


def save(store,s,record=None):
    s["revision"]+=1
    data=pack(s,680000)
    with store.db() as c:
        cur=c.execute("""INSERT INTO campaigns VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                        rev=excluded.rev,touched=excluded.touched,state=excluded.state
                        WHERE campaigns.rev=excluded.rev-1""",(s["id"],s["revision"],time.time_ns(),data))
        require(cur.rowcount==1,"任务已在另一个窗口更新，请重新加载。")
        if record is not None:
            c.execute("INSERT INTO turns VALUES (?,?,?)",(s["id"],s["seq"],pack(record,175000)))


def load(store,key):
    require(re.fullmatch("[a-f0-9]{24}",key),"任务编号无效。")
    with store.db() as c:
        row=c.execute("SELECT state FROM campaigns WHERE id=?",(key,)).fetchone()
    require(row,"没有找到该任务。")
    return json.loads(row[0])


def records(store,key,limit=CAP):
    with store.db() as c:
        return [json.loads(r[0]) for r in c.execute("SELECT record FROM turns WHERE campaign=? ORDER BY seq DESC LIMIT ?",(key,limit))]


def compact_refs(found):
    refs=[]
    for name in ("progress","failure"):
        for row in found.get(name,[])[:2]:
            refs.append(dict(id=row["id"],kind=name,score=round(row["score"],4),
                             gap=clip(row["gap"],240),move=clip(row["move"],190),
                             scope=clip(row["scope"],170),outcome=clip(row["outcome"],300),
                             adjacent=[dict(id=n["id"],kind=n["kind"],relation=n["rel"],
                                            outcome=clip(n["outcome"],170)) for n in row["neighbors"][:2]]))
    return refs


def lean_doc(s):
    if s["topic"]=="poly":
        doc=lab.poly(s["left"],s["right"],[])
    else:
        doc={"route":"prefix","counterexamples":[s["pending"][0]]}
    if s["lean"]:
        doc["autolean"]=s["lean"]
    return doc


def describe(store,s):
    """Build the next task only from the state before the new action."""
    if s["topic"]=="free":
        if s["backend"]=="local":
            result=alignment.analyze(store,s["problem"],goal=s["advice"],diagnostic=clip(s["diagnostic"],390))
            opts=[r["frame"] for r in result["ranking"] if r["frame"] not in s["selected"]]
            if result["frame"]=="unknown" or not opts:
                opts=["unknown"]
            else:
                opts=([result["frame"]] if result["frame"] in opts else [])+[i for i in opts if i!=result["frame"]]
            title="从候选结构中选一个进行条件检查。"
            return "free",opts,title,result["inputs"],result
        key={"structure":clip(s["problem"],1000),"gap":clip(s["advice"] or s["last"] or s["problem"],850)}
        analysis=None
        if store.model==embedding.ID and embedding.WEIGHTS.is_file() and local_model.available():
            try:
                analysis=alignment.analyze(store,s["problem"],goal=s["advice"],state=clip(s["last"],360),
                                           diagnostic=clip(s["diagnostic"],390))
                if analysis["frame"]!="unknown":
                    key=analysis["inputs"]
            except (Fault,OSError,subprocess.TimeoutExpired):
                analysis=None
        return "free",["derive","counterexample","revise","stop"],"提出新推导、反例或修正，明确还缺少的条件。",key,analysis
    if s["topic"]=="erdos" and not s["pending"]:
        bound=next(n for n in STOPS if n>s["bound"])
        key={"structure":QUESTION,"gap":"逐项相等需要三个坐标均一致。检查新的有限范围并复核前两项命中的数对。"}
        return "scan",["scan "+str(bound)],"筛出前两项相符的数对，再比较第三项。",key,None
    if s["lean"] is None:
        s["lean"]=autolean.guide(lean_doc(s),0)
    a=s["lean"]
    require(a["status"]=="waiting","Lean 未就绪或目标无法生成。请检查 Lean 4.37.1 的安装和输入范围。")
    key,gap=experience.state(a["kind"],a["target"],a["attempts"])
    return "lean",a["request"]["actions"],a["request"]["question"],{"gap":gap,"structure":key},None


def prepare(store,s):
    tool,actions,question,key,analysis=describe(store,s)
    if s["diagnostic"]:key["failure"]=clip(s["diagnostic"],420)
    key={k:clip(v,1000) for k,v in key.items()}
    warning=""
    try:
        found=alignment.recall(store,key,k=2)
        refs=compact_refs(found)
        alignment.embed(store,key,persist=True)
    except (Fault,OSError):
        refs=[]
        warning="嵌入模型未就绪，本步仅用当前任务的历史。待索引笔记仍保留。"
    use_refs=s["shared"] or s["backend"] not in gateway.REMOTE
    payload=dict(problem=s["problem"],step=s["seq"]+1,question=question,actions=actions,
                 history=s["previous"][-3:],guidance=s["advice"],memory=refs if use_refs else [])
    if analysis:
        payload["hypothesis_only"]={"frame":analysis["name"],"gap":analysis["gap"],"scope":analysis["status"]}
    s["request"]=dict(payload=payload,tool=tool,inputs=key,matches=refs,warning=warning,analysis=analysis)
    return s["request"]


def choose(s,request,reply=None):
    p=request["payload"]
    if request["tool"]=="scan":
        return {"action":p["actions"][0],"idea":"按预设边界进行独立的有限搜索。","risk":"有限范围不能推出全称结论。","next":"逐一验证候选数对。"}
    if s["backend"]=="manual":
        require(reply,"等待对话回复。")
        return gateway.validate(reply,p["actions"])
    if s["backend"] in gateway.REMOTE:
        return gateway.ask(s["backend"],p)
    if request["tool"]=="free":
        key=p["actions"][0]
        spec=alignment.FRAMES[key]
        return dict(action=key,idea=spec["structure"] or "未找到可靠的结构映射。",
                    risk=spec["gap"] or "当前信息不足。",next=spec["test"])
    return gateway.local(p)


def execute(s,req,decision):
    tool=req["tool"]
    act=decision["action"]
    require(act in req["payload"]["actions"])
    if tool=="scan":
        n=next(k for k in STOPS if k>s["bound"])
        evidence=erdos.search(n,min(n,1500))
        old=s["bound"]
        s["pending"]=[pair for pair in evidence["prefix_pairs"] if pair[1]>old]
        s["bound"]=n
        text=f"累计检查 {evidence['pairs_covered']:,} 对。前两项相符 {len(evidence['prefix_pairs'])} 对，三项相符 {len(evidence['triple_pairs'])} 对。本段新增 {len(s['pending'])} 对待核验。"
        if evidence["triple_pairs"]:
            s["status"]="finished"
            s["message"]="发现数值候选，需要单独复核。"
        return "progress",text,f"有界计算 · 1 ≤ m < n ≤ {n}，朴素复核至 {min(n,1500)}",evidence
    if tool=="free":
        text=decision["idea"]+" 需核对 "+decision["risk"]+" 下一步 "+decision["next"]
        if s["previous"] and clip(text,515)==s["previous"][-1]["result"]:
            s.update(status="finished",message="检测到连续相同的研究建议，已停止重复尝试。")
        if act=="stop" or act=="unknown" or (s["backend"]=="local" and len(s["selected"])>=2):
            s["status"]="finished"
            s["message"]="已完成候选方向整理，尚无形式化证明。"
        if s["backend"]=="local":
            s["selected"].append(act)
        return "open",text,"待核对 · 仅为研究建议",dict(action=act,verified=False)
    report=autolean.guide(lean_doc(s),0,act)
    require(report["attempts"] and report["attempts"][-1]["action"]==act,"Lean 未返回该步的检查结果。")
    last=report["attempts"][-1]
    label,outcome=experience.diagnose(report["kind"],report["target"],last)
    s["lean"]=report
    if report["status"]!="waiting":
        if report["status"] not in ("checked","exhausted","stuck"):
            s["status"]="blocked"
            s["message"]="Lean 检查中断。可在修复环境后重新开始此目标。"
            s["lean"]=None
        elif s["topic"]=="poly":
            s["status"]="checked" if report["status"]=="checked" else "finished"
            s["message"]=report["scope"] if s["status"]=="checked" else "已用完本目标的受限策略。命题尚未核验。"
        else:
            pair=s["pending"].pop(0)
            s["verified_pairs" if report["status"]=="checked" else "unverified_pairs"].append(pair)
            s["lean"]=None
    evidence={k:report[k] for k in ("kind","target","goal_sha256","scope","status","dependencies","version","proof")}
    evidence["step"]={k:last[k] for k in ("action","status","source","source_sha256","diagnostic","exit_code","kept_prefix")}
    return label,outcome,report["scope"],evidence


def commit(store,s,req,decision,elapsed):
    old_target=s["lean"]["goal_sha256"] if s["lean"] else None
    label,outcome,scope,evidence=execute(s,req,decision)
    if s["topic"]=="erdos" and s["bound"]==10000 and not s["pending"] and s["status"]=="running":
        s["status"]="bounded"
        s["message"]=f"数值检查至 10000。Lean 独立排除 {len(s['verified_pairs'])} 对，未核验 {len(s['unverified_pairs'])} 对。更大的 n 未覆盖，一般问题仍开放待查。"
    key=req["inputs"]
    seq=s["seq"]+1
    links=[(s["last_note"],"follows")] if s["last_note"] else []
    links.extend((r["id"],"ref") for r in req["payload"]["memory"] if r["id"]!=s["last_note"])
    if label=="progress" and old_target:
        links.extend((n,"resolves") for h,n in s["avoid"] if h==old_target)
    basis={"scan":"独立复核的有限计算","free":"本地结构模板" if s["backend"]=="local" else "待核对建议",
           "lean":"Lean 通过" if label=="progress" else "Lean 诊断"}[req["tool"]]
    nid=store.add("campaign/"+s["id"]+"/"+str(seq),s["id"],label,
                  evidence.get("target",s["problem"]),key["structure"],key["gap"],decision["action"],outcome,scope,
                  basis+" · "+gateway.NAMES[s["backend"]],{"tool":evidence,"decision":decision,"before":key},
                  links,prior_failure=key.get("failure",""))
    if label=="failure" and old_target:s["avoid"].append([old_target,nid])
    if len(s["avoid"])>12:s["avoid"]=s["avoid"][-12:]
    item=dict(seq=seq,stamp=now(),note=nid,kind=label,decision=decision,outcome=outcome,scope=scope,
              evidence=evidence,request=req,backend=s["backend"],basis=basis)
    s["last_note"]=nid
    s["last"]=clip(outcome,500)
    s["diagnostic"]=clip(outcome,410) if label=="failure" else ""
    s["previous"]=(s["previous"]+[{"step":seq,"action":decision["action"],"result":clip(outcome,515),"scope":clip(scope,175)}])[-3:]
    s["seq"]=seq
    s["request"]=None
    s["spent"]+=max(0,time.monotonic()-elapsed)
    if s["status"]=="running" and (seq>=s["steps"] or s["spent"]>=s["minutes"]*60):
        s["status"]="limit"
        s["message"]="达到本次预算，已保存进度。可增加预算后继续。"
    save(store,s,item)


def clean_reply(text,actions):
    raw=text.strip()
    require(0<len(raw.encode())<=4100,"请提交本步的 JSON 回复或选择动作。")
    if raw in actions:
        return dict(action=raw,idea="交互选择 "+raw,risk="以实际检查结果为准。",next="查看工具反馈。")
    if raw.startswith('```') and raw.endswith('```'):
        raw="\n".join(raw.splitlines()[1:-1])
    return gateway.validate(unpack(raw.encode(),4100),actions)


class Campaigns:
    """One active run. Network attempts are checkpointed before crossing the client boundary."""
    def __init__(self,store):
        self.store=store
        self.lock=threading.RLock()
        self.active=None
        self.signal=None
        self.worker=None
        with store.db() as c:
            c.executescript(SQL)

    def recent(self):
        with self.store.db() as c:
            return [json.loads(r[0]) for r in c.execute("SELECT state FROM campaigns ORDER BY touched DESC LIMIT 14")]

    def get(self,key):
        with self.lock:
            s=load(self.store,key)
            if s["status"]=="running" and key!=self.active:
                s.update(status="paused",message="上次运行已中断。请核对已用请求次数后继续。")
            return s

    def begin(self,s,background=True):
        with self.lock:
            require(self.active is None,"已有研究任务在运行，请等它暂停或完成。")
            save(self.store,s)
            self.start(s["id"],s["revision"],background=background)
        return s["id"]

    def review(self,key,revision,kind,note):
        require(kind in ("failure","progress"))
        bounded(note,600)
        with self.lock:
            s=self.get(key)
            require(key!=self.active and s["revision"]==revision and s["topic"]=="free" and s["seq"]>0,
                    "只允许复核已经完成的自由研究步骤。")
            require(s.get("reviewed")!=s["seq"],"这一步已有人工复核记录。")
            r=records(self.store,key,1)[0]
            inputs=r["request"]["inputs"]
            nid=self.store.add("review/"+key+"/"+str(s["seq"]),key,kind,s["problem"],
                                inputs["structure"],inputs["gap"],r["decision"]["idea"],note,
                                "仅适用于本轮已核对的条件。","用户复核 · 未经形式验证",
                                {"turn":s["seq"],"response":r["decision"]},[(r["note"],"trial")],
                                prior_failure=inputs.get("failure",""))
            s.update(last_note=nid,reviewed=s["seq"],last=note,diagnostic=clip(note,410) if kind=="failure" else "",
                     request=None,status="paused" if s["status"]=="waiting" else s["status"])
            s["previous"][-1]["review"]=clip(note,380)
            s.setdefault("reviews",[]).append({"seq":s["seq"],"note":nid,"kind":kind,"text":note})
            save(self.store,s)
            return nid

    def control(self,key,revision,action):
        with self.lock:
            s=self.get(key)
            require(s["status"] not in END,"该任务已结束。")
            if key==self.active:
                require(action in ("paused","stopped"))
                if self.signal!="stopped":self.signal=action
            else:
                require(s["revision"]==revision,"任务状态已变化，请重新载入。")
                s.update(status=action,message="已保留本地进度。")
                save(self.store,s)

    def start(self,key,revision,*,reply="",guidance="",extra=0,backend=None,background=True):
        with self.lock:
            require(self.active is None,"已有任务在运行。")
            s=self.get(key)
            require(s["revision"]==revision and s["status"] not in END,"状态已变化或任务已结束。")
            if backend:
                require(backend in gateway.NAMES and backend not in gateway.REMOTE)
                s.update(backend=backend,request=None,shared=False)
            if guidance:
                s["advice"]=bounded(guidance,300)
                s["instructions"]=(s["instructions"]+[{"after":s["seq"],"text":guidance}])[-120:]
                s["request"]=None
            if extra:
                require(extra in (1,5,12))
                s["steps"]=min(CAP,s["steps"]+extra)
                s["minutes"]=min(480,s["minutes"]+30)
            if s["backend"] in gateway.REMOTE:
                s["steps"]=min(REMOTE_CAP,s["steps"])
                require(s["calls"]<s["steps"],"本任务已用完授权请求次数，请增加预算或改用本地模式。")
                if s["backend"]=="api":
                    require(gateway.api_model()==s["api_model"],"模型设置已变化，请另建任务。")
            require(s["seq"]<s["steps"] and s["spent"]<60*s["minutes"],"需要先增加预算。")
            decision=None
            if reply:
                require(s["backend"]=="manual" and s["status"]=="waiting" and s["request"],"此轮未等待回复。")
                decision=clean_reply(reply,s["request"]["payload"]["actions"])
            s.update(status="running",message="",error="")
            self.active=key
            self.signal=None
            try:
                save(self.store,s)
                if background:
                    self.worker=threading.Thread(target=self._loop,args=(s,decision),daemon=True)
                    self.worker.start()
                else:
                    self._loop(s,decision)
            except Exception:
                self.active=None
                raise

    def _loop(self,s,reply):
        try:
            while s["status"]=="running":
                t=time.monotonic()
                req=s["request"] or prepare(self.store,s)
                if self.signal:
                    break
                if s["spent"]+time.monotonic()-t>=s["minutes"]*60:
                    s.update(status="limit",message="已到运行时间预算，尚未提交下一次推理。")
                    s["spent"]+=time.monotonic()-t
                    save(self.store,s)
                    break
                if not reply and s["backend"]=="manual" and req["tool"]!="scan":
                    s["status"]="waiting"
                    s["spent"]+=time.monotonic()-t
                    save(self.store,s)
                    break
                if req["tool"]!="scan" and s["backend"] in gateway.REMOTE:
                    require(s["calls"]<s["steps"],"已到授权调用上限。")
                    s["calls"]+=1
                    save(self.store,s)
                answer=choose(s,req,reply)
                reply=None
                if self.signal=="stopped":
                    break
                commit(self.store,s,req,answer,t)
                if self.signal:break
            if self.signal and s["status"] not in END:
                s.update(status=self.signal,message="已在步骤边界停止，未发起下一次推理。")
                save(self.store,s)
        except Exception as exc:
            if isinstance(exc,Fault):message=str(exc)
            elif isinstance(exc,subprocess.TimeoutExpired):message="模型请求已超时。"
            else:message="本地执行异常。请检查模型、Lean 工具链或存储。"
            try:
                saved=load(self.store,s["id"])
                if saved["revision"]==s["revision"] and saved["status"]=="running":
                    saved.update(status=self.signal or "blocked",message=message+" 已保留最近一次完整进度，不会自动换用其他服务。")
                    save(self.store,saved)
            except Exception:
                pass
        finally:
            with self.lock:
                self.active=None
                self.signal=None
