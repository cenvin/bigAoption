import requests, urllib3, json, datetime, calendar, math
urllib3.disable_warnings()
_o = requests.get
requests.get = lambda *a, **k: _o(*a, verify=False, **{x: y for x, y in k.items() if x != 'verify'})
import akshare as ak
import pandas as pd
from statistics import NormalDist
ND = NormalDist()
def N(x): return ND.cdf(x)

# Black-Scholes 欧式Put定价与delta (股指期权为欧式,适用)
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
    return N(d1) - 1  # put delta 为负

# 指数基准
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
def nxt(d): return [t for t in tdays if t > d][0]
def add(y, m, k):
    t = y * 12 + m - 1 + k
    return t // 12, t % 12 + 1

# 36期, 与实3档完全一致: 2312到期次日开仓 -> 2611到期
cyc = []; y, m = 2023, 11
for _ in range(36):
    od = nxt(expd(y, m)); ty, tm = add(y, m, 1); E = expd(ty, tm)
    cyc.append({'ym': f'{ty}{tm:02d}', 'od': od, 'E': E, 'S': px[od]})
    y, m = ty, tm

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

r = 0.02  # 无风险利率假设
results = []; equity = []; realized = 0.0

for c in cyc:
    od, E, S = c['od'], c['E'], c['S']
    T = (E - od).days / 365.0
    pre = 'ho' + c['ym'][2:] + 'P'
    best = None
    base = int(S // 50) * 50
    # 虚值Put: K<S, 50点网格, 扫描下方各档选delta最接近0.20的
    for K in range(base - 600, base, 50):
        if K < 2000: continue
        sym = pre + str(K)
        ser = get_ser(sym)
        if od not in ser: continue
        prem = ser[od]
        if prem < 0.5: continue
        iv = impl_vol(prem, S, K, T, r)
        delta = abs(put_delta(S, K, T, r, iv))
        err = abs(delta - 0.20)
        if best is None or err < best[0]: best = (err, K, prem, delta, iv, sym)
    if best is None:
        print('SKIP', c['ym'], 'no contract'); continue
    _, K, prem, delta, iv, sym = best
    # 逐日盯市
    for t in [t for t in tdays if od <= t < E]:
        cur = get_ser(sym).get(t, prem)
        equity.append((t, realized + (prem - cur) * 100))
    ST = px[E]
    net = round((prem - max(K - ST, 0)) * 100)
    realized += net
    equity.append((E, realized))
    results.append({'ym': c['ym'], 'od': str(od), 'E': str(E), 'S': round(S, 2), 'K': K,
                    'prem': round(prem, 2), 'delta': round(delta, 3), 'iv': round(iv, 3),
                    'ST': round(ST, 2), 'net': net})

peak = -1e18; mdd = 0; info = None
for t, eq in equity:
    if eq > peak: peak = eq; pk = t
    d = peak - eq
    if d > mdd: mdd = d; info = (str(pk), str(t))

total = sum(x['net'] for x in results)
avg_expo = sum(x['S'] * 100 for x in results) / len(results) if results else 1
wins = sum(1 for x in results if x['net'] > 0)
out = {'total': total, 'mdd': round(mdd), 'info': info, 'n': len(results), 'win': wins,
       'avg_expo': round(avg_expo), 'ret_avg': round(total / avg_expo * 100, 2),
       'trades': results, 'equity': [(str(t), round(e)) for t, e in equity]}
json.dump(out, open('data_delta020.json', 'w'), ensure_ascii=False)
print('=== 0.20 delta Put 按月滚动 3年 ===')
print('收益', format(total, ','), '| 日盯回撤', format(round(mdd), ','), '| 期数', len(results), '| 胜', wins)
print('回撤区间', info, '| 名义敞口收益率', round(total / avg_expo * 100, 2), '%')
print('平均delta', round(sum(x['delta'] for x in results) / len(results), 3),
      '| 平均权利金', round(sum(x['prem'] for x in results) / len(results), 1), '点')
print('前5期:', [(x['ym'], x['K'], x['prem'], x['delta']) for x in results[:5]])
