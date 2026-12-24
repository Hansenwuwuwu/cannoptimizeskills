# cannjudge-opt · Ascend C 算子优化 Skill

给编程 Agent 的算子优化指南。先读数学定义与基线实现，再用关键路径和真实负载判断哪些工作值得消除。每轮给出一个首选方向，说明为什么先做、哪些证据会改变选择。

**Agent 从 [SKILL.md](skills/cannjudge-opt/SKILL.md) 开始。** 收到“继续”时，先查项目交接、当前源码和未结束的实验。按[执行流程](skills/cannjudge-opt/references/workflow.md)补齐缺少的证据，避免重跑已完成的工作。

**先确认任务范围。** 只要方案时，基于已有材料给出路线排序、风险和待验证项，不启动实验。获准实施时，按下面的主线逐轮推进。

## 优化主线

| 顺序 | Agent 要做什么 | 做完后如何决定下一步 |
| --- | --- | --- |
| 1 · 读题与代码 | 从输出倒推必要计算，对照题面、reference 和维护源码，追踪 Host 到实际 Kernel | 若历史通过版有合法反例，先隔离修复。保留[基线记录](skills/cannjudge-opt/references/baseline.md) |
| 2 · 查参考与 API | 从[参考仓库](skills/cannjudge-opt/references/sources.md)找同类数据流，核对[目标 SDK 约束](skills/cannjudge-opt/references/api-evidence.md) | 写清能借用的机制、与本题的差异和验证方法 |
| 3 · 跑通基线 | 在目标设备上编译、验算、测时，记录目标输入、边界、对照和波动 | 若必须重构，先证明等价并重新测时，结构版不单独提交 |
| 4 · 选主攻方向 | 估算[关键路径](skills/cannjudge-opt/references/measurement.md)上能省的时间，对比不同[优化路线](skills/cannjudge-opt/references/strategies.md) | 若保守情景改变排序，先查影响选择的未知量。每轮只改一个主要变量 |
| 5 · 验证与评测 | 先验证正确性，再同机交错比较父版与候选。同类有效改动合并复测 | 有明确收益且获授权时提交一次。对数计分用[同一 TBest 快照](skills/cannjudge-opt/references/scoring.md)复算，工程按真实负载验收 |
| 6 · 记录并继续 | 分开记录目标、对照和总体变化，更新[交接](skills/cannjudge-opt/references/handoff.md) | 有收益就从保留版继续。局部快、总体退就查[路由与回退](skills/cannjudge-opt/references/contracts-routing.md)。假设不成立就换机制 |

## 如何选择优化策略

先看数学定义是否允许更低复杂度的算法，再估现有路径能消掉多少计算和搬运。将新增的重排、同步和其他输入的退化算回去。下表按瓶颈选方向，M、S、P 没有固定的执行顺序。

| 瓶颈证据 | 优先尝试 | 验证重点 |
| --- | --- | --- |
| 存在重复子问题、冗余读取或多次中间写回 | **M · 算法与数据通路**。降低复杂度、消除遍历或复用片上数据 | 计算语义和精度是否保持，关键路径是否缩短 |
| 核间负载不均，搬运与计算互相等待 | **S · 结构与调度**。调整分核、流水或缓冲布局 | 最慢核、尾块和同步等待如何变化 |
| 同一实现的耗时随工作量呈现稳定趋势，或接近资源上限 | **P · 参数**。在有依据的区间调整 tile、核数或路由阈值 | 阈值两侧、未改路径和通用回退是否稳定 |

当局部指令减少却没有缩短关键路径时，先查是否有其他成本抵消收益。若这条路线的收益上限已低于实际需求，重新选择机制。按用户约定的目标、预算和停止条件决定继续、换题或结束。

## 参考资料去哪里找

按当前问题选来源，不必预先克隆所有仓库。完整的[参考库检索表](skills/cannjudge-opt/references/sources.md)列出了具体文件、检索命令和来源冲突时的处理方法。

| 要回答的问题 | 优先查哪里 | 具体看什么 |
| --- | --- | --- |
| API 有哪些限制，遇到相似报错怎么办？ | [cannbot-knowledge](https://gitcode.com/cann/cannbot-knowledge) | `knowledge/ops/ascendc/` 下的 `apis/`、`guides/` 和 `runbooks/` |
| 这个重载能否在目标芯片上使用？ | 目标 SDK、[昇腾文档](https://www.hiascend.com/document)、[asc-devkit](https://gitcode.com/cann/asc-devkit) | 对齐 CANN 版本、SoC、函数签名、dtype、步长单位和暂存要求 |
| 怎样写一个最小 API 验证？ | [asc-devkit 基础示例](https://gitcode.com/cann/asc-devkit/tree/639b2b5c1031188107d23d785d52b935f1b4f13b/examples/01_simd_cpp_api/03_basic_api)、[Ascend/samples](https://github.com/Ascend/samples) | 初始化、搬运方向、编译方式和 kernel 启动 |
| 成熟算子如何分核、分块和处理尾部？ | [ops-nn](https://gitcode.com/cann/ops-nn)、[ops-transformer](https://gitcode.com/cann/ops-transformer) | 从 `op_host` 的 tiling 决策追到 `op_kernel` 的实际模板，再读 `tests` |
| 同类优化有没有实测收益？ | [Ascend C 优化案例集](https://github.com/HyosungSink/CANN-AscendC-optimization-Cases) | 先看 README 的证据分级，再对照 `docs/` 的逐形状记录和 `code/` 的实现 |
| 哪些竞赛思路能迁移到新题？ | [Ascend C 竞赛档案](https://github.com/Hansenwuwuwu/ascend-c-competition-archive) | 从 `methods/README.md` 进入设计复盘，核对原题契约、源码和迁移限制 |

## 现有材料能检查什么

独立安装后按[工具选择表](skills/cannjudge-opt/references/tools.md)找到输入格式、命令和结果解释。拿到源码可查 Kernel 入口参数的直接写入，拿到输出可核对多输出数值，拿到计时和回执再做配对分析与收益判断。沿用项目的正式判据，工具只覆盖表中列出的范围。

## 安装与调用

把 [skills/cannjudge-opt](skills/cannjudge-opt/) 整个目录复制到目标项目的 `.agents/skills/` 下。按 [Codex 的技能目录约定](https://developers.openai.com/codex/skills/)，复制后应能看到 `.agents/skills/cannjudge-opt/SKILL.md`。保留同目录的 `agents/`、`references/`、`scripts/` 和 `LICENSE`。

在算子项目中给出目标和权限，例如下面这条任务。

```text
使用 $cannjudge-opt 持续优化当前归一化算子，目标是降低真实请求的 p95 延迟。
先复现正确基线，再选整体收益最大的可行方向。可用项目现有的开发设备，暂不提交。
每轮记录目标和对照，保留有证据的改动。达到项目延迟目标或用完本轮预算后停下。
```

获准实施但只有源码时，Agent 可先做静态审查、CPU 验证和候选准备。已有直接 Judge 授权时可使用项目的提交流程，明确标注未做的设备验证。仓库内的脚本只做离线分析，实际执行环境由[项目适配器](adapters/README.md)提供。

[示例与离线工具](examples/README.md) · [历史实验复盘](skills/cannjudge-opt/references/lessons.md) · [测试](tests/) · [行为复核场景](tests/SCENARIOS.md) · [MIT 许可](LICENSE)
