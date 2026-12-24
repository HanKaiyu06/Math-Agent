# 来源与依赖 · Erdős #850

[[Index|研究地图]] · [[Problem|定义域]] · [[Reduction|条件归约]] · [[R01-Tool|独立计算]] · [[Open|待核验]]

## 研究口径

[原题页 #850](https://www.erdosproblems.com/850) 在本次查阅中受站点访问限制，未能直接核对最新措辞、评论或状态。[题目转录](https://www.dumbprime.com/erdos/problem/850/) 用于交叉核对整数措辞及两项例子。这里不对题目当前解决状态作判断。

[Shorey 与 Tijdeman，arXiv:1612.05438v1，第 9 节](https://arxiv.org/html/1612.05438v1#S9) 的 Theorem 9.1 明确取两个不同的**正整数**，条件为其 Conjecture 9.1（Baker 型显式 abc）。定义域和式 (21)、(22) 已与正文对照。本文只复述条件关系，没有独立审定全文及其引用的证明。

- 代码只处理正整数，约定 $P(1)=\varnothing$，$\operatorname{rad}(1)=1$。
- 若非零整数按绝对值取素因子集合，$(-4,2)$ 逐项比较的是 $(4,3,2)$ 和 $(2,3,4)$，两边集合依次为 $\{2\},\{3\},\{2\}$。这是该字面整数解释下的例子，不属于正整数版。
- 每个素数都整除 0。若允许出现 0，如何定义素因子集合和根数必须另作说明，程序一律拒绝。
- $(75,1215)$ 的前两项分别给出 $\{3,5\},\{2,19\}$，第三项 $77$ 和 $1217$ 的根数不同。此例是两项测试的阳性对照，只有上限至少为 1215 的主搜索才覆盖该对。

## 预印本的依赖路线

下表记录 2026 年 12 月 11 日版的文本依据。箭头表示有待检查的数学依赖，不表示已经验证了蕴含。GitHub 主分支可能更新。

| 位置 | 查阅到的内容 | 待核验 |
|---|---|---|
| [Arithmetic tensor geometry](https://github.com/openai/math/tree/main/preprints/Arithmetic-tensor-geometry-December-11-2026) | 目录 README 将后续应用指向 [Adelic comparison](https://github.com/openai/math/tree/main/preprints/Adelic-comparison-for-tensors-and-Hodge-filtrations-December-11-2026) | 几何估计、比较定理及其假设 |
| [Vojta’s conjecture and strong Bombieri–Lang](https://github.com/openai/math/tree/main/preprints/Vojtas-conjecture-and-strong-Bombieri-Lang-December-11-2026) | 正文引言约第 649–660 行及比较章节引用算术张量几何和 adelic comparison | 截断高度不等式、例外集和有效常数 |
| [The abc conjecture](https://github.com/openai/math/tree/main/preprints/The-abc-conjecture-December-11-2026) | 对照 README 和 [正文 Theorem A](https://github.com/openai/math/blob/main/preprints/The-abc-conjecture-December-11-2026/build/main.tex#L116-L137) 的最大值形式、取整和幂塔定义 | 从 Vojta 专门化到三点标记直线、常数传递、证明正确性及这里的应用 |

依赖简写为 **ATG → adelic comparison → Vojta → 有效 abc → [[Reduction]]**。仅比较了相关陈述和引用位置，未逐步复核证明。题目计算不读取论文，也不调用任何网络服务。

供版本比对的 Git blob 标识（非仓库提交号）如下。

- ATG 目录 README 为 eb8f8bab8b4d80b6169caa324271ba1ae3c5320d
- Vojta 正文 build/main.tex 为 4db3eaad8ae5815550a79cc4557238422d28d919
- abc 正文 build/main.tex 为 c6e8f56d4b1fc5666b332365ca69c2824d4130ac

[原仓库说明](https://github.com/openai/math) 提醒各稿的核验程度不同。本研究命题没有形式化证明。Web 的 Lean 小例与这些命题分开记录。请独立核对版本、所用定理和每个证明步骤。
