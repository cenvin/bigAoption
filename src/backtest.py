import requests, urllib3, math, json
urllib3.disable_warnings()
_orig = requests.get
def _get(*a, **kw):
    kw['verify'] = False
    return _orig(*a, **kw)
requests.get = _get
import akshare as ak
import pandas as pd
import calendar, datetime

MULT = 100  # 合约乘数 100元/点

# ---------- 1. 交易日历 ----------
idx = ak.stock_zh_index_daily(symbol='sh000016')
idx['date'] = pd.to_datetime(idx['date'])
idx = idx.sort_values('date').reset_index(drop=True)
px = dict(zip(idx['date'].dt.date, idx['close']))
tdays = sorted(idx['date'].dt.date.tolist())

def next_tday(d, n=1):
    later=[t for t in tdays if t>d]
    return later[n-1] if len(later)>=n else None

def third_friday(y,m):
    fridays=[d for d in range(1, calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,d).weekday()==4]
    return datetime.date(y,m,fridays[2])

def exp_date(y,m):
    tf=third_friday(y,m)
    # 遇非交易日顺延
    d=tf
    while d not in px and d<=tf+datetime.timedelta(days=10):
        d+=datetime.timedelta(days=1)
    return d

def itm_put_strike(S, step=50):
    # 一档实值put: 大于S的最小行权价档 (25<K<=10000, 当月/下2月间距50)
    return math.floor(S/step)*step + step

# ---------- 2. 构建过去一年的到期周期 ----------
# 当前 2026-11。回测过去一年: 开仓覆盖 2025-12 至 2026-11 到期的合约
periods=[]
for y,m in [(2025,12),(2026,1),(2026,2),(2026,3),(2026,4),(2026,5),
            (2026,6),(2026,7),(2026,8),(2026,9),(2026,10),(2026,11)]:
    E=exp_date(y,m)
    periods.append({'ym':f'{y}{m:02d}','exp':E})

results=[]
for p in periods:
    E=p['exp']
    # 上一到期日 -> 开仓日 = 上一到期后第2个交易日
    # 上一到期日: 取E之前的那个到期日
    idxp=periods.index(p)
    if idxp==0:
        # 第一个合约上一到期日为2025-11-21
        prev_exp=exp_date(2025,11)
    else:
        prev_exp=periods[idxp-1]['exp']
    open_day=next_tday(prev_exp,2)
    S_open=px[open_day]
    K=itm_put_strike(S_open)
    ym=p['ym']; yy=ym[:4]; mm=ym[4:]
    sym=f'ho{yy[2:]}{mm}P{int(K)}'
    # 读取权利金(开仓日收盘价)
    try:
        d=ak.option_cffex_sz50_daily_sina(symbol=sym)
        row=d[d['date']==open_day]
        if len(row)==0:
            row=d[d['date']<=open_day].tail(1)
        premium=float(row.iloc[0]['close'])
        vol=float(row.iloc[0]['volume'])
        pdate=row.iloc[0]['date']
    except Exception as e:
        premium=None; vol=None; pdate=None
    # 到期结算价
    S_T=px.get(E)
    if S_T is None:  # 非交易日取前一交易日
        prev=[t for t in tdays if t<E][-1]
        S_T=px[prev]
    intrinsic=max(K-S_T,0) if (premium is not None) else None
    # 卖方净盈亏(点): 收权利金 - 到期内在价值
    net_pt=(premium-intrinsic) if premium is not None else None
    net_cny=net_pt*MULT if net_pt is not None else None
    results.append({
        '合约月':p['ym'],'合约代码':sym,'开仓日':str(open_day),'开仓指数':round(S_open,2),
        '行权价K':int(K),'权利金(点)':premium,'开仓成交量':vol,'权利金日期':str(pdate),
        '到期日':str(E),'到期指数':round(S_T,2),'内在价值(点)':intrinsic,
        '净盈亏(点)':round(net_pt,2) if net_pt is not None else None,
        '净盈亏(元)':round(net_cny,0) if net_cny is not None else None,
    })

df=pd.DataFrame(results)
pd.set_option('display.unicode.east_asian_width',True)
pd.set_option('display.width',250)
print(df.to_string(index=False))
print('\n合计净盈亏(元):', df['净盈亏(元)'].sum())
print('胜率:', (df['净盈亏(元)']>0).sum(), '/', len(df))
print('平均每月(元):', round(df['净盈亏(元)'].mean(),0))
df.to_csv('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/backtest_result.csv',index=False,encoding='utf-8-sig')
