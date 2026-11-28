import pandas as pd
# -*- coding: utf-8 -*-
import requests, urllib3, math, json, calendar, datetime
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
import akshare as ak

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
def itm3_strike(S):
    gs=[]
    if S<2500:
        k=(int(S)//25)*25+25
        while k<=2500: gs.append(k); k+=25
        k=2550
    else:
        k=(int(S)//50)*50+50
        if k<=2500:k=2550
    while k<=int(S)+1000: gs.append(k); k+=50
    return gs[2]
def ym_add(y,m,delta):
    tot=y*12+(m-1)+delta; return tot//12, tot%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}
y,m=2023,1
for _ in range(50):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

cache={}
def get_prem(sym,od):
    if sym not in cache:
        try:
            dd=ak.option_cffex_sz50_daily_sina(symbol=sym)
            cache[sym]={row['date']:float(row['close']) for _,row in dd.iterrows()}
        except Exception: cache[sym]={}
    tbl=cache[sym]; v=tbl.get(od)
    if v is None:
        pv=[dt for dt in tbl if dt<=od]; v=tbl[max(pv)] if pv else None
    return v

results={1:[],2:[],3:[]}
# 每种节奏: 单仓位滚动, 持仓到期后次日开新仓
for hold in [1,2,3]:
    py,pm=2023,11   # 上一到期月(首个开仓基准)
    while True:
        od=next_tday(all_exp[ym_str(py,pm)],1) if ym_str(py,pm) in all_exp else None
        if od is None: break
        # 目标到期月 = 上一到期月 + hold
        ty,tm=ym_add(py,pm,hold)
        targ=ym_str(ty,tm)
        if targ not in all_exp: break
        E=all_exp[targ]
        if E>datetime.date(2026,11,30): break   # 回测截止2026-11
        S=px[od]; K=itm3_strike(S)
        ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
        sym=f'ho{targ[2:]}P{K}'
        prem=get_prem(sym,od); usedK=K
        if prem is None:
            for ex in [25,-25,50,-50,75,-75,100,-100]:
                k2=K+ex
                if k2<=0: continue
                v=get_prem(f'ho{targ[2:]}P{k2}',od)
                if v is not None: prem=v; usedK=k2; break
        if prem is None:
            net=None
        else:
            net=round((prem-max(usedK-ST,0))*MULT,0)
        results[hold].append({'od':str(od),'S':round(S,2),'targ':targ,'K':K,'usedK':usedK,
                              'prem':prem,'E':str(E),'ST':round(ST,2),'net':net})
        # 下一个开仓基准 = 本次目标到期月
        py,pm=ty,tm

json.dump(results,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_roll.json','w'),ensure_ascii=False)
print('缓存合约',len(cache))
for hold in [1,2,3]:
    rs=results[hold]; miss=sum(1 for r in rs if r['net'] is None)
    vals=[r['net'] for r in rs if r['net'] is not None]
    cum=[];s=0
    for v in vals: s+=v; cum.append(s)
    peak=cum[0];mdd=0
    for v in cum: peak=max(peak,v);mdd=max(mdd,peak-v)
    win=sum(1 for v in vals if v>0)
    print(f'持有{hold}月: 交易{len(rs)}期 缺失{miss} 累计{cum[-1]:,.0f} 回撤{mdd:,.0f} 胜率{win}/{len(vals)} 比{cum[-1]/mdd:.2f} 月均{round(cum[-1]/len(vals)):,}')
