import requests, urllib3, json, datetime, calendar, math
urllib3.disable_warnings()
_o = requests.get
requests.get = lambda *a, **k: _o(*a, verify=False, **{x: y for x, y in k.items() if x != 'verify'})
import akshare as ak
import pandas as pd
from statistics import NormalDist
ND = NormalDist()
def N(x): return ND.cdf(x)
def bs_put(S, K, T, r, sig):
    if sig <= 0 or T <= 0: return max(K - S, 0)
    d1 = (math.log(S / K) + (r + sig * sig / 2) * T) / (sig * math.sqrt(T))
    d2 = d1 - sig * math.sqrt(T)
    return K * math.exp(-r * T) * N(-d2) - S * N(-d1)
def impl_vol(price, S, K, T, r):
    lo, hi = 1e-4, 3.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if bs_put(S, K, T, r, mid) < price: lo = mid
        else: hi = mid
    return (lo + hi) / 2
def put_delta(S, K, T, r, sig):
    d1 = (math.log(S / K) + (r + sig * sig / 2) * T) / (sig * math.sqrt(T))
    return N(d1) - 1

idx = ak.stock_zh_index_daily(symbol='sh000016')
idx['date'] = pd.to_datetime(idx['date'])
px = dict(zip(idx['date'].dt.date, idx['close'].astype(float)))
tdays = sorted(px.keys())

def tf(y, m):
    fr = [d for d in range(1, calendar.monthrange(y, m)[1] + 1) if datetime.date(y, m, d).weekday() == 4]
    return datetime.date(y, m, fr[2])
def expd(y, m):
    d = tf(y, m)
    while d not in px and d <= tf(y, m) + datetime.timedelta(days=12): d += datetime.timedelta(days=1)
    return d
# 到期日全集 (2023-11 ~ 2026-12)
exps = sorted(set(expd(y, m) for y in [2023,2024,2025,2026] for m in range(1,13)
                  if datetime.date(2023,11,1) <= expd(y,m) <= datetime.date(2026,12,31)))

SER = {}
def get_ser(sym):
    if sym in SER: return SER[sym]
    out = {}
    try:
        df = ak.option_cffex_sz50_daily_sina(symbol=sym)
        for _, row in df.iterrows():
            dt = row['date']
            if hasattr(dt, 'date'): dt = dt.date()
            else: dt = datetime.date.fromisoformat(str(dt)[:10])
            out[dt] = float(row['close'])
    except Exception: pass
    SER[sym] = out
    return out

r = 0.02
START = datetime.date(2023, 11, 20)
END = datetime.date(2026, 11, 26)
open_days = [t for t in tdays if START <= t <= END]
trades = []
for t in open_days:
    S = px[t]
    # 选剩余期限最接近30天的到期日
    fut = [e for e in exps if e > t]
    if not fut: continue
    E = min(fut, key=lambda e: abs((e - t).days - 30))
    days_to_exp = (E - t).days
    if days_to_exp < 15 or days_to_exp > 50: continue
    T = days_to_exp / 365.0
    pre = 'ho' + E.strftime('%y%m') + 'P'
    best = None
    base = int(S // 50) * 50
    for K in range(base - 600, base, 50):
        if K < 2000: continue
        sym = pre + str(K)
        ser = get_ser(sym)
        if t not in ser: continue
        prem = ser[t]
        if prem < 0.5: continue
        iv = impl_vol(prem, S, K, T, r)
        delta = abs(put_delta(S, K, T, r, iv))
        err = abs(delta - 0.20)
        if best is None or err < best[0]: best = (err, K, prem, delta, iv)
    if best is None: continue
    _, K, prem, delta, iv = best
    ST = px.get(E)
    if ST is None: continue
    net = round((prem - max(K - ST, 0)) * 100)
    trades.append({'od': str(t), 'E': str(E), 'dte': days_to_exp, 'S': round(S,2),
                   'K': K, 'prem': round(prem,2), 'delta': round(delta,3), 'net': net})

total = sum(x['net'] for x in trades)
wins = sum(1 for x in trades if x['net'] > 0)
# 峰值同时持仓数(按开仓日到到期日区间)
events = []
for x in trades:
    events.append((x['od'], 1)); events.append((x['E'], -1))
events.sort()
cur = 0; peak_pos = 0
for _, d in events:
    cur += d; peak_pos = max(peak_pos, cur)
json.dump({'total': total, 'n': len(trades), 'win': wins, 'peak_pos': peak_pos,
           'avg_delta': round(sum(x['delta'] for x in trades)/len(trades),3),
           'avg_prem': round(sum(x['prem'] for x in trades)/len(trades),1),
           'trades': trades}, open('data_delta020_daily.json','w'), ensure_ascii=False)
print('=== 0.20 delta Put 日频(每交易日开1张30DTE,持到期) 3年 ===')
print('收益', format(total, ','), '| 交易笔数', len(trades), '| 胜', wins, f'({wins/len(trades)*100:.1f}%)')
print('峰值同时持仓', peak_pos, '张 | 平均delta', round(sum(x['delta'] for x in trades)/len(trades),3),
      '| 平均权利金', round(sum(x['prem'] for x in trades)/len(trades),1),'点')
print('前5笔:', [(x['od'],x['E'],x['K'],x['prem'],x['net']) for x in trades[:5]])
