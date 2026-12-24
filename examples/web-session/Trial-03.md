# 第 3 轮 · 检验合并素因子能否保留顺序

[[Index]] · [[Feedback]]

上一条路线被拒绝，改查合并集合造成的信息丢失。

预置路线 · 规则驱动

## 思路

```text
检验合并素因子能否保留顺序
```

## 候选

```text
用三个根数的最小公倍数表示素因子并集。寻找并集相同、逐项签名却不同的起点。
```

## 假设

```text
正整数范围内，逐项相同必然推出并集相同。这里试探逆命题。
```

## 缺口

```text
并集丢失了素因子所在的位置。逆命题若失败，只能将并集作为筛选条件。
```

## 验证计划

```text
按最小公倍数分组，列出同组配对及首个不符位置。人工区分逆命题反例与 #850 候选。固定 Lean 小例没有验证此逆命题。
```

依据 · [Erdős #850 · 原题入口（本次未直读）](https://www.erdosproblems.com/850)

## 本地计算

并集相同 20 对，逐项不同 20 对，N=10000 内三项命中 0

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
  },
  {
    "round": 2,
    "route": "gap",
    "title": "用差值整除条件排查候选",
    "evidence": "6 对前缀候选中 6 对不满足整除条件，N=10000 内三项命中 0",
    "counterexamples": 6,
    "blocker": "整除只给必要条件。预印本的有效 abc 界仍有巨大阈值，不能直接排除全部正整数。",
    "open_question": "不使用未审查的预印本，如何进一步限制 R 与差值？",
    "audit_kind": "preset_rules",
    "audit_finding": "抽取首个不符项，(2, 8) 第 3 项的根数分别为 2、10。没有逐项证明反向蕴含。有限核对无法验证外部定理。",
    "comments": [],
    "human": {
      "decision": "reject",
      "note": "自动测试模拟拒绝，缺少一般论证"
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
    "m": 1,
    "n": 2,
    "left": [
      1,
      2,
      3
    ],
    "right": [
      2,
      3,
      2
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 3,
    "n": 4,
    "left": [
      3,
      2,
      5
    ],
    "right": [
      2,
      5,
      6
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 6,
    "n": 7,
    "left": [
      6,
      7,
      2
    ],
    "right": [
      7,
      2,
      3
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 3,
    "n": 8,
    "left": [
      3,
      2,
      5
    ],
    "right": [
      2,
      3,
      10
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 4,
    "n": 8,
    "left": [
      2,
      5,
      6
    ],
    "right": [
      2,
      3,
      10
    ],
    "match_by_offset": [
      true,
      false,
      false
    ]
  },
  {
    "m": 9,
    "n": 10,
    "left": [
      3,
      10,
      11
    ],
    "right": [
      10,
      11,
      6
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 5,
    "n": 14,
    "left": [
      5,
      6,
      7
    ],
    "right": [
      14,
      15,
      2
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 24,
    "n": 25,
    "left": [
      6,
      5,
      26
    ],
    "right": [
      5,
      26,
      3
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 12,
    "n": 26,
    "left": [
      6,
      13,
      14
    ],
    "right": [
      26,
      3,
      14
    ],
    "match_by_offset": [
      false,
      false,
      true
    ]
  },
  {
    "m": 5,
    "n": 48,
    "left": [
      5,
      6,
      7
    ],
    "right": [
      6,
      7,
      10
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 14,
    "n": 48,
    "left": [
      14,
      15,
      2
    ],
    "right": [
      6,
      7,
      10
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 34,
    "n": 49,
    "left": [
      34,
      35,
      6
    ],
    "right": [
      7,
      10,
      51
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 20,
    "n": 54,
    "left": [
      10,
      21,
      22
    ],
    "right": [
      6,
      55,
      14
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 13,
    "n": 63,
    "left": [
      13,
      14,
      15
    ],
    "right": [
      21,
      2,
      65
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 55,
    "n": 75,
    "left": [
      55,
      14,
      57
    ],
    "right": [
      15,
      38,
      77
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 20,
    "n": 98,
    "left": [
      10,
      21,
      22
    ],
    "right": [
      14,
      33,
      10
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 54,
    "n": 98,
    "left": [
      6,
      55,
      14
    ],
    "right": [
      14,
      33,
      10
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 33,
    "n": 119,
    "left": [
      33,
      34,
      35
    ],
    "right": [
      119,
      30,
      11
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 169,
    "n": 323,
    "left": [
      13,
      170,
      57
    ],
    "right": [
      323,
      6,
      65
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  },
  {
    "m": 89,
    "n": 623,
    "left": [
      89,
      30,
      91
    ],
    "right": [
      623,
      78,
      5
    ],
    "match_by_offset": [
      false,
      false,
      false
    ]
  }
]
```

## 自检或自审

```text
{
  "kind": "preset_rules",
  "finding": "抽取首个不符项，(1, 2) 第 1 项的根数分别为 1、2。并集相同仍需核对顺序。逆命题的反例不回答原题。",
  "blocker": "并集丢失了素因子所在的位置。逆命题若失败，只能将并集作为筛选条件。",
  "question": "最少需要保留多少位置信息才能排除并集误判？"
}
```

## 人工评论

```text
[]
```

## 人工意见

```text
{
  "decision": "stop",
  "note": "测试停止，非真实人工验收"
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
