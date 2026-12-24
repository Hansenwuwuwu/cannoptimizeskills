# cannjudge-opt · Ascend C 算子优化 Skill

给编程 Agent 的执行指南。接手一个已有算子，先验证基线正确性，再找最值得消除的开销。每轮只改一个主要变量，用测量结果决定下一轮从哪个版本、沿哪条路线继续。

**Agent 从 [SKILL.md](skills/cannjudge-opt/SKILL.md) 开始。** 收到“继续”时，先查项目交接、当前源码和未结束的实验。按[执行流程](skills/cannjudge-opt/references/workflow.md)补齐缺少的证据，避免重跑已完成的工作。

## 优化主线

| 顺序 | Agent 要做什么 | 做完后如何决定下一步 |
| --- | --- | --- |
| 1 · 读题与代码 | 对照题面、reference 和维护源码，追踪 Host 分派到实际 Kernel | 若历史通过版有合法反例，先隔离修复。保留[基线记录](skills/cannjudge-opt/references/baseline.md) |
| 2 · 查参考与 API | 从[参考仓库](skills/cannjudge-opt/references/sources.md)找同类数据流，核对[目标 SDK 约束](skills/cannjudge-opt/references/api-evidence.md) | 写清能借用的机制、与本题的差异和验证方法 |
| 3 · 跑通基线 | 在目标设备上编译、验算、测时，记录目标输入、边界、对照和波动 | 若必须重构，先证明等价并重新测时，结构版不单独提交 |
| 4 · 选主攻方向 | 定位[关键路径](skills/cannjudge-opt/references/measurement.md)，按覆盖范围、整体收益和代价选[优化策略](skills/cannjudge-opt/references/strategies.md) | 证据不足先做区分原因的探针。证据充分就只改一个主要变量 |
| 5 · 验证与评测 | 先验证正确性，再同机交错比较父版与候选。同类有效改动合并复测 | 有明确收益且获授权时提交一次。对数计分用[同一 TBest 快照](skills/cannjudge-opt/references/scoring.md)复算，工程按真实负载验收 |
| 6 · 记录并继续 | 分开记录目标、对照和总体变化，更新[交接](skills/cannjudge-opt/references/handoff.md) | 有收益就从保留版继续。局部快、总体退就查[路由与回退](skills/cannjudge-opt/references/contracts-routing.md)。假设不成立就换机制 |

**先选方向，再选参数。** 能消除整趟计算或搬运时，先改算法或数据通路。主要时间花在等待和负载不均时，先改分核、流水或布局。有明确的资源边界和测量趋势后，再调 tile 和阈值。

一条路线结束后，重新看本题剩余的机会。按用户约定的目标、预算和停止条件决定继续、换题或结束。可从[按行去均值的两轮推演](skills/cannjudge-opt/references/walkthrough.md)看完整过程，或查[历史复盘](skills/cannjudge-opt/references/lessons.md)中的 FFT 竞态、归一化精度和设备与 Judge 结果分歧。

## 安装与调用

把 [skills/cannjudge-opt](skills/cannjudge-opt/) 整个目录复制到目标项目的 `.agents/skills/` 下。按 [Codex 的技能目录约定](https://developers.openai.com/codex/skills/)，复制后应能看到 `.agents/skills/cannjudge-opt/SKILL.md`。保留同目录的 `agents/`、`references/`、`scripts/` 和 `LICENSE`。

在算子项目中给出目标和权限，例如下面这条任务。

```text
使用 $cannjudge-opt 持续优化当前归一化算子，目标是降低真实请求的 p95 延迟。
先复现正确基线，再选整体收益最大的可行方向。可用项目现有的开发设备，暂不提交。
每轮记录目标和对照，保留有证据的改动。达到项目延迟目标或用完本轮预算后停下。
```

只有源码时，Agent 可先做静态审查、CPU 验证和候选准备。已有直接 Judge 授权时可使用项目的提交流程，明确标注未做的设备验证。仓库内的脚本只做离线分析，实际执行环境由[项目适配器](adapters/README.md)提供。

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

例如，想把逐行搬运合并成一次 `DataCopyPad`，可以先查知识库中 GM→UB 与 UB→GM 两张卡片，按当前 SDK 核对间隔单位，再看案例集的短行搬运方案。最后用两行不同标记、不同间隔验证第二行起点。见 [API 核验示例](skills/cannjudge-opt/references/api-evidence.md)。

## 离线例子 · 宽行快了 20%，短行慢了 50%，该合入吗？

在**本仓库根目录**运行下面两条命令。只需 Python 3.10+ 标准库，无需 CANN、NPU 或比赛账号。系统使用 `python3` 时替换命令中的 `python`。

```sh
python skills/cannjudge-opt/scripts/opt.py compare examples/score.json examples/parent.json examples/candidate.json
python skills/cannjudge-opt/scripts/opt.py workload examples/workload.json
```

下表来自[合成数据](examples/README.md)。竞赛示例对三个点等权计分，两版共用同一份 TBest。工程示例按请求比例计算平均延迟。

| 输入类型 | 基线 | 候选 | 耗时变化 | 对整题得分的贡献 | 工程请求占比 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 宽行 | 15 µs | 12 µs | −20% | +6.33 | 90% |
| 短行 | 1 µs | 1.5 µs | +50% | −16.67 | 10% |
| 尾块 | 3 µs | 3 µs | 持平 | 0 | 未纳入 |

- **按竞赛得分选版本**，从 66.67 降至 56.33，保留基线。用 `plan` 估算只改宽行、允许尾块略慢的方案，预计可增 6.19 分，仍需实测。
- **按工程负载选版本**，平均延迟从 13.60 降至 10.95 µs。若短请求另有延迟要求，或目标是 p95，还需检查对应的原始样本。

**下一轮先查短行实际走了哪条路径。** 如果短行也切到了新模板，就测不同宽度和对齐条件，寻找两条路径性能交叉的区间。如果短行仍走旧模板，就先查公共代码、编译产物和同源波动。详见[路径选择与边界验证](skills/cannjudge-opt/references/contracts-routing.md)。

## 离线工具与贡献

<details>
<summary>展开查看基线记录、方案排序、配对计时和实验历史命令</summary>

从仓库根目录执行。`start` 会创建一份新记录，已有同名文件时退出，避免覆盖实验历史。其余命令读取合成 JSON，格式见[示例说明](examples/README.md)。

```sh
python skills/cannjudge-opt/scripts/opt.py start demo examples/source baseline.local.md
python skills/cannjudge-opt/scripts/opt.py plan examples/score.json examples/parent.json examples/ideas.json
python skills/cannjudge-opt/scripts/opt.py profile examples/prof-a.json examples/prof-b.json
python skills/cannjudge-opt/scripts/opt.py review examples/history.json
python skills/cannjudge-opt/scripts/opt.py traffic 16000000 1000
```

`profile` 按配对键保留有效样本。示例中宽行总耗时有四对，向量耗时只有一对，尚不足以把收益归因于向量计算。`traffic` 只给出指定带宽假设下的耗时估算。

还可以用 [cce_analyze.py](skills/cannjudge-opt/scripts/cce_analyze.py) 比较中间文本中的指令模式，用 [codegen_diff.py](skills/cannjudge-opt/scripts/codegen_diff.py) 比较二进制。提取特定布局的 `.o` 设备代码需要 `llvm-objcopy`。

旧版的 `prof_ab`、`pair_diff` 和 `headroom` 功能分别对应 `profile`、`compare` 和 `traffic`。输入格式与退出码有变化。旧版远端和队列脚本由项目自行接入，[gate.py](adapters/gate.py) 只提供离线预检。

</details>

欢迎提交带有适用条件、对照数据、失败边界和复现步骤的改进。使用合成或脱敏数据，注明外部材料的版本、来源和许可。请勿提交凭证、私有评测数据或未经许可的代码。

```sh
python -B -m unittest discover -s tests -v
```

[离线测试](tests/) · [行为复核场景](tests/SCENARIOS.md) · [MIT 许可](LICENSE)
