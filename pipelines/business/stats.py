"""Small statistics toolbox (stdlib): Mann-Whitney U and bootstrap confidence intervals."""
from __future__ import annotations
import itertools, math, random
from statistics import mean, median

EXACT_LIMIT = 50_000   # enumerate permutations when C(N, n1) is at most this many


def _ranks(values):
    """Average ranks (1-based) with ties."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        r = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = r
        i = j + 1
    return ranks


def mann_whitney_u(x, y):
    """Two-sided Mann-Whitney U test. Returns dict with u (for x), u_y, p, method and rank-biserial effect.
    Exact permutation p when feasible (handles ties), else normal approximation with tie and continuity correction."""
    x, y = [float(v) for v in x], [float(v) for v in y]
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        raise ValueError("both groups need at least one value")
    pooled = x + y
    ranks = _ranks(pooled)
    r1 = sum(ranks[:n1])
    u1 = r1 - n1 * (n1 + 1) / 2
    u2 = n1 * n2 - u1
    mu = n1 * n2 / 2
    N = n1 + n2
    if math.comb(N, n1) <= EXACT_LIMIT:
        obs = abs(u1 - mu)
        hit = tot = 0
        for idx in itertools.combinations(range(N), n1):
            s = sum(ranks[i] for i in idx) - n1 * (n1 + 1) / 2
            tot += 1
            if abs(s - mu) >= obs - 1e-9:
                hit += 1
        p, method = hit / tot, "exact"
    else:
        counts = {}
        for v in pooled:
            counts[v] = counts.get(v, 0) + 1
        tie = sum(t ** 3 - t for t in counts.values())
        sd = math.sqrt(n1 * n2 / 12 * ((N + 1) - tie / (N * (N - 1))))
        if sd == 0:
            p = 1.0
        else:
            z = (abs(u1 - mu) - 0.5) / sd
            p = min(1.0, math.erfc(max(z, 0.0) / math.sqrt(2)))
        method = "normal"
    return {"u": u1, "u_other": u2, "n1": n1, "n2": n2, "p": p, "method": method,
            "rank_biserial": (u1 - u2) / (n1 * n2)}   # >0: x tends to be larger


def bootstrap_ci(values, stat=mean, n_boot=2000, alpha=0.05, seed=0):
    """Percentile bootstrap CI for stat(values). Deterministic for a given seed."""
    vals = [float(v) for v in values]
    if not vals:
        raise ValueError("no values")
    rnd = random.Random(seed)
    n = len(vals)
    est = sorted(stat([vals[rnd.randrange(n)] for _ in range(n)]) for _ in range(n_boot))
    return {"estimate": stat(vals), "low": _pct(est, alpha / 2), "high": _pct(est, 1 - alpha / 2),
            "n": n, "n_boot": n_boot, "alpha": alpha}


def bootstrap_diff_ci(x, y, stat=mean, n_boot=2000, alpha=0.05, seed=0):
    """Percentile bootstrap CI for stat(x) - stat(y), resampling each group independently."""
    x, y = [float(v) for v in x], [float(v) for v in y]
    if not x or not y:
        raise ValueError("both groups need values")
    rnd = random.Random(seed)
    nx, ny = len(x), len(y)
    d = sorted(stat([x[rnd.randrange(nx)] for _ in range(nx)]) - stat([y[rnd.randrange(ny)] for _ in range(ny)])
               for _ in range(n_boot))
    return {"estimate": stat(x) - stat(y), "low": _pct(d, alpha / 2), "high": _pct(d, 1 - alpha / 2),
            "nx": nx, "ny": ny, "n_boot": n_boot, "alpha": alpha}


def _pct(sorted_vals, q):
    k = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


__all__ = ["mann_whitney_u", "bootstrap_ci", "bootstrap_diff_ci", "mean", "median"]
