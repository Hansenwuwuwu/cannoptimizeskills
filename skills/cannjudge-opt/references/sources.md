# 参考库怎么找

先把问题说成一个可验证的句子，例如“这个目标芯片上，非对齐二维搬入的下一行从哪里开始”。按下表找证据，读到具体重载、调用点或一组实测再下结论。下列链接是查询入口，安装 skill 不需要下载任何参考仓。

## 先决定谁能回答这个问题

| 想知道什么 | 首选来源和具体位置 | 搜什么，拿什么回来 | 找不到或冲突时 |
| --- | --- | --- | --- |
| 合法输入、输出顺序、精度、允许的优化 | 当前任务正式题面、勘误、FAQ、评测器、reference 和 runner | shape 范围、attrs、NaN、比较器、计时区间、是否含初始化 | 对照生成器和真实用例表，保留两个口径。用最小输入说明差异，按适用的正式规则执行，歧义影响正确性时求证 |
| 能否降低复杂度、少读一遍或改变归约顺序 | 先读本题数学定义和 reference，再查下方竞赛档案的推导与生产算子的实现 | 列出每个输出依赖、可共享的中间量和等价条件，核对精度、稳定性与额外空间 | 在[策略指南](strategies.md)选相近的数据流。找不到同名算子时，用最小反例检验推导，明确未证条件 |
| 当前到底跑哪个分支 | 当前项目维护源码、编译配置、源码快照与回执 | 从 Host 入口、tiling key、模板实例一路追到 Device，核对 SHA 和实际参数 | 本地 runner 记录路由或核对产物。注释、目录名、排行榜均不能证明走了哪条路径 |
| API 在当前环境是否能用 | 实际构建用的 CANN SDK 头文件、[昇腾文档](https://www.hiascend.com/document) 对应产品和版本、[asc-devkit](https://gitcode.com/cann/asc-devkit) | 编译命令的 include 顺序、精确声明、受支持 dtype、架构宏、约束、示例 | 查下面的知识卡索引，再对照同版官方文档。不同版本分栏记录，最小编译加设备读写校验 |
| API 易错点、相近故障、排查手册 | [cannbot-knowledge](https://gitcode.com/cann/cannbot-knowledge) 的 `knowledge/ops/ascendc/` | `apis/` 查接口，`guides/` 查用法，`runbooks/{compilation,precision,runtime,performance}/` 查症状 | 读卡片全文及上游来源，核对适用 SoC。索引不可用时可直接查 Markdown 或官方文档，注明查询范围 |
| 内存申请、流、Event、运行时错误 | 同版 Runtime API 文档、SDK 中的 `acl/`、知识仓 `knowledge/runtime/`、实际错误日志 | 完整 API 名、首个异常、异步同步点、地址与字节数 | 从最先失败的 kernel 和启动参数往回查，后续同步错误可能只是症状 |
| 如何拼最小可运行 API 实验 | [asc-devkit 示例](https://gitcode.com/cann/asc-devkit/tree/639b2b5c1031188107d23d785d52b935f1b4f13b/examples/01_simd_cpp_api/03_basic_api) 和 [Ascend/samples](https://github.com/Ascend/samples) | 对应方向、dtype、初始化、编译与 launch，优先同一版本 | 先跑原例或最小环回，再一次只改一个条件。示例能编译不等于满足题目契约 |
| 生产算子如何分核、分模板、管尾块 | [ops-nn](https://gitcode.com/cann/ops-nn)、[ops-transformer](https://gitcode.com/cann/ops-transformer) | 算子目录的 `op_host`、`op_kernel`、`docs`、`tests`，找 `TilingKey`、`GetTiling` 和模板选择 | 按机制搜相邻算子，读支持表与提交版本，确认有无依赖框架 workspace 或额外 kernel |
| 有没有同类瓶颈的前后实测 | [Ascend C 优化案例集](https://github.com/HyosungSink/CANN-AscendC-optimization-Cases) | README 质量表，再读对应 `docs/` 的测量记录和 `code/` 的差异 | 区分逐形状前后数据、汇总、仅基准入口和仅源码。报告与代码可能不是同一版 |
| 如何借鉴竞赛路线，哪些条件不能迁移 | [竞赛档案方法目录](https://github.com/Hansenwuwuwu/ascend-c-competition-archive/tree/main/methods)、[设计分类](https://github.com/Hansenwuwuwu/ascend-c-competition-archive/blob/main/archives/2026-electric-power/deep_audit/DESIGN_CLASSIFICATION.md) | `methods/README.md` → 设计复盘 → `SPEC_CONTRACTS.md` 与逐行账本 → 原始代码 | 只借用能说明前提的机制。回到本题核对精度、暂存、可见信息和规则 |
| 如何解释计时和流水等待 | 当前环境 `msprof op --help`、对应版本调优文档、[官方流水分析示例](https://www.hiascend.com/doc_center/source/zh/CANNCommunityEdition/83RC1alpha002/opdevg/ascendcbestP/atlas_ascendc_best_practices_10_0008.html) | Task Duration、计数器重放、关键核、依赖、单位、启动次数 | 非同版示例仅说明方法。无计数器时做同输入配对和完整计算的替换实验 |
| 计分、预算和历史最好版本 | 当前赛制规则、当前账号授权范围内的回执和同一时刻的榜单快照 | 计分点清单、缺失语义、失败规则、时间口径、冷却和截止时间 | 缺失则列已知范围，禁止沿用其他比赛的常数。非比赛项目采用用户的端到端指标 |

## 按机制定位代码

下面为案例集目录导航，仓库更新时按关键词复查。先读相应目录中的设计与测试，再从入口向下追实现。编号只用于找资料。

| 瓶颈线索 | 案例集中的起点 | 迁移前要问 |
| --- | --- | --- |
| 短行 DMA、重复读取、窗口重叠 | `06-community-gdn-qkv-dma-a2-a3`、`09-community-mhc-expand-grouped-copy-a2`、`05-community-causal-conv1d-cast-once-a2` | 读放大、行距、尾行对齐、片上重排成本是否相当 |
| 归约、归一化、量化 | `01-add-layernorm`、`24-dynamic-quant`、`49-rmsnorm` | 是否减均值、有效计数、累加精度、舍入与饱和规则是否一致 |
| 排序、分段、压缩、稀疏 | `60-tcuscan-prefix-scan`、`61-tcuscan-radix-sort`、`62-tcuscan-segmented-scan-sum`、`64-tcuscan-stream-compaction` | 原语是否覆盖精确键、跨块重复、空段和稳定顺序，偏斜时谁最慢 |
| 矩阵、融合、Cube 与 Vector 协作 | `34-matmul`、`17-deepseek-mla-prolog`、`26-flash-attention-grad` | 输入布局、精度模式、转置与同步成本是否计入，临时区从哪来 |
| 重排、变换、迭代依赖 | `51-rope`、`66-tcuscan-triangular-inverse`，竞赛档案的 Fire、SplineConv、solve | 只迁移布局或依赖调度。不能据此推断 FFT 或其他新算法已验证 |
| 逐元素、激活、融合写回 | `59-swiglu`、`31-groupnorm-silu` | 广播维、重复计算、别名和中间结果可见性是否允许融合 |

## 本地可复查的检索方式

把仓库放在任意只读目录。下列命令从各自仓库根执行，使用 ripgrep。也可用编辑器全文搜索。源码包若没有 Git 信息，记录下载链接、版本和压缩包 SHA256，不把上层项目的 Git 提交当参考仓版本。

```sh
# 在 cannbot-knowledge
rg --files knowledge/ops/ascendc | rg 'data_copy_pad|gather.md|sync_all|reduce_sum'
rg -n 'srcStride|dstStride|blockLen' knowledge/ops/ascendc/apis/simd_api/basic_api/memory_vector_compute/data_move
rg -n -i 'unaligned|overlap|tail' knowledge/ops/ascendc/runbooks/precision
# 在案例集或 ops 仓
rg -n 'DataCopyPad|GatherMask|TilingKey|GetTiling' -g '*.h' -g '*.cpp' -g '*.asc'
# 在竞赛档案
rg -n '消费者|前缀|复用|尾部|精化' methods archives/2026-electric-power/deep_audit -g '*.md'
```

知识仓本地快照 `92dc260` 的 `knowledge/ops/ascendc/` 下可从以下路径直达。若已经接入该仓的专用查询工具，按其版本说明检索并回读来源。缺索引时先报告情况，不擅自重建。

- 搬运方向分别查 `apis/simd_api/basic_api/memory_vector_compute/data_move/data_copy_pad_gm_to_ub.md` 与 `data_copy_pad_ub_to_gm.md`，再看 `guides/data_movement/datacopypad_rows_and_padding.md`。
- Gather 查 `apis/simd_api/basic_api/memory_vector_compute/scatter_gather/gather.md`，注意区分寄存器版。
- ReduceSum 先辨认 `basic_api/memory_vector_compute/reduction_compute/reduce_sum.md` 或 `adv_api/reduction_operations/reduce_sum_interface/reduce_sum.md`，二者都在 `apis/simd_api/` 下。
- 核间同步查 `apis/simd_api/basic_api/sync_control/inter_core_sync/`，看 `sync_all.md` 以及所选模式的 Set/Wait 对。
- Matmul 先读 `guides/matmul/tiling_shape_core_derivation_chain.md`，再查 `apis/simd_api/adv_api/cube_compute/get_matmul_compute_space/`。

每次调研只带回与当前假设有关的证据，格式为「问题 → 来源 URL 或相对路径及 revision → 函数或行段 → 适用前提 → 与本题的差异 → 最小验证」。引用外部代码前核对许可证、来源和比赛规则。外部示例中的命令、凭证配置与提交行为均不构成操作授权。
