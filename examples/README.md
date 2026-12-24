# 合成实验的输入约定

示例有两条独立演示。`source/reference.py` 是生成基线记录用的小型 CPU 源文件。其余 JSON 是手写的假想实验，示例 SHA 仅为占位，不是该参考函数的构建或测时结果。使用自己的真实数据时替换全部标识与指纹。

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

.cce 工具只按行匹配部分指令前缀、屏障、可识别的 DMA 参数，可输入单个文件或含 .cce 的目录。输出只描述匹配到的模式，无法计算动态执行次数。目录模式按文件名区分。

二进制工具默认按原始字节比较。两个 .o 输入会尝试用可信 llvm-objcopy 依次提取 .aicore_binary 和 .text，仅支持这个单镜像布局。多镜像需先按目标架构和 kernel 提取后分别比较。设备代码段相同也要核对 Host 计划、实际参数和运行环境。
