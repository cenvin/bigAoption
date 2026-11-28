# 统一实验配置

`experiments/*.json` 一个文件定义完整实验，避免用一长串 CLI 参数复现研究。

```bash
# 一条命令跑完全部回测 + walk-forward
PYTHONPATH=src python3 -m bigoption experiment --file experiments/default.json

# 只跑其中一部分，输出到指定根目录
PYTHONPATH=src python3 -m bigoption experiment --only study --output-root /tmp/ci
```

## 配置结构

| 段 | 作用 |
| --- | --- |
| `data` | 策略配置与指数/期权/期货 CSV 路径 |
| `settings` | 成本模型、保证金模型、规模倍数、手续费/滑点覆盖 |
| `backtest` | 全量回测输出目录 |
| `study` | walk-forward 窗口、选择目标、样本数、约束、显著性水平 |

`study.fdr_alpha` 设为 `0.05` 时，训练窗筛选会先对逐期盈亏做符号检验并应用 BH-FDR 校正，只保留有统计证据的策略，再按目标值排序。默认 `null` 表示不启用。

## CI

`.github/workflows/test.yml` 在每次 push / PR 时运行：

1. 61 项单元测试 + golden master（校验原始数据和 `summary.csv` 哈希）；
2. 一次 walk-forward 冒烟测试（验证实验配置可用）。
