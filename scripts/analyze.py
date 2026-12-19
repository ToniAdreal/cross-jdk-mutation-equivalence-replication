#!/usr/bin/env python3
"""Cross-JDK mutation stability analysis per frozen contract.

Usage: analyze.py <mutants.csv> <summary.json>
Stdlib only (statistics implemented directly; no scipy dependency).
Contract: handoff_lines/ist/EXPERIMENT_CONTRACT.md sections 4-5.
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict

KEY = ["mutatedClass", "mutatedMethod", "methodDescription",
       "lineNumber", "mutator", "index", "description"]


import re as _re
_LAMBDA = _re.compile(r"(lambda\$[A-Za-z0-9_$]*)\$\d+")


_UNBOX = {
    "Ljava/lang/Boolean;": "Z", "Ljava/lang/Byte;": "B",
    "Ljava/lang/Character;": "C", "Ljava/lang/Short;": "S",
    "Ljava/lang/Integer;": "I", "Ljava/lang/Long;": "J",
    "Ljava/lang/Float;": "F", "Ljava/lang/Double;": "D",
}


def norm_key(r):
    """Mutant identity key with synthetic-lambda artifacts normalized.

    Two javac 21 vs 25 synthetic-method differences are compiler naming
    artifacts, not mutant identity: (1) lambda index numbering
    (Validate lambda$toSupplier$1 vs $0, same line); (2) lambda impl
    method parameter boxing (ArrayUtils subarray lambdas: (I)[B vs
    (Ljava/lang/Integer;)[B, same line/mutator/status). For lambda$
    methods only, the index is wildcarded and boxed parameter types in
    methodDescription are unboxed.
    """
    vals = []
    is_lambda = r["mutatedMethod"].startswith("lambda$")
    for k in KEY:
        v = r[k]
        if k in ("mutatedMethod", "description"):
            v = _LAMBDA.sub(r"\1$*", v)
        if k == "methodDescription" and is_lambda:
            for boxed, prim in _UNBOX.items():
                v = v.replace(boxed, prim)
        vals.append(v)
    return tuple(vals)
EQ_BOUND_PP = 1.0


def score(rows):
    c = Counter(r["status"] for r in rows)
    killed, survived = c.get("KILLED", 0), c.get("SURVIVED", 0)
    denom = killed + survived
    return {
        "counts": dict(c),
        "total": len(rows),
        "score_covered": (killed / denom) if denom else None,
        "score_all": (killed / len(rows)) if rows else None,
    }


def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def t_cdf(t, df):
    # regularized incomplete beta via continued fraction
    x = df / (df + t * t)
    a, b = df / 2.0, 0.5
    # betacf
    def betacf(a, b, x):
        MAXIT, EPS, FPMIN = 200, 3e-14, 1e-300
        qab, qap, qam = a + b, a + 1.0, a - 1.0
        c = 1.0
        d = 1.0 - qab * x / qap
        if abs(d) < FPMIN:
            d = FPMIN
        d = 1.0 / d
        h = d
        for m in range(1, MAXIT + 1):
            m2 = 2 * m
            aa = m * (b - m) * x / ((qam + m2) * (a + m2))
            d = 1.0 + aa * d
            if abs(d) < FPMIN:
                d = FPMIN
            c = 1.0 + aa / c
            if abs(c) < FPMIN:
                c = FPMIN
            d = 1.0 / d
            h *= d * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
            d = 1.0 + aa * d
            if abs(d) < FPMIN:
                d = FPMIN
            c = 1.0 + aa / c
            if abs(c) < FPMIN:
                c = FPMIN
            d = 1.0 / d
            de = d * c
            h *= de
            if abs(de - 1.0) < EPS:
                break
        return h
    def betai(a, b, x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                      + a * math.log(x) + b * math.log(1 - x))
        if x < (a + 1) / (a + b + 2):
            return bt * betacf(a, b, x) / a
        return 1 - bt * betacf(b, a, 1 - x) / b
    ib = betai(a, b, x)
    return 1 - 0.5 * ib if t >= 0 else 0.5 * ib


def t_ppf(p, df):
    lo, hi = -100.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def mean(xs):
    return sum(xs) / len(xs)


def sd(xs):
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else 0.0


def wilson(k, n, z=1.959964):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def fisher_exact(a, b, c, d):
    # two-sided Fisher exact via hypergeometric sums
    def logC(n, k):
        if k < 0 or k > n:
            return float("-inf")
        return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
    n = a + b + c + d
    r1, c1 = a + b, a + c
    def prob(x):
        return math.exp(logC(c1, x) + logC(n - c1, r1 - x) - logC(n, r1))
    p_obs = prob(a)
    lo = max(0, r1 - (n - c1))
    hi = min(r1, c1)
    return sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p_obs * (1 + 1e-9))


def main():
    rows = list(csv.DictReader(open(sys.argv[1])))
    main_rows = [r for r in rows if r["rerun"] == ""]
    by = defaultdict(list)
    for r in main_rows:
        by[(r["project"], r["class_short"], r["jdk"])].append(r)

    classes = sorted({(p, s) for (p, s, j) in by})
    per_class = {}
    deltas = []
    matched_total = 0
    flips_total = 0
    flip_dir = Counter()
    ks_pairs = 0
    mut_flip = defaultdict(lambda: [0, 0])  # mutator -> [flips, ks_pairs]
    migrations = Counter()
    flip_details = []

    for (proj, short) in classes:
        r21 = by.get((proj, short, "21"), [])
        r25 = by.get((proj, short, "25"), [])
        s21, s25 = score(r21), score(r25)
        entry = {"jdk21": s21, "jdk25": s25}
        if s21["score_covered"] is not None and s25["score_covered"] is not None:
            d = (s25["score_covered"] - s21["score_covered"]) * 100
            entry["delta_pp"] = d
            deltas.append(d)
        # Multiset matching: PIT emits distinct mutants sharing the 7-tuple key
        # (136 duplicate keys in phase-1 data). Group by key, pair within group
        # after sorting by status order; count pair disagreements.
        ORDER = {"KILLED": 0, "SURVIVED": 1, "NO_COVERAGE": 2, "TIMED_OUT": 3,
                 "MEMORY_ERROR": 4, "RUN_ERROR": 5, "NON_VIABLE": 6}
        g21, g25 = defaultdict(list), defaultdict(list)
        for r in r21:
            g21[norm_key(r)].append(r)
        for r in r25:
            g25[norm_key(r)].append(r)
        keys = set(g21) & set(g25)
        matched_n = sum(min(len(g21[k]), len(g25[k])) for k in keys)
        entry["matched"] = matched_n
        entry["matched_keys"] = len(keys)
        entry["unmatched_21"] = len(r21) - matched_n
        entry["unmatched_25"] = len(r25) - matched_n
        entry["match_rate"] = matched_n / max(len(r21), len(r25)) if max(len(r21), len(r25)) else None
        matched_total += matched_n
        cflips = 0
        for k in keys:
            a_list = sorted(g21[k], key=lambda r: ORDER.get(r["status"], 9))
            b_list = sorted(g25[k], key=lambda r: ORDER.get(r["status"], 9))
            for ra, rb in zip(a_list, b_list):
                a, b = ra["status"], rb["status"]
                if a in ("KILLED", "SURVIVED") and b in ("KILLED", "SURVIVED"):
                    ks_pairs += 1
                    mut = ra["mutator"].split(".")[-1]
                    mut_flip[mut][1] += 1
                    if a != b:
                        cflips += 1
                        flips_total += 1
                        flip_dir[f"{a}->{b}"] += 1
                        mut_flip[mut][0] += 1
                        flip_details.append({
                            "class": short, "method": ra["mutatedMethod"],
                            "line": ra["lineNumber"], "mutator": mut,
                            "jdk21": a, "jdk25": b,
                            "description": ra["description"],
                        })
                elif a != b:
                    migrations[f"{a}->{b}"] += 1
        entry["flips"] = cflips
        per_class[f"{proj}__{short}"] = entry

    out = {"per_class": per_class, "matched_total": matched_total,
           "ks_pairs": ks_pairs, "flips_total": flips_total,
           "flip_directions": dict(flip_dir),
           "migrations": dict(migrations),
           "flip_details": flip_details}

    # TOST on per-class deltas (pp)
    if len(deltas) >= 2:
        n = len(deltas)
        m, s = mean(deltas), sd(deltas)
        se = s / math.sqrt(n)
        df = n - 1
        t90 = t_ppf(0.95, df)
        t95 = t_ppf(0.975, df)
        ci90 = (m - t90 * se, m + t90 * se)
        ci95 = (m - t95 * se, m + t95 * se)
        # TOST p-values
        if se > 0:
            t1 = (m + EQ_BOUND_PP) / se
            t2 = (EQ_BOUND_PP - m) / se
            p_tost = max(1 - t_cdf(t1, df), 1 - t_cdf(t2, df))
        else:
            p_tost = 0.0 if abs(m) < EQ_BOUND_PP else 1.0
        # Wilcoxon signed-rank (normal approx with tie correction omitted; report W)
        nz = [d for d in deltas if d != 0]
        ranks = sorted(range(len(nz)), key=lambda i: abs(nz[i]))
        rk = [0.0] * len(nz)
        i = 0
        while i < len(nz):
            j = i
            while j + 1 < len(nz) and abs(nz[ranks[j + 1]]) == abs(nz[ranks[i]]):
                j += 1
            avg = (i + j) / 2 + 1
            for t in range(i, j + 1):
                rk[ranks[t]] = avg
            i = j + 1
        wplus = sum(rk[i] for i in range(len(nz)) if nz[i] > 0)
        out["tost"] = {
            "n_classes": n, "deltas_pp": deltas, "mean_pp": m, "sd_pp": s,
            "ci90_pp": ci90, "ci95_pp": ci95, "bound_pp": EQ_BOUND_PP,
            "equivalent": ci90[0] >= -EQ_BOUND_PP and ci90[1] <= EQ_BOUND_PP,
            "p_tost": p_tost, "wilcoxon_Wplus": wplus, "wilcoxon_n": len(nz),
        }

    # flip rate + McNemar
    if ks_pairs:
        fr = flips_total / ks_pairs
        lo, hi = wilson(flips_total, ks_pairs)
        b_ = flip_dir.get("KILLED->SURVIVED", 0)
        c_ = flip_dir.get("SURVIVED->KILLED", 0)
        if b_ + c_ > 0:
            chi2 = (abs(b_ - c_) - 1) ** 2 / (b_ + c_) if b_ + c_ >= 25 else None
            # exact binomial two-sided
            n_ = b_ + c_
            k_ = min(b_, c_)
            p_exact = min(1.0, 2 * sum(math.comb(n_, i) * 0.5 ** n_ for i in range(k_ + 1)))
        else:
            chi2, p_exact = None, 1.0
        out["flip_rate"] = {"rate": fr, "wilson95": [lo, hi],
                            "mcnemar_chi2_cc": chi2, "mcnemar_exact_p": p_exact}

    # mutator structure (Fisher vs rest, Bonferroni)
    muts = {}
    tests = []
    for mut, (f, tot) in sorted(mut_flip.items()):
        if tot == 0:
            continue
        rf, rt = flips_total - f, ks_pairs - tot
        p = fisher_exact(f, tot - f, rf, rt - rf) if tot and rt else 1.0
        muts[mut] = {"flips": f, "ks_pairs": tot, "rate": f / tot if tot else None, "fisher_p": p}
        tests.append(p)
    bonf = 0.05 / len(tests) if tests else 0.05
    for mut in muts:
        muts[mut]["significant_bonferroni"] = muts[mut]["fisher_p"] < bonf
    out["mutators"] = muts
    out["bonferroni_alpha"] = bonf

    # rerun reproducibility
    rerun_rows = [r for r in rows if r["rerun"] == "rerun"]
    if rerun_rows:
        rb = defaultdict(list)
        for r in rerun_rows:
            rb[(r["project"], r["class_short"], r["jdk"])].append(r)
        rep = {}
        def flip_groups(rows21, rows25):
            g21, g25 = defaultdict(list), defaultdict(list)
            for r in rows21:
                g21[norm_key(r)].append(r["status"])
            for r in rows25:
                g25[norm_key(r)].append(r["status"])
            out = {}
            for k in set(g21) & set(g25):
                c21 = Counter(s for s in g21[k] if s in ("KILLED", "SURVIVED"))
                c25 = Counter(s for s in g25[k] if s in ("KILLED", "SURVIVED"))
                n = min(sum(c21.values()), sum(c25.values()))
                same = sum(min(c21[s], c25[s]) for s in ("KILLED", "SURVIVED"))
                flips = n - same
                if flips:
                    out[k] = {"flips": flips, "c21": dict(c21), "c25": dict(c25)}
            return out
        for (proj, short) in classes:
            q21 = rb.get((proj, short, "21"), [])
            q25 = rb.get((proj, short, "25"), [])
            if not q21 and not q25:
                continue
            mf = flip_groups(by.get((proj, short, "21"), []), by.get((proj, short, "25"), []))
            rf = flip_groups(q21, q25)
            same_dir = sum(1 for k in set(mf) & set(rf)
                           if mf[k]["c21"] == rf[k]["c21"] and mf[k]["c25"] == rf[k]["c25"])
            rep[f"{proj}__{short}"] = {
                "main_flip_groups": len(mf),
                "main_flips": sum(v["flips"] for v in mf.values()),
                "rerun_flip_groups": len(rf),
                "rerun_flips": sum(v["flips"] for v in rf.values()),
                "reproduced_groups_same_counts": same_dir,
            }
        out["rerun_reproducibility"] = rep

    json.dump(out, open(sys.argv[2], "w"), indent=2)
    print(json.dumps({k: out[k] for k in ("matched_total", "ks_pairs", "flips_total")}, indent=2))
    if "tost" in out:
        print("TOST:", json.dumps(out["tost"], indent=2))
    if "flip_rate" in out:
        print("FLIP:", json.dumps(out["flip_rate"], indent=2))


if __name__ == "__main__":
    main()
