"""A small arithmetic grammar. Polynomials are tuples, constant coefficient first."""
from fractions import Fraction as F
import re

from .guard import Fault, MAX_RESULT, bounded, pack, require

DEGREE, TOKENS, DEPTH = 16, 96, 12
ZERO, ONE, X = (F(0),), (F(1),), (F(0), F(1))
POINT = re.compile(r"([+-]?[0-9]{1,9})(?:/([0-9]{1,9}))?")
TOKEN = re.compile(r"[0-9]+|[x()+*/^-]")


def small(q, bits=128):
    require(max(q.numerator.bit_length(), q.denominator.bit_length()) <= bits,
            "有理数分子或分母超出位数上限")
    return q


def polynomial(items):
    while len(items) > 1 and items[-1] == 0:
        items.pop()
    return tuple(small(x) for x in items)


def add(a, b, sign=1):
    out = list(a) + [F(0)] * max(0, len(b) - len(a))
    for i, q in enumerate(b):
        out[i] += sign * q
    return polynomial(out)


def mul(a, b):
    require(len(a) + len(b) - 2 <= DEGREE, "多项式次数超过 16")
    out = [F(0)] * (len(a) + len(b) - 1)
    for i, p in enumerate(a):
        for j, q in enumerate(b):
            out[i+j] = small(out[i+j] + small(p*q))
    return polynomial(out)


def natural(s):
    require(s.isascii() and s.isdigit() and len(s) <= 9, "需要至多 9 位十进制非负整数")
    return int(s)


class Parser:
    """sum -> product -> signed power -> atom. No implicit multiplication."""

    def __init__(self, text):
        bounded(text, 192)
        self.tokens = []
        pos = 0
        while pos < len(text):
            if text[pos] == " ":
                pos += 1
                continue
            match = TOKEN.match(text, pos)
            require(match is not None, "表达式含未许可符号")
            self.tokens.append(match.group())
            require(len(self.tokens) <= TOKENS, "表达式超过 96 个词法单元")
            pos = match.end()
        self.tokens.append("")
        self.i = 0
        self.tree = None  # Keep the original operations for an independent Lean check.

    def peek(self):
        return self.tokens[self.i]

    def take(self):
        token = self.peek()
        require(token != "", "表达式意外结束")
        self.i += 1
        return token

    def parse(self):
        result = self.total(0)
        require(self.peek() == "", "表达式尾部有多余内容")
        return result

    def total(self, depth):
        require(depth <= DEPTH, "括号超过 12 层")
        a = self.product(depth)
        while self.peek() in ("+", "-"):
            sign = 1 if self.take() == "+" else -1
            left = self.tree
            a = add(a, self.product(depth), sign)
            self.tree = ("+" if sign == 1 else "-", left, self.tree)
        return a

    def product(self, depth):
        a = self.factor(depth)
        while self.peek() in ("*", "/"):
            op = self.take()
            left = self.tree
            b = self.factor(depth)
            self.tree = (op, left, self.tree)
            if op == "/":
                require(len(b) == 1 and b != ZERO, "除数必须化为非零有理常数")
                b = (1 / b[0],)
            a = mul(a, b)
        return a

    def factor(self, depth):
        negative = self.take() == "-" if self.peek() in ("+", "-") else False
        token = self.take()
        if token == "(":
            base = self.total(depth + 1)
            require(self.take() == ")", "缺少右括号")
        elif token == "x":
            base = X
            self.tree = "x"
        else:
            self.tree = natural(token)
            base = (F(self.tree),)
        if self.peek() == "^":
            self.take()
            n = natural(self.take())
            require(n <= DEGREE, "指数超过 16")
            require(n != 0 or base != ZERO, "不接受零多项式的零次幂")
            value = ONE
            for _ in range(n):
                value = mul(value, base)
            base = value
            self.tree = ("^", self.tree, n)
        if negative:
            self.tree = ("neg", self.tree)
        return tuple(-q for q in base) if negative else base


def parse(text):
    return Parser(text).parse()


def point(text):
    m = POINT.fullmatch(bounded(text, 20))
    require(m is not None, "样本点应为整数或 p/q，分母为正，各至多 9 位")
    denom = int(m[2] or 1)
    require(denom != 0, "样本分母不能为零")
    return F(int(m[1]), denom)


def at(poly, x):
    value = F(0)
    for q in reversed(poly):
        value = small(small(value*x, 256) + q, 256)
    return str(value)


def check(tool, lhs, rhs, points):
    """Only local evidence about the two expressions. Never a proof status."""
    require(tool in ("identity", "samples") and type(points) is list,
            "只接受 identity 或 samples 及样本数组")
    require((tool == "identity" and not points) or
            (tool == "samples" and 1 <= len(points) <= 12),
            "identity 需要空数组，samples 需要 1 至 12 个点")
    a, b = parse(lhs), parse(rhs)
    if tool == "identity":
        result = {"evidence": "coefficient_match" if a == b else "coefficient_mismatch",
                  "left": list(map(str, a)), "right": list(map(str, b)),
                  "left_minus_right": list(map(str, add(a, b, -1)))}
    else:
        xs = [point(x) for x in points]
        require(len(set(xs)) == len(xs), "请提供互不相同的有理样本点")
        rows = [{"x": str(x), "left": at(a, x), "right": at(b, x)} for x in xs]
        witness = next((row for row in rows if row["left"] != row["right"]), None)
        result = {"evidence": "counterexample" if witness else "finite_match",
                  "rows": rows, "first_difference": witness}
    pack(result, MAX_RESULT)
    return result
