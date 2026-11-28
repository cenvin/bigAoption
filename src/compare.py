import requests, urllib3, math, json
urllib3.disable_warnings()
_orig=requests.get
def _get(*a,**kw):
    kw['verify']=False; return _orig(*a,**kw)
requests.get=_get
import akshare as ak
import pandas as pd, calendar, datetime

MULT=100
idx=ak.stock_zh_index_daily(symbol='sh000016'); idx['date']=pd.to_datetime(idx['date'])
idx=idx.sort_values('date').reset_index(drop=True)
px=dict(zip(idx['date'].dt.date, idx['close']))
tdays=sorted(idx['date'].dt.date.tolist())
def next_tday(d,n=1):
    l=[t for t in tdays if t>d]; return l[n-1] if len(l)>=n else None
def third_friday(y,m):
    f=[d for d in range(1,calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,d).weekday()==4]
    return datetime.date(y,m,f[2])
def exp_date(y,m):
    d=third_friday(y,m)
    while d not in px and d<=third_friday(y,m)+datetime.timedelta(days=10): d+=datetime.timedelta(days=1)
    return d
def strike(S,step=50): return math.floor(S/step)*step+step

periods=[(f'{y}{m:02d}',exp_date(y,m),exp_date(y,m) if not(i==0) else exp_date(2025,11)) for i,(y,m) in enumerate(
    [(2025,12),(2026,1),(2026,2),(2026,3),(2026,4),(2026,5),(2026,6),(2026,7),(2026,8),(2026,9),(2026,10),(2026,11)])]

def run(n):
    out=[]
    for i,(ym,E,_) in enumerate(periods):
        prev = exp_date(2025,11) if i==0 else periods[i-1][1]
        od=next_tday(prev,n); S=px[od]; K=strike(S)
        sym=f'ho{ym[:4][2:]}{ym[4:]}P{int(K)}'
        d=ak.option_cffex_sz50_daily_sina(symbol=sym)
        row=d[d['date']==od]
        if len(row)==0: row=d[d['date']<=od].tail(1)
        prem=float(row.iloc[0]['close'])
        ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
        net=(prem-max(K-ST,0))*MULT
        out.append({'ym':ym,'od':str(od),'K':K,'prem':prem,'E':str(E),'ST':round(ST,2),'net':round(net,0)})
    return out

for n in [1,2]:
    r=run(n)
    tot=sum(x['net'] for x in r)
    win=sum(1 for x in r if x['net']>0)
    print(f'--- 开仓=到期后第{n}个交易日 ---  总盈亏 {tot} 元, 胜率 {win}/{len(r)}')
    for x in r: print(f"  {x['ym']} 开{x['od']} K{x['K']} 权{x['prem']:>5} 到期{x['E']} 指{x['ST']:>8} 净{x['net']:>8}")
