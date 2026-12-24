"""Model-driven search over bounded Lean actions. The target never comes from the model."""
from fractions import Fraction
import hashlib
import re
import subprocess
import time

from . import algebra, certificates, erdos850, leancheck, local_model, reasoner
from .guard import Fault, require, pack

LIMIT, SECONDS = 5, 55
NAME = "agentGoal"
LABEL = {**certificates.LABEL, "checked": "Lean 验证通过", "waiting":"等待下一步", "closed":"已结束，证明未完成", "exhausted": "尝试次数用完",
         "stuck": "没有新的动作", "model_error": "模型不可用或输出无效",
         "timeout": "已超时", "empty": "无适用目标", "failed": "证明未完成"}
TACTICS = {
    "introduce variable": "intro x", "reflexivity": "rfl", "simplify": "simp",
    "polynomial normalization": "grind", "expand powers": "simp [Rat.pow_succ]",
    "distribute left": "simp [Rat.mul_add]", "distribute right": "simp [Rat.add_mul]",
}


# Fixed code paths and literal tactics. An inference only selects an entry in a map.
def _poly(doc):
    candidate = doc["trace"]["rounds"][0]["candidate"]
    left, right = algebra.Parser(candidate["lhs"]), algebra.Parser(candidate["rhs"])
    a, b = left.parse(), right.parse()
    l = certificates._expr(left.tree).replace("_x", "x")
    r = certificates._expr(right.tree).replace("_x", "x")
    samples = [algebra.point(s) for s in candidate["points"]]
    require(len(samples) <= 12)
    points = samples or [Fraction(k) for k in range(algebra.DEGREE + 1)]
    has_difference = any(algebra.at(a,x) != algebra.at(b,x) for x in points)
    statement = f"∀ x : Rat, {l} = {r}"
    hint = f"Rational expressions: {candidate['lhs']} and {candidate['rhs']}."
    if has_difference:
        choices = {}
        for value in points:
            x = certificates._rat(value)
            choices[f"test {value}"] = (f"intro h\n  have bad : (let x : Rat := {x}; {l} ≠ {r}) := by decide +kernel\n"
                                       f"  exact bad (h {x})")
        return ("counterexample", "", f"¬ ({statement})", choices,
                hint+" Find one rational input where the two values differ. Try a point not ruled out by Lean.",
                "用模型选择的有理数反例，证明输入的等式并非恒等式。")
    if samples:
        claims = [f"(let x : Rat := {certificates._rat(x)}; {l} = {r})" for x in samples]
        choices = {k:k for k in ("rfl", "simp", "grind", "decide +kernel")}
        return ("samples", "", " ∧ ".join(claims), choices,
                hint+" These are closed terms. Use decide +kernel for exact computation.",
                f"只验证输入的 {len(samples)} 个样本点，不推出一般结论。")
    require(a == b)
    return ("identity", "", statement, TACTICS, hint+
            " Introduce the variable to work under forall. Reflexivity needs identical terms. "
            "Polynomial normalization handles rational powers, products and sums in one step. "
            "Distribution and expansion are individual rewrites.", "检验两个表达式是否对所有有理数相等。")


def _pair(doc, index):
    rows = doc["counterexamples"]
    require(type(index) is int and 0 <= index < len(rows))
    row = rows[index]
    if type(row) is dict:
        m, n = row["m"], row["n"]
    else:
        require(type(row) is list and len(row)==2)
        m, n = row
    require(type(m) is type(n) is int and 1 <= m < n <= 10000)
    options, facts = {}, []
    for i in range(3):
        a, b = erdos850.prime_factors(m+i), erdos850.prime_factors(n+i)
        facts.append(f"offset {i}: {m+i} has primes {sorted(a)}, {n+i} has primes {sorted(b)}")
        # Include common prime factors too. Lean must verify the actual witness.
        for p in sorted(a|b):
            if p <= 127:
                options[f"witness {i} {p}"] = (
                    f"exact excludesPair {m} {n} {i} {p} (by decide) (by decide) (by decide)")
    return ("pair", certificates.HEADER, f"¬ SameThree {m} {n}", options,
            "Find an offset i and a prime p that divides EXACTLY ONE of the two entries at offset i. "
            "The command witness i p applies the excludesPair lemma.\n"+"\n".join(facts),
            f"只验证 ({m}, {n}) 这一对不满足三项条件，不验证枚举完整性或一般猜想。")


def _problem(doc, index):
    if doc["route"] == "poly":
        require(type(index) is int and index == 0)
        return _poly(doc)
    return _pair(doc, index)


def _clip(s, size):
    b = s.encode()
    if len(b) <= size:
        return s
    return b[:size-4].decode("utf-8","ignore")+" ..."


def _question(report, hint, remaining, steps):
    history = report["attempts"]
    goal = _clip(report["target"], 1550)
    previous = ""
    if history:
        previous = ("\nPrevious attempt: "+history[-1]["action"]+
                    "\nLean feedback:\n"+_clip(history[-1]["diagnostic"], 1100)+
                    "\nRevise the proof without changing the goal.")
    return (hint+"\n"+goal+" := by\n  "+"\n  ".join(steps)+previous+
            "\nChoose one next action from: "+", ".join(remaining)+"\nAction:")


def _check(source, target):
    report = {"status":"not_run", "commands":[], "version":None, "statements":{NAME:target},
              "dependencies":{NAME:None}}
    return leancheck._execute(report, source.encode(), "Certificate.lean", (NAME,))


def _partial(status, diag):
    errors = re.findall(r"(?m)^.*?\berror: ([^\n]*)",diag)
    return (status == "failed" and len(errors)==1 and errors[0].strip()=="unsolved goals"
            and "⊢" in diag)


def _drive(doc, index=0, limit=LIMIT, *, backend='local', interactive=False, action_in=None):
    require(type(backend) is str and backend in reasoner.SOURCES)
    source = reasoner.SOURCES[backend]
    require(type(limit) is int and 1 <= limit <= LIMIT)
    kind, header, claim, actions, hint, scope = _problem(doc,index)
    target = "theorem "+NAME+" : "+claim
    goal_hash = hashlib.sha256((header+target).encode()).hexdigest()
    result = {"backend":backend, "model":source.name, "engine":source.engine,
              "weights_sha256":local_model.SHA if backend=="local" else None,
              "kind":kind, "index":index, "target":target, "goal_sha256":goal_hash, "scope":scope,
              "status":"empty", "attempts":[], "limit":limit, "time_limit_s":source.total,
              "proof":None, "dependencies":None, "version":None, "message":""}
    if not actions:
        return result
    if leancheck.binary() in (None,"shim"):
        result["status"]="missing"
        return result
    if interactive:
        require(backend=="chat")
        result.update(engine="Web · 逐步协作",time_limit_s=None)
        previous = doc.get("autolean")
        if previous is not None:
            require(previous["backend"]=="chat" and previous["status"]=="waiting" and
                    previous["index"]==index and previous["goal_sha256"]==goal_hash)
            result["attempts"]=list(previous["attempts"])
            result["version"]=previous["version"]
        require((action_in is None)==(previous is None))
    started = time.monotonic()
    deadline = started + source.total
    tried = {item["action"] for item in result["attempts"]}
    steps = [actions[t["action"]] for t in result["attempts"] if t["kept_prefix"]]
    for i in range(len(result["attempts"])+1,limit+1):
        remaining = [a for a in actions if a not in tried]
        # Leave room for closing the goal. Do not spend the entire budget on rewrites.
        if kind == "identity" and i > 2:
            remaining = [a for a in remaining if a in ("simplify","reflexivity","polynomial normalization")]
        if not remaining:
            result["status"]="stuck"
            break
        # Reserve time for the bounded Lean subprocess, even on a final retry.
        budget = deadline-time.monotonic()-13
        if budget < 1:
            result["status"]="timeout"
            break
        prompt = _question(result,hint,remaining,steps)
        if kind == "identity" and i > 2:
            prompt += " Close the equation now. Use normalization for unequal expressions, reflexivity for identical terms."

        before = time.monotonic()
        if interactive and action_in is None:
            result.update(status="waiting",request={"question":prompt,"actions":remaining})
            break
        if interactive:
            require(type(action_in) is str and action_in in remaining, "请从当前可用动作中选择。")
        try:
            if interactive:
                action,action_in=action_in,None
            else:
                action = reasoner.choose(backend,prompt,remaining,min(source.per_call,budget))
            require(type(action) is str and action in remaining,"模型选择无效或重复的动作。")
        except subprocess.TimeoutExpired:
            result["status"]="timeout"
            break
        except (Fault,OSError) as e:
            result.update(status="model_error",message=str(e) if isinstance(e,Fault) else "无法启动所选推理方式。")
            break
        tried.add(action)
        # No text from an inference is spliced into Lean. The value is a trusted step.
        trial_steps = steps+[actions[action]]
        src = header+target+" := by\n  "+"\n  ".join(trial_steps)+f"\n#print axioms {NAME}\n"
        checked = _check(src,target)
        status = checked["status"]
        cmd = checked["commands"][-1] if checked["commands"] else {}
        raw = (cmd.get("stdout","")+"\n"+cmd.get("stderr","")).strip()
        # A failed declaration often prints a synthetic sorryAx. Never use it as a proof.
        partial = kind in ("identity","samples") and _partial(status, raw) and "warning:" not in raw
        item = {"number":i, "prompt":prompt, "allowed_actions":remaining, "action":action,
                "source":src, "source_sha256":hashlib.sha256(src.encode()).hexdigest(),
                "status":status, "compiled_step":actions[action], "kept_prefix":partial, "exit_code":cmd.get("exit_code"),
                "diagnostic":_clip(raw,2200), "elapsed_s":round(time.monotonic()-before,3)}
        result["attempts"].append(item)
        result["version"]=checked["version"]
        if status=="checked":
            result.update(status="checked",proof=src,dependencies=checked["dependencies"])
            break
        if status!="failed" or cmd.get("command")!="lean Certificate.lean" or cmd.get("exit_code")!=1:
            result["status"]=status
            break
        if partial:
            steps=trial_steps
        result["status"]="exhausted"
    result["elapsed_s"]=round(time.monotonic()-started,3)
    if interactive:
        result["elapsed_s"]=round(sum(a["elapsed_s"] for a in result["attempts"]),3)
    pack(result,114688)
    return result


def run(doc, index=0, limit=LIMIT, *, backend='local'):
    return _drive(doc,index,limit,backend=backend)


def guide(doc,index,action=None):
    # Continue only the server-owned trace. No source, proof status or client history is trusted.
    return _drive(doc,index,backend="chat",interactive=True,action_in=action)
