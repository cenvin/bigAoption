"""轻量统计检验（纯标准库）。

用于回答"样本外盈利是能力还是随机"以及"挑最优时做了多少次比较"：

- ``binom_test``：盈利次数的精确二项检验（原假设 p=0.5）；
- ``bootstrap_ci``：任意统计量的 bootstrap 置信区间；
- ``bh_fdr``：Benjamini–Hochberg 多重比较校正；
- ``sign_test_p``：单期盈亏符号检验。
"""
from __future__ import annotations

import math
import random
import statistics
from collections.abc import Iterable, Callable


def binom_test(k: int, n: int, p: float = 0.5) -> float:
    """双尾精确二项检验。n=0 时返回 1.0。"""
    if n <= 0:
        return 1.0
    k = min(max(k, 0), n)
    pmf = [math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    observed = pmf[k]
    return min(1.0, sum(v for v in pmf if v <= observed + 1e-12))


def bootstrap_ci(values: Iterable[float], stat: Callable[[list[float]], float] = statistics.mean,
                 n_boot: int = 2000, alpha: float = 0.05, seed: int = 20261128
                 ) -> tuple[float | None, float | None]:
    """返回 (下界, 上界)；样本为空时返回 (None, None)。"""
    vals = list(values)
    if not vals:
        return None, None
    rng = random.Random(seed)
    n = len(vals)
    boots = sorted(stat([vals[rng.randrange(n)] for _ in range(n)])
                   for _ in range(n_boot))
    lo = int(alpha / 2 * n_boot)
    hi = min(n_boot - 1, int((1 - alpha / 2) * n_boot))
    return boots[lo], boots[hi]


def bh_fdr(pvalues: Iterable[float], alpha: float = 0.05) -> list[bool]:
    """Benjamini–Hochberg FDR 校正，返回每个假设是否被拒绝。"""
    p = list(pvalues)
    m = len(p)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: p[i])
    reject = [False] * m
    last = -1
    for i in range(m - 1, -1, -1):
        if p[order[i]] <= alpha * (i + 1) / m:
            last = i
            break
    for j in range(last + 1):
        reject[order[j]] = True
    return reject


def sign_test_p(nets: Iterable[float]) -> float:
    """逐期盈亏的符号检验（忽略持平期）。"""
    vals = list(nets)
    pos = sum(1 for v in vals if v > 0)
    n = pos + sum(1 for v in vals if v < 0)
    return binom_test(pos, n)


def significance_label(p: float | None, n: int, alpha: float = 0.05) -> str:
    if p is None or n < 5:
        return "样本不足"
    return "显著" if p < alpha else "不显著"
