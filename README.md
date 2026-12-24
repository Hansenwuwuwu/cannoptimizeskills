# cannjudge-opt · Ascend C 算子优化 Skill

帮你和编程 Agent 接手一个已有的 Ascend C 算子，从正确基线出发，定位性能瓶颈，选择下一项改动，并判断哪些优化值得保留。适用于工程负载调优和 CANNJudge 比赛。

[Skill 入口](skills/cannjudge-opt/SKILL.md) · [参考仓库检索表](skills/cannjudge-opt/references/sources.md) · [优化策略](skills/cannjudge-opt/references/strategies.md) · [两轮实验示例](skills/cannjudge-opt/references/walkthrough.md) · [MIT](LICENSE)

**宽行快了 20%，短行慢了 50%，这版该不该合入？** 在下面的合成示例里，同一个改动让工程负载的平均延迟减少 2.65 µs，却让整题得分下降 10.34 分。这个 Skill 帮你把目标、对照和总体收益分开看，再决定是拆分路径、继续实验，还是回退。

## 快速上手

### 在自己的算子项目中使用

把 [skills/cannjudge-opt](skills/cannjudge-opt/) 整个目录复制到目标项目的 `.agents/skills/` 下。按 [Codex 的技能目录约定](https://developers.openai.com/codex/skills/)，复制后应能看到 `.agents/skills/cannjudge-opt/SKILL.md`。保留同目录的 `agents/`、`references/`、`scripts/` 和 `LICENSE`。

在目标项目里，可以直接交给 Agent 这样一项任务。

```text
使用 $cannjudge-opt 接手当前归一化算子，目标是降低真实请求的 p95 延迟。
先对照 reference 和现有源码，找出正确基线，补测短行、长行和非对齐尾块。
从性能数据里选一个最值得验证的瓶颈，每轮只改一个主要变量。
可以本地改代码和运行测试，暂不提交。给出目标与对照的结果、保留哪版和下一步理由。
```

只有源码也能开始。先做契约检查、CPU 验证和实验设计，拿到设备后再测基线。已有构建、SSH 或 Judge 工具的项目可以按[适配约定](adapters/README.md)接入。仓库脚本不会自动登录、读取凭证或提交代码。

### 不接设备，先跑一个例子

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

## 怎样持续优化一个算子

| 阶段 | 本轮要回答的问题 | 留下的记录 |
| --- | --- | --- |
| [接手基线](skills/cannjudge-opt/references/workflow.md) | 哪份源码可复现？公开点之外还有哪些合法输入？ | [基线记录](skills/cannjudge-opt/references/baseline.md)、源码 SHA256、已知反例 |
| [定位瓶颈](skills/cannjudge-opt/references/measurement.md) | 慢在读写、计算、重排、同步还是负载不均？ | 关键路径、目标输入、未改对照、同源波动 |
| [选择策略](skills/cannjudge-opt/references/strategies.md) | 改算法或数据通路、改流水结构，还是调分块参数？ | 一个主要变量、预期信号和否定条件 |
| [验证收益](skills/cannjudge-opt/references/scoring.md) | 正确性是否保持？目标提速能否抵消其他路径的回退？ | 同机配对结果、逐项变化和整体指标 |
| [决定下一轮](skills/cannjudge-opt/references/handoff.md) | 哪版继续维护？什么新证据值得重试旧方案？ | 维护版、最好单次、实验分支和下一项假设 |

[策略表](skills/cannjudge-opt/references/strategies.md)覆盖逐元素、搬运与窗口、规约、量化、稀疏索引、排序压缩、矩阵计算、FFT、邻域搜索和特殊函数。遇到融合算子，按数据流拆成阶段，分别寻找可迁移的机制。

建议先读[按行去均值的两轮推演](skills/cannjudge-opt/references/walkthrough.md)，再看[历史实验复盘](skills/cannjudge-opt/references/lessons.md)中的 FFT 共享参数竞态、归一化 NaN 反例和设备与 Judge 结果分歧。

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
