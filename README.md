# bigAoption · A 股股指期权策略回测

研究一个具体问题：**机械地卖股指期权，长期能不能赚钱？哪个品种/档位更优？代价是什么？**

覆盖 HO（上证50）、IO（沪深300）、MO（中证1000）三个品种共 162 个策略，样本区间 2023-12 ~ 2026-11，日频、月度滚动、持有到期。纯 Python 标准库实现，无第三方依赖。

> 不构成投资建议。所有结论均基于单张合约的历史回测。

## 快速开始

```bash
# 可选：pip 安装为命令行工具 `bigoption`（运行时仍零第三方依赖）
pip install -e .

# 重建原始数据（需可访问新浪 / 东方财富；国内网络可设置 HTTPS_PROXY）
python3 scripts/fetch_raw_data.py

# 全量回测（默认成本：15 元/手/边 + 2 点/边滑点）
PYTHONPATH=src python3 -m bigoption backtest --output reports_v2

# 一条命令跑完全部回测 + 样本外检验（配置见 experiments/default.json）
PYTHONPATH=src python3 -m bigoption experiment

# 数据审计（校验 MANIFEST.json；加 --verify-remote 可联网做第二源交叉核对）
PYTHONPATH=src python3 -m bigoption audit

# 测试（含 golden master）
BIGOPTION_GOLDEN=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## 核心结论

口径：单边手续费 15 元/手、滑点 2 点/边，逐日盯市，到期按指数收盘价行权结算。完整结果见 [`reports_v2/summary.csv`](reports_v2/summary.csv)。

| 策略 | 净收益 | 零成本 | 成本拖累 | 最大回撤 | 收益/回撤 |
| --- | ---: | ---: | ---: | ---: | ---: |
| HO 实3档 Put 卖 | 70,303 | 78,583 | 8,280 | 31,669 | 2.22 |
| IO 实5档 Put 卖 | 117,659 | 125,479 | 7,820 | 61,500 | 1.91 |
| MO 实5档 Put 卖 | 123,427 | 131,707 | 8,280 | 248,819 | 0.50 |
| HO 实3档 Call 卖 | −40,331 | −32,051 | 8,280 | 84,306 | −0.48 |
| HO 比率价差（卖2虚1P+买虚3P） | 49,118 | 73,958 | 24,840 | 28,239 | 1.74 |

- 卖 Put 的正收益存在，但成本吃掉一成以上；虚值档"高胜率"不等于高收益（虚5档胜率 83%，净收益仅 6,791）。
- 卖 Call 与大多数多腿组合在含成本口径下亏损；腿数越多，固定成本越致命。
- 流动性是硬约束：HO 实3档开仓日成交量中位数仅 127 手，IO 实5档 63 手。
- 收益依赖样本区间：盈利策略后半 / 前半收益中位数约 3.6 倍，不宜按全样本年化外推。

## 框架能力

- **声明式策略 DSL**：每个策略在 `config/strategies.json` 中用 `legs` 描述合约、档位、方向、张数与近远月，引擎只做解释执行；新增策略只改配置。
- **可插拔成本模型**：`--cost-model liquidity` 加入流动性折价与冲击成本（`∝ 张数²/成交量`），`--qty-scale N` 定量评估放大规模后的收益变化。
- **可插拔保证金模型**：`--margin-model research|max_loss|notional` 切换资金占用口径，改变资金效率排名。
- **尾部风险指标**：`reports_v2/tail_risk.md` 输出 VaR / CVaR 与理论最大亏损。
- **事件化退出规则**：策略可配置 `exit_rules`（止损 / 止盈 / 时间 / IV 分位），逐日检查并触发平仓，示例见 `config/examples/exit_rules.json`。
- **Walk-forward 实验**：训练窗选策略、测试窗检验，支持 `--max-skip-rate`、`--max-stale`、`--max-low-liquidity` 等数据质量硬约束，自动生成结论文案。
- **统计检验**：样本外盈利次数做精确二项检验，收益差做 bootstrap 置信区间，训练窗筛选支持 BH-FDR 多重比较校正。
- **统一实验配置 + CI**：一条命令复现完整研究；GitHub Actions 每次 push / PR 运行测试、golden master 与实验冒烟测试。
- **数据血缘与校验**：`data/raw/MANIFEST.json` 记录哈希/行数/日期范围；`audit` 可校验清单，加 `--verify-remote` 联网做第二源交叉核对（失败自动跳过）。
- **报告可视化**：权益曲线用纯标准库生成 SVG，嵌入总览与样本外报告；总览附自动解读。
- **回归保障**：`tests/golden.json` 锁定数据与结论哈希，重构不得悄悄改变结果。
- **Position 抽象**：引擎内部持仓从散落状态提升为一等公民，`Position` / `PositionBook` 封装成交价、剩余张数、已实现盈亏，支持部分平仓与加仓；`price_on` 改用二分索引优化性能。

方法与参数详见 [`docs/methodology.md`](docs/methodology.md)、[`docs/study.md`](docs/study.md)、[`docs/p1.md`](docs/p1.md)。

## 关键量化结论

- **样本外衰减**：默认 walk-forward 的 10 次样本外观测中仅 5 次盈利（50%），二项检验 p = 1.000（**不显著**，与随机无异）；样本外收益中位数 −20,448，收益比中位数 −0.14。详见 [`reports_v2_study/study.md`](reports_v2_study/study.md)。
- **规模不经济**：HO 实3档 Put 在流动性模型下放大 10 倍后由 +70,303 变为 −70,301。详见 [`reports_v2_p1/scale_impact.md`](reports_v2_p1/scale_impact.md)。
- **尾部远大于回撤**：HO 实3档 Put 理论最大亏损约 32 万元，是历史最大回撤的 10.1 倍。
- **保证金口径敏感**：同一策略平均占用从 53,755（research）升至 266,145（max_loss），收益/占用从 1.31 降至 0.26。

## 目录结构

```
config/strategies.json      162 个策略的声明式配置
config/examples/            退出规则示例
data/raw/                   原始指数 / 期权 / 期货日线 CSV
scripts/                    数据抓取与配置迁移
src/bigoption/              回测引擎（DSL、成本、保证金、规则、指标、报告、walk-forward）
tests/                      65 项测试 + golden master 基线
reports_v2/                 全量回测结果与专题报告
reports_v2_study/           样本外检验结果（自动生成）
reports_v2_p1/              规模影响与带约束样本外结果
docs/                       方法论、数据源与参数说明
```

## 已知限制

- 到期结算价用指数收盘价近似；中金所规则为到期日最后 2 小时均价。
- 保证金为研究近似，不含交易所组合保证金细则；指数腿的完整资金占用未计入。
- IV 由收盘价反解且仅用已抓取合约，不是官方 IV；`iv_rank` 只有 252 个观测窗口。
- Delta 对冲用现货指数调仓并允许分数头寸，成本为近似值。
- 未建模强平、盘中触发、流动性冲击与动态买卖价差；深度实值合约缺日时用前一日价格盯市并标记。
- 3 个 IO 深度合约无历史数据，相关周期会被跳过并计入 `skip_rate`。
