# Walk-forward 样本外检验

## 为什么需要它

`backtest` 回答"某个策略在样本期内赚了多少"，`study` 回答"**如果只依据过去一段行情挑策略，在随后没见过的行情里还能不能赚钱**"。

v2 已披露前后半样本收益差约 3.6 倍，但那仍是事后切分。Walk-forward 把这件事变成实验流水线：

1. 训练窗：跑全部候选策略，按目标指标选出 top N；
2. 测试窗：**只用选出的策略**跑一遍，记录样本外表现；
3. 滚动到下一个 fold，重复；最后汇总所有样本外观测并自动写结论文案。

测试窗的数据**不参与**策略选择，因此可以对"从 162 个策略里挑最优"这一偏差做直接检验。

## 用法

```bash
PYTHONPATH=src python3 -m bigoption study \
  --output reports_v2_study \
  --train-months 12 --test-months 12 --mode anchored \
  --objective return_mdd_ratio --top 5 --min-cycles 6
```

常用参数：

| 参数 | 默认 | 含义 |
| --- | --- | --- |
| `--mode` | `anchored` | `anchored`=训练窗从样本起点扩展；`rolling`=训练窗固定长度滚动 |
| `--train-months` / `--test-months` | 12 / 12 | 训练/测试窗长度（月） |
| `--step-months` | = `test-months` | 相邻 fold 的间隔 |
| `--start-ym` / `--end-ym` | 配置的起止 | 实验样本区间（`YYYYMM`） |
| `--objective` | `return_mdd_ratio` | 训练窗选择指标，可用 `total` / `sharpe` / `win_rate` 等 |
| `--top` | 5 | 每期入选策略数 |
| `--min-cycles` | 6 | 训练窗最少有效期数，避免短样本偶然最优 |
| `--min-total` | 无 | 可选：训练窗收益下限（如 0 表示只选盈利策略） |
| `--max-stale` / `--max-low-liquidity` | 无 | 可选：数据质量/流动性硬约束 |
| `--fee` / `--slippage` | 配置的成本 | 可覆盖成本口径做压力测试 |

## 输出

| 文件 | 内容 |
| --- | --- |
| `folds.csv` | 每个 fold 的训练/测试窗口与入选策略 |
| `oos_summary.csv` | 入选策略的样本内指标与样本外指标逐行对照 |
| `oos_equity.csv` | 每个入选策略在测试窗的逐日权益（首尾相接） |
| `study.json` | 结构化结果，便于二次分析或自动生成报告 |
| `study.md` | 完整报告，含**自动生成的结论文案**，可贴入 README |

## 怎么读结论

- **样本外为正比例**：入选策略在测试窗盈利的次数占比。接近 50% 说明选策略的能力接近随机。
- **样本外/样本内收益比**：衡量"样本内最优"的收益衰减程度；远小于 1 说明样本内指标被高估。
- **跨窗口入选重合度**：同一策略是否反复入选。重合度低说明排名不稳定。
- 这些指标仍基于**同一段历史数据**：它约束了选择偏差，但不涵盖流动性冲击、尾部风险与执行误差，不能外推为未来收益。

## 与声明式策略 DSL 的关系

Walk-forward 会批量跑全部候选策略，前提是"新增策略"足够便宜。因此策略形态已从引擎的 `if kind == ...` 分支改为 `config/strategies.json` 中的声明式 `legs`：

```json
{
  "name": "IO_铁鹰_月", "symbol": "IO", "kind": "iron_condor",
  "hold_months": 1,
  "legs": [
    {"cp": "P", "offset": -1, "side": -1},
    {"cp": "P", "offset": -2, "side": 1},
    {"cp": "C", "offset": 1, "side": -1},
    {"cp": "C", "offset": 2, "side": 1}
  ]
}
```

`offset` 是相对 ATM 的行权价档数；`ref: "spot"` + `moneyness/tier` 则保留"按标的价格选实虚档"的旧口径；`month: "far"` 表示次月腿。旧配置（只有 `kind`）由 `dsl.py` 的模板渲染，仍然可用，也可运行 `scripts/migrate_config.py` 升级为显式 `legs`。

## P1 新增约束与模型

Walk-forward 现在还可以直接使用新指标与约束：

```bash
PYTHONPATH=src python3 -m bigoption study \
  --max-skip-rate 0.1 --max-stale 4 --max-low-liquidity 20 \
  --cost-model liquidity --qty-scale 5 --margin-model max_loss \
  --objective cvar_95
```

- `--max-skip-rate`：跳过期占比上限，避免"跳过极端月份"造成的虚高收益；
- `--cost-model` / `--qty-scale`：在样本内外统一使用流动性成本口径；
- `--objective cvar_95`：用尾部损失（负值越大越好）而非收益/回撤挑策略；
- `--margin-model`：改变资金占用口径，可配合 `return_on_margin` 使用。

带缺数据约束的输出示例见 `reports_v2_p1/study.md`。

## 统计检验（自动生成）

`study.md` 现在包含自动生成的统计检验段：

- **二项检验**：样本外盈利次数 vs 随机 50%，给出精确 p 值和「显著 / 不显著 / 样本不足」标签；
- **bootstrap 置信区间**：样本外收益均值/中位数、样本外/样本内收益比的中位数，95% CI；
- **BH-FDR 多重比较校正**：`--fdr-alpha 0.05` 时先对训练窗每个策略做符号检验，校正后只保留有统计证据的候选；
- **逐策略表**：每策略样本外期数、均值、符号检验 p、FDR 是否显著、均值 CI。

注意：每个策略在每个 fold 只有 1 次样本外观测，逐策略符号检验的 p 值天然接近 1、CI 退化为单点；因此逐策略结果只能作为描述性信息，整体结论以二项检验和 bootstrap CI 为准。

用统一配置一次跑完回测和检验：

```bash
PYTHONPATH=src python3 -m bigoption experiment --file experiments/default.json
```

配置结构见 [`experiments.md`](experiments.md)。


## 图表与自动解读

`study.md` 内嵌 `oos_equity.svg`（样本外权益曲线，纯标准库生成），`overview.md` 内嵌 `overview_equity.svg` 并附一段自动解读：净收益前 10 的卖 Put / 买方构成、成本拖累占零成本收益的比例、低流动性月份的出现次数。这些是描述性统计，显著性判断以「统计检验」段为准。

## Position 抽象与 price_on 索引

引擎的"持仓"从散落的状态变量提升为一等公民：

- `src/bigoption/positions.py` 定义 `Position`（封装成交价、剩余张数、已实现盈亏）和 `PositionBook`（管理一个周期内的全部头寸，支持全平、部分平仓与加仓）
- `src/bigoption/data.py` 的 `price_on()` 改用二分索引（`bisect_right`）替代逐日线性扫描，语义完全一致，性能从 O(n) 降为 O(log n)
- `src/bigoption/engine.py` 内部状态从散落的 `(Leg, 成交价)` 元组改为 `PositionBook` 对象：开仓、逐日盯市（`book.mark`）与结算平仓（`book.close_all`）均由账簿管理，保留所有原有逻辑（提前退出、对冲、carry 等）；部分平仓与加仓能力由 `PositionBook` 提供供策略扩展使用

验证结果：76 项测试全部通过；引擎接入 `PositionBook` 后，162 策略的 summary.csv 与 equity.csv 与改动前基线逐字节一致（`diff -r`），零回归。
