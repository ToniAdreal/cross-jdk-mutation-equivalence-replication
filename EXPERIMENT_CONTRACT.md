# IST 线实验合同：跨 JDK 变异分数稳定性独立复核

- 冻结时间：2026-12-18 09:02 PST（2026-12-19 01:02 CST），实验运行前冻结。
- 目标刊：Information and Software Technology（IST），负结果短文（short communication）形态优先。
- 执行者：IST 线实验执行者（本轮）。协调协议：`handoff_lines/_infra/COORDINATION.md`，逐条遵守。
- 背景：Instinct 先导 657/657 未支持预期差异（跨 JDK 变异分数稳定性先导阴性）。先导只作背景，不作结论，不进本轮数字。

## 1. 题目与研究问题

题目（工作题）：Mutation Score Stability Across JDK Versions: An Independent Replication with Equivalence Testing。

- RQ1（分数级）：同一测试套件、同一 mutator 集下，变异分数在 JDK 21 与 JDK 25 之间是否等价（差落在预先冻结的等价界内）？
- RQ2（变异体级）：逐变异体状态（KILLED/SURVIVED 等）在两 JDK 间是否翻转？翻转率与方向如何？
- RQ3（结构级）：若存在差异，是否集中于特定 mutator 类型或特定类（可解释结构），还是无结构噪声（flakiness）？
- RQ4（生成级）：两 JDK 下生成的变异体集合是否一致（数量与身份匹配率）？

与已投稿去重：SQJ 讲 LLM 测试修复筛选（候选测试的修复与准入），EMSE 方差篇讲 LLM 生成测试的变异分数方差分解（同一 JDK 内、跨生成批次）。本线只讲同一既有测试套件在不同 JDK 版本下变异分数的可比性，不涉及 LLM 生成或修复，主张、图表与两者不重复。

## 2. 独立数据与选类规则

先导 657 个变异体的具体类清单在本机与交接登记中均不可考（仅有「657/657 未支持预期差异」一行）。重叠风险如实声明：若先导取自 commons-lang/commons-collections 的类，本轮存在部分重叠可能；缓解措施如下，写入合同并在报告中复述：

1. 本轮以 commons-collections 为主体（8/12 类）。SQJ 环境证明与候选工作以 commons-lang 为中心，先导大概率不以 collections 为主体。
2. commons-lang 选 4 类，明确排除 CharUtils（SQJ 单类环境证明类，104 个变异体，与先导或 SQJ 证据链距离最近）。
3. 选类按先验规则（下），不按任何预期结果筛选；类清单在跑 PIT 前冻结于本节，跑后不增删（基线失效类按第 5 节规则排除并登记，不算增删）。

选类规则（跑前冻结）：类须同时满足 (a) 有同名或对应 JUnit 5 测试类可作 targetTests；(b) 源码 300–2100 行，逻辑密度足以产生百级变异体；(c) 非环境依赖型（不用 SystemUtils、StopWatch、RandomUtils 等环境/计时/随机类，避免把环境噪声误读为 JDK 效应）；(d) 覆盖不同逻辑形态：数值解析、算术、布尔逻辑、边界校验、缓存淘汰、链表结构、多键映射、树形列表、集合工具、环形队列。

冻结类清单（12 类，源码行数于 2026-12-18 在华硕机实测）：

| # | 项目 | 目标类 | 测试类（targetTests） | 源码行数 |
|---|---|---|---|---|
| 1 | commons-lang 3.23.0-SNAPSHOT | org.apache.commons.lang3.math.NumberUtils | org.apache.commons.lang3.math.NumberUtilsTest | 1707 |
| 2 | commons-lang | org.apache.commons.lang3.math.Fraction | org.apache.commons.lang3.math.FractionTest | 992 |
| 3 | commons-lang | org.apache.commons.lang3.BooleanUtils | org.apache.commons.lang3.BooleanUtilsTest | 1257 |
| 4 | commons-lang | org.apache.commons.lang3.Validate | org.apache.commons.lang3.ValidateTest | 1345 |
| 5 | commons-collections 4.6.1-SNAPSHOT | org.apache.commons.collections4.map.LRUMap | org.apache.commons.collections4.map.LRUMapTest | 544 |
| 6 | commons-collections | org.apache.commons.collections4.map.LinkedMap | org.apache.commons.collections4.map.LinkedMapTest | 360 |
| 7 | commons-collections | org.apache.commons.collections4.map.MultiKeyMap | org.apache.commons.collections4.map.MultiKeyMapTest | 908 |
| 8 | commons-collections | org.apache.commons.collections4.list.TreeList | org.apache.commons.collections4.list.TreeListTest | 1158 |
| 9 | commons-collections | org.apache.commons.collections4.ListUtils | org.apache.commons.collections4.ListUtilsTest | 720 |
| 10 | commons-collections | org.apache.commons.collections4.SetUtils | org.apache.commons.collections4.SetUtilsTest | 643 |
| 11 | commons-collections | org.apache.commons.collections4.MapUtils | org.apache.commons.collections4.MapUtilsTest | 2026 |
| 12 | commons-collections | org.apache.commons.collections4.queue.CircularFifoQueue | org.apache.commons.collections4.queue.CircularFifoQueueTest | 434 |

源码位置：华硕机 `/home/instinct/sqj-work/work/commons-lang` 与 `commons-collections`（SQJ 预取，离线测试已全绿）。两仓 pom 均设 maven.compiler.source/target=1.8，即两 JDK 下字节码目标同为 Java 8（class file v52）；本轮比较的因此是「同一目标字节码等级下，javac 21 与 javac 25 代码生成差异 + JDK 21 与 JDK 25 运行时/类库行为差异」的合成效应，这正是实践中跨 JDK 迁移时变异分数可比性的实际问题（项目通常不改 target 随 JDK 迁移）。此口径在报告中明示，不声称分离了编译器与运行时效应。

## 3. 最小实验（每类 × 每 JDK 一次 PIT）

环境：华硕机 instinct 账号隔离运行（sqj-job systemd 瞬时服务：4 核、6 GiB、零 swap、无外网）。JDK 21 与 JDK 25（Temurin，`/home/instinct/sqj-work/tools/jdk21` 与 `jdk25`，协调员安装中）；跑前以 `java -version` 实测并把完整版本串写入 `data/env_record.txt`，版本串以实测为准，本合同不预填版本号。Maven 3.9.9（`/home/instinct/sqj-work/tools/apache-maven-3.9.9/bin/mvn`），离线参数 `-o -Dmaven.repo.local=/home/instinct/sqj-work/.m2`。

每类每 JDK 的固定步骤：

1. 基线门：以该 JDK 编译并运行目标测试类（surefire 单测类），全绿才进 PIT；基线失败的（类, JDK）组合登记失败原因，该类退出配对比较（见第 5 节）。
2. PIT：`org.pitest:pitest-maven:1.31.0:mutationCoverage`，参数冻结：`mutators=DEFAULTS`、`threads=2`、`timeoutFactor=1.25`、`timeoutConstant=4000`、`outputFormats=XML,HTML`、`timestampedReports=false`、`additionalClasspathElements` 含 pitest-junit5-plugin 1.2.3、`jvmArgs=-Xmx768m`、`MAVEN_OPTS=-Xmx1536m`。targetClasses 与 targetTests 按第 2 节表逐类单跑（每类独立一次 PIT 调用，避免类间覆盖串扰）。
3. 原始输出 `mutations.xml` 原样保存至 `data/<project>__<Class>__jdk<21|25>/mutations.xml`，附该次 PIT 控制台日志尾部与墙钟耗时。
4. 重活串行：全部 PIT 与编译走 HEAVY_LOCK（`sudo mkdir /home/instinct/sqj-work/handoff/HEAVY_LOCK` 成功才跑，跑完 `rmdir` 释放；拿不到等 60 秒重试并在日志记录等待）。

复跑规则（跑前冻结）：若任一类出现状态翻转（第 4 节定义），该类在两 JDK 下各复跑一次 PIT；翻转在复跑中重现才计为 JDK 效应候选，不重现计为不稳定（flakiness）证据并单独报告。无翻转的类不复跑。

## 4. 指标与统计口径（跑前冻结）

变异体状态按 PIT 原始 status 分开记：KILLED、SURVIVED、NO_COVERAGE、TIMED_OUT、MEMORY_ERROR、RUN_ERROR、NON_VIABLE。纪律：TIMED_OUT 与 NO_COVERAGE 不计杀伤；只有 KILLED 计杀伤。

- 主变异分数（每类每 JDK）：KILLED / (KILLED + SURVIVED)，即已覆盖变异体中的杀伤率。NO_COVERAGE、TIMED_OUT 等不进分母，另行报告计数。
- 次分数：KILLED / 全部生成变异体；并报告 PIT 自带 score 以便对照。
- 分数差：Δ = score(JDK25) − score(JDK21)，以百分点计。
- 变异体配对：两 JDK 的变异体按 (mutatedClass, mutatedMethod, methodDescription, lineNumber, mutator, index, description) 七元组匹配。匹配率 = 双边匹配数 / max(N21, N25)。未匹配变异体单独计数（生成级差异，RQ4）。
- 翻转：在已匹配且两边状态均属 {KILLED, SURVIVED} 的变异体中，状态不同的比例；方向分开记（21 杀 25 活、21 活 25 杀）。涉及 NO_COVERAGE/TIMED_OUT 的状态变化另计「覆盖/超时迁移」，不混入翻转率。
- 等价性检验（TOST）：以 12 个类的 Δ 为配对样本，单样本 TOST，等价界 ±1.0 个百分点（跑前冻结；依据：1pp 约等于常规变异分数报告的最小实践显著差，小于此差不改变「测试套件质量是否退化」的工程判断）。α=0.05，即 90% 置信区间完全落在 [−1, +1]pp 内判等价成立。同时报告 Δ 均值、90%/95% CI、Wilcoxon 符号秩检验（差异检验，仅作对照，不作等价结论依据）。
- 变异体级检验：McNemar 检验（翻转方向对称性）与翻转率的 Wilson 95% CI。
- 结构分析：按 mutator 类型汇总 Δ 与翻转（MATH、NEGATE_CONDITIONALS、CONDITIONALS_BOUNDARY、RETURN_VALS、VOID_METHOD_CALLS、INCREMENTS、INVERT_NEGS、FALSE_RETURNS、TRUE_RETURNS、EMPTY_RETURNS、NULL_RETURNS、PRIMITIVE_RETURNS 等以 PIT 输出为准）；任一 mutator 翻转率显著高于总翻转率（Fisher 精确检验，Bonferroni 校正后 p<0.05）记为结构信号。
- 功效说明：12 类配对 TOST 在 Δ 类间 SD 为 0.5pp 时对 ±1pp 界的功效充足；SD 更大时可能落入「不确定」区，判定规则已覆盖该情形（第 5 节搁置条件）。变异体级 N 预期数千级，翻转率 CI 宽度约 ±0.1–0.3pp。

数字只来自对 `mutations.xml` 原始输出的脚本解析（`scripts/parse_mutations.py` 与 `scripts/analyze.py`），不手抄 PIT 控制台数字作结论。

## 5. 判定门槛与退出条件（跑前冻结）

有效性前提：进入配对比较的类须两 JDK 基线全绿且两边 PIT 均成功产出 mutations.xml。有效类少于 8 个，或已匹配变异体总数少于 1000，则本轮不作等价结论，直接搁置并写明环境原因。

判定三向（按序判定，互斥）：

1. 负结果短文值得写（成稿向）：有效性前提满足，且 (a) TOST 等价成立（90% CI ⊆ [−1,+1]pp）；(b) 翻转率 < 0.5% 且 Wilson 95% CI 上界 < 1.0%；(c) 无 Bonferroni 校正后显著的 mutator 结构信号；(d) 已匹配变异体 ≥ 2000。实践含义：JDK 21→25 迁移后变异分数在 ±1pp 内可比，分数变化超过该界更可能源于测试或代码变更而非 JDK 本身；短文贡献为等价界、翻转解剖与迁移核查清单。
2. 正向成稿（有差异信号改写）：任一成立：(a) |Δ 均值| > 1pp 且 95% CI 不含 0；(b) 翻转率 ≥ 2% 且复跑重现；(c) 存在校正后显著的 mutator 结构信号且复跑重现。改写为「跨 JDK 变异分数差异的结构与成因」正向稿，逐翻转变异体做成因分类（类库行为变更、JIT/浮点、覆盖迁移等，以证据为准）。
3. 搁置：不满足 1 与 2 的其余情形，包括等价不确定（CI 同时跨 0 与等价界）、翻转不重现（flakiness 主导）、有效性前提不满足。搁置时 PHASE1_REPORT 写明卡点与重启条件，不凑负结果结论。

退出条件：PIT 在 JDK 25 下系统性不可运行（工具链不兼容且离线 .m2 内无可用替代版本）时，记录失败证据并搁置，不改用其他 JDK 对凑数。单类 PIT 墙钟超过 30 分钟则该类标记超时退出并登记（不阻塞其余类）。

## 6. 交付物

本地 `~/workspace/papers-publication/handoff_lines/ist/`：

- `EXPERIMENT_CONTRACT.md`（本文件）
- `scripts/`：华硕机运行脚本（run.sh 等）、`parse_mutations.py`、`analyze.py`
- `data/`：`env_record.txt`、每（类,JDK）的 `mutations.xml` 与运行日志、解析后 `mutants.csv`/`summary.json`（脚本生成，带 md5 回读验数）
- `PHASE1_REPORT.md`：冻结数字、判定（三向之一）、效度威胁、去向建议
- `FIGURE_BRIEF.md`：成稿向时 15–18 图逐张规格（前 2 张框架图+逻辑图，注明 ChatGPT「图片生成器」参考图只定版式、数据由脚本自冻结结果渲染）；搁置时写明理由与缩减图单
- `LITERATURE_CHECK.md`：45+ 篇逐条核真（变异测试、PIT、跨版本稳定性、等价性检验方法学）；搁置时给支撑判定清单并注明

纪律：不投稿、不联系编辑、不花钱；EDQUOT 写入后回读验数（wc/md5）；先导数字不进结论。
