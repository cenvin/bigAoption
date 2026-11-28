# canonical 原始数据

由 `scripts/fetch_raw_data.py` 生成，回测引擎只读这两个 CSV。

## index_daily.csv

`date,symbol,open,high,low,close,settle`

`symbol` 为品种代码 `HO`/`IO`/`MO`，`settle` 可为空（此时结算价取 `close`）。

## option_daily.csv

`date,symbol,code,expiry,strike,cp,open,high,low,close,volume`

- `code`：新浪合约代码，如 `ho2312P2425`。
- `cp`：`C`/`P`。
- 缺失交易日未插值；引擎在前一日有价时前填，并在结果中标记 `stale_fill_cycles`。

## 重建

```bash
HTTPS_PROXY=http://127.0.0.1:7890 python3 scripts/fetch_raw_data.py
```

注意：新浪对部分深度实值合约没有历史日线，脚本会跳过并打印警告。
