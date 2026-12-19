# IST 线合同修正案 A1：样本扩容（判定门槛不变）

- 修正时间：2026-12-19 05:45 CST。原合同 `EXPERIMENT_CONTRACT.md`（2026-12-18 09:02 PST 冻结）其余条款不变。
- 触发事实：Phase-1（原 12 类）PIT DEFAULTS 实际产出 1656 个变异体/JDK，低于合同规划估计（「数千级」）与判定门槛 1(d) 要求的已匹配变异体 ≥2000。Phase-1 结果（12 类 Δ 全为 0、翻转 0）已如实记录于 `data/summary.json`（扩容前版本），不因扩容改写。
- 修正内容：新增 5 类扩容样本，判定门槛、等价界（±1pp）、指标口径、PIT 参数、基线门、复跑规则全部沿用原合同；最终判定在 Phase-1 与扩容合并数据上作出，Phase-1 单独结果在报告中并列呈现。
- 扩容类（选类规则同原合同 §2：有对应 JUnit 5 测试类、非环境依赖型；本批以大体量工具类补足变异体数）：
  1. commons-lang `org.apache.commons.lang3.StringUtils`（9569 行）/ `StringUtilsTest`
  2. commons-lang `org.apache.commons.lang3.ArrayUtils`（9912 行）/ `ArrayUtilsTest`
  3. commons-lang `org.apache.commons.lang3.ObjectUtils`（1348 行）/ `ObjectUtilsTest`
  4. commons-lang `org.apache.commons.lang3.CharSequenceUtils`（461 行）/ `CharSequenceUtilsTest`
  5. commons-collections `org.apache.commons.collections4.CollectionUtils`（1975 行）/ `CollectionUtilsTest`
- 单类 PIT 30 分钟上限沿用原合同 §5 退出条件；超时类登记退出，不阻塞其余类。
- 环境修正记录（非合同条款变更）：commons-collections 在 JDK 25 下因 pom 的 JDK[24,) profile 指定 jacoco 0.8.13（离线 .m2 仅有 0.8.16）构建失败；全部 Maven 调用加 `-Dcommons.jacoco.version=0.8.16`（与 JDK 21 实际使用的 JaCoCo 版本一致），JaCoCo 仅作覆盖率代理，不改变测试语义与 PIT 参数。Phase-1 collections JDK 25 八类已按此修正重跑完成，失败日志保留在 `data/compile__commons-collections__jdk25.log`（重跑后覆盖为成功日志，失败原因记录于本修正案与 PHASE1_REPORT）。
- 变异体身份匹配修正记录：PIT 原始输出中 136 个七元组合法重复键（distinct 变异体共享键），匹配改为键组内多重集配对；合成 lambda 方法编号在 javac 21/25 间不同（Validate `lambda$toSupplier$1` vs `$0`，同行同 mutator 同状态），身份键对 lambda 编号做规范化。两项均为测量定义修正，原始键匹配结果（1655/1656）与规范化结果（1656/1656）在报告中并列。
