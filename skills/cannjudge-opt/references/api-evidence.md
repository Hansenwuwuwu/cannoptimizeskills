# API 怎么选，怎么核对

先在[参考库检索表](sources.md)找到适用的文档、知识卡和实际调用。以下按典型 Ascend C 场景介绍候选，是否可用取决于**具体产品、SDK、调用模式和重载**。不能直接从 API 名或另一个产品的样例推断性能。

选 API 时按顺序回答三个问题。接口能否表达这段计算？当前环境是否支持？它能缩短哪条依赖？前两项有证据也只能证明可行性。若转换、同步或额外缓冲抵消了收益，回到[路线选择](strategies.md)。下面的最小验证是实施建议，仅审查时列出未核对的项目即可。

| 需要的操作 | 候选和作用 | 改代码前查清 | 最小验证 |
| --- | --- | --- | --- |
| 连续、二维、非对齐搬运 | DataCopy、DataCopyPad 在不同存储位置间搬运 | 方向、Params 类型、步长单位、字段上限、尾行和补齐值 | 两行不同标记，GM 与 UB 留不同空隙，核对所有间隔和 guard |
| 间接读和压紧 | Gather 按偏移收集，GatherMask 按掩码筛取 | 基址与偏移单位、张量位置、mask 格式、有效输出长度、别名约束 | 逆序、重复、首末索引、部分有效 lane |
| 向量算术和转换 | Adds、Muls、Cast、Compare、Select | 实际输入输出类型、舍入模式、饱和与特殊值、mask 和 repeat 参数 | 负值、上下界、半整数和尾块，核对中间精度 |
| 行或分段归约 | ReduceSum、ReduceMax 或多级归约 | 基础或高阶接口、临时区、累加类型、返回布局、归约次序 | 单元素、跨向量宽、抵消和精度敏感数据 |
| 缓冲和局部流水 | TPipe、TQue、TBuf，事件和 PipeBarrier | 谁分配和释放、队列深度、依赖方向、隐式同步、何时可复用 | 单 tile、两轮、尾轮、慢消费者，观察等待与覆盖 |
| 矩阵数据通路 | Matmul 及其 tiling、LoadData、Mmad、Fixpipe | ND/NZ 等布局、指令支持、转置、精度、核角色、L1/L0/UB 占用和写回 | 小矩阵对照、矩形、K 尾块、打包解包与多轮累加 |
| 多核协作 | SyncAll、CrossCoreSetFlag / CrossCoreWaitFlag | 参与核、调度模式、标志位范围与保留位、生产者发布及回收 | 单轮与多轮、非均匀任务、最后一个生产者和所有退出分支 |

## 示例一　如何避免二维搬运错一行

[DataCopyPad 9.0 接口说明](https://www.hiascend.com/doc_center/source/zh/canncommercial/900/API/ascendcopapi/atlasascendc_api_07_0265.html) 和本地知识卡中，所讨论的 GM ↔ VECIN/VECOUT 非对齐搬运接口，blockLen 按字节计。相邻块的间隔从前一块末尾量到下一块开头，GM 侧按字节，VECIN/VECOUT 侧按 32 字节块。换方向时 src 和 dst 的单位随位置改变。不能照搬到其他 DataCopy 重载、寄存器 API 或不同架构的紧凑模式。

算一个**整行对齐、无额外填充**的例子。每行有效 64 B，两行，GM 行首相距 160 B，UB 行首相距 96 B。

| 方向 | blockCount | blockLen | srcStride | dstStride |
| --- | ---: | ---: | ---: | ---: |
| GM → UB | 2 | 64 | 96 | 1 |
| UB → GM | 2 | 64 | 1 | 96 |

验证时先初始化所有间隙，单独观察第二行起点，再查回写。不能只做对称环回，两个方向同时写错可能互相抵消。非对齐时另算每行填充、dummy 区和最后一块实际占用，不能把有效长度当片上跨度。检查硬件允许值与字段类型两者，整数类型装得下并不保证硬件支持。

## 示例二　索引单位和精度

[Gather 的 9.0 示例](https://www.hiascend.com/doc_center/source/en/CANNCommunityEdition/900/API/ascendcopapi/atlasascendc_api_07_0092.html) 对应本地向量 Gather。以字节偏移版本为例，取 FP32 元素下标 [2, 0, 2] 时偏移是 [8, 0, 8]，另核对 srcBaseAddr。先在足够宽的类型计算上界，再转换为目标偏移类型。元素下标、字节地址、mask 的 lane 数和 repeat 步幅分别标单位。不要用近似浮点键代替需要精确区分的整型排序键。

## 资源和同步预算

- 对每个存储层分别列出缓冲、对齐后的行跨度、深度、活跃区间和 API 额外空间。峰值为同一时刻所有仍在使用的区域并集大小，另加保留空间。允许复用前证明最晚读早于下一次覆盖。
- Matmul 从 Host tiling 追到实际设备入口，核对 [MultiCoreMatmulGetTmpBufSize 的适用条件](https://www.hiascend.com/document/detail/en/CANNCommunityEdition/900/API/ascendcopapi/atlasascendc_api_07_0708.html)。检查完整路径的布局转换和同步。单段矩阵乘快不能代表算子快。
- 对同步画出“生产 → 可读 → 消费完毕 → 可覆盖”。所有参与者的轮次、flag、退出条件必须匹配，含无有效输出的参与核。混合核不要假定相同的块号含义。查当前平台模式、分组、比例和保留位。删除屏障先证明依赖，再做多轮压力测试。

## 一条可交接的 API 记录

```text
用途 / 精确函数签名和调用位置 / SoC、SDK、编译器及架构选项
来源链接、版本或本地声明位置 / 输入输出 dtype 与存储位置
单位、对齐、最大范围 / 别名、尾部、暂存与同步约束
最小用例及预期 / 编译结果 / 设备行为 / 完整算子结论 / 未决项
```

只有源码时写“已核对声明”。实际编译成功另记，单 API 设备探针通过另记。失败后保留原日志和改动，不把查到文档、编译通过和性能提升合成一个结论。
