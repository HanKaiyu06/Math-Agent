"""Small finite experiments for the positive-integer reading of Erdős #850."""
from math import prod

from .guard import MAX_RESULT, pack, require

MAX_N = 10_000
MAX_CROSS = 1_500
MAX_HITS = 128


def integer(k, low, high):
    require(type(k) is int and low <= k <= high,
            "需要界内正整数，N 为 2..10000，复核上限为 2..min(N,1500)，单个数上限 10002")
    return k


def prime_factors(k):
    """Trial division for a single positive input. Multiplicities discarded."""
    integer(k, 1, MAX_N+2)
    factors = set()
    d = 2
    while d*d <= k:
        if k % d == 0:
            factors.add(d)
            while k % d == 0:
                k //= d
        d += 1
    if k > 1:
        factors.add(k)
    return frozenset(factors)


def rad(k):
    return prod(prime_factors(k))


def signature(n):
    integer(n, 1, MAX_N)
    return (rad(n), rad(n+1), rad(n+2))


def compare(m, n):
    integer(n, 2, MAX_N)
    integer(m, 1, n-1)
    a, b = signature(m), signature(n)
    return {"m": m, "n": n, "left": list(a), "right": list(b),
            "match_by_offset": [x == y for x, y in zip(a, b)]}


def sieve(limit):
    """Each prime contributes exactly once to each multiple."""
    integer(limit, 2, MAX_N)
    values = [1]*(limit+3)
    values[0] = None  # 0 is outside the domain.
    for p in range(2, limit+3):
        if values[p] == 1:
            for j in range(p, limit+3, p):
                values[j] *= p
    return values


def _append(hits, m, n):
    require(len(hits) < MAX_HITS, "候选个数超过限制，停止且不报告完整搜索")
    hits.append([m, n])


def _grouped(values, limit):
    # Encounter n in increasing order. Buckets contain ALL earlier m with
    # identical first two radicals. Only such m can match the third coordinate.
    integer(limit, 2, MAX_N)
    earlier, two, three = {}, [], []
    for n in range(1, limit+1):
        prefix = (values[n], values[n+1])
        group = earlier.setdefault(prefix, [])
        for m in group:
            _append(two, m, n)
            if values[m+2] == values[n+2]:
                _append(three, m, n)
        group.append(n)
    return two, three


def naive(limit):
    """Independent trial division, direct set comparisons and nested pair loops."""
    integer(limit, 2, MAX_CROSS)
    factors = [None] + [prime_factors(k) for k in range(1, limit+3)]
    two, three = [], []
    for n in range(2, limit+1):
        for m in range(1, n):
            if factors[m] == factors[n] and factors[m+1] == factors[n+1]:
                require(len(two) < MAX_HITS, "朴素复核候选超过限制")
                two.append([m, n])
                if factors[m+2] == factors[n+2]:
                    three.append([m, n])
    return [prod(s) for s in factors[1:]], two, three


def search(limit, cross):
    integer(limit, 2, MAX_N)
    integer(cross, 2, min(limit, MAX_CROSS))
    values = sieve(limit)
    two, three = _grouped(values, limit)
    roots, direct_two, direct_three = naive(cross)
    require(roots == values[1:cross+3] and
            direct_two == [pair for pair in two if pair[1] <= cross] and
            direct_three == [pair for pair in three if pair[1] <= cross],
            "两种实现结果不一致，停止且不报告搜索结论")
    result = {"evidence": "finite_search", "limit": limit,
              "pairs_covered": limit*(limit-1)//2, "largest_term": limit+2,
              "prefix_pairs": two, "triple_pairs": three,
              "cross_limit": cross, "direct_pairs": cross*(cross-1)//2,
              "direct_prefix_pairs": direct_two, "direct_triple_pairs": direct_three,
              "radicals_compared": cross+2, "cross_agrees": True,
              "first_uncovered_n": limit+1}
    pack(result, MAX_RESULT)
    return result


def candidate(limit, cross):
    integer(limit, 2, MAX_N)
    integer(cross, 2, min(limit, MAX_CROSS))
    return {"tool": "erdos850", "limit": limit, "cross": cross,
            "idea": "按前两项根数分组，把同组的所有严格递增下标对送入第三项比较。再对小区间逐对比较素因子集合。",
            "assumptions": ["1 ≤ m < n ≤ N，第三项最大为 N+2。仅考虑正整数。",
                            "比较对应位置的不同素因子集合，忽略重数。rad(1) = 1。",
                            "有限搜索不依赖 abc、Vojta 或 ATG。"],
            "open_question": f"n ≥ {limit+1} 时还有三项吻合的可能吗？条件归约所依赖的预印本及常数是否适用？"}


def pair_list(pairs):
    return "、".join(f"({m}, {n})" for m, n in pairs) or "无"


def describe(result):
    n, k = result["limit"], result["cross_limit"]
    return "\n".join([
        f"主搜索　1 ≤ m < n ≤ {n}，覆盖 {result['pairs_covered']} 对，计算整数 1 至 {n+2} 的根数。",
        "按前两项分桶排除不可能的配对。覆盖数包含被排除者，并非实际逐对比较次数。",
        f"两项命中 {len(result['prefix_pairs'])} 对（含可能的三项命中）　{pair_list(result['prefix_pairs'])}",
        f"三项命中 {len(result['triple_pairs'])} 对　{pair_list(result['triple_pairs'])}",
        "",
        f"独立复核　1 ≤ m < n ≤ {k}，直接比较 {result['direct_pairs']} 对。",
        f"逐项核对 1 至 {k+2} 的根数，另核对两项及三项命中清单，均一致。",
        f"复核两项清单　{pair_list(result['direct_prefix_pairs'])}",
        f"复核三项清单　{pair_list(result['direct_triple_pairs'])}",
        "",
        f"主搜索未覆盖 n ≥ {n+1}，独立复核未覆盖 n ≥ {k+1}。负数和零不在程序定义域。",
        "仅为有限计算记录。没有排除区间外的情形，不能据此宣称 #850 已解决。"
    ])
