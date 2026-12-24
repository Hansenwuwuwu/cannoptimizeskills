# 示例与离线工具

[仓库首页](../README.md) · [按行去均值的两轮推演](../skills/cannjudge-opt/references/walkthrough.md) · [DataCopyPad 两行验证](../skills/cannjudge-opt/references/api-evidence.md)

## 从已有证据开始

[独立安装后的工具表](../skills/cannjudge-opt/references/tools.md)按输入材料列出命令、返回值和限制。这里的路径以仓库根目录为准。下面两个命令使用项目自己的本地文件，只读检查，不启动算子。替换参数后再使用。

```sh
python skills/cannjudge-opt/scripts/kernel_argument_audit.py kernel.asc --type Plan
python skills/cannjudge-opt/scripts/compare_outputs.py expected.npz actual.npz
```

第一个命令可筛查全局入口按值传入的规划参数有没有直接写入，返回 2 时先确认入口与类型。第二个命令需要 NumPy。两份归档使用相同输入和具名输出，默认严格比较，只有契约允许时才添加容差或特殊值选项。两个工具都不能代替项目验收。

## 宽行快了 20%，短行慢了 50%，该合入吗？

在**本仓库根目录**运行下面两条命令。只需 Python 3.10+ 标准库，无需 CANN、NPU 或比赛账号。系统使用 `python3` 时替换命令中的 `python`。

```sh
python skills/cannjudge-opt/scripts/opt.py compare examples/score.json examples/parent.json examples/candidate.json
python skills/cannjudge-opt/scripts/opt.py workload examples/workload.json
```

下表使用合成数据。竞赛示例对三个点等权计分，两版共用同一份 TBest。工程示例按请求比例计算平均延迟。

| 输入类型 | 基线 | 候选 | 耗时变化 | 对整题得分的贡献 | 工程请求占比 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 宽行 | 15 µs | 12 µs | −20% | +6.33 | 90% |
| 短行 | 1 µs | 1.5 µs | +50% | −16.67 | 10% |
| 尾块 | 3 µs | 3 µs | 持平 | 0 | 未纳入 |

- **按竞赛得分选版本**，从 66.67 降至 56.33，保留基线。用下方的 `plan` 估算只改宽行、允许尾块略慢的方案，预计可增 6.19 分，仍需实测。
- **按工程负载选版本**，平均延迟从 13.60 降至 10.95 µs。若短请求另有延迟要求，或目标是 p95，还需检查对应的原始样本。

**下一轮先查短行实际走了哪条路径。** 如果短行也切到了新模板，就测不同宽度和对齐条件，寻找两条路径性能交叉的区间。如果短行仍走旧模板，就先查公共代码、编译产物和同源波动。详见[路径选择与边界验证](../skills/cannjudge-opt/references/contracts-routing.md)。

## 创建基线记录并比较方案

从仓库根目录执行。`start` 会创建一份新记录，已有同名文件时退出，避免覆盖实验历史。`plan` 按预计整体收益、可行性和成本排序。`review` 统计连续否定的次数和待核对的实验数。

```sh
python skills/cannjudge-opt/scripts/opt.py start demo examples/source baseline.local.md
python skills/cannjudge-opt/scripts/opt.py plan examples/score.json examples/parent.json examples/ideas.json
python skills/cannjudge-opt/scripts/opt.py profile examples/prof-a.json examples/prof-b.json
python skills/cannjudge-opt/scripts/opt.py review examples/history.json
python skills/cannjudge-opt/scripts/opt.py traffic 16000000 1000
```

读 `plan` 的排序时，再考虑一次保守情景。如果 `pack-rows` 对短行也有额外初始化开销，原本省下的分数是否足以抵消？用同一父版和另一份假设表评估，优先查明能改变排序的成本。详见[策略指南](../skills/cannjudge-opt/references/strategies.md)。

`profile` 按配对键保留有效样本。示例中宽行总耗时有四对，向量耗时只有一对，尚不足以把收益归因于向量计算。`traffic` 只给出指定带宽假设下的耗时估算。

## 合成实验的输入约定

`start` 用 [source/reference.py](source/reference.py) 演示如何生成基线记录。其他命令读取独立构造的合成 JSON，其中的耗时和 SHA 仅用于演示。接入真实数据时请替换全部标识、指纹和测量值。

| 文件 | 使用方法 |
| --- | --- |
| [score.json](score.json) | 记录一份完整的计分配置。示例有三个点，只有 wide 为预设目标。替换 snapshot 为可追溯的规则及快照标识 |
| [parent.json](parent.json) 与 [candidate.json](candidate.json) | 各是一份完整运行。compare 读取同一冻结参照，不能把两个不完整回执拼成一个 |
| [ideas.json](ideas.json) | 对每种策略只填写预计会变化的点，包含预期回退。parent_sha256 绑定父版。confidence 与 cost 是人为假设 |
| [prof-a.json](prof-a.json) 与 [prof-b.json](prof-b.json) | 设备用时的合成对照。pair 是同一实验内的配对键。各列缺失位置不同，null 保留原位 |
| [history.json](history.json) | 按时间排序，每项代表一个候选。末尾 pending 不计入已完成的连续否定 |
| [workload.json](workload.json) | 非竞赛的平均延迟。按各族调用次数或比例填 weight，必须非负且总和大于零。输入 A、B 在同一环境与协议下的族内平均值 |
| [gate.json](gate.json) | 只演示历史时间点的离线检查，时间、授权和身份均为虚构，不能复用为真实授权 |

## 产物比较

从仓库根执行以下命令，参数换成自己的文件。两种工具的退出码 0 表示所比较的内容相同，1 表示发现差异，2 表示参数、输入或提取失败。

```sh
python skills/cannjudge-opt/scripts/cce_analyze.py A.cce B.cce
python skills/cannjudge-opt/scripts/codegen_diff.py A.bin B.bin
python skills/cannjudge-opt/scripts/codegen_diff.py A.o B.o --objcopy /path/to/llvm-objcopy
```

[.cce 分析工具](../skills/cannjudge-opt/scripts/cce_analyze.py)只按行匹配部分指令前缀、屏障、可识别的 DMA 参数，可输入单个文件或含 .cce 的目录。输出只描述匹配到的模式，无法计算动态执行次数。目录模式按文件名区分。

[二进制比较工具](../skills/cannjudge-opt/scripts/codegen_diff.py)默认按原始字节比较。两个 .o 输入会尝试用可信 llvm-objcopy 依次提取 .aicore_binary 和 .text，仅支持这个单镜像布局。多镜像需先按目标架构和 kernel 提取后分别比较。设备代码段相同也要核对 Host 计划、实际参数和运行环境。

## 旧版迁移与测试

旧版的 `prof_ab`、`pair_diff` 和 `headroom` 功能分别对应 `profile`、`compare` 和 `traffic`。输入格式与退出码有变化。旧版远端和队列脚本由项目自行接入，[gate.py](../adapters/gate.py) 只提供离线预检。

欢迎提交带有适用条件、对照数据、失败边界和复现步骤的改进。使用合成或脱敏数据，注明外部材料的版本、来源和许可。请勿提交凭证、私有评测数据或未经许可的代码。

```sh
python -B -m unittest discover -s tests -v
```

单元测试只使用合成输入。缺少 NumPy 时跳过可选的数值对照测试，其余工具使用 Python 标准库。

[离线测试](../tests/) · [行为复核场景](../tests/SCENARIOS.md)
