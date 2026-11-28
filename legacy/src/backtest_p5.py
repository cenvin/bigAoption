# -*- coding: utf-8 -*-
import requests, urllib3, math, json, calendar, datetime
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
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

def itm_strikes(S,count=5):
    # 真实行权价网格: <=2500 用25点, >2500 用50点; 取大于S的前count档
    gs=[]
    if S<2500:
        k=(int(S)//25)*25+25
        while k<=2500:
            gs.append(k); k+=25
        k=2550
    else:
        k=(int(S)//50)*50+50
        if k<=2500: k=2550
    while k<=int(S)+1000:
        gs.append(k); k+=50
    return gs[:count]

months=[]; y,m=2023,12
for _ in range(36):
    months.append((y,m)); y,m=(y+1,1) if m==12 else (y,m+1)
periods=[(f'{y}{m:02d}',exp_date(y,m)) for y,m in months]
prev_first=exp_date(2023,11)

cache={}; recs=[]
for i,(ym,E) in enumerate(periods):
    prev=prev_first if i==0 else periods[i-1][1]
    od=next_tday(prev,1); S=px[od]
    ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
    Ks=itm_strikes(S,5)
    rec={'ym':ym,'od':str(od),'S':round(S,2),'E':str(E),'ST':round(ST,2),'prem':{},'K':{},'net':{}}
    for idx_d,K in enumerate(Ks,1):
        d=idx_d
        sym=f'ho{ym[:4][2:]}{ym[4:]}P{K}'
        if sym not in cache:
            try:
                dd=ak.option_cffex_sz50_daily_sina(symbol=sym)
                cache[sym]={row['date']:float(row['close']) for _,row in dd.iterrows()}
            except Exception: cache[sym]={}
        tbl=cache[sym]
        prem=tbl.get(od)
        if prem is None:
            prevd=[dt for dt in tbl if dt<=od]
            prem=tbl[max(prevd)] if prevd else None
        rec['K'][d]=K; rec['prem'][d]=prem
        if prem is None: rec['net'][d]=None; continue
        rec['net'][d]=round((prem-max(K-ST,0))*MULT,0)
    recs.append(rec)
    print(f'{i+1:02d} {ym} done (cache {len(cache)})')

json.dump(recs,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_p5.json','w'),ensure_ascii=False)
print('\n=== 实值P 1-5档汇总 ===')
for d in range(1,6):
    vals=[r['net'][str(d)] for r in recs]
    miss=sum(1 for v in vals if v is None)
    if miss: print(f'{d}档 缺失{miss}期'); continue
    cum=[];s=0
    for v in vals: s+=v; cum.append(s)
    peak=cum[0];mdd=0
    for v in cum: peak=max(peak,v);mdd=max(mdd,peak-v)
    win=sum(1 for v in vals if v>0)
    print(f'{d}档 累计{cum[-1]:>10,.0f} 回撤{mdd:>9,.0f} 胜率{win:>2}/36 收益/回撤{cum[-1]/mdd:.2f} 月均{round(cum[-1]/36):>7,} 平均权利金{sum(r["prem"][str(d)] for r in recs)/36:.1f}')
