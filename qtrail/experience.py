"""Turn domain evidence into scoped notes. Only pre-action state enters retrieval keys."""
from pathlib import Path
import json
import re
from .memory import clip, digest
from .guard import Fault

GAPS={
 "identity":"两式等价但语法树不同，直接按定义化简可能无法闭合，需要在同一个代数结构中对齐两侧。",
 "counterexample":"前几个输入给出同一结果，仍须寻找一个使两侧取值不同的具体见证来否定全称断言。",
 "samples":"目标是若干具体有理点上的相等性。需要在每个给定点做精确计算，不能外推。",
 "pair":"要否定逐位置的集合相等，需要找到同一坐标上只属于一侧的元素。前几个坐标相同并不够。",
}
METHOD={
 "identity":"尝试将两侧多项式化为同一正规形。先确认定义域与除数条件。",
 "counterexample":"寻找使两边取值不同的样本。重新计算新题，旧反例不一定适用。",
 "pair":"逐坐标比较两集合的对称差，从非空差集中选见证。不能照搬旧的素数。",
 "samples":"分别精确求值或进行内核计算，保留样本点范围。"
}


def state(kind,target,prior):
    gap=GAPS[kind]
    current=target
    for old in reversed(prior):
        if old["kept_prefix"] and "⊢" in old["diagnostic"]:
            current=old["diagnostic"].split("⊢",1)[1].split("'agentGoal'",1)[0].strip()
            break
    if prior and not prior[-1]["kept_prefix"]:
        last=prior[-1]
        if last["action"]=="reflexivity":
            gap+=" 反身性策略没有使目标闭合。"
        elif kind=="pair":
            gap+=" 已试过的候选没有给出单侧整除的见证。"
        elif "no progress" in last["diagnostic"]:
            gap+=" 上一步化简未改变当前目标。"
    return clip(current,950),gap


def diagnose(kind,target,t):
    action,raw=t["action"],t["diagnostic"]
    if t["status"]=="checked":
        msg=METHOD[kind]
        if kind=="pair":
            msg+=" "+pair_fact(target,action)
        return "progress","Lean 已接受所列声明。"+msg
    if t["kept_prefix"]:
        return "partial","本步被保留，仍有待证目标。"+clip(raw.split("⊢")[-1].split("'agentGoal'")[0],390)
    if t["status"]!="failed" or t["exit_code"]!=1:
        return "incident","工具异常或报告未经确认，不作数学判断。"
    if kind=="pair" and "is false" in raw:
        return "failure",pair_fact(target,action)+" 这个候选不能区分两侧。失败只排除这条见证路线。"
    if "no progress" in raw:
        return "failure","所用化简规则没有推进当前目标。检查重写方向、匹配形式和是否需要换到代数正规形。"
    if "definitionally equal" in raw:
        return "failure","两边无法按定义直接归约为同一个项。反身性不足以证明它们相等。"
    if "binary relation" in raw:
        return "failure","目标外层还不是可用反身性的二元关系。先处理量词，或使用能直接处理整个式子的策略。"
    if "decide" in raw:
        return "failure","计算策略没有证明所选条件。先核对代入值，再区分错误见证与归约卡住。"
    return "failure","该步骤没有关闭目标。具体原因待查，不足以断言原命题为假。"


def pair_fact(target,action):
    m=re.search(r'SameThree (\d+) (\d+)',target)
    a=re.fullmatch(r'witness (\d+) (\d+)',action)
    if not m or not a:return ""
    i,p=map(int,a.groups())
    x,y=(int(k)+i for k in m.groups())
    return f"第 {i+1} 项，{x}、{y} 除以 {p} 的余数分别是 {x%p}、{y%p}。"


class Trail:
    def __init__(self,store,run,seq=1,origin="本地运行"):
        self.store,self.run,self.sequence,self.origin=store,run,seq,origin
        self.tag=f"{run}/{seq}"
        self.refs=[]
        self.hits=None

    def recall(self,kind,target,prior):
        structure,gap=state(kind,target,prior)
        try:
            hits=self.store.search(structure,gap,omit=self.run)
        except (Fault,OSError):
            return []
        self.hits=hits
        self.refs=[r["id"] for values in hits.values() for r in values[:2]]
        # Only trusted, fixed strategy descriptions can enter a local prompt.
        for r in hits["progress"]:
            if r["basis"].startswith("Lean 通过 · ") and r["score"]>=0.55 and r["title"].startswith(kind+" ·"):
                return [METHOD[kind]]
        return []

    def step(self,report):
        rows=report["attempts"]
        t=rows[-1]
        n=t["number"]
        kind=report["kind"]
        structure,gap=state(kind,report["target"],rows[:-1])
        label,msg=diagnose(kind,report["target"],t)
        src=self.origin+" · "+report["backend"]
        basis=("Lean 通过" if label=="progress" else "规则诊断")+" · "+src
        if self.origin.startswith("随包"):basis="历史记录 · "+basis
        links=[(i,"ref") for i in self.refs]
        with self.store.db() as c:
            earlier=c.execute("SELECT id,kind FROM notes WHERE run=? AND event LIKE ? ORDER BY id",
                           (self.run,self.tag+"/step/%")).fetchall()
            if earlier:
                links.append((earlier[-1][0],"follows"))
                if label=="progress":
                    links.extend((i,"resolves") for i,k in earlier if k=="failure")
            first=c.execute("SELECT id FROM notes WHERE event=?",(self.tag+"/route",)).fetchone()
            if first:links.append((first[0],"trial"))
        ev={k:t[k] for k in ("number","action","compiled_step","status","kept_prefix","exit_code","diagnostic","source","source_sha256")}
        ev.update(target=report["target"],version=report["version"],goal_sha256=report["goal_sha256"],
                  model=report["model"],reason="预置诊断规则",references=self.refs)
        if label=="progress":ev["dependencies"]=report["dependencies"]
        return self.store.add(self.tag+f"/step/{n}",self.run,label,kind+" · "+clip(report["target"],205),
                   structure,gap,t["action"],msg,report["scope"],basis,ev,links)


def capture(store,key,book):
    store.save(key,book)
    n=len(book["turns"])
    d=book["turns"][-1]
    tag=f"{key}/{n}"
    with store.db() as c:
        if c.execute("SELECT id FROM notes WHERE event=?",(tag+"/route",)).fetchone():return
        before=c.execute("SELECT id FROM notes WHERE event=?",(f"{key}/{n-1}/route",)).fetchone()
    p=d["preset"]
    structure=clip(str(p["assumptions"])+" "+d["fact"])
    gap=clip(d["audit"]["blocker"]+" "+d["audit"]["question"])
    label="open"
    outcome=d["audit"]["finding"]
    if d["route"] in ("prefix","union") and d["counterexamples"]:
        label="failure"
        row=d["counterexamples"][0]
        outcome=(("前两项相同仍允许第三项不同。" if d["route"]=="prefix" else
                  "取并集抹掉了位置，不同的有序序列可以有同一个并集。")+
                  f" 例 ({row['m']}, {row['n']})，两组签名为 {row['left']} 和 {row['right']}。")
    if d["route"]=="poly":
        cand=d["trace"]["rounds"][0]["candidate"]
        structure=f"{cand['lhs']} = {cand['rhs']}。"+structure
    store.add(tag+"/route",key,label,p["title"],structure,gap,p["idea"],outcome,
              clip(str(p["assumptions"])),"研究路线 · "+("模型待核实" if d["model"] else "规则摘要"),
              {"turn":n,"evidence":d["fact"],"source":p.get("source")},
              [(before[0],"follows")] if before else [])


def examples(store):
    base=Path(__file__).resolve().parent.parent/"examples"
    for name in ("Pair","Square","Cube","Counterexample","Samples"):
        file=base/"agent"/(name+".json")
        report=json.loads(file.read_text())
        if report["status"]!="checked":continue
        run="demo-"+name
        trail=Trail(store,run,origin="随包示例")
        for i in range(len(report["attempts"])):
            partial=dict(report,attempts=report["attempts"][:i+1])
            trail.step(partial)
    while store.stats()["pending"] and store.index(24):pass
    return store.stats()
