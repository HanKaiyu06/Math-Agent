# 第 1 轮 · 先匹配两项，再检查第三项

[[Index]] · [[Feedback]]

用户选择的首轮预置路线

预置路线 · 规则驱动

## 思路

```text
先匹配两项，再检查第三项
```

## 候选

```text
把三项相同的必要条件用作筛选器。保留同一前缀里的所有起点，逐对寻找第三项差异。
```

## 假设

```text
只取正整数。唯一分解允许把素因子集合编码成根数，顺序不能交换。
```

## 缺口

```text
两项吻合不保证第三项吻合。没有控制搜索区间之外的起点。
```

## 验证计划

```text
筛到 N+2，按前两项分组并比较第三项，再在 K 内试除逐对复核。Lean 仅检查 77 和 1217 对 7 的整除差异。
```

依据 · [题目转录与两项例](https://www.dumbprime.com/erdos/problem/850/)

## 本地计算

两项相同 6 对，第三项不同 6 对，N=10000 内三项命中 0

## 上轮输入

```text
[]
```

## 工具结果

```text
{
  "evidence": "finite_search",
  "limit": 10000,
  "pairs_covered": 49995000,
  "largest_term": 10002,
  "prefix_pairs": [
    [
      2,
      8
    ],
    [
      6,
      48
    ],
    [
      14,
      224
    ],
    [
      30,
      960
    ],
    [
      75,
      1215
    ],
    [
      62,
      3968
    ]
  ],
  "triple_pairs": [],
  "cross_limit": 1500,
  "direct_pairs": 1124250,
  "direct_prefix_pairs": [
    [
      2,
      8
    ],
    [
      6,
      48
    ],
    [
      14,
      224
    ],
    [
      30,
      960
    ],
    [
      75,
      1215
    ]
  ],
  "direct_triple_pairs": [],
  "radicals_compared": 1502,
  "cross_agrees": true,
  "first_uncovered_n": 10001
}
```

## 不符项

```text
[
  {
    "m": 2,
    "n": 8,
    "left": [
      2,
      3,
      2
    ],
    "right": [
      2,
      3,
      10
    ],
    "match_by_offset": [
      true,
      true,
      false
    ]
  },
  {
    "m": 6,
    "n": 48,
    "left": [
      6,
      7,
      2
    ],
    "right": [
      6,
      7,
      10
    ],
    "match_by_offset": [
      true,
      true,
      false
    ]
  },
  {
    "m": 14,
    "n": 224,
    "left": [
      14,
      15,
      2
    ],
    "right": [
      14,
      15,
      226
    ],
    "match_by_offset": [
      true,
      true,
      false
    ]
  },
  {
    "m": 30,
    "n": 960,
    "left": [
      30,
      31,
      2
    ],
    "right": [
      30,
      31,
      962
    ],
    "match_by_offset": [
      true,
      true,
      false
    ]
  },
  {
    "m": 75,
    "n": 1215,
    "left": [
      15,
      38,
      77
    ],
    "right": [
      15,
      38,
      1217
    ],
    "match_by_offset": [
      true,
      true,
      false
    ]
  },
  {
    "m": 62,
    "n": 3968,
    "left": [
      62,
      21,
      2
    ],
    "right": [
      62,
      21,
      3970
    ],
    "match_by_offset": [
      true,
      true,
      false
    ]
  }
]
```

## 自检或自审

```text
{
  "kind": "preset_rules",
  "finding": "抽取首个不符项，(2, 8) 第 3 项的根数分别为 2、10。只检查了有限起点。须区分两项命中和三项命中。",
  "blocker": "两项吻合不保证第三项吻合。没有控制搜索区间之外的起点。",
  "question": "怎样限制下一个区间内可能出现的三项候选？"
}
```

## 人工评论

```text
[
  "测试评论，检查第三项"
]
```

## 人工意见

```text
{
  "decision": "keep",
  "note": "自动测试模拟人工保留，未作真实人工验收"
}
```

## Lean 固定小例 · 未找到本地 Lean

```text
{
  "status": "missing",
  "commands": [],
  "version": null,
  "statements": {
    "qtThird": "theorem qtThird : (77 : Nat) % 7 = 0 ∧ (1217 : Nat) % 7 ≠ 0",
    "qtSquare": "theorem qtSquare : 1 + (8 : Nat) * (8 + 2) = (8 + 1) ^ 2",
    "qtCube": "theorem qtCube : ((2 : Nat) + 1) ^ 3 - 2 ^ 3 = 19 ∧ 6 * (2 : Nat) + 1 = 13"
  },
  "source_sha256": "bc2eb03bf6f6a0693d200cc2afe1a2ad98377f161e6a4d3e10f5d4ae65bd5357",
  "dependencies": {
    "qtThird": null,
    "qtSquare": null,
    "qtCube": null
  },
  "scope": "仅限三个固定小例，不证明 #850，也不验证用户输入。"
}
```
