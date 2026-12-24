"""Translate bounded data to Lean. No code, paths or tactics from callers."""
from fractions import Fraction
from hashlib import sha256

from . import algebra, leancheck
from .guard import require

LABEL = {**leancheck.LABEL, "checked": "本轮所列命题通过", "empty": "没有可验证的命题",
         "failed": "Lean 未通过，查看输出", "unknown": "结果待核对"}
PRIMES = tuple(n for n in range(2, 128) if all(n % k for k in range(2, n)))
MAX_PROOFS = 24
HEADER = """abbrev QtPrime (p : Nat) : Prop :=
  2 ≤ p ∧ ∀ d : Fin p, 2 ≤ d.val → p % d.val ≠ 0

def SameThree (m n : Nat) : Prop :=
  ∀ i : Nat, i < 3 → ∀ p : Nat, QtPrime p → ((m+i)%p = 0 ↔ (n+i)%p = 0)

theorem excludesPair (m n i p : Nat) (hi : i < 3) (hp : QtPrime p)
    (hd : ¬ ((m+i)%p = 0 ↔ (n+i)%p = 0)) : ¬ SameThree m n := by
  intro h
  exact hd (h i hi p hp)

"""


def _pairs(doc):
    rows = doc["counterexamples"]
    require(type(rows) is list and len(rows) <= 128)
    witnesses, claims = [], []
    for row in rows[:MAX_PROOFS]:
        if type(row) is dict:
            m, n = row["m"], row["n"]
        else:
            require(type(row) is list and len(row) == 2)
            m, n = row
        require(type(m) is type(n) is int and 1 <= m < n <= 10000)
        # Search again from the two integers. Do not take a Python equality flag as proof.
        pair = next(((i, p) for i in range(3) for p in PRIMES
                     if ((m+i) % p == 0) != ((n+i) % p == 0)), None)
        if pair is None:
            continue
        i, p = pair
        name = f"qtPair{len(claims)+1}"
        witnesses.append({"name": name, "m": m, "n": n, "offset": i, "prime": p,
                          "left_remainder": (m+i) % p, "right_remainder": (n+i) % p})
        claims.append((name, f"¬ SameThree {m} {n}",
                       f"  exact excludesPair {m} {n} {i} {p} (by decide) (by decide) (by decide)"))
    scope = (f"本轮有 {len(rows)} 对不符记录，为其中 {len(claims)} 对生成逐对排除证明。"
             "每对只需找到一个素数，在同一位置整除一侧、却不整除另一侧。"
             "验证范围仅限所列数对，不涵盖搜索完整性、路线推理或 #850 的一般结论。")
    return HEADER, claims, witnesses, scope


def _expr(tree):
    # Emit a fully parenthesised term from the original arithmetic syntax tree.
    if type(tree) is int:
        require(0 <= tree <= 999999999)
        return f"({tree} : Rat)"
    if tree == "x":
        return "_x"
    op = tree[0]
    if op == "neg":
        return f"(-{_expr(tree[1])})"
    if op == "^":
        require(type(tree[2]) is int and 0 <= tree[2] <= algebra.DEGREE)
        return f"({_expr(tree[1])} ^ {tree[2]})"
    require(op in ("+", "-", "*", "/"))
    return f"({_expr(tree[1])} {op} {_expr(tree[2])})"


def _rat(q):
    return f"(({q.numerator} : Rat) / {q.denominator})"


def _polynomial(doc):
    c = doc["trace"]["rounds"][0]["candidate"]
    l, r = algebra.Parser(c["lhs"]), algebra.Parser(c["rhs"])
    a, b = l.parse(), r.parse()
    header = (f"def qtLeft (_x : Rat) : Rat := {_expr(l.tree)}\n"
              f"def qtRight (_x : Rat) : Rat := {_expr(r.tree)}\n\n")
    samples = c["tool"] == "samples"
    require(type(c["points"]) is list and len(c["points"]) <= 12)
    points = ([algebra.point(t) for t in c["points"]] if samples else
              [Fraction(j) for j in range(algebra.DEGREE+1)])
    bad = next((x for x in points if algebra.at(a, x) != algebra.at(b, x)), None)
    if bad is not None:
        x = _rat(bad)
        proof = (f"  intro h\n  have bad : qtLeft {x} ≠ qtRight {x} := by decide +kernel\n"
                 f"  exact bad (h {x})")
        return (header, [("qtNotIdentity", "¬ (∀ x : Rat, qtLeft x = qtRight x)", proof)],
                [{"x": str(bad)}], f"用 x = {bad} 作反例，检验两式是否并非对所有有理数相等。")
    if samples:
        claims = [(f"qtPoint{i}", f"qtLeft {_rat(x)} = qtRight {_rat(x)}", "  decide +kernel")
                  for i, x in enumerate(points, 1)]
        return header, claims, [], f"仅验证指定的 {len(points)} 个有理点，不推断恒等式。"
    require(a == b)
    return (header, [("qtIdentity", "∀ x : Rat, qtLeft x = qtRight x",
                      "  intro x\n  unfold qtLeft qtRight\n  grind")], [],
            "检验原式在所有有理数上是否相等。自动证明失败时，等式的真假仍需另行判断。")


def prepare(doc):
    header, claims, witnesses, scope = _polynomial(doc) if doc["route"] == "poly" else _pairs(doc)
    statements = {name: f"theorem {name} : {claim}" for name, claim, _ in claims}
    src = header + "".join(f"{statements[name]} := by\n{proof}\n#print axioms {name}\n\n"
                           for name, _, proof in claims) if claims else ""
    require(len(src.encode()) <= 24576 and len(claims) <= MAX_PROOFS)
    return {"status": "not_run" if claims else "empty", "commands": [], "version": None,
            "source": src, "source_sha256": sha256(src.encode()).hexdigest() if src else None,
            "statements": statements, "dependencies": dict.fromkeys(statements),
            "witnesses": witnesses, "scope": scope}


def run(doc):
    # Rebuild from bounded evidence. Never execute text from a saved report.
    report = prepare(doc)
    if report["status"] != "not_run":
        return report
    return leancheck._execute(report, report["source"].encode(), "Certificate.lean",
                              tuple(report["statements"]))
