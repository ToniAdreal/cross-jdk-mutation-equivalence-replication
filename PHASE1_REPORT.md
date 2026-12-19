# IST 线 Phase-1 报告：跨 JDK 变异分数稳定性复核

- 判定：**负结果短文值得写**（合同判定 1 全部条件满足，见 §4）。目标刊 Information and Software Technology。
- 实验：同一测试套件、同一 PIT 配置，在 Temurin JDK 21.0.13.1+2 与 25.0.5.1+2 下对 17 个类（commons-lang 8 类、commons-collections 9 类）逐类运行 PIT 1.31.0（DEFAULTS mutators），变异体级配对比较。
- 冻结依据：`EXPERIMENT_CONTRACT.md`（2026-12-18 09:02 PST 冻结）+ `CONTRACT_AMENDMENT.md` A1（2026-12-19 05:45 CST，扩容 5 类，门槛不变）。
- 数字来源：`data/` 下 34 份 PIT 原始 `mutations.xml` 解析（`scripts/parse_mutations.py` → `data/mutants.csv`，`scripts/analyze.py` → `data/summary.json`）。超时与无覆盖不计杀伤；主分数 = KILLED/(KILLED+SURVIVED)。

## 1. 核心结果（冻结数字）

| 指标 | 结果 |
|---|---|
| 有效类 | 17/17（基线门全过） |
| 变异体（每 JDK） | 5781 |
| 已匹配变异体 | 5781/5781（100%，规范化身份键；原始键 5772/5781，见 §3） |
| K/S 配对 | 4481 |
| KILLED↔SURVIVED 翻转 | **0**（翻转率 0%，Wilson 95% CI [0, 0.086%]） |
| McNemar 精确检验 | p = 1.0 |
| 类级 Δ（score25 − score21） | 16 类为 0.0000pp；ArrayUtils −0.0118pp（1 个变异体 KILLED→TIMED_OUT 净迁移所致） |
| Δ 均值 / SD | −0.0007pp / 0.0029pp |
| TOST（界 ±1pp，α=0.05） | 等价成立；90% CI [−0.0019, +0.0005]pp，95% CI [−0.0022, +0.0008]pp；等价在 ±0.002pp 的界下亦成立 |
| 汇总分数（covered 口径） | JDK21 84.8350%，JDK25 84.8316%，差 −0.0034pp |
| 状态迁移（非翻转） | KILLED→TIMED_OUT 3、TIMED_OUT→KILLED 2，全部在 ArrayUtils |
| mutator 级结构 | 12 个 mutator 翻转均为 0，Fisher p 全为 1.0，无 Bonferroni 校正后显著项 |
| 状态总账 | JDK21：K 3804 / S 680 / NC 1231 / TO 60 / ME 6；JDK25：K 3803 / S 680 / NC 1231 / TO 61 / ME 6 |

逐类明细（N、K/S/NC/TO、主分数）见 `data/summary.json` 的 `per_class`；Phase-1 原 12 类单独结果（1656 变异体、Δ 全 0、翻转 0、TOST 等价）在 `data/summary_phase1.json`，与合并结论一致。

## 2. 复跑与噪声归因

合同复跑规则以 K/S 翻转为触发，本轮翻转 0，未触发；但 ArrayUtils 出现 5 例超时相关迁移，另行复跑该类两 JDK 各一次（`data/*_rerun/`，复跑前按目标 JDK 重新编译）：

- JDK21 主跑 vs 复跑：1930/1930 状态全同，迁移 0。
- JDK25 主跑 vs 复跑：1 例 KILLED→TIMED_OUT（同 JDK 自复跑亦出现超时迁移）。
- 复跑轮 21 vs 25：翻转 0，迁移 K→TO 3、TO→K 1，与主跑迁移集合不一致。

结论：超时迁移是 PIT 墙钟超时判定在负载下的抖动，不是 JDK 效应；K/S 判定在主跑与复跑共 4 次运行中零翻转。TIMED_OUT 总量两 JDK 近乎相等（60 vs 61；Fraction 两 JDK 均为 16）。

## 3. 生成级发现（RQ4 副产品，成稿素材）

变异体集合在两 JDK 下逐类等量（5781 = 5781），但原始七元身份键有 9 例对不上，全部源于 javac 合成 lambda 方法的生成差异：

1. **lambda 编号**：Validate 的 `lambda$toSupplier$1`（JDK21）vs `$0`（JDK25），同行（1110）、同 mutator、同状态（KILLED）。ArrayUtils 共 26 个 lambda 变异体同理。
2. **lambda 实现方法参数装箱**：ArrayUtils 8 个 subarray lambda 的方法描述符 JDK21 为 `(I)[B` 等基本类型，JDK25 为 `(Ljava/lang/Integer;)[B` 等装箱类型，同行、同 mutator、同状态。

另有 136 个七元组合法重复键（distinct 变异体共享键，源于 PIT 键粒度），匹配须用键组内多重集配对而非字典折叠。实践含义：跨 JDK 做变异体级纵向比较时，身份匹配必须规范化合成方法编号与装箱签名，否则会把生成差异误报为变异体增删；但分数层结论不受影响（9 例状态两边全同）。

## 4. 判定对照（合同 §6 冻结门槛）

有效性前提：有效类 17 ≥ 8 ✓；已匹配 5781 ≥ 1000 ✓。

判定 1（负结果短文值得写）四条件：
- (a) TOST 等价成立 ✓（90% CI 完全落在 ±1pp 内，且实际半宽约 0.0012pp）；
- (b) 翻转率 0% < 0.5%，Wilson 上界 0.086% < 1.0% ✓；
- (c) 无校正后显著 mutator 结构 ✓（12 个 mutator Fisher p 全 1.0）；
- (d) 已匹配 5781 ≥ 2000 ✓（经修正案 A1 扩容达成；Phase-1 单独 1656 未达此项，故扩容后才判定，门槛未改）。

判定 2（正向成稿）三条件均不满足：|Δ均值| 0.0007pp ≪ 1pp；翻转率 0；无结构信号。判定 3（搁置）不适用。

**判定：负结果短文值得写。** 主张边界（与已投稿去重）：本线只主张「在 target 1.8 字节码、PIT DEFAULTS、单测试类口径下，JDK 21→25 迁移时变异分数与变异体级判定可直接比较，实测差异上界约 0.002pp / 翻转率上界 0.086%」，并给出合成方法身份规范化与超时抖动两个比较方法学注意事项。不涉及 LLM 测试修复（SQJ）与 LLM 生成测试方差分解（EMSE 方差篇）。

## 5. 效度威胁与边界

- **单一 PIT 版本与 mutator 集**：1.31.0 + DEFAULTS；其他工具（Major、MuJava）与 STRONGER/ALL 集未测，结论限于 PIT 生态主流配置。
- **字节码目标 1.8**：两项目 pom 均为 source/target 1.8，测的是「同一字节码目标、不同 JDK 编译与运行」；target 21/25 字节码（新 invokedynamic 形态、string concat 等）未覆盖，成稿须明示，Phase-2 可补 target 维度。
- **两个项目、工具类为主**：commons-lang/collections 为成熟工具库，分数 70.8%–96.7%；并发、IO、反射密集型代码未覆盖。
- **单测试类口径**：每类只用同名测试类（合同冻结），与全套件运行的覆盖归属不同；跨 JDK 比较在同口径下成立，全套件口径待 Phase-2 复核。
- **先导重叠风险**：Instinct 先导 657 变异体的类清单不可考，本轮 17 类可能与先导部分重叠；本轮为独立冻结合同与独立运行，结论不依赖先导数据（先导 657/657 阴性与本轮方向一致，仅作背景）。
- **超时抖动**：TIMED_OUT 由墙钟判定，负载相关；本轮以复跑归因抖动，成稿建议跨 JDK 比较时将 TIMED_OUT 单列并复跑迁移类。
- **等价界选择**：±1pp 为跑前冻结；实测 CI 半宽约 0.0012pp，结论对界选择不敏感（±0.002pp 亦等价）。
- **环境事件**：commons-collections 在 JDK25 下因 JaCoCo 0.8.13 离线缺失首跑构建失败，以 `-Dcommons.jacoco.version=0.8.16`（与 JDK21 实际版本一致）修复重跑，失败与修复记录于修正案 A1；JaCoCo 仅为覆盖率代理，不改变测试语义。HEAVY_LOCK 串行执行，4 核/6GiB 隔离单元，环境记录见 `data/env_record.txt`。

## 6. 交付物与复现

- 合同：`EXPERIMENT_CONTRACT.md`、`CONTRACT_AMENDMENT.md`
- 脚本：`scripts/run_ist.sh`、`scripts/run_expand.sh`、`scripts/run_rerun.sh`、`scripts/parse_mutations.py`、`scripts/analyze.py`（纯标准库统计，t 分布函数自检通过）、文献核真脚本与候选/结果 JSON
- 数据：`data/`（34 份 mutations.xml + pit/baseline 日志与 rc、env_record.txt、mutants.csv、summary.json、summary_phase1.json、回拉包 ist_data.tgz / ist_expand.tgz / ist_rerun.tgz，md5 双端核对一致）、`run.log`、`run_expand.log`、`run_rerun.log`
- 图件：`FIGURE_BRIEF.md`（16 图逐张规格，成稿向）
- 文献：`LITERATURE_CHECK.md`（74 篇逐条核真计入）
- 复现：华硕机 `sqj-ist` 隔离单元执行三脚本（HEAVY_LOCK 串行）；本地 `python3 scripts/parse_mutations.py data data/mutants.csv && python3 scripts/analyze.py data/mutants.csv data/summary.json` 可重算全部数字。

未投稿、未联系编辑、未产生费用。下一步（成稿线）：按 FIGURE_BRIEF 以 ChatGPT「图片生成器」出参考图定版式、脚本自冻结数据渲染 16 图，撰写短文后走期刊模板与投稿流程。

## 7. 判定门独立复算记录（IST-GATE-RECOMPUTE-20261218）

`scripts/recompute_gate_check.py`（纯标准库）自 `data/mutants.csv` 原始行独立重算（身份键与分数口径同合同测量定义：lambda 编号通配、lambda 参数去装箱、键组内多重集配对、score_covered = KILLED/(KILLED+SURVIVED)），九项与 `data/summary.json` 逐项对读全一致：matched_total 5,781、ks_pairs 4,481、flips_total 0、迁移 {KILLED→TIMED_OUT: 3, TIMED_OUT→KILLED: 2}、TOST 90% CI [−0.0019, +0.0005]pp、Wilson 95% [0, 0.0857%]、Δ 均值 −0.0007pp、SD 0.0029pp、Bonferroni 显著 mutator 0 类。脚本输出 `GATE1_ALL_PASS=True SUMMARY_MATCH=True`。14:14 PST 巡检轮审计（`hidden_files/pp1218_1414_work/jot_ist_audit_2026-12-18_1414PST.md`）自同一 CSV 配对重算亦得翻转 0、迁移 5，三方一致。冻结文件 md5：`data/mutants.csv` 8e007a74deb854de4d06d907ad763057、`data/summary.json` 4be17f52bacb70c4b03c1a6272926d9b、`data/summary_phase1.json` 6873f181ce6f04ed669b9a304f92350d。

判定门 1 四条件复算逐项：(a) TOST 90% CI [−0.0019, +0.0005]pp ⊆ [−1, +1]pp，过；(b) 翻转率 0%（0/4,481）< 0.5%，Wilson 95% 上界 0.0857% < 1.0%，过；(c) 12 类 mutator Fisher p 全为 1.0，Bonferroni（α≈0.00417）显著 0 类，过；(d) 已匹配 5,781 ≥ 2,000，过。逐类 Δ：16 类为 0，仅 ArrayUtils −0.0118pp（净 1 个 KILLED→TIMED_OUT 迁移），最大 |Δ| 0.0118pp。判定门 2 三条均不成立，判定门 3 不触发。

## 8. JDK 迁移核查清单（判定门 1 短文贡献第三项）

1. 迁移前后固定 PIT 版本与 mutator 集再比分数（证据：两 JDK 同参同集，生成集合 100% 匹配）。
2. 分数差在 ±1pp 内按等价处理，不追因于 JDK（证据：TOST 90% CI 量级 ±0.002pp）。
3. 差超过 1pp 时先查测试与代码变更，再查 TIMED_OUT 边界变异体（证据：唯一非零 Δ 类的差全部来自超时边界迁移；复跑归因见 §2）。
4. 逐变异体状态比对优先于总分比对：KILLED↔SURVIVED 翻转才是杀伤变化信号，KILLED↔TIMED_OUT 迁移按运行噪声处理并复跑迁移类。
5. 身份匹配须规范化合成 lambda 编号与装箱签名，重复键用键组内多重集配对（证据：§3 九例生成差异、136 个合法重复键）。
6. 报告分数时同时报告 NO_COVERAGE 与 TIMED_OUT 计数，超时计数漂移会污染 score_all 口径。
7. 大类单独核对：最大类 ArrayUtils 1,930 个变异体仍零翻转。
