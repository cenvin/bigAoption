# -*- coding: utf-8 -*-
import requests, urllib3, math, json, calendar, datetime
urllib3.disable_warnings()
_orig=requests.get
def _get(*a,**kw):
    kw['verify']=False; return _orig(*a,**kw)
requests.get=_get
import akshare as ak
import pandas as pd

MULT=100
idx=ak.stock_zh_index_daily(symbol='sh000016'); idx['date']=pd.to_datetime(idx['date'])
idx=idx.sort_values('date').reset_index(drop=True)
px=dict(zip(idx['date'].dt.date, idx['close']))
tdays=sorted(idx['date'].dt.date.tolist())
def next_tday(d,n=1):
    l=[t for t in tdays if t>d]; return l[n-1] if len(l)>=n else None
def tf(y,m):
    f=[d for d in range(1,calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,d).weekday()==4]
    return datetime.date(y,m,f[2])
def exp_date(y,m):
    d=tf(y,m)
    while d not in px and d<=tf(y,m)+datetime.timedelta(days=10): d+=datetime.timedelta(days=1)
    return d
def strike(S,step=50): return math.floor(S/step)*step+step

months=[(2025,12),(2026,1),(2026,2),(2026,3),(2026,4),(2026,5),
        (2026,6),(2026,7),(2026,8),(2026,9),(2026,10),(2026,11)]
periods=[(f'{y}{m:02d}',exp_date(y,m)) for y,m in months]

def run(n):
    out=[]
    for i,(ym,E) in enumerate(periods):
        prev=exp_date(2025,11) if i==0 else periods[i-1][1]
        od=next_tday(prev,n); S=px[od]; K=strike(S)
        sym=f'ho{ym[:4][2:]}{ym[4:]}P{int(K)}'
        d=ak.option_cffex_sz50_daily_sina(symbol=sym)
        row=d[d['date']==od]
        if len(row)==0: row=d[d['date']<=od].tail(1)
        prem=float(row.iloc[0]['close']); vol=float(row.iloc[0]['volume'])
        ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
        intr=max(K-ST,0); net=(prem-intr)*MULT
        out.append({'ym':ym,'sym':sym,'od':str(od),'S':round(S,2),'K':K,'prem':prem,
                    'vol':int(vol),'E':str(E),'ST':round(ST,2),'intr':round(intr,2),
                    'net':round(net,0)})
    return out

main=run(2); alt=run(1)
json.dump({'main':main,'alt':alt},open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data.json','w'),ensure_ascii=False)

def metrics(r):
    cum=[]; s=0
    for x in r: s+=x['net']; cum.append(s)
    peak=cum[0]; mdd=0
    for v in cum:
        peak=max(peak,v); mdd=max(mdd,peak-v)
    tot=cum[-1]; win=sum(1 for x in r if x['net']>0)
    return {'cum':cum,'total':tot,'win':win,'n':len(r),'mdd':mdd,
            'avg':round(tot/len(r),0),'best':max(x['net'] for x in r),'worst':min(x['net'] for x in r)}
mm=metrics(main); ma=metrics(alt)
print('MAIN', {k:v for k,v in mm.items() if k!='cum'})
print('ALT', {k:v for k,v in ma.items() if k!='cum'})
