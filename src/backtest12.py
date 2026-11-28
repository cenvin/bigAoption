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
def step_of(S): return 25 if S<2500 else 50
def strike(S, d, direction, opt):
    # direction: 'itm'/'otm';  put实值K>S, call实值K<S
    st=step_of(S)
    if opt=='P':
        K = math.floor(S/st)*st + d*st if direction=='itm' else math.floor(S/st)*st - (d-1)*st
    else:  # call
        K = math.floor(S/st)*st - (d-1)*st if direction=='itm' else math.floor(S/st)*st + d*st
    return int(K)

months=[]; y,m=2023,12
for _ in range(36):
    months.append((y,m)); y,m=(y+1,1) if m==12 else (y,m+1)
periods=[(f'{y}{m:02d}',exp_date(y,m)) for y,m in months]
prev_first=exp_date(2023,11)

# 策略定义: (名称, 期权类型, 方向, 档位)
strats=[]
for opt in ['P','C']:
    for direction,label in [('itm','实值'),('otm','虚值')]:
        for d in [1,2,3]:
            strats.append((f'{label}{opt}{d}档',opt,direction,d))
names=[s[0] for s in strats]

# 缓存: (ym, sym) -> dict of date->close
cache={}
records=[]
for i,(ym,E) in enumerate(periods):
    prev=prev_first if i==0 else periods[i-1][1]
    od=next_tday(prev,1); S=px[od]
    ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
    rec={'ym':ym,'od':str(od),'S':round(S,2),'E':str(E),'ST':round(ST,2),'pnl':{}}
    for name,opt,direction,d in strats:
        K=strike(S,d,direction,opt)
        sym=f'ho{ym[:4][2:]}{ym[4:]}{opt}{K}'
        key=(ym,sym)
        if key not in cache:
            try:
                dd=ak.option_cffex_sz50_daily_sina(symbol=sym)
                cache[key]={row['date']:float(row['close']) for _,row in dd.iterrows()}
            except Exception:
                cache[key]={}
        tbl=cache[key]
        prem=tbl.get(od)
        if prem is None:
            prevd=[dt for dt in tbl if dt<=od]
            prem=tbl[max(prevd)] if prevd else None
        if prem is None:
            rec['pnl'][name]=None; continue
        intrinsic = max(K-ST,0) if opt=='P' else max(ST-K,0)
        net=(prem-intrinsic)*MULT
        rec['pnl'][name]=round(net,0)
    records.append(rec)
    print(f'{i+1:02d} {ym} 完成, 缓存{len(cache)}合约')

json.dump({'strats':names,'records':records},open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data12.json','w'),ensure_ascii=False)
print('\n=== 汇总 ===')
summary=[]
for name in names:
    vals=[r['pnl'][name] for r in records]
    if any(v is None for v in vals):
        print(name,'有缺失',sum(1 for v in vals if v is None)); continue
    cum=[];s=0
    for v in vals: s+=v; cum.append(s)
    peak=cum[0];mdd=0
    for v in cum: peak=max(peak,v);mdd=max(mdd,peak-v)
    win=sum(1 for v in vals if v>0)
    summary.append((name,cum[-1],mdd,win,round(cum[-1]/mdd,2) if mdd else None))
    print(f'{name:10s} 累计{cum[-1]:>10,.0f} 回撤{mdd:>9,.0f} 胜率{win:>2}/36 比{cum[-1]/mdd if mdd else 0:.2f}')
