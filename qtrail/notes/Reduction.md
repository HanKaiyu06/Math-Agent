# 条件归约草稿 · 待人工核验

[[Index|研究地图]] · [[Problem|正整数版]] · [[Sources|依赖与出处]] · [[R01-Tool|有限实验]] · [[Open|未覆盖范围]]

**状态为候选推导。** 下述论证假设预印本的有效 abc 结论可在这里原样使用。证明、常数和适用条件尚待独立审查。未作形式化验证。

## 1　单独列明外部假设

暂取 OpenAI《The abc conjecture》Theorem A 所写的命题。正整数 $a+b=c$ 互素，$\varepsilon>0$，设 $L=1+\lceil1/\varepsilon\rceil$（原稿用 $N$，这里改用 $L$ 以免与搜索上限混淆）。假设

$$
c\le \max\{\operatorname{tow}_6(10^{15}L),\,\operatorname{rad}(abc)^{1+\varepsilon}\}.
$$

其中 $\operatorname{tow}_0(t)=t$，$\operatorname{tow}_{j+1}(t)=2^{\operatorname{tow}_j(t)}$。取 $\varepsilon=3/4$ 得 $L=3$，记 $B=\operatorname{tow}_6(3\times10^{15})$。这里只保留符号，不计算幂塔。

## 2　检查假想反例怎样进入该不等式

设正整数 $1\le m<n$ 的三项素因子集合逐项相等。令 $R=\operatorname{rad}(n(n+1)(n+2))$。

1. 任取 $p\mid R$，有某个 $i\in\{0,1,2\}$ 使 $p\mid n+i$。同一位置的素因子集合相同，所以 $p\mid m+i$，进而 $p\mid n-m$。由于 $R$ 是不同素数的积，$R\mid(n-m)$，从而 $R\le n-m<n$。
2. 取 $(a,b,c)=(1,n(n+2),(n+1)^2)$。三者为正且 $a+b=c$。后两者相差 1，故两两互素。平方不改变素因子集合，所以 $\operatorname{rad}(abc)=R$，即使 $n$ 与 $n+2$ 有公因子也成立。
3. 因 $n\ge2$，有 $R^{7/4}<n^{7/4}<n^2<(n+1)^2=c$。在上述假设下，$c\le\max\{B,R^{7/4}\}$ 迫使 $(n+1)^2\le B$。

## 3　剩余缺口

- Shorey–Tijdeman 第 9 节在 Baker 型猜想下利用无此阈值的严格不等式 (22)。不能把含有 $B$ 的最大值界替换成那个不等式。上面也没有从通常的带乘法常数的 abc 形式推出同一阈值。
- 即使接受 Theorem A，凡是 $n>N$ 且 $(n+1)^2\le B$ 的部分仍需处理。这里的搜索无法穷尽这个符号界。若不接受该假设，实验对所有 $n>N$ 均不提供排除结论。
- 下次人工审查应核对 [[Sources]] 所列中间依赖和适用条件，另行寻找覆盖剩余范围的论证。有限搜索不证明 #850。
