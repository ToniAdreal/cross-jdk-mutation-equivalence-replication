#!/usr/bin/env python3
"""IST 线判定门独立复算：自 data/mutants.csv 原始行重算四条判定门 1 条件，
与 data/summary.json 逐项对读。纯标准库。运行：python3 scripts/recompute_gate_check.py
"""
import csv, json, math, re
from collections import Counter, defaultdict

BASE = "data/mutants.csv"
SUMMARY = "data/summary.json"

_LAMBDA = re.compile(r"(lambda\$[A-Za-z0-9_$]*)\$\d+")
_UNBOX = {"Ljava/lang/Boolean;": "Z", "Ljava/lang/Byte;": "B", "Ljava/lang/Character;": "C",
          "Ljava/lang/Short;": "S", "Ljava/lang/Integer;": "I", "Ljava/lang/Long;": "J",
          "Ljava/lang/Float;": "F", "Ljava/lang/Double;": "D"}

def key(r):
    # 身份键与规范化口径同 analyze.py 的 norm_key（合同测量定义）：lambda 编号通配、
    # lambda 方法参数装箱类型去装箱；键组内多重集配对处理合法重复键
    is_lambda = r["mutatedMethod"].startswith("lambda$")
    method = _LAMBDA.sub(r"\1$*", r["mutatedMethod"])
    desc = _LAMBDA.sub(r"\1$*", r["description"])
    mdesc = r["methodDescription"]
    if is_lambda:
        for boxed, prim in _UNBOX.items():
            mdesc = mdesc.replace(boxed, prim)
    return (r["project"], r["class_short"], r["mutatedClass"], method,
            mdesc, r["lineNumber"], r["mutator"], r["index"], desc)

rows = [r for r in csv.DictReader(open(BASE)) if r["rerun"] == ""]
by_jdk = {21: defaultdict(list), 25: defaultdict(list)}
for r in rows:
    by_jdk[int(r["jdk"])][key(r)].append(r)

pairs = []          # (key, r21, r25)
unmatched21 = unmatched25 = 0
for k in set(by_jdk[21]) | set(by_jdk[25]):
    a, b = by_jdk[21].get(k, []), by_jdk[25].get(k, [])
    n = min(len(a), len(b))
    # 键组内多重集配对：按状态排序后逐一配对（与 analyze.py flip_groups 口径一致）
    a_s = sorted(a, key=lambda r: r["status"])
    b_s = sorted(b, key=lambda r: r["status"])
    for i in range(n):
        pairs.append((k, a_s[i], b_s[i]))
    unmatched21 += len(a) - n
    unmatched25 += len(b) - n

matched_total = len(pairs)
KS = {"KILLED", "SURVIVED"}
ks_pairs = flips = 0
flip_dir = Counter()
migrations = Counter()
mut_flip = defaultdict(lambda: [0, 0])
for k, a, b in pairs:
    sa, sb = a["status"], b["status"]
    if sa != sb:
        migrations[f"{sa}->{sb}"] += 1
    if sa in KS and sb in KS:
        ks_pairs += 1
        mut = k[6].rsplit(".", 1)[-1]
        mut_flip[mut][1] += 1
        if sa != sb:
            flips += 1
            flip_dir[f"{sa}->{sb}"] += 1
            mut_flip[mut][0] += 1

def wilson(k_, n, z=1.959964):
    if n == 0: return (0.0, 0.0)
    p = k_ / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))

flip_rate = flips / ks_pairs if ks_pairs else 0.0
w_lo, w_hi = wilson(flips, ks_pairs)

# 每类变异分数差（score_covered 口径：detected / covered）
def score_covered(rs):
    # 同 analyze.py：KILLED / (KILLED + SURVIVED)
    k = sum(1 for r in rs if r["status"] == "KILLED")
    sv = sum(1 for r in rs if r["status"] == "SURVIVED")
    return k / (k + sv) if (k + sv) else 0.0

classes = sorted({(r["project"], r["class_short"]) for r in rows})
deltas = []
per_class = {}
for proj, cls in classes:
    r21 = [r for r in rows if r["project"] == proj and r["class_short"] == cls and r["jdk"] == "21"]
    r25 = [r for r in rows if r["project"] == proj and r["class_short"] == cls and r["jdk"] == "25"]
    d = (score_covered(r25) - score_covered(r21)) * 100.0
    deltas.append(d)
    per_class[f"{proj}__{cls}"] = d

n = len(deltas)
mean = sum(deltas) / n
sd = math.sqrt(sum((d - mean) ** 2 for d in deltas) / (n - 1)) if n > 1 else 0.0
# t 分位数（df=n-1）：用硬编码表覆盖本数据 df=16，通用回退正态近似并标注
T_TABLE = {16: (1.745884, 2.119905)}
t90, t95 = T_TABLE.get(n - 1, (1.644854, 1.959964))
se = sd / math.sqrt(n)
ci90 = (mean - t90 * se, mean + t90 * se)
ci95 = (mean - t95 * se, mean + t95 * se)

# mutator Fisher 精确检验（该 mutator 翻转 vs 其余翻转，2x2 双侧）
def fisher_p(f, tot, F, T):
    # 表 [[f, tot-f],[F-f, (T-tot)-(F-f)]]，固定边际超几何双侧
    a, b = f, tot - f
    c, d = F - f, (T - tot) - (F - f)
    N = a + b + c + d
    def hg(x):
        return math.comb(a + c, x) * math.comb(b + d, a + b - x) / math.comb(N, a + b)
    p_obs = hg(a)
    lo = max(0, (a + b) - (b + d)); hi = min(a + b, a + c)
    return sum(hg(x) for x in range(lo, hi + 1) if hg(x) <= p_obs + 1e-12)

alpha_bonf = 0.05 / max(1, len(mut_flip))
mut_results = {}
for mut, (f, tot) in sorted(mut_flip.items()):
    p = fisher_p(f, tot, flips, ks_pairs)
    mut_results[mut] = {"flips": f, "ks_pairs": tot, "fisher_p": p,
                        "significant_bonferroni": p < alpha_bonf}

s = json.load(open(SUMMARY))
checks = {
    "matched_total": (matched_total, s["matched_total"]),
    "ks_pairs": (ks_pairs, s["ks_pairs"]),
    "flips_total": (flips, s["flips_total"]),
    "migrations": (dict(migrations), s["migrations"]),
    "ci90_pp": ([round(x, 6) for x in ci90], [round(x, 6) for x in s["tost"]["ci90_pp"]]),
    "wilson95": ([round(w_lo, 6), round(w_hi, 6)], [round(x, 6) for x in s["flip_rate"]["wilson95"]]),
    "mean_pp": (round(mean, 6), round(s["tost"]["mean_pp"], 6)),
    "sd_pp": (round(sd, 6), round(s["tost"]["sd_pp"], 6)),
    "mutator_sig_count": (sum(1 for v in mut_results.values() if v["significant_bonferroni"]),
                          sum(1 for v in s["mutators"].values() if v["significant_bonferroni"])),
}
print("== 与 summary.json 对读 ==")
all_ok = True
for name, (mine, theirs) in checks.items():
    ok = mine == theirs
    all_ok &= ok
    print(f"{name}: recompute={mine} summary={theirs} {'OK' if ok else 'MISMATCH'}")

gate = {
    "a_tost_equivalent": ci90[0] >= -1.0 and ci90[1] <= 1.0,
    "b_flip_rate": (flip_rate < 0.005) and (w_hi < 0.01),
    "c_no_mutator_signal": not any(v["significant_bonferroni"] for v in mut_results.values()),
    "d_matched_ge_2000": matched_total >= 2000,
}
print("\n== 判定门 1 四条件 ==")
print(f"(a) TOST 90% CI [{ci90[0]:.6f}, {ci90[1]:.6f}]pp ⊆ [-1,1]pp: {gate['a_tost_equivalent']}")
print(f"(b) flip_rate {flip_rate:.6%} (<0.5%), Wilson95 upper {w_hi:.6%} (<1.0%): {gate['b_flip_rate']}")
print(f"(c) Bonferroni(alpha={alpha_bonf:.6f}) significant mutators: "
      f"{[m for m,v in mut_results.items() if v['significant_bonferroni']]} -> {gate['c_no_mutator_signal']}")
print(f"(d) matched_total {matched_total} >= 2000: {gate['d_matched_ge_2000']}")
print(f"max |delta| = {max(abs(d) for d in deltas):.6f}pp; nonzero deltas: "
      f"{ {k: round(v,6) for k,v in per_class.items() if v != 0.0} }")
print(f"migrations: {dict(migrations)}; unmatched21={unmatched21} unmatched25={unmatched25}")
print(f"\nGATE1_ALL_PASS={all(gate.values())} SUMMARY_MATCH={all_ok}")
