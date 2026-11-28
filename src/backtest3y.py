import pandas as pd
# -*- coding: utf-8 -*-
import requests, urllib3, math, json, calendar, datetime
urllib3.disable_warnings()
_orig=requests.get
def _get(*a,**kw):
    kw['verify']=False; return _orig(*a,**kw)
requests.get=_get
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
def strike(S, step):  # 一档实值put: 大于S的最小行权价档
    return math.floor(S/step)*step + step

# 过去3年: 2023-12 至 2026-11 到期
months=[]
y,m=2023,12
for _ in range(36):
    months.append((y,m))
    y,m=(y+1,1) if m==12 else (y,m+1)
periods=[(f'{y}{m:02d}',exp_date(y,m)) for y,m in months]

# 上一个到期日(用于第一个合约)
prev_first=exp_date(2023,11)

def run():
    out=[]
    for i,(ym,E) in enumerate(periods):
        prev=prev_first if i==0 else periods[i-1][1]
        od=next_tday(prev,1)   # 到期次日
        S=px[od]
        step=25 if S<2500 else 50
        K=strike(S,step)
        sym=f'ho{ym[:4][2:]}{ym[4:]}P{int(K)}'
        d=ak.option_cffex_sz50_daily_sina(symbol=sym)
        row=d[d['date']==od]
        if len(row)==0: row=d[d['date']<=od].tail(1)
        if len(row)==0:
            print('NO DATA',sym); continue
        prem=float(row.iloc[0]['close']); vol=float(row.iloc[0]['volume']); pdate=row.iloc[0]['date']
        ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
        intr=max(K-ST,0); net=(prem-intr)*MULT
        out.append({'ym':ym,'sym':sym,'od':str(od),'S':round(S,2),'K':K,'prem':prem,
                    'vol':int(vol),'pdate':str(pdate),'E':str(E),'ST':round(ST,2),
                    'intr':round(intr,2),'net':round(net,0)})
    return out

r=run()
json.dump(r,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data3y.json','w'),ensure_ascii=False)
cum=[]; s=0
for x in r: s+=x['net']; cum.append(s)
peak=cum[0]; mdd=0
for v in cum: peak=max(peak,v); mdd=max(mdd,peak-v)
win=sum(1 for x in r if x['net']>0)
print('期数',len(r),'总盈亏',cum[-1],'胜率',f'{win}/{len(r)}','最大回撤',mdd,
      '月均',round(cum[-1]/len(r)),'最好',max(x['net'] for x in r),'最差',min(x['net'] for x in r))
print('\n逐月:')
for i,x in enumerate(r):
    print(f"{i+1:02d} {x['ym']} 开{x['od']} 指{x['S']:>7.0f} K{x['K']:>5} 权{x['prem']:>6.1f} 到期{x['E']} 指{x['ST']:>7.0f} 净{x['net']:>9,.0f} 累计{cum[i]:>9,.0f}")
