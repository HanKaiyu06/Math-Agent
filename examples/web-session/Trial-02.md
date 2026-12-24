# 第 2 轮 · 用差值整除条件排查候选

[[Index]] · [[Feedback]]

已有不符项，转查差值整除这一必要条件。

预置路线 · 规则驱动

## 思路

```text
用差值整除条件排查候选
```

## 候选

```text
若三项逐项同素因子，R = rad(n(n+1)(n+2)) 的每个素因子都整除 n−m，故 R 整除 n−m。
```

## 假设

```text
m、n 为正且 m < n。该必要条件不依赖 abc。另行引入高度界才需要外部假设。
```

## 缺口

```text
整除只给必要条件。预印本的有效 abc 界仍有巨大阈值，不能直接排除全部正整数。
```

## 验证计划

```text
对每个两项命中计算 R 与余数，独立比较三项。Lean 仅核对 n=8 的平方等式。人工检查一般整除论证及定理依赖。
```

依据 · [Shorey–Tijdeman · §9 正整数与条件结果](https://arxiv.org/html/1612.05438v1#S9)

## 本地计算

6 对前缀候选中 6 对不满足整除条件，N=10000 内三项命中 0

## 上轮输入

```text
[
  {
    "round": 1,
    "route": "prefix",
    "title": "先匹配两项，再检查第三项",
    "evidence": "两项相同 6 对，第三项不同 6 对，N=10000 内三项命中 0",
    "counterexamples": 6,
    "blocker": "两项吻合不保证第三项吻合。没有控制搜索区间之外的起点。",
    "open_question": "怎样限制下一个区间内可能出现的三项候选？",
    "audit_kind": "preset_rules",
    "audit_finding": "抽取首个不符项，(2, 8) 第 3 项的根数分别为 2、10。只检查了有限起点。须区分两项命中和三项命中。",
    "comments": [
      "测试评论，检查第三项"
    ],
    "human": {
      "decision": "keep",
      "note": "自动测试模拟人工保留，未作真实人工验收"
    }
  }
]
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
    ],
    "radical": 30,
    "difference": 6,
    "remainder": 6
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
    ],
    "radical": 210,
    "difference": 42,
    "remainder": 42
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
    ],
    "radical": 23730,
    "difference": 210,
    "remainder": 210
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
    ],
    "radical": 447330,
    "difference": 930,
    "remainder": 930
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
    ],
    "radical": 693690,
    "difference": 1140,
    "remainder": 1140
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
    ],
    "radical": 2584470,
    "difference": 3906,
    "remainder": 3906
  }
]
```

## 自检或自审

```text
{
  "kind": "preset_rules",
  "finding": "抽取首个不符项，(2, 8) 第 3 项的根数分别为 2、10。没有逐项证明反向蕴含。有限核对无法验证外部定理。",
  "blocker": "整除只给必要条件。预印本的有效 abc 界仍有巨大阈值，不能直接排除全部正整数。",
  "question": "不使用未审查的预印本，如何进一步限制 R 与差值？"
}
```

## 人工评论

```text
[]
```

## 人工意见

```text
{
  "decision": "reject",
  "note": "自动测试模拟拒绝，缺少一般论证"
}
```

## Lean 固定小例 · 未运行

```text
{
  "status": "not_run",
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
