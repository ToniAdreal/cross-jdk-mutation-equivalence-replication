#!/usr/bin/env python3
"""IST 线图件渲染：16 张图全部由冻结数据（data/mutants.csv、data/summary.json、
data/summary_phase1.json）脚本渲染。版式对照 figure_refs_high/ref01–ref16.png
（ChatGPT High「图片生成器」参考图，仅定版式与视觉风格）；图中一切数值来自
本脚本对冻结文件的计算，绝不从参考图取数。

运行：python3 figures/make_figures.py（工作区根目录为 handoff_lines/ist/）
输出：figures/fig01.pdf … fig16.pdf；控制台打印冻结数字断言结果。
"""
import csv
import json
import math
import os
import re
from collections import Counter, defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

# ---------- 视觉风格（对照参考图配色） ----------
NAVY = "#1F4E79"
SLATE = "#7F9DBD"
OLIVE = "#6A7F4F"
BRICK = "#B34A3C"
WARM = "#8A8378"
LIGHT = "#EAF0F6"
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": "#555555",
    "axes.labelcolor": "#222222",
    "text.color": "#222222",
    "xtick.color": "#333333",
    "ytick.color": "#333333",
    "axes.linewidth": 0.8,
    "figure.dpi": 200,
    "savefig.bbox": "tight",
})

def style_ax(ax, grid_axis=None):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid_axis:
        ax.grid(True, axis=grid_axis, color="#DDDDDD", linewidth=0.6, zorder=0)
        ax.set_axisbelow(True)

# ---------- 数据加载与配对（口径同 scripts/recompute_gate_check.py） ----------
_LAMBDA = re.compile(r"(lambda\$[A-Za-z0-9_$]*)\$\d+")
_UNBOX = {"Ljava/lang/Boolean;": "Z", "Ljava/lang/Byte;": "B", "Ljava/lang/Character;": "C",
          "Ljava/lang/Short;": "S", "Ljava/lang/Integer;": "I", "Ljava/lang/Long;": "J",
          "Ljava/lang/Float;": "F", "Ljava/lang/Double;": "D"}

def nkey(r):
    is_lambda = r["mutatedMethod"].startswith("lambda$")
    method = _LAMBDA.sub(r"\1$*", r["mutatedMethod"])
    desc = _LAMBDA.sub(r"\1$*", r["description"])
    mdesc = r["methodDescription"]
    if is_lambda:
        for b, p in _UNBOX.items():
            mdesc = mdesc.replace(b, p)
    return (r["project"], r["class_short"], r["mutatedClass"], method,
            mdesc, r["lineNumber"], r["mutator"], r["index"], desc)

def rkey(r):
    return (r["project"], r["class_short"], r["mutatedClass"], r["mutatedMethod"],
            r["methodDescription"], r["lineNumber"], r["mutator"], r["index"], r["description"])

def pair_rows(rows, keyfn):
    by = {21: defaultdict(list), 25: defaultdict(list)}
    for r in rows:
        by[int(r["jdk"])][keyfn(r)].append(r)
    pairs, un21, un25 = [], 0, 0
    unmatched = []
    for k in set(by[21]) | set(by[25]):
        a = sorted(by[21].get(k, []), key=lambda r: r["status"])
        b = sorted(by[25].get(k, []), key=lambda r: r["status"])
        n = min(len(a), len(b))
        for i in range(n):
            pairs.append((k, a[i], b[i]))
        un21 += len(a) - n
        un25 += len(b) - n
        unmatched += a[n:] + b[n:]
    return pairs, un21, un25, unmatched

rows_all = list(csv.DictReader(open(os.path.join(DATA, "mutants.csv"))))
rows = [r for r in rows_all if r["rerun"] == ""]
rerun_rows = [r for r in rows_all if r["rerun"] != ""]
S = json.load(open(os.path.join(DATA, "summary.json")))
S1 = json.load(open(os.path.join(DATA, "summary_phase1.json")))

pairs, un21, un25, _ = pair_rows(rows, nkey)
rpairs, run21, run25, runmatched = pair_rows(rows, rkey)
KS = {"KILLED", "SURVIVED"}

def wilson(k_, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k_ / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))

def newcombe_diff_ci(k1, n1, k2, n2, z=1.959964):
    """Newcombe (1998) method 10: CI for p2 - p1 (returns pp)."""
    l1, u1 = wilson(k1, n1, z)
    l2, u2 = wilson(k2, n2, z)
    p1, p2 = k1 / n1, k2 / n2
    d = p2 - p1
    lo = d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2)
    hi = d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)
    return d * 100, lo * 100, hi * 100

# ---------- 冻结数字断言 ----------
def check(name, got, want, tol=0.0):
    ok = abs(got - want) <= tol if isinstance(want, (int, float)) else got == want
    print(f"ASSERT {name}: got={got} want={want} {'OK' if ok else 'FAIL'}")
    assert ok, f"{name}: {got} != {want}"

ks_pairs = sum(1 for _, a, b in pairs if a["status"] in KS and b["status"] in KS)
flips = sum(1 for _, a, b in pairs if a["status"] in KS and b["status"] in KS and a["status"] != b["status"])
trans = Counter((a["status"], b["status"]) for _, a, b in pairs if a["status"] != b["status"])
check("matched_total", len(pairs), S["matched_total"])
check("matched_total_frozen", len(pairs), 5781)
check("ks_pairs", ks_pairs, 4481)
check("flips_total", flips, 0)
check("mig_K_TO", trans[("KILLED", "TIMED_OUT")], 3)
check("mig_TO_K", trans[("TIMED_OUT", "KILLED")], 2)
check("unmatched_norm", (un21, un25), (0, 0))
check("unmatched_raw_21", run21, 29)
check("unmatched_raw_25", run25, 29)
check("raw_unmatched_all_lambda", all(r["mutatedMethod"].startswith("lambda$") for r in runmatched), True)
check("matched_keys_sum", sum(v["matched_keys"] for v in S["per_class"].values()), 5281)
w_lo, w_hi = wilson(flips, ks_pairs)
check("wilson_upper_pct", round(w_hi * 100, 4), 0.0857, tol=0.0005)
check("ci90_lo", round(S["tost"]["ci90_pp"][0], 4), -0.0019, tol=0.0002)
check("ci90_hi", round(S["tost"]["ci90_pp"][1], 4), 0.0005, tol=0.0002)
check("mean_pp", round(S["tost"]["mean_pp"], 4), -0.0007, tol=0.0002)
check("sd_pp", round(S["tost"]["sd_pp"], 4), 0.0029, tol=0.0002)
check("phase1_matched", S1["matched_total"], 1656)
check("phase1_flips", S1["flips_total"], 0)

classes = sorted(S["per_class"].keys(),
                 key=lambda c: (0 if c.startswith("commons-lang") else 1, c))
def short(c):
    return c.split("__", 1)[1]
def proj(c):
    return "lang" if c.startswith("commons-lang") else "coll"

# per-class KS pairs & transitions from pairing
per_ks = Counter()
per_trans = defaultdict(Counter)
for k, a, b in pairs:
    cls = f"{a['project']}__{a['class_short']}"
    if a["status"] in KS and b["status"] in KS:
        per_ks[cls] += 1
    if a["status"] != b["status"]:
        per_trans[cls][(a["status"], b["status"])] += 1
check("per_ks_sum", sum(per_ks.values()), 4481)

def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path)
    plt.close(fig)
    print("WROTE", path)

# ================= Fig. 1 系统框架图 =================
fig, ax = plt.subplots(figsize=(7.4, 3.4))
ax.set_xlim(0, 100); ax.set_ylim(0, 46); ax.axis("off")
def box(x, y, w, h, text, fc="white", ec=NAVY, tc="#222222", fs=8.2, lw=1.4):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15,rounding_size=0.8",
                                facecolor=fc, edgecolor=ec, linewidth=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc)
def arrow(x1, y1, x2, y2, color=SLATE, ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11,
                                 color=color, linewidth=1.3, linestyle=ls))
box(1, 17, 15, 12, "17 classes\n8 commons-lang\n9 commons-\ncollections", fs=7.6)
for i, (jdk, y) in enumerate([("JDK 21", 30), ("JDK 25", 8)]):
    box(21, y, 11, 8, jdk, fs=8.6)
    box(35, y, 13, 8, "javac\ntarget 1.8", fs=7.6)
    box(51, y, 13, 8, "Baseline gate\nJUnit 5 green", fs=7.4)
    box(67, y, 13, 8, "PIT 1.31.0\nDEFAULTS", fs=7.6)
    box(83, y, 13, 8, "mutations.xml\n5,781 mutants", fs=7.2)
    arrow(16, 23, 21, y + 4); arrow(32, y + 4, 35, y + 4); arrow(48, y + 4, 51, y + 4)
    arrow(64, y + 4, 67, y + 4); arrow(80, y + 4, 83, y + 4)
box(38, 19.5, 24, 7, "Parse & pair\n(normalized identity)", ec=OLIVE, fs=7.4)
arrow(89.5, 30, 62, 26.5, color=WARM); arrow(89.5, 16, 62, 19.5, color=WARM)
box(67, 19.5, 14, 7, "Comparison", ec=OLIVE, fs=8.4)
box(84, 19.5, 15, 7, "Decision\ngates", ec=BRICK, fs=7.8)
arrow(62, 23, 67, 23, color=WARM)
arrow(81, 23, 84, 23, color=BRICK, ls=(0, (3, 2)))
ax.text(50, 1.5, "Same test class, same PIT parameters, per-class isolated runs (HEAVY_LOCK, 4 cores / 6 GiB).",
        ha="center", fontsize=7.2, color=WARM)
save(fig, "fig01.pdf")

# ================= Fig. 2 研究逻辑图 =================
fig, ax = plt.subplots(figsize=(7.4, 3.6))
ax.set_xlim(0, 100); ax.set_ylim(0, 48); ax.axis("off")
rqs = [("RQ1\nScore level", "Δ per class\nTOST ±1 pp"),
       ("RQ2\nMutant level", "Flip rate\nMcNemar, Wilson"),
       ("RQ3\nStructure level", "Per-mutator Fisher\nBonferroni"),
       ("RQ4\nGeneration level", "Match rate\nidentity keys")]
for i, (rq, metric) in enumerate(rqs):
    y = 38 - i * 10.5
    box(1, y, 20, 8, rq, fs=7.8)
    box(27, y, 24, 8, metric, fs=7.4)
    arrow(21, y + 4, 27, y + 4)
    arrow(51, y + 4, 58, 24, color=WARM)
box(58, 19.5, 15, 9, "Three-way\ndecision\n(frozen)", ec=NAVY, fs=7.8)
box(78, 38, 21, 8.5, "Gate 1: negative-\nresult paper ✓", fc="#EDF2E4", ec=OLIVE, fs=7.4)
box(78, 27, 21, 8.5, "Gate 2: positive-\nsignal paper", ec=WARM, fs=7.4)
box(78, 16, 21, 8.5, "Gate 3: shelve", ec=WARM, fs=7.4)
arrow(73, 26, 78, 41, color=OLIVE); arrow(73, 24, 78, 31, color=WARM); arrow(73, 22, 78, 20, color=WARM)
ax.text(88.5, 13.5, "Gate 1: (a) TOST equiv.  (b) flips < 0.5%, Wilson < 1.0%\n(c) no mutator signal  (d) matched ≥ 2,000",
        ha="center", fontsize=6.8, color="#444444")
ax.text(50, 2.5, "Thresholds frozen before any PIT run (contract §5); verdict computed mechanically from frozen data.",
        ha="center", fontsize=7.2, color=WARM)
save(fig, "fig02.pdf")

# ================= Fig. 3 逐类分数 =================
fig, ax = plt.subplots(figsize=(7.4, 3.8))
x = np.arange(len(classes))
s21 = [S["per_class"][c]["jdk21"]["score_covered"] * 100 for c in classes]
s25 = [S["per_class"][c]["jdk25"]["score_covered"] * 100 for c in classes]
ax.bar(x - 0.2, s21, 0.4, color=NAVY, label="JDK 21", zorder=3)
ax.bar(x + 0.2, s25, 0.4, color=SLATE, label="JDK 25", zorder=3)
for i, c in enumerate(classes):
    d = S["per_class"][c]["delta_pp"]
    lab = "Δ=0" if d == 0 else f"Δ={d:.3f}"
    ax.text(i, max(s21[i], s25[i]) + 1.6, lab, ha="center", fontsize=6.2,
            color=BRICK if d != 0 else WARM)
ax.set_xticks(x)
ax.set_xticklabels([f"{short(c)}\n({proj(c)})" for c in classes], rotation=38, ha="right", fontsize=7)
ax.set_ylabel("Mutation score, covered (%)")
ax.set_ylim(0, 112)
ax.legend(frameon=False, fontsize=8, loc="lower left")
style_ax(ax, "y")
save(fig, "fig03.pdf")

# ================= Fig. 4 森林图（等价界） =================
fig, ax = plt.subplots(figsize=(7.4, 4.4))
order = sorted(classes, key=lambda c: S["per_class"][c]["delta_pp"])
ys = np.arange(len(order))[::-1]
ax.axvspan(-1, 1, color=LIGHT, zorder=0)
ax.axvline(-1, color=BRICK, linewidth=1.2); ax.axvline(1, color=BRICK, linewidth=1.2)
ax.axvline(0, color=WARM, linestyle="--", linewidth=0.9)
ax.text(0, len(order) + 0.7, "±1 pp equivalence bounds", ha="center", fontsize=8, color=BRICK)
for y, c in zip(ys, order):
    pc = S["per_class"][c]
    k21 = pc["jdk21"]["counts"]["KILLED"]; n21 = k21 + pc["jdk21"]["counts"]["SURVIVED"]
    k25 = pc["jdk25"]["counts"]["KILLED"]; n25 = k25 + pc["jdk25"]["counts"]["SURVIVED"]
    d, lo, hi = newcombe_diff_ci(k21, n21, k25, n25)
    ax.errorbar(d, y, xerr=[[d - lo], [hi - d]], fmt="o", color=NAVY, ecolor=NAVY,
                elinewidth=1.1, capsize=3, markersize=4, zorder=3)
ax.set_yticks(list(ys))
ax.set_yticklabels([short(c) for c in order], fontsize=7.2)
ax.set_xlabel("Δ = score(JDK 25) − score(JDK 21) (percentage points), Newcombe 95% CI")
ax.set_xlim(-1.35, 1.35)
# mean diamond
m = S["tost"]["mean_pp"]; lo90, hi90 = S["tost"]["ci90_pp"]
ax.plot([lo90, m, hi90, m, lo90], [-1.35, -1.05, -1.35, -1.65, -1.35], color=OLIVE, linewidth=1.4)
ax.fill([lo90, m, hi90, m], [-1.35, -1.05, -1.35, -1.65], color=OLIVE, alpha=0.55)
ax.text(0, -3.1, f"Mean Δ = {m:.4f} pp, 90% CI [{lo90:.4f}, {hi90:.4f}] pp (diamond, magnified in inset)",
        ha="center", fontsize=7.4, color="#444444")
ax.text(0, len(order) + 1.9, "Per-class CIs wider than the plot range are listed in Table 3",
        ha="center", fontsize=7.0, color=WARM)
# inset zoom
axin = ax.inset_axes([0.55, 0.55, 0.42, 0.4])
axin.set_facecolor("white")
for sp in axin.spines.values():
    sp.set_edgecolor("#888888")
for y, c in zip(ys, order):
    pc = S["per_class"][c]
    k21 = pc["jdk21"]["counts"]["KILLED"]; n21 = k21 + pc["jdk21"]["counts"]["SURVIVED"]
    k25 = pc["jdk25"]["counts"]["KILLED"]; n25 = k25 + pc["jdk25"]["counts"]["SURVIVED"]
    d, lo, hi = newcombe_diff_ci(k21, n21, k25, n25)
    axin.errorbar(d, y, xerr=[[d - lo], [hi - d]], fmt="o", color=NAVY, ecolor=NAVY,
                  elinewidth=0.9, capsize=2, markersize=3)
axin.plot([lo90, m, hi90, m, lo90], [-1.35, -1.05, -1.35, -1.65, -1.35], color=OLIVE, linewidth=1.2)
axin.fill([lo90, m, hi90, m], [-1.35, -1.05, -1.35, -1.65], color=OLIVE, alpha=0.55)
axin.axvline(0, color=WARM, linestyle="--", linewidth=0.8)
axin.set_xlim(-0.06, 0.06); axin.set_ylim(-2.4, len(order) - 0.4)
axin.set_yticks([])
axin.set_title("zoom: ±0.06 pp", fontsize=7.4)
axin.tick_params(labelsize=6.5)
style_ax(ax)
save(fig, "fig04.pdf")

# ================= Fig. 5 状态构成 =================
fig, ax = plt.subplots(figsize=(7.4, 3.2))
statuses = ["KILLED", "SURVIVED", "NO_COVERAGE", "TIMED_OUT", "MEMORY_ERROR"]
colors = {"KILLED": NAVY, "SURVIVED": BRICK, "NO_COVERAGE": WARM, "TIMED_OUT": "#D9A441", "MEMORY_ERROR": "#6E5A7E"}
tot = {}
for jdk in ("jdk21", "jdk25"):
    tot[jdk] = Counter()
    for c in classes:
        for st, n in S["per_class"][c][jdk]["counts"].items():
            tot[jdk][st] += n
check("tot_K21", tot["jdk21"]["KILLED"], 3804); check("tot_K25", tot["jdk25"]["KILLED"], 3803)
check("tot_S", tot["jdk21"]["SURVIVED"], 680); check("tot_NC", tot["jdk21"]["NO_COVERAGE"], 1231)
check("tot_TO21", tot["jdk21"]["TIMED_OUT"], 60); check("tot_TO25", tot["jdk25"]["TIMED_OUT"], 61)
check("tot_ME", tot["jdk21"]["MEMORY_ERROR"], 6)
for i, jdk in enumerate(["jdk21", "jdk25"]):
    left = 0
    for st in statuses:
        n = tot[jdk][st]
        ax.barh(i, n, left=left, color=colors[st], edgecolor="white", linewidth=0.6,
                label=st if i == 0 else None, zorder=3)
        if n >= 300:
            ax.text(left + n / 2, i, f"{n:,}", ha="center", va="center", fontsize=8, color="white")
        left += n
    ax.text(left + 90, i, f"TO {tot[jdk]['TIMED_OUT']}, ME {tot[jdk]['MEMORY_ERROR']}", va="center", fontsize=7.6, color="#444444")
ax.set_yticks([0, 1]); ax.set_yticklabels(["JDK 21", "JDK 25"])
ax.set_xlabel("Mutants (n = 5,781 per JDK)")
ax.set_xlim(0, 6600)
ax.legend(frameon=False, fontsize=7.6, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 1.02))
style_ax(ax, "x")
save(fig, "fig05.pdf")

# ================= Fig. 6 状态转移矩阵 =================
fig, ax = plt.subplots(figsize=(5.6, 4.4))
sts = ["KILLED", "SURVIVED", "NO_COVERAGE", "TIMED_OUT", "MEMORY_ERROR"]
M = np.zeros((5, 5), dtype=int)
for _, a, b in pairs:
    M[sts.index(a["status"]), sts.index(b["status"])] += 1
check("diag_sum", int(np.trace(M)), 5781 - 5)
cmap = plt.get_cmap("Blues")
vmax = math.sqrt(M.max())
for i in range(5):
    for j in range(5):
        v = M[i, j]
        frac = math.sqrt(v) / vmax if v > 0 else 0.0
        ax.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor=cmap(frac),
                               edgecolor="white", linewidth=1.2))
        if v > 0:
            tc = "white" if frac > 0.5 else "#222222"
            wt = "bold" if i != j else "normal"
            ax.text(j, i, f"{v:,}", ha="center", va="center", fontsize=8.6, color=tc, fontweight=wt)
        if i != j and v > 0:
            ax.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, edgecolor=BRICK, linewidth=1.6))
ax.set_xlim(-0.5, 4.5); ax.set_ylim(4.5, -0.5)
ax.set_xticks(range(5)); ax.set_xticklabels(["KILLED", "SURVIVED", "NO_COVERAGE", "TIMED_OUT", "MEMORY_ERROR"], rotation=24, ha="right", fontsize=7.6)
ax.set_yticks(range(5)); ax.set_yticklabels(sts, fontsize=7.6)
ax.set_xlabel("Status under JDK 25"); ax.set_ylabel("Status under JDK 21")
ax.set_title("Off-diagonal cells: 5 timeout-boundary migrations, 0 K/S flips", fontsize=8.4)
save(fig, "fig06.pdf")

# ================= Fig. 7 逐类翻转率 =================
fig, ax = plt.subplots(figsize=(7.4, 4.2))
order7 = sorted(classes, key=lambda c: per_ks[c])
ys = np.arange(len(order7))
for y, c in zip(ys, order7):
    n = per_ks[c]
    lo, hi = wilson(0, n)
    ax.errorbar(0, y, xerr=[[0], [hi * 100]], fmt="o", color=NAVY, ecolor=NAVY,
                elinewidth=1.1, capsize=3, markersize=4, zorder=3)
    ax.text(hi * 100 + 0.35, y, f"0/{n:,}", va="center", fontsize=6.8, color="#444444")
ax.axvline(w_hi * 100, color=BRICK, linestyle="--", linewidth=1.1)
ax.text(w_hi * 100 + 0.3, len(order7) - 0.4, f"overall Wilson 95% upper = {w_hi*100:.3f}% (0/4,481)",
        fontsize=7.4, color=BRICK)
ax.set_yticks(list(ys)); ax.set_yticklabels([short(c) for c in order7], fontsize=7.2)
ax.set_xlabel("KILLED↔SURVIVED flip rate (%) with Wilson 95% interval")
ax.set_xlim(-0.4, 24)
style_ax(ax, "x")
save(fig, "fig07.pdf")

# ================= Fig. 8 翻转方向平衡 =================
fig, ax = plt.subplots(figsize=(7.4, 3.2))
labels = ["KILLED → SURVIVED\n(flip)", "SURVIVED → KILLED\n(flip)",
          "KILLED → TIMED_OUT\n(migration)", "TIMED_OUT → KILLED\n(migration)"]
vals = [0, 0, trans[("KILLED", "TIMED_OUT")], trans[("TIMED_OUT", "KILLED")]]
cols = [BRICK, BRICK, "#D9A441", "#D9A441"]
bars = ax.bar(range(4), vals, 0.55, color=cols, zorder=3)
for i, v in enumerate(vals):
    ax.text(i, v + 0.12, str(v), ha="center", fontsize=9, fontweight="bold")
ax.set_xticks(range(4)); ax.set_xticklabels(labels, fontsize=7.6)
ax.set_ylabel("Mutants")
ax.set_ylim(0, 4.2)
ax.text(0.5, 3.55, "McNemar exact p = 1.0 (0 discordant K/S pairs)", ha="center", fontsize=8, color="#444444")
style_ax(ax, "y")
save(fig, "fig08.pdf")

# ================= Fig. 9 mutator 翻转结构 =================
fig, ax = plt.subplots(figsize=(7.4, 4.0))
muts = sorted(S["mutators"].items(), key=lambda kv: kv[1]["ks_pairs"])
ys = np.arange(len(muts))
for y, (m, v) in zip(ys, muts):
    lo, hi = wilson(v["flips"], v["ks_pairs"])
    ax.errorbar(0, y, xerr=[[0], [hi * 100]], fmt="o", color=NAVY, ecolor=NAVY,
                elinewidth=1.1, capsize=3, markersize=4, zorder=3)
    ax.text(hi * 100 + 0.5, y, f"0/{v['ks_pairs']:,}", va="center", fontsize=6.8, color="#444444")
ax.set_yticks(list(ys))
ax.set_yticklabels([m.replace("Mutator", "") for m, _ in muts], fontsize=7.2)
ax.set_xlabel("Flip rate (%) with Wilson 95% interval")
ax.text(0.98, 0.97, "All Fisher p = 1.0; Bonferroni α = 0.00417; no significant mutator",
        transform=ax.transAxes, ha="right", va="top", fontsize=7.6, color="#444444")
style_ax(ax, "x")
save(fig, "fig09.pdf")

# ================= Fig. 10 mutator 级分数差 =================
mut_rows = defaultdict(lambda: {21: [], 25: []})
for r in rows:
    mut_rows[r["mutator"].rsplit(".", 1)[-1]][int(r["jdk"])].append(r)
def score_of(rs):
    k = sum(1 for r in rs if r["status"] == "KILLED")
    s = sum(1 for r in rs if r["status"] == "SURVIVED")
    return (k / (k + s) * 100 if k + s else 0.0), k, s
fig, ax = plt.subplots(figsize=(7.4, 4.0))
muts10 = sorted(mut_rows.keys(), key=lambda m: score_of(mut_rows[m][25])[0] - score_of(mut_rows[m][21])[0])
ys = np.arange(len(muts10))
for y, m in zip(ys, muts10):
    s21, k21, sv21 = score_of(mut_rows[m][21])
    s25, k25, sv25 = score_of(mut_rows[m][25])
    d, lo, hi = newcombe_diff_ci(k21, k21 + sv21, k25, k25 + sv25)
    col = BRICK if d != 0 else NAVY
    ax.errorbar(d, y, xerr=[[d - lo], [hi - d]], fmt="o", color=col, ecolor=col,
                elinewidth=1.1, capsize=3, markersize=4, zorder=3)
    if d != 0:
        ax.text(hi + 0.15, y, f"{d:+.4f} pp (one net K→TO migration)", va="center", fontsize=7.2, color=BRICK)
ax.axvline(0, color=WARM, linestyle="--", linewidth=0.9)
ax.set_yticks(list(ys))
ax.set_yticklabels([m.replace("Mutator", "") for m in muts10], fontsize=7.2)
ax.set_xlabel("Δ mutation score by mutator (pp), Newcombe 95% CI")
style_ax(ax, "x")
save(fig, "fig10.pdf")

# ================= Fig. 11 生成一致性 =================
raw_un = Counter()
for r in runmatched:
    raw_un[f"{r['project']}__{r['class_short']}"] += 1
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.4, 4.6), sharex=True,
                               gridspec_kw={"height_ratios": [3, 1.4], "hspace": 0.12})
x = np.arange(len(classes))
matched = [S["per_class"][c]["matched"] for c in classes]
ax1.bar(x, matched, 0.6, color=NAVY, zorder=3)
ax1.set_ylabel("Matched mutants\n(normalized key)")
ax1.set_ylim(0, 2150)
for i, c in enumerate(classes):
    ax1.text(i, matched[i] + 45, f"{matched[i]:,}", ha="center", fontsize=6.4, color="#444444")
raw_per_side = [raw_un.get(c, 0) // 2 for c in classes]
ax2.bar(x, raw_per_side, 0.6, color=BRICK, zorder=3)
ax2.set_ylabel("Raw-key unmatched\n(per JDK side)")
ax2.set_ylim(0, 30)
for i, v in enumerate(raw_per_side):
    if v > 0:
        ax2.text(i, v + 0.6, str(v), ha="center", fontsize=7, color=BRICK, fontweight="bold")
ax2.set_xticks(x)
ax2.set_xticklabels([short(c) for c in classes], rotation=38, ha="right", fontsize=7)
ax1.text(0.99, 0.92, "Normalized matching: 5,781/5,781 (100%) on every class",
         transform=ax1.transAxes, ha="right", fontsize=7.8, color=OLIVE)
ax2.text(0.99, 0.78, "Raw seven-tuple key: 29 unmatched per side, all synthetic lambda methods",
         transform=ax2.transAxes, ha="right", fontsize=7.8, color=BRICK)
style_ax(ax1, "y"); style_ax(ax2, "y")
save(fig, "fig11.pdf")

# ================= Fig. 12 Δ vs 规模 =================
fig, ax = plt.subplots(figsize=(7.4, 3.6))
for c in classes:
    pc = S["per_class"][c]
    covered = pc["jdk21"]["counts"]["KILLED"] + pc["jdk21"]["counts"]["SURVIVED"]
    d = pc["delta_pp"]
    ax.scatter(covered, d, s=pc["matched"] / 6, color=BRICK if d != 0 else NAVY,
               alpha=0.75, edgecolor="white", linewidth=0.6, zorder=3)
    if d != 0:
        ax.annotate(f"{short(c)}: {d:.3f} pp", (covered, d), textcoords="offset points",
                    xytext=(-8, -14), fontsize=7.6, color=BRICK)
ax.axhline(0, color=WARM, linestyle="--", linewidth=0.9)
ax.set_xlabel("Covered mutants under JDK 21 (KILLED + SURVIVED); point size ∝ matched mutants")
ax.set_ylabel("Δ (pp)")
ax.set_ylim(-0.02, 0.02)
ax.text(0.02, 0.92, "Equivalence bounds ±1 pp lie far outside this ±0.02 pp zoom",
        transform=ax.transAxes, fontsize=7.6, color="#444444")
style_ax(ax, "y")
save(fig, "fig12.pdf")

# ================= Fig. 13 迁移解剖 =================
fig, ax = plt.subplots(figsize=(7.4, 3.4))
x = np.arange(len(classes))
kto = [per_trans[c][("KILLED", "TIMED_OUT")] for c in classes]
tok = [per_trans[c][("TIMED_OUT", "KILLED")] for c in classes]
ax.bar(x, kto, 0.55, color="#D9A441", label="KILLED → TIMED_OUT", zorder=3)
ax.bar(x, tok, 0.55, bottom=kto, color=SLATE, label="TIMED_OUT → KILLED", zorder=3)
for i, c in enumerate(classes):
    if kto[i] + tok[i] > 0:
        ax.text(i, kto[i] + tok[i] + 0.15, f"{kto[i]}+{tok[i]}", ha="center", fontsize=7.6, fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels([short(c) for c in classes], rotation=38, ha="right", fontsize=7)
ax.set_ylabel("Non-flip migrations")
ax.set_ylim(0, 6.4)
ax.legend(frameon=False, fontsize=7.6, loc="upper right")
ax.text(0.02, 0.88, "NO_COVERAGE and MEMORY_ERROR counts identical across JDKs (1,231 and 6); no coverage migrations",
        transform=ax.transAxes, fontsize=7.4, color="#444444")
style_ax(ax, "y")
save(fig, "fig13.pdf")

# ================= Fig. 14 复跑抽查（零翻转） =================
def agree(rs_a, rs_b):
    da, db = defaultdict(list), defaultdict(list)
    for r in rs_a: da[nkey(r)].append(r)
    for r in rs_b: db[nkey(r)].append(r)
    same = 0; diffs = Counter(); flips_ = 0; total = 0
    for k in set(da) | set(db):
        a = sorted(da.get(k, []), key=lambda r: r["status"])
        b = sorted(db.get(k, []), key=lambda r: r["status"])
        for i in range(min(len(a), len(b))):
            total += 1
            if a[i]["status"] == b[i]["status"]:
                same += 1
            else:
                diffs[(a[i]["status"], b[i]["status"])] += 1
                if a[i]["status"] in KS and b[i]["status"] in KS:
                    flips_ += 1
    return total, same, flips_, diffs

au_main21 = [r for r in rows if r["class_short"] == "ArrayUtils" and r["jdk"] == "21"]
au_main25 = [r for r in rows if r["class_short"] == "ArrayUtils" and r["jdk"] == "25"]
au_re21 = [r for r in rerun_rows if r["class_short"] == "ArrayUtils" and r["jdk"] == "21"]
au_re25 = [r for r in rerun_rows if r["class_short"] == "ArrayUtils" and r["jdk"] == "25"]
comps = []
t, sm, fl, df = agree(au_main21, au_main25); comps.append(("Main run\nJDK 21 vs 25", t, sm, fl, sum(df.values())))
t, sm, fl, df = agree(au_re21, au_re25); comps.append(("Rerun round\nJDK 21 vs 25", t, sm, fl, sum(df.values())))
t, sm, fl, df = agree(au_main21, au_re21); comps.append(("JDK 21\nmain vs rerun", t, sm, fl, sum(df.values())))
t, sm, fl, df = agree(au_main25, au_re25); comps.append(("JDK 25\nmain vs rerun", t, sm, fl, sum(df.values())))
check("rerun_jdk21_identical", comps[2][2], 1930)
check("rerun_jdk25_diff", comps[3][4], 1)
check("rerun_round_flips", comps[1][3], 0)
fig, ax = plt.subplots(figsize=(7.4, 3.4))
x = np.arange(4)
ax.bar(x - 0.2, [c[3] for c in comps], 0.4, color=BRICK, label="K/S flips", zorder=3)
ax.bar(x + 0.2, [c[4] for c in comps], 0.4, color="#D9A441", label="Timeout-boundary migrations", zorder=3)
for i, c in enumerate(comps):
    ax.text(i - 0.2, c[3] + 0.12, str(c[3]), ha="center", fontsize=8.4, fontweight="bold")
    ax.text(i + 0.2, c[4] + 0.12, str(c[4]), ha="center", fontsize=8.4, fontweight="bold")
    ax.text(i, 6.1, f"identical {c[2]:,}/{c[1]:,}", ha="center", fontsize=7.2, color="#444444")
ax.set_xticks(x); ax.set_xticklabels([c[0] for c in comps], fontsize=7.8)
ax.set_ylabel("Mutants (ArrayUtils, n = 1,930)")
ax.set_ylim(0, 6.8)
ax.legend(frameon=False, fontsize=7.8, loc="upper right")
style_ax(ax, "y")
save(fig, "fig14.pdf")

# ================= Fig. 15 等价界敏感性 =================
fig, ax = plt.subplots(figsize=(7.4, 3.4))
flip_point = max(abs(S["tost"]["ci90_pp"][0]), abs(S["tost"]["ci90_pp"][1]))
bounds = np.logspace(-3, 0.35, 400)
verdict = (bounds >= flip_point).astype(float)
ax.fill_between(bounds, verdict, step="post", color=LIGHT, zorder=1)
ax.step(bounds, verdict, where="post", color=NAVY, linewidth=1.6, zorder=3)
ax.axvline(1.0, color=BRICK, linestyle="--", linewidth=1.2)
ax.axvline(flip_point, color=OLIVE, linestyle=":", linewidth=1.4)
ax.annotate(f"conclusion flips at\n±{flip_point:.4f} pp", (flip_point, 0.55),
            textcoords="offset points", xytext=(10, 0), fontsize=7.8, color=OLIVE)
ax.annotate("frozen bound ±1 pp", (1.0, 0.55), textcoords="offset points",
            xytext=(-86, 0), fontsize=7.8, color=BRICK)
ax.set_xscale("log")
ax.set_yticks([0, 1]); ax.set_yticklabels(["not equivalent", "equivalent"])
ax.set_xlabel("Equivalence bound half-width (pp, log scale)")
ax.set_ylim(-0.15, 1.25)
ax.text(0.02, 0.88, "90% CI [−0.0019, +0.0005] pp; equivalence holds for every bound ≥ 0.0019 pp",
        transform=ax.transAxes, fontsize=7.6, color="#444444")
style_ax(ax, "x")
save(fig, "fig15.pdf")

# ================= Fig. 16 迁移核查清单 =================
items = [
    ("1. Fix PIT version and mutator set\n    before comparing scores", "Same parameters both JDKs;\ngeneration matched 100%", "Strong"),
    ("2. Treat score differences within\n    ±1 pp as equivalent", "TOST 90% CI within ±0.002 pp", "Strong"),
    ("3. Above 1 pp, check test/code changes,\n    then timeout-boundary mutants", "Only nonzero Δ traced to\ntimeout-boundary mutants", "Strong"),
    ("4. Compare per-mutant status first: K/S\n    flips signal kill changes; K↔TO\n    moves are run noise, rerun the class", "0 flips in 4,481 K/S pairs;\nrerun reproduced TO jitter", "Strong"),
    ("5. Normalize synthetic lambda identity\n    (numbering, boxed descriptors);\n    pair duplicate keys as multisets", "29/side raw-key misses,\nall lambda; 100% after", "Strong"),
    ("6. Report NO_COVERAGE and\n    TIMED_OUT counts with scores", "TO 60 vs 61, NC 1,231 = 1,231;\nall-mutant score drifts", "Moderate"),
    ("7. Check large classes separately", "Largest class: 1,930 mutants,\nzero flips", "Strong"),
]
fig, ax = plt.subplots(figsize=(7.4, 4.2))
ax.set_xlim(0, 100); ax.set_ylim(0, 70); ax.axis("off")
col_x = [1, 40, 78]; col_w = [38, 37, 21]
heads = ["Check item", "Evidence in this study", "Strength"]
for j, htxt in enumerate(heads):
    ax.add_patch(Rectangle((col_x[j], 63), col_w[j], 6, facecolor=NAVY, edgecolor="white"))
    ax.text(col_x[j] + col_w[j] / 2, 66, htxt, ha="center", va="center", color="white", fontsize=8.4, fontweight="bold")
for i, (item, ev, strength) in enumerate(items):
    y = 54 - i * 7.6
    fc = "#F4F7FA" if i % 2 == 0 else "white"
    for j, txt in enumerate([item, ev, strength]):
        ax.add_patch(Rectangle((col_x[j], y), col_w[j], 7.2, facecolor=fc, edgecolor="#CCCCCC", linewidth=0.6))
        if j == 2:
            bc = OLIVE if strength == "Strong" else "#D9A441"
            ax.add_patch(FancyBboxPatch((col_x[j] + 4, y + 1.9), col_w[j] - 8, 3.4,
                                        boxstyle="round,pad=0.1,rounding_size=1.2", facecolor=bc, edgecolor=bc))
            ax.text(col_x[j] + col_w[j] / 2, y + 3.6, strength, ha="center", va="center", color="white", fontsize=8, fontweight="bold")
        else:
            ax.text(col_x[j] + 1.5, y + 3.6, txt, ha="left", va="center", fontsize=7.4)
ax.text(50, 0.8, "Checklist for comparing mutation scores across a JDK 21→25 migration (target 1.8 bytecode, PIT DEFAULTS).",
        ha="center", fontsize=7.4, color=WARM)
save(fig, "fig16.pdf")

print("ALL FIGURES DONE")
