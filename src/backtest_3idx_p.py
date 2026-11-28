# -*- coding: utf-8 -*-
"""三品种(50/300/1000) x 虚5-实5档Put 按月滚动 3年回测 + 名义敞口收益率"""
import requests, urllib3, json, calendar, datetime
import pandas as pd
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
import akshare as ak

MULT=100
CUTOFF=datetime.date(2026,11,30)
CFG={
 '50':  {'idx':'sh000016','pre':'ho','fn':ak.option_cffex_sz50_daily_sina},
 '300': {'idx':'sh000300','pre':'io','fn':ak.option_cffex_hs300_daily_sina},
 '1000':{'idx':'sh000852','pre':'mo','fn':ak.option_cffex_zz1000_daily_sina},
}
IDX={}; PX={}; TDAYS={}
for mk,cfg in CFG.items():
    df=ak.stock_zh_index_daily(symbol=cfg['idx']); df['date']=pd.to_datetime(df['date'])
    df=df.sort_values('date').reset_index(drop=True)
    PX[mk]=dict(zip(df['date'].dt.date,df['close']))
    TDAYS[mk]=sorted(df['date'].dt.date.tolist())
tdays=TDAYS['50']
def next_tday(d,n=1):
    l=[t for t in tdays if t>d]; return l[n-1] if len(l)>=n else None
def tf(y,m):
    f=[dd for dd in range(1,calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,dd).weekday()==4]
    return datetime.date(y,m,f[2])
def exp_date(y,m):
    d=tf(y,m)
    while d not in PX['50'] and d<=tf(y,m)+datetime.timedelta(days=10): d+=datetime.timedelta(days=1)
    return d
def ym_add(y,m,d):
    t=y*12+(m-1)+d; return t//12,t%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}; y,m=2023,1
for _ in range(56):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

def grid(mk):
    if mk in ('50','300'):
        gs=[]; k=((1800+24)//25)*25
        while k<=2500: gs.append(k); k+=25
        k=2550
        while k<=4500: gs.append(k); k+=50
    else:  # 1000: <5000用50, >=5000用100
        gs=[]; k=((4000+49)//50)*50
        while k<5000: gs.append(k); k+=50
        k=5000
        while k<=7500: gs.append(k); k+=100
    return sorted(set(gs))

def pick(S,mk,d,direc):
    g=grid(mk)
    arr=[k for k in g if k>S] if direc=='itm' else [k for k in g if k<S][::-1]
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

# 档位: 虚5..虚1, 实1..实5
levels=[('虚',d) for d in [5,4,3,2,1]]+[('实',d) for d in [1,2,3,4,5]]
def lname(direc,d): return ('虚' if direc=='otm' else '实')+str(d)+'档'

SER={}
def get_ser(sym,mk):
    key=(mk,sym)
    if key in SER: return SER[key]
    try:
        df=CFG[mk]['fn'](symbol=sym)
        SER[key]={(r['date'].date() if hasattr(r['date'],'date') else datetime.date.fromisoformat(str(r['date']))):float(r['close']) for _,r in df.iterrows()}
    except Exception:
        SER[key]={}
    return SER[key]
def px_on(ser,day):
    v=ser.get(day)
    if v is None:
        pv=[dt for dt in ser if dt<=day]; v=ser[max(pv)] if pv else None
    return v

# 预抓所有合约(带相邻回退)
need=set()
for mk in CFG:
    for c in cycles:
        S=PX[mk][c['od']]
        for direc in ['itm','otm']:
            for d in range(1,6):
                K=pick(S,mk,d,direc)
                if K: need.add((mk,f'{CFG[mk]["pre"]}{c["ym"]}P{K}'))
print('需抓合约',len(need),flush=True)
for i,(mk,sym) in enumerate(sorted(need)):
    get_ser(sym,mk)
    if (i+1)%300==0: print('抓取',i+1,'/',len(need),flush=True)
print('缓存',len(SER),flush=True)

def resolve(mk,sym,K,od):
    ser=get_ser(sym,mk); v=px_on(ser,od)
    if v is not None: return v,sym,K,ser
    pre=CFG[mk]['pre']; ym=sym[len(pre):len(pre)+4]
    step=100 if mk=='1000' else 50
    for ex in [step,-step,2*step,-2*step,3*step,-3*step]:
        k2=K+ex
        if k2<=0: continue
        s2=f'{pre}{ym}P{k2}'; se2=get_ser(s2,mk); v2=px_on(se2,od)
        if v2 is not None: return v2,s2,k2,se2
    return None,sym,K,ser

def run(mk,direc,d):
    equity=[]; settle=[]; realized=0.0; trades=[]; expo=[]
    for c in cycles:
        od=c['od']; E=c['E']; S=PX[mk][od]
        K=pick(S,mk,d,direc)
        if K is None: continue
        sym=f'{CFG[mk]["pre"]}{c["ym"]}P{K}'
        prem,usym,uK,ser=resolve(mk,sym,K,od)
        if prem is None: continue
        for t in [t for t in tdays if od<=t<=E]:
            cur=px_on(ser,t) or prem
            equity.append((t,realized+(prem-cur)*MULT,'持仓'))
        ST=PX[mk].get(E) or PX[mk][[t for t in tdays if t<E][-1]]
        net=(prem-max(uK-ST,0))*MULT
        realized+=net
        equity.append((E,realized,'结算')); settle.append((E,realized))
        expo.append(S*MULT)   # 名义敞口=开仓指数点位x100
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
            'trades':trades}

RES={}
for mk in CFG:
    RES[mk]={}
    for direc in ['otm','itm']:
        for d in range(1,6):
            RES[mk][lname(direc,d)]=run(mk,direc,d)
    print(f'=== {mk} ===',flush=True)
    for name,v in RES[mk].items():
        print(f'  {name:6s} 收益{v["total"]:>9,} 回撤{v["mdd"]:>8,} 名义敞口收益率{v["ret_avg"]:>6.2f}% 逐期累加{v["ret_period"]:>6.2f}% 年化{v["cagr"]:>5.2f}% 期数{v["n"]}',flush=True)
json.dump(RES,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_3idx_p.json','w'),ensure_ascii=False)
print('DONE',flush=True)
