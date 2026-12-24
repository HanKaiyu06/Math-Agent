# Math Agent

**一个能记住失败尝试、检索相似难点、用 Lean 4 检验候选步骤的本地数学研究工作台。**

Math Agent turns each attempt into a searchable research note. It keeps model suggestions, finite computations and Lean-checked statements separate.

[快速开始](#快速开始) · [系统架构](#系统架构) · [实验与复现](#实验与复现) · [使用手册](GUIDE.zh-CN.md) · [提示词](Math-Agent-Prompts.md) · [CLI](CLI.md)

## 一个例子

取两组三个连续的正整数。如果前两项的素因子集合分别相同，第三项也一定满足这个条件吗？

考虑 `(75, 76, 77)` 和 `(1215, 1216, 1217)`。两组的第一项都只有素因子 3 和 5，第二项都只有素因子 2 和 19。但 11 整除 77，却不整除 1217。

工作台记录了模型尝试过的四个无效见证，以及第五次选中 11 后通过 Lean 检验的步骤。这个反例排除了这一对候选，并说明只比较前两项不够。更大范围的数学问题仍需独立研究。

[五次尝试的记录](examples/agent/Pair.json) · [对应的 Lean 声明](examples/agent/Pair.lean)

## 系统架构

每一步先冻结当前已知、目标与已有诊断，再检索历史经验。任务控制器只执行允许的动作，并把本轮结果留给下一步。

```mermaid
flowchart TD
    UI["本机网页 · 命令行"] --> C["任务控制器 · 预算、暂停与续跑"]
    C --> B["提取当前结构、难点与先前失败"]
    B --> R["向量检索 · 展开相邻笔记"]
    M[("本地研究库 · SQLite 与 Markdown")] --> R
    R --> P["选择候选动作 · 本地模型、对话协作或已授权的远程模型"]
    P --> G{"校验动作与参数"}
    G --> L["Lean 4 · 固定目标和受限策略"]
    G --> N["有限计算 · 枚举与独立复核"]
    G --> H["自由推导 · 等待人工复核"]
    L --> E["归档步骤、证据与适用范围"]
    N --> E
    H --> E
    E --> M
    E --> D{"仍有预算且需要继续？"}
    D -->|继续| C
    D -->|结束或暂停| O["保存进度 · 导出记录"]
    classDef primary fill:#164b43,color:#ffffff,stroke:#164b43
    classDef memory fill:#e5f4ec,color:#153c34,stroke:#4a8872
    classDef check fill:#fff3df,color:#63380e,stroke:#b67b30
    class C,P primary
    class B,R,M,E memory
    class L,N,H check
```

| 模块 | 职责 | 入口 |
|---|---|---|
| 任务控制 | 检查预算和修订号，记录检查点，管理暂停与恢复 | [campaign.py](qtrail/campaign.py) |
| 研究记忆 | 分别编码难点、结构和已有失败，查询近邻并沿已记录的关系展开一跳 | [alignment.py](qtrail/alignment.py) · [memory.py](qtrail/memory.py) |
| 模型接入 | 提供本地选择、人工协作和可选的远程推理，验证返回的结构 | [gateway.py](qtrail/gateway.py) |
| 形式验证 | 从有限策略表构造 Lean 源码，检查退出状态、诊断与公理依赖 | [autolean.py](qtrail/autolean.py) · [leancheck.py](qtrail/leancheck.py) |
| 数值实验 | 用分组筛选和独立的朴素枚举复核有限范围 | [erdos850.py](qtrail/erdos850.py) |

检索时，难点、结构和失败诊断的默认权重分别为 **60%、25%、15%**。缺少失败诊断时，前两项按比例重新分配。相似度只用来找候选资料。每条建议仍需核对原问题的定义域、假设与量词方向。

## 快速开始

使用 Python 3.10 或更高版本。在仓库根目录执行以下命令即可打开网页。基本界面与对话协作只依赖 Python 标准库。

```sh
python3 -B -S run.py --open
```

打开 [本机工作台](http://127.0.0.1:8765/research)，选择「自由问题」和「对话协作」。试试输入“两个连续函数在子集上相等，何时能推出处处相等？”每一轮都能查看实际输入、候选建议和相邻笔记。

| 可选功能 | 需要配置的环境 |
|---|---|
| 本地模型与向量检索 | Apple Silicon 可依次运行 `python3 -B -S setup_local.py` 和 `python3 -B -S setup_embedding.py` |
| 多项式与数对验证 | 单独安装 [Lean 4](https://lean-lang.org/) 的 [指定版本](lean-toolchain)，运行 `python3 -B -S run.py --check` |
| 远程推理 | 在本机单独配置并显式启用。详见[连接方式与预算](GUIDE.zh-CN.md) |

## 实验与复现

| 实验 | 观察结果 | 证据 |
|---|---|---|
| Erdős #850 正整数版本 | 检查了 `1 ≤ m < n ≤ 10000` 的 49,995,000 对整数。前两项吻合的 6 对均由 Lean 逐对排除 | [运行与复验记录](evidence/research-1.0.json) |
| 跨领域笔记检索 | 12 道补充题中，直接检索首位命中 5 道，结构化检索命中 6 道。前三名命中数分别为 11 和 12 | [逐题排名](examples/v1/evaluation.json) |
| 自动测试 | 配置完整的环境中通过 119 项测试，另有 7 份导出的 Lean 文件通过独立复验 | [测试记录](evidence/tests-1.0.txt) · [复验脚本](examples/v1/validate.py) |

有限枚举只覆盖列明的范围。检索对照使用 6 条人工整理的历史笔记和合成题，样本量较小。自由推导只作为建议保存，不能自动获得形式验证状态。

```sh
python3 -B -S -m unittest discover -s tests
python3 -B -S -m tests.http_flow
```

配置本地模型和 Lean 后，可在项目目录复现实验。以下命令会更新对应的实验结果文件。

```sh
python3 -B -S examples/v1/validate.py
python3 -B -S examples/v1/benchmark.py
```

## 隐私与数据

- 工作台只监听本机回环地址。研究记录以明文存放在 `.research/`。请勿将本机服务暴露到公网。
- 模型权重、工具链、账户配置、密钥文件与研究数据库均已列入 [Git 忽略规则](.gitignore)。示例目录仅包含随项目提供的数学实验材料。
- 默认不开启远程推理。启用后仅在授权范围内发送任务信息。外发历史笔记摘要需要额外勾选。分享导出文件前请检查题面、笔记和工具反馈。
