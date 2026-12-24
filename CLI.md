# QTrail 0.1.0 · 旧版命令行功能记录（仅指 CLI，网页版以 README 为准）

从 **Erdős #850 正整数版** 开始。每轮保留一个候选、可重算的证据、审查意见和未解决问题。人工决定下一步。在 Python 3.10+ 上使用标准库运行，无需安装包、下载数据或设置密钥。只有显式选择 `ask` 才会向 OpenAI 发送请求。

**随包已有实跑结果**　[研究地图](examples/erdos850/Index.md) · [六对失败候选](examples/erdos850/Failures.md) · [来源与依赖](examples/erdos850/Sources.md) · [条件归约草稿](examples/erdos850/Reduction.md) · [实际命令与输出](evidence/v0.1-tests.txt)

## 1　离线运行

解压后进入含本 README 的 `QTrail` 目录。在 macOS 或 Linux 终端运行下列命令。Windows 可将 `python3` 换为 `py -3`，建议使用 UTF-8 终端。`-B` 禁止生成字节码缓存，`-S` 跳过 site 初始化。

```sh
python3 -B -S -m qtrail erdos850 --limit 10000 --cross 1500 --out my850
python3 -B -S -m qtrail replay my850
python3 -B -S -m unittest discover -s tests -v
```

打开 `my850/Index.md`，或用 Obsidian 将 **my850 这一个目录** 打开为仓库。每个研究目录独立使用同一套页名。`--out` 必须指向父目录已存在的新目录，重复运行请换目录名。程序不会扫描其他笔记或自动续跑。

### 本次实测

| 工作 | 精确范围 | 结果 |
|---|---|---|
| 分组搜索 | $1\le m<n\le 10\,000$，根数算到 10,002 | 覆盖 49,995,000 对，前两项吻合 6 对，三项吻合 0 对 |
| 独立朴素复核 | $1\le m<n\le 1\,500$，根数核到 1,502 | 逐对检查 1,124,250 对，前两项吻合 5 对，三项吻合 0 对。与主搜索在共同区间的清单、根数全部一致 |
| 未覆盖 | 主搜索 $n\ge10\,001$，朴素复核 $n\ge1\,501$ | 无相应范围的排除结论。没有解决 #850 |

按 $n$ 升序，主搜索中两项吻合的候选为 $(2,8),(6,48),(14,224),(30,960),(75,1215),(62,3968)$。例如 $75$ 和 $1215$ 的签名分别为 $(15,38,77)$ 与 $(15,38,1217)$，第三项不同。

### 如何复核

令 $P(t)$ 为正整数 $t$ 的不同素因子集合，$\operatorname{rad}(t)$ 为这些素数的乘积，约定 $\operatorname{rad}(1)=1$。唯一分解保证比较根数等价于比较集合。三项签名为

$$
S(t)=(\operatorname{rad}(t),\operatorname{rad}(t+1),\operatorname{rad}(t+2)).
$$

1. `qtrail/erdos850.py` 从 1 到 $N+2$ 筛出所有根数。遍历 $n=1,\dots,N$，按前两项分组，取同组**所有**更小的 $m$，再比较第三项。异组必有一项不等，故可以跳过。覆盖对数 $N(N-1)/2$ 包括跳过的对。
2. 独立复核在 $K$ 内逐数试除并保留素因子集合，再用双重循环逐对比较集合，不复用筛表或分组。交叉核对所有 $1,\dots,K+2$ 的根数、两项清单和三项清单。出现差异则报错停止。
3. 强制 $2\le N\le10\,000$，$2\le K\le\min(N,1500)$。单数 `prime_factors` 和 `rad` 仅接受 1 至 10,002 的整数，`signature` 的起点最多 10,000。每份命中清单最多 128 对，超限就停止，不返回截断的“完整”结果。
4. 此案例只运行一轮确定性搜索，写入 `pending` 等待人工审查。模型无权调度它、扩大搜索上限或更改来源记录。较小的示范可用 `--limit 120 --cross 120`。

直接调用同一套离线工具也可以查看素因子。

```python
from qtrail.erdos850 import prime_factors, rad, signature, compare
print(sorted(prime_factors(75)), rad(1))
print(signature(1215))
print(compare(75, 1215))
```

### 定义域、条件与未审查环节

[题页](https://www.erdosproblems.com/850) 此次未能直接访问。整数措辞和例子参照[题目转录](https://www.dumbprime.com/erdos/problem/850/)。[Shorey–Tijdeman 第 9 节](https://arxiv.org/html/1612.05438v1#S9) 明确研究正整数。若对非零负整数按绝对值比较素因子集，$(-4,2)$ 在字面整数版本下给出例子，两组三项都是 $\{2\},\{3\},\{2\}$。每个素数都整除 0，涉及 0 需另行约定。本工具拒绝非正输入。

[ATG](https://github.com/openai/math/tree/main/preprints/Arithmetic-tensor-geometry-December-11-2026) → adelic comparison → Vojta → [有效 abc](https://github.com/openai/math/tree/main/preprints/The-abc-conjecture-December-11-2026) 是**待复核的依赖链**。随包来源页区分了查阅过的陈述与尚未验证的证明。有限搜索不依赖任何一篇预印本。

若暂时假定 OpenAI《The abc conjecture》Theorem A 成立且适用，取 $\varepsilon=3/4$，$1+\lceil1/\varepsilon\rceil=3$，$B=\operatorname{tow}_6(3\times10^{15})$。设正整数三项签名相同，$R=\operatorname{rad}(n(n+1)(n+2))$。每个相应素数整除 $n-m$，故 $R\mid(n-m)$ 且 $R<n$。由 $1+n(n+2)=(n+1)^2$ 得到互素三元组，根数为 $R$。假设给出

$$
(n+1)^2\le\max\{B,R^{7/4}\}.
$$

因 $R^{7/4}<n^2$，仅能条件性地得到 $(n+1)^2\le B$。这和 Shorey–Tijdeman 在 Baker 型显式猜想下使用的无阈值不等式有区别。**幂塔仅作符号记录**，程序无法穷尽该范围。预印本、适用条件和此归约均待独立审查。没有形式化验证。

## 2　人工审查与归档

阅读 `R01-Candidate.md`、`R01-Assumptions.md` 和 `R01-Tool.md`，对照 `Failures.md`、`Open.md` 与 `R01-Review.md`。检查区间端点、条件和推导后，可将意见写进一个新快照。下例展示如何记录一条审查意见，请按自己的检查结果改写。

```sh
python3 -B -S -m qtrail review my850 --round 1 --decision keep --reviewer "审查人" --note "保留有限区间记录。一般情形和预印本依赖仍待检查。" --out my850-reviewed
python3 -B -S -m qtrail replay my850-reviewed
```

`review` 仅对待审轮次生效，重算后生成新目录，原目录保留。`keep` 表示保留，`reject` 表示否决。`human_proof_reported` 仅供另有人工作出的论证陈述，系统不验证作者身份或论证内容。已有表达式冲突或 #850 的有限枚举不接受此标记。程序从不自动签署人工意见。

| 字段 | 解释 |
|---|---|
| `candidate` | 候选推导、假设、工具输入与待解决问题，文本可能含错 |
| `finite_match` / `counterexample` | 仅所列样例吻合，或精确算出首个不符点。还应人工核对定义域 |
| `coefficient_match` / `coefficient_mismatch` | 有理系数多项式在规定语法下的系数比较，只覆盖输入表达式 |
| `finite_search` | 所列有界区间内的枚举证据 |
| `review.decision` | 待审、人工决定或人工自报证明，和计算结果分别保存 |
| `automatic_proof` / `formal_proof` | 固定为 `none` / `not_implemented`。该 CLI 数值记录不运行 Lean。Web 版通过独立的 certificate 记录本轮验证，详见 README |

`session.json` 是重算输入。`replay` 从中提取候选，离线重算并比较结构与结果。它不连接模型，也不认证文件来源、Markdown 文本、论文或证明。每次存盘逐文件替换，整组文件无事务保证。请保留自己另写的笔记，`review` 重新生成页面时只带入结构化记录。多个模型也可能共同漏掉同一前提，因此没有以投票、模型自述或工具通过来认定证明的路径。

## 3　多项式与有理数实验

```sh
python3 -B -S -m qtrail demo --out algebra-demo
python3 -B -S -m qtrail check --lhs "1/3+1/6" --rhs "1/2" --out rationals
python3 -B -S -m qtrail check --lhs "x^2" --rhs "x" --points -1/2 0 1/2 --out samples
```

`demo` 是三个固定的离线检查。拟合式 $6x+1$ 在 $x=0,1$ 与 $(x+1)^3-x^3$ 吻合，到 $x=2$ 时左值 19、右值 13。修正式 $3x^2+3x+1$ 的升幂系数与左边同为 $[1,3,3]$。三条记录都留待人工审查。

`check` 不传 `--points` 时比较系数。可用 `--problem`、`--idea`、重复的 `--assume` 和 `--open-question` 记录自己的问题。表达式以负号开头可写 `--lhs=-x`。在终端中用引号包住表达式。

- 自写语法仅允许十进制整数、变量 `x`、括号、空格、`+ - * / ^`。乘法必须显写，除数须化为非零常数，指数为非负整数字面量。拒绝零多项式零次幂、小数、函数调用、其他名字和代码。`-x^2` 解释为 `-(x^2)`。
- 每式最多 192 字节、96 个词法单元、12 层括号。每个整数字面量最多 9 位，指数和中间次数最多 16。用 `fractions.Fraction` 计算，保留的系数分子分母各 ≤128 位，代入计算 ≤256 位。超限即停，部分可化简的式子也可能因中间结果过大被拒绝。
- 有限检查接受 1–12 个互异有理点，使用整数或 `p/q`，分母为正，分子分母各最多 9 位。假设是说明文字，不会自动变成约束。
- 工具不解释 Python 代码、不启动 shell、不执行模型输出，也没有让模型指定文件路径或网络地址的入口。

## 4　可选的 OpenAI 模型模式

**只有 `ask` 需要密钥。会向 OpenAI 发送数据，API 可能按使用量产生费用。** 使用操作系统或密钥管理器把 `OPENAI_API_KEY` 注入当前进程环境。程序不接受命令行密钥，不加载 `.env`，不打印或归档密钥、请求头和原始响应。不要把密钥、敏感题目或私人资料写进命令、问题或审查意见。归档是本地明文，终端也可能保留历史。

```sh
python3 -B -S -m qtrail ask "在 Q[x] 中，比较 (x+1)^3-x^3 与由两个样本拟合的直线。" --model gpt-4.1-mini --rounds 2 --out model-run
```

- 模型优先级为 `--model`、`OPENAI_MODEL`、默认 `gpt-4.1-mini`。请选账户可用且支持 [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) 与[结构化输出](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses) 的模型。缺密钥时明确报错，返回码 2，未发请求。
- 每轮仅一次固定 HTTPS 请求、一个结构化候选、一个本地工具。模型仅可提议 `samples` 或 `identity`。本地程序严格核对字段与大小。首轮发送题目、固定指令、格式等配置。只有 `next` 加非空意见才会发送下一轮，内容还包括先前的候选、检查结果和审查意见。`store=false` 不代表数据从未离开本机。
- 每轮先写待审快照，再显示证据。输入 `keep` 或 `reject` 并附意见即停止。直接回车、意见留空或 EOF 保留待审状态并停止。无自动重试。模型拒绝、超限、无效 JSON、网络错误均停止。首轮失败可能只留下空的新目录，之后失败会保留已完成的检查。
- 默认 2 轮，硬上限 4 轮。套接字超时 30 秒，单次最大 1,200 输出 token。请求体 ≤32 KiB，响应体 ≤64 KiB，候选 ≤4 KiB，工具结果 ≤12 KiB，归档 JSON ≤128 KiB。JSON 最深 16 层，拒绝重复键。
- 文本为单行 UTF-8。问题 ≤1,536 字节，思路 ≤768，假设 1–4 条、每条 ≤240，待查问题 ≤384，人工意见 ≤1,024，模型名和审查人各 ≤96。命令行最多 64 个参数、合计 16 KiB。较长历史可能先触发请求体限制。

本次仅用内存中的模拟 HTTPS 响应测试适配器，未连接模型 API，未验证真实账户、模型可用性、费用或线上兼容性。

## 5　验证与文件

在 macOS arm64 的 CPython 3.13.3 上实跑 **46 项单元测试全部通过**。首次测试发现负分数被命令行解析为选项，修复后已加入回归覆盖。测试还包括非法输入、极限与反例、独立复核故障、归档双链、重算篡改、人工闸门、模拟 HTTP 和密钥回显。Python 3.10 是目标最低版本，未在该解释器上实跑。完整命令、输出和退出码见 [TEST-RESULTS.txt](evidence/v0.1-tests.txt)。

- `qtrail/erdos850.py` 与 `qtrail/notes/` 负责有界搜索和来源、条件归约。
- `qtrail/algebra.py` 与 `qtrail/guard.py` 负责受限语法、精确计算和输入防护。
- `qtrail/study.py`、`qtrail/vault.py`、`qtrail/responses.py` 和 `qtrail/__main__.py` 分别负责研究循环、归档、模型适配和命令行。
- `tests/` 是标准库 unittest 测试，`examples/` 是本次运行生成的独立研究目录。

[MathRaft Harness 的公开 README](https://github.com/SHENMR-web/MathRaft_Harness) 提供了分阶段探索和核验的思路。QTrail 是独立编写的命令行原型，不包含该项目的代码、安装包或模型。
