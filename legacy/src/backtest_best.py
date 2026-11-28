# -*- coding: utf-8 -*-
import requests, urllib3, math, json, calendar, datetime
import pandas as pd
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
def full_grid(S, lo=1800, hi=3800):
    gs=[]
    k=((lo+24)//25)*25
    while k<=2500: gs.append(k); k+=25
    k=2550
    while k<=hi: gs.append(k); k+=50
    return sorted(set(gs))
def strikes(S):
    g=full_grid(S)
    itm=[k for k in g if k>S][:5]
    otm=[k for k in g if k<S][::-1][:5]
    return itm, otm
def ym_add(y,m,delta):
    tot=y*12+(m-1)+delta; return tot//12, tot%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}
y,m=2023,1
for _ in range(54):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

# 单仓位滚动开仓序列: 每个hold独立
def build_cycles(hold):
    cyc=[]; y,m=2023,11
    while True:
        prev=ym_str(y,m)
        od=next_tday(all_exp[prev],1) if prev in all_exp else None
        ty,tm=ym_add(y,m,hold); targ=ym_str(ty,tm); E=all_exp.get(targ)
        if od is None or E is None or E>datetime.date(2026,11,30): break
        cyc.append({'prev':prev,'od':od,'targ':targ,'E':E})
        y,m=ty,tm
    return cyc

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

# 策略: (方向,档位,hold)  方向 itm=实值 otm=虚值
strategies=[]
for direc in ['itm','otm']:
    for d in range(1,6):
        for hold in [1,2,3]:
            strategies.append((direc,d,hold))

# 抓取: 遍历所有需要的(开仓日,目标月,行权价)
# 收集所有任务
tasks=set()
for hold in [1,2,3]:
    for c in build_cycles(hold):
        od=c['od']; S=px[od]; targ=c['targ'][2:]
        itm,otm=strikes(S)
        for d,K in enumerate(itm,1):
            tasks.add((f'ho{targ}P{K}',od))
        for d,K in enumerate(otm,1):
            tasks.add((f'ho{targ}P{K}',od))

print('需抓取合约-日期对',len(tasks))
for i,(sym,od) in enumerate(sorted(tasks)):
    get_prem(sym,od)
    if (i+1)%200==0: print('抓取进度',i+1,'/',len(tasks))
print('缓存合约',len(cache))

# 计算每策略每期盈亏
results={}
for direc,d,hold in strategies:
    name=f'{"实" if direc=="itm" else "虚"}{d}档_持{hold}月'
    cyc=build_cycles(hold)
    recs=[]
    for c in cyc:
        od=c['od']; S=px[od]; E=c['E']; targ=c['targ'][2:]
        ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
        itm,otm=strikes(S)
        K=(itm if direc=='itm' else otm)[d-1]
        prem=get_prem(f'ho{targ}P{K}',od); usedK=K
        if prem is None:
            cands=[K+25,K-25,K+50,K-50,K+75,K-75] if direc=='itm' else [K-25,K+25,K-50,K+50]
            for k2 in cands:
                if k2<=0: continue
                v=get_prem(f'ho{targ}P{k2}',od)
                if v is not None: prem=v; usedK=k2; break
        if prem is None:
            net=None
        else:
            net=round((prem-max(usedK-ST,0))*MULT,0)
        recs.append({'ym':c['targ'],'od':str(od),'E':str(E),'S':round(S,2),'K':usedK,
                     'prem':prem,'ST':round(ST,2),'net':net})
    results[name]={'direc':direc,'d':d,'hold':hold,'recs':recs}

json.dump(results,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_best.json','w'),ensure_ascii=False)

# 多窗口指标
def metrics(vals):
    cum=[];s=0
    for v in vals: s+=v; cum.append(s)
    peak=cum[0];mdd=0
    for v in cum: peak=max(peak,v);mdd=max(mdd,peak-v)
    win=sum(1 for v in vals if v>0)
    return {'total':cum[-1],'mdd':mdd,'win':win,'n':len(vals),
            'ratio':cum[-1]/mdd if mdd else 0,'avg':round(cum[-1]/len(vals))}

windows={'1年':datetime.date(2025,12,1),'2年':datetime.date(2024,12,1),'3年':datetime.date(2023,12,1)}
summary={}
for wname,wstart in windows.items():
    summary[wname]={}
    for name,info in results.items():
        vals=[r['net'] for r in info['recs'] if r['net'] is not None and datetime.date.fromisoformat(r['E'])>=wstart]
        if len(vals)<2: continue
        summary[wname][name]=metrics(vals)

json.dump(summary,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/summary_best.json','w'),ensure_ascii=False)

for wname in windows:
    print(f'\n=== {wname}窗口 TOP5 by 收益/回撤比 ===')
    ranking=sorted(summary[wname].items(),key=lambda x:x[1]['ratio'],reverse=True)
    for name,s in ranking[:5]:
        print(f'  {name:16s} 收益{s["total"]:>9,.0f} 回撤{s["mdd"]:>8,.0f} 比{s["ratio"]:.2f} 胜率{s["win"]}/{s["n"]}')
