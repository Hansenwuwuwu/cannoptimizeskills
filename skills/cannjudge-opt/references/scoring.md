# 如何选值得优化的输入族

## 先确认指标

普通工程先确定应用目标与负载分布。相同批量下，平均延迟收益可按 `Σ wᵢ(tAᵢ - tBᵢ)` 估计，权重归一化。吞吐要固定并发与总工作，尾延迟要看完整样本分布，不能对各族的 p95 简单加权。精度、峰值内存和尾部回退可作为额外约束。

比赛先保存对应赛制和**同一个**有来源、带时间的 TBest 快照，记录所有计分点、单位、失败规则、缺失规则、排名取值方式和舍入位置。确认是等权对数计分后才使用下面的工具。其他赛制需要独立适配。

工程模式运行 `python scripts/opt.py workload workload.json`。输入包含 `problem, environment, protocol, metric=mean_latency, parent_sha256, candidate_sha256` 和 `families`。每个族给出 `weight, parent_us, candidate_us`。权重按总和归一化，`saved_us` 正值表示节省，`change_pct` 正值表示该族变慢，`regressions` 列出所有回退族，是否超过噪声与容忍度需单独验证。

## 固定参照复算

```text
S(t,b) = 100 / (1 + ln(max(t,b)/b) / ln(base))
Δ整题 = Σ [ S(Bᵢ,bᵢ) − S(Aᵢ,bᵢ) ] / N
```

b 为冻结的逐点 TBest，base 必须大于 1。快于旧 b 的点在这个分析中封顶 100。官方刷新 b 后可能重算历史分，不能把本地差值当作新榜单。base 为 1.5 时，慢 1.5 倍得 50，慢 2.25 倍约得 33.33。中间不舍入。

- `score.json` 含 `problem, snapshot, formula=log_mean, base, count, best_us, target, failure, missing_time`。count 与 best_us 的完整键集合共同定义分母。target 是**预先选定**的受影响点，其余为对照。若有多个变化族就明确列出，不能事后剔除回退点。
- 每份运行是单次完整结果，含 `id, problem, sha256, points`。按点 ID 对齐，状态为 `pass` 或 `fail`。不拼各次最快值，不用缺少隐藏点的结果声称全题收益。
- `failure=zero_point` 表示失败点计零仍进分母。`zero_total` 表示一处失败整题零，工具此时不再分摊目标/对照总分。失败点的残留计时不参与打分。
- `missing_time=unknown` 遇到通过但缺时的点停止复算。只有规则明确时才能指定 `zero_point`。无耗时绝不能解释成 0 µs。缺点、缺基准、未完成或非正时间都不能作为有效计时。
- 时间全用 µs。结果中的 `delta` 为 B−A，正值表示得分提高。`target_delta` 和 `control_delta` 是对**整题**的贡献，分母相同。工具不判断统计显著性。

## 方案排序

从技能目录运行 `python scripts/opt.py plan score.json parent.json ideas.json`。每个方案写明受影响点的预测耗时，包含可能变慢的点，未列出的点按父版不变。`confidence` 为主观可行性，范围 (0,1]，`cost` 为同单位正成本。排序参考 `预计净分差 × confidence / cost`。负净收益方案仅作风险提示。先排除违反正确性或资源限制的方案，再判断排序对乐观与保守估计是否敏感。

合成例中 tiny 从 1 变 1.5 µs 的代价为 −16.67 整题分。wide 从 15 变 12 µs 带来 +6.33 分，合起来约 −10.34。若能让 tiny 不变，仅使 tail 从 3 变 3.02 µs，则预计 +6.19。第二种只是待测假设。先验证窄行与宽行是否确实存在稳定的成本交叉，再决定分路。

实测后使用 `python scripts/opt.py compare score.json parent.json candidate.json`。另记实际榜面结果、同源波动和控制族。目标变快但整题回退时，保留有效机制线索，不能宣称整题已提升。
