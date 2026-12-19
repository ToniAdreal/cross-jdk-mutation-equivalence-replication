# Cross-JDK Mutation Equivalence — Replication Package

Replication package for the manuscript *"Mutation scores survive the JDK 21 to 25
migration: an equivalence study of 5,781 PIT mutants in 17 Java classes"*
(submitted to Information and Software Technology).

## Contents

- `EXPERIMENT_CONTRACT.md` — preregistered study contract (subjects, frozen PIT
  parameters, metrics, three-way decision gates).
- `CONTRACT_AMENDMENT.md` — Phase-1 expansion amendment (5 classes added under
  unchanged thresholds) and measurement-definition corrections.
- `PHASE1_REPORT.md` — frozen results report, including the independent gate
  recompute record and the JDK migration checklist.
- `data/mutants.csv` — frozen mutant-level parse of all PIT runs (main + rerun rows).
- `data/summary.json`, `data/summary_phase1.json` — frozen analysis summaries
  (17-class merged data and Phase-1 12-class data).
- `data/<project>__<Class>__jdk<21|25>/mutations.xml` — raw PIT output per run
  (34 main runs + 2 ArrayUtils rerun runs).
- `data/env_record.txt` — measured JDK version strings.
- `scripts/parse_mutations.py` — parses `mutations.xml` files into `mutants.csv`.
- `scripts/analyze.py` — computes pairing, scores, flips, TOST, Wilson bounds,
  and per-mutator tests into `summary.json`.
- `scripts/recompute_gate_check.py` — independent pure-stdlib recompute of the
  nine headline figures and gate-1 conditions from `mutants.csv` alone
  (expected output: `GATE1_ALL_PASS=True SUMMARY_MATCH=True`).
- `scripts/run_ist.sh`, `scripts/run_expand.sh`, `scripts/run_rerun.sh` — the
  original PIT run scripts (executed on the experiment machine; paths refer to
  that machine's layout).
- `figures/make_figures.py` — renders all 16 manuscript figures from
  `data/mutants.csv` and `data/summary.json`, asserting the frozen numbers
  (5,781 matched, 0 flips, TOST 90% CI [-0.0019, +0.0005] pp, 5 migrations).
  Rendered PDFs are in `figures/fig01.pdf` … `fig16.pdf`.
- `manuscript/ist_equivalence.tex`, `manuscript/references.bib` — manuscript source.

## Reproducing the headline numbers

From the package root:

```bash
python3 scripts/recompute_gate_check.py   # independent gate check
python3 figures/make_figures.py           # figures + frozen-number assertions
```

Frozen file checksums (md5, as packaged): `data/mutants.csv`
`cfce8b15405aec126104f38c7e7f4a55`, `data/summary.json`
`65cb57c2d8508993b3dee0ecd618a639`, `data/summary_phase1.json`
`6873f181ce6f04ed669b9a304f92350d`. (PHASE1_REPORT.md §7 records md5 values
from the gate-recompute round; the packaged files are the coordinator's frozen
copies, and both the recompute script and the figure script reproduce every
headline number from them.)

## Configuration summary

Temurin JDK 21.0.13.1+2 vs 25.0.5.1+2; PIT 1.31.0, mutators=DEFAULTS,
threads=2, timeoutFactor=1.25, timeoutConstant=4000, pitest-junit5-plugin 1.2.3;
bytecode target 1.8 both sides; one JUnit 5 test class per target class;
17 classes from Apache Commons Lang and Commons Collections.
