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

def full_grid(S, lo=1800, hi=3600):
    gs=[]
    k=((lo+24)//25)*25
    while k<=2500: gs.append(k); k+=25
    k=2550
    while k<=hi: gs.append(k); k+=50
    return sorted(set(gs))
def itm(S,d):
    g=full_grid(S); return [k for k in g if k>S][d-1]
def otm(S,d):
    g=full_grid(S); return [k for k in g if k<S][::-1][d-1]
def ym_add(y,m,delta):
    tot=y*12+(m-1)+delta; return tot//12, tot%12+1
def ym_str(y,m): return f'{y}{m:02d}'

# 开仓序列: 2023-11到期 -> 2026-11, 按月
all_exp={}
y,m=2023,1
for _ in range(50):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

cycles=[]
y,m=2023,11
while True:
    prev=ym_str(y,m)
    od=next_tday(all_exp[prev],1)
    ty,tm=ym_add(y,m,1)
    targ=ym_str(ty,tm)
    E=all_exp.get(targ)
    if od is None or E is None or E>datetime.date(2026,11,30): break
    cycles.append({'prev':prev,'od':od,'targ':targ,'E':E})
    y,m=ty,tm

cache={}
def get_prem(sym,od,dirn=0):
    """dirn: 0=精确, +1=向上找, -1=向下找; 返回(权利金,实际行权价)"""
    if sym not in cache:
        try:
            dd=ak.option_cffex_sz50_daily_sina(symbol=sym)
            cache[sym]={row['date']:float(row['close']) for _,row in dd.iterrows()}
        except Exception: cache[sym]={}
    tbl=cache[sym]; v=tbl.get(od)
    if v is None:
        pv=[dt for dt in tbl if dt<=od]; v=tbl[max(pv)] if pv else None
    return v

# 策略配置: 卖腿固定3档实值, 买腿分别=不买/1档虚值/3档虚值/5档虚值
buy_legs={'裸卖':None,'买1档虚值':1,'买3档虚值':3,'买5档虚值':5}

records=[]
for c in cycles:
    od=c['od']; S=px[od]; E=c['E']
    ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
    targ=c['targ'][2:]
    Ks=itm(S,3)
    # 卖腿权利金
    sym_s=f'ho{targ}P{Ks}'
    prem_s=get_prem(sym_s,od); usedKs=Ks
    if prem_s is None:
        for ex in [25,-25,50,-50,75,-75,100,-100]:
            k2=Ks+ex
            if k2<=0: continue
            v=get_prem(f'ho{targ}P{k2}',od)
            if v is not None: prem_s=v; usedKs=k2; break
    rec={'ym':c['targ'],'od':str(od),'S':round(S,2),'E':str(E),'ST':round(ST,2),
         'Ks':usedKs,'prem_s':prem_s,'pnl':{}}
    if prem_s is None:
        for name in buy_legs: rec['pnl'][name]=None
        records.append(rec); continue
    # 各买腿
    for name,bd in buy_legs.items():
        if bd is None:
            net=(prem_s-max(usedKs-ST,0))*MULT
            rec['pnl'][name]=round(net,0)
            continue
        Kb=otm(S,bd)
        sym_b=f'ho{targ}P{Kb}'
        prem_b=get_prem(sym_b,od); usedKb=Kb
        if prem_b is None:
            # 虚值向下找相邻有价
            for ex in [-25,25,-50,50,-75,75]:
                k2=Kb+ex
                if k2<=0: continue
                v=get_prem(f'ho{targ}P{k2}',od)
                if v is not None: prem_b=v; usedKb=k2; break
        if prem_b is None:
            rec['pnl'][name]=None; continue
        # 组合盈亏 = 净权利金 - (卖腿赔付 - 买腿赔付)
        pay_s=max(usedKs-ST,0)
        pay_b=max(usedKb-ST,0)
        net=((prem_s-prem_b)-(pay_s-pay_b))*MULT
        rec['pnl'][name]=round(net,0)
        rec.setdefault('legs',{})[name]={'Kb':usedKb,'prem_b':prem_b}
    records.append(rec)
    print(f"{len(records):02d} {c['targ']} S{S:.0f} Ks{usedKs} 权s{prem_s:.1f} K5{rec.get('Kb')} 权b{rec.get('prem_b')}")

json.dump(records,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_spread.json','w'),ensure_ascii=False)

print('\n=== 垂直价差汇总(3年,按月) ===')
summary={}
for name in buy_legs:
    vals=[r['pnl'][name] for r in records]
    miss=sum(1 for v in vals if v is None)
    if miss: print(f'{name}: 缺失{miss}期'); continue
    cum=[];s=0
    for v in vals: s+=v; cum.append(s)
    peak=cum[0];mdd=0
    for v in cum: peak=max(peak,v);mdd=max(mdd,peak-v)
    win=sum(1 for v in vals if v>0)
    summary[name]={'cum':cum,'total':cum[-1],'mdd':mdd,'win':win,'ratio':cum[-1]/mdd,
                   'avg':round(cum[-1]/len(vals)),'best':max(vals),'worst':min(vals)}
    print(f'{name:10s} 累计{cum[-1]:>10,.0f} 回撤{mdd:>9,.0f} 胜率{win:>2}/{len(vals)} 比{cum[-1]/mdd:.2f} 月均{round(cum[-1]/len(vals)):>6,} 最好{max(vals):>8,.0f} 最差{min(vals):>9,.0f}')
json.dump(summary,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/summary_spread.json','w'))
