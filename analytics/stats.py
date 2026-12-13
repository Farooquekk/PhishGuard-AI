"""Small, dependency-free statistics for the research chapter."""
import math
import statistics


def _betacf(a, b, x, max_iter=200, eps=3e-14):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c
        c = c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c
        c = c if abs(c) > 1e-300 else 1e-300
        delta = d * c
        h *= delta
        if abs(delta - 1) < eps:
            break
    return h


def betainc(a, b, x):
    """Regularised incomplete beta function I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return bt * _betacf(a, b, x) / a
    return 1 - bt * _betacf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    return betainc(df / 2, 0.5, df / (df + t * t))


def paired_summary(pre, post):
    """Paired t-test and Cohen's d (dz) for matching lists of pre/post scores."""
    n = len(pre)
    if n == 0:
        return {"n": 0}
    diffs = [b - a for a, b in zip(pre, post)]
    out = {"n": n, "mean_pre": round(statistics.mean(pre), 2), "mean_post": round(statistics.mean(post), 2),
           "mean_diff": round(statistics.mean(diffs), 2)}
    if n < 2:
        return out
    sd = statistics.stdev(diffs)
    out["sd_diff"] = round(sd, 2)
    if sd == 0:
        out.update(t=None, df=n - 1, p=None, cohens_d=None)
        return out
    t = statistics.mean(diffs) / (sd / math.sqrt(n))
    out.update(t=round(t, 3), df=n - 1, p=round(t_two_sided_p(t, n - 1), 4), cohens_d=round(statistics.mean(diffs) / sd, 2))
    return out


def cronbach_alpha(rows):
    """rows: list of equal-length lists of item scores, one list per respondent."""
    k = len(rows[0]) if rows else 0
    if k < 2 or len(rows) < 2:
        return None
    item_vars = [statistics.pvariance([r[i] for r in rows]) for i in range(k)]
    total_var = statistics.pvariance([sum(r) for r in rows])
    if total_var == 0:
        return None
    return round(k / (k - 1) * (1 - sum(item_vars) / total_var), 3)
