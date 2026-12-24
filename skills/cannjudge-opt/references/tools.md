# 根据手上的证据选工具

从含 `SKILL.md` 的目录运行。使用 Python 3.10+。工具不连接设备或评测服务。`opt.py start` 会新建文件，其他命令读取已有材料。仅要方案时不要为填表启动实验。没有原始证据就保留未知项。

| 手里有什么 | 用哪个命令 | 怎么读结果 |
| --- | --- | --- |
| 已选定的源码目录 | `python scripts/opt.py start OP SOURCE_DIR RECORD.md` | 在源码树外生成[基线模板](baseline.md)，见[指纹口径](handoff.md) |
| Kernel 偶发错误或跨核共享规划参数 | `python scripts/kernel_argument_audit.py kernel.asc --type Plan` | 核对命中行的写入对象和跨核可见性 |
| 同输入的参考输出和实际输出 | `python scripts/compare_outputs.py expected.npz actual.npz` | 对照输出名、形状、类型和首个差异，详见下文 |
| 一对 [A/B 计时记录](measurement.md) | `python scripts/opt.py profile A.json B.json` | `dur.median_delta` 是 B−A 的中位数。负值表示更快，另看缺失、波动和对照 |
| 逻辑字节数与假设带宽 | `python scripts/opt.py traffic BYTES GB_PER_S` | 十进制 GB/s 下的条件耗时，不能替代关键路径实测 |
| 同一工程负载的族内平均值和权重 | `python scripts/opt.py workload workload.json` | `saved_us` 为正表示整体平均延迟下降。不能估计尾延迟 |
| 一份完整基线和若干可行方案 | `python scripts/opt.py plan score.json parent.json ideas.json` | 同一[计分口径](scoring.md)下的主观排序。只有预测，不写入实测 |
| 两份完整回执和冻结参照 | `python scripts/opt.py compare score.json parent.json candidate.json` | `delta` 为正表示得分提高。另看 `all_pass` 和目标、对照贡献 |
| 对应编译产物 | `python scripts/cce_analyze.py A.cce B.cce` 或 `python scripts/codegen_diff.py A.bin B.bin` | 看匹配的指令模式或字节是否变化，再核对实际模板与运行参数 |
| 按时间排序的候选摘要 | `python scripts/opt.py review history.json` | [交接](handoff.md)时分清连续否定与在途项，按项目约定决定是否转向 |

`opt.py` 正常输出 JSON 时返回 0，输入无效时返回 2。比较工具和入口审查返回 0 表示在所检查的范围内没有发现差异或可疑写入，1 表示有差异或命中，2 表示输入或检查条件不满足。先查看输出范围。遇到缺失、未覆盖或异常退出，不能记为正确。

## 怀疑规划参数被意外修改

[入口审查脚本](../scripts/kernel_argument_audit.py)识别常见的 `__global__ void` 和 `__global__ __vector__ void` 定义。`--type` 填不带命名空间的按值参数类型名，默认 `Plan`。先看 `entries` 列出的入口和参数与当前实现是否一致，再检查 `findings` 的行号。没有任何匹配参数时返回 2。

这是文本筛查。直接赋值、成员与简单下标的写入、复合赋值和自增减值得复查。宏、同名遮蔽、复杂签名和运算符可能造成漏报或误报。指针、引用、别名和被调函数需要沿调用链另查。命中后判断是否共享、是否应该复制到核内私有变量，再依据[契约](contracts-routing.md)验证。不能仅凭文本判定存在竞态。

## 核对多输出数值

[输出比较脚本](../scripts/compare_outputs.py)是唯一依赖 NumPy 的检查工具。仅使用可信的本地文件。由项目 runner 对同一输入、相同属性和相同输出顺序分别导出两个具名归档，例如 `np.savez(path, y=y, count=count)`。核对两边均包含契约要求的全部输出，避免共同漏项。对多种容差的输出分组比较，记录原始输入和两版源码指纹。

- 默认严格比较输出名、shape 和 dtype。整数与布尔值始终精确比较。浮点默认零容差，正负零视为相等。按契约指定 `--atol` 和 `--rtol` 时使用 `abs(actual − reference) ≤ atol + rtol × abs(reference)`。复数的实部、虚部分别判断。
- 默认拒绝任何 NaN 和无穷。契约允许时分别使用 `--equal-nan` 和 `--equal-inf`，位置必须相同，无穷符号也要一致。对象数组、非数值、超过双精度的浮点分量不支持。
- 先查 `missing`、`extra`，再按输出查看 `reason` 或 `mismatches` 与 `first_index`。零长度输出只能检查结构。归档较大时按输入或输出拆分，保留完整覆盖记录。
- 需要相对范数、排序容忍、往返变换、按位相等或其他专用规则时，使用项目比较器。通用逐元素检查不能替代这些规则，也不能证明没有越界读取或同步错误。

## 安装后如何准备 JSON

字段定义分布在[测量](measurement.md)、[计分](scoring.md)与[交接](handoff.md)。各文件使用 UTF-8，SHA 为 64 位小写十六进制。示意结构如下，省略号代表要替换的字符串。`rows` 和 `events` 保留原顺序。

```json
{"problem":"...","case":"...","environment":"...","protocol":"...","unit":"us","sha256":"...","rows":[{"pair":1,"dur":null}]}
```

为 A、B 分别准备一份。`pair` 使用同一种类型且各自唯一。把 `dur` 换成该次的正数耗时，缺测保留 null。没有有效配对时不可推断增益。

```json
{"problem":"...","parent_sha256":"...","ideas":[{"name":"...","time_us":{"point-id":1.0},"confidence":0.5,"cost":1}]}
```

`time_us` 只写预计受影响的点，必须包含预期退化。数字均为占位。参照和完整运行的嵌套结构分别为 `best_us: {点名: 耗时}` 和 `points: {点名: {status: "pass", time_us: 耗时}}`。仅有部分回执时标明可见范围，缺少的测试点保持未知。
