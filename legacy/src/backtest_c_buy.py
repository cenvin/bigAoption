# -*- coding: utf-8 -*-
"""上证50 买入Call 全档位(虚5-实5) 按月滚动 3年回测 + 逐日盯市回撤 + 名义敞口收益率"""
import requests, urllib3, json, calendar, datetime
import pandas as pd
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
import akshare as ak

MULT=100
CUTOFF=datetime.date(2026,11,30)
idx='sh000016'; pre='ho'
fn=ak.option_cffex_sz50_daily_sina

df=ak.stock_zh_index_daily(symbol=idx); df['date']=pd.to_datetime(df['date'])
df=df.sort_values('date').reset_index(drop=True)
PX=dict(zip(df['date'].dt.date,df['close']))
tdays=sorted(df['date'].dt.date.tolist())
def next_tday(d,n=1):
    l=[t for t in tdays if t>d]; return l[n-1] if len(l)>=n else None
def tf(y,m):
    f=[dd for dd in range(1,calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,dd).weekday()==4]
    return datetime.date(y,m,f[2])
def exp_date(y,m):
    d=tf(y,m)
    while d not in PX and d<=tf(y,m)+datetime.timedelta(days=10): d+=datetime.timedelta(days=1)
    return d
def ym_add(y,m,d):
    t=y*12+(m-1)+d; return t//12,t%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}; y,m=2023,1
for _ in range(56):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

# 真实行权价网格(跨2500边界)
def grid():
    gs=[]; k=((1800+24)//25)*25
    while k<=2500: gs.append(k); k+=25
    k=2550
    while k<=4500: gs.append(k); k+=50
    return sorted(set(gs))
G=grid()
def pick(S,direc,d):
    # call虚值K>S, 实值K<S
    arr=[k for k in G if k>S] if direc=='otm' else [k for k in G if k<S][::-1]
    return arr[d-1] if len(arr)>=d else None

def build(hold=1):
    cyc=[]; y,m=2023,11
    while True:
        prev=ym_str(y,m)
        od=next_tday(all_exp[prev],1) if prev in all_exp else None
        ty,tm=ym_add(y,m,hold); targ=ym_str(ty,tm); E=all_exp.get(targ)
        if od is None or E is None or E>CUTOFF: break
        cyc.append({'od':od,'E':E,'ym':targ[2:]}); y,m=ty,tm
    return cyc
cycles=build(1)
print('交易期',len(cycles),flush=True)

SER={}
def get_ser(sym):
    if sym in SER: return SER[sym]
    try:
        d=fn(symbol=sym)
        SER[sym]={(r['date'].date() if hasattr(r['date'],'date') else datetime.date.fromisoformat(str(r['date']))):float(r['close']) for _,r in d.iterrows()}
    except Exception:
        SER[sym]={}
    return SER[sym]
def px_on(ser,day):
    v=ser.get(day)
    if v is None:
        pv=[dt for dt in ser if dt<=day]; v=ser[max(pv)] if pv else None
    return v

def resolve(ym,K,od):
    sym=f'{pre}{ym}C{K}'
    ser=get_ser(sym); v=px_on(ser,od)
    if v is not None: return v,sym,K,ser
    for ex in [50,-50,100,-100,150,-150,200,-200]:
        k2=K+ex
        if k2<=0: continue
        s2=f'{pre}{ym}C{k2}'; se2=get_ser(s2); v2=px_on(se2,od)
        if v2 is not None: return v2,s2,k2,se2
    return None,sym,K,ser

def run(direc,d):
    equity=[]; settle=[]; realized=0.0; trades=[]; expo=[]
    for c in cycles:
        od=c['od']; E=c['E']; S=PX[od]
        K=pick(S,direc,d)
        if K is None: continue
        prem,usym,uK,ser=resolve(c['ym'],K,od)
        if prem is None: continue
        for t in [t for t in tdays if od<=t<=E]:
            cur=px_on(ser,t) or prem
            equity.append((t,realized+(cur-prem)*MULT,'持仓'))
        ST=PX.get(E) or PX[[t for t in tdays if t<E][-1]]
        net=(max(ST-uK,0)-prem)*MULT   # call买方
        realized+=net
        equity.append((E,realized,'结算')); settle.append((E,realized))
        expo.append(S*MULT)
        trades.append({'ym':c['ym'],'net':round(net),'S':round(S,1),'K':uK,'prem':round(prem,1)})
    peak=-1e18;pkdt=None;mdd=0;info=None
    for t,eq,ph in equity:
        if eq>peak: peak=eq;pkdt=t
        dd=eq-peak
        if dd<mdd: mdd=dd;info={'peak':str(pkdt),'trough':str(t),'pv':round(peak),'tv':round(eq)}
    pk=-1e18;mdd_s=0
    for t,eq in settle:
        if eq>pk: pk=eq
        mdd_s=max(mdd_s,pk-eq)
    n=len(trades); avg_expo=sum(expo)/n if n else 0
    tot=round(realized)
    ret_avg=tot/avg_expo if avg_expo else 0
    ret_period=sum(t['net']/e for t,e in zip(trades,expo)) if n else 0
    return {'total':tot,'mdd':round(abs(mdd)),'mdd_settle':round(mdd_s),'info':info,
            'n':n,'avg_expo':round(avg_expo),'ret_avg':round(ret_avg*100,2),
            'ret_period':round(ret_period*100,2),'cagr':round(((1+ret_period)**(1/3)-1)*100,2),
            'equity':[(str(t),round(eq),ph) for t,eq,ph in equity],
            'settle':[(str(t),round(eq)) for t,eq in settle],
            'trades':trades}

levels=[('虚',d) for d in [5,4,3,2,1]]+[('实',d) for d in [1,2,3,4,5]]
def lname(direc,d): return ('虚' if direc=='otm' else '实')+str(d)+'档'

RES={}
for direc in ['otm','itm']:
    for d in range(1,6):
        RES[lname(direc,d)]=run(direc,d)
        print(f'  {lname(direc,d):6s} 收益{RES[lname(direc,d)]["total"]:>9,} 回撤{RES[lname(direc,d)]["mdd"]:>8,} 名义敞口收益率{RES[lname(direc,d)]["ret_avg"]:>6.2f}% 逐期累加{RES[lname(direc,d)]["ret_period"]:>6.2f}% 年化{RES[lname(direc,d)]["cagr"]:>5.2f}% 期数{RES[lname(direc,d)]["n"]}',flush=True)
json.dump(RES,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_c_buy.json','w'),ensure_ascii=False)
print('DONE',flush=True)
