# -*- coding: utf-8 -*-
"""统一逐日盯市引擎: 全策略族按日盯市重算收益与最大回撤"""
import requests, urllib3, json, calendar, datetime
import pandas as pd
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
import akshare as ak

MULT=100
CUTOFF=datetime.date(2026,11,30)

IDX={}
PX={}; TDAYS={}
for mk,code in [('50','sh000016'),('300','sh000300')]:
    df=ak.stock_zh_index_daily(symbol=code); df['date']=pd.to_datetime(df['date'])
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
def ym_add(y,m,delta):
    tot=y*12+(m-1)+delta; return tot//12,tot%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}
y,m=2023,1
for _ in range(56):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

def grid(S):
    gs=[]
    k=((1800+24)//25)*25
    while k<=2500: gs.append(k); k+=25
    k=2550
    while k<=4000: gs.append(k); k+=50
    return sorted(set(gs))
def pick(S,d,direc,opt):
    g=grid(S)
    if opt=='P':
        arr=[k for k in g if k>S] if direc=='itm' else [k for k in g if k<S][::-1]
    else:
        arr=[k for k in g if k<S][::-1] if direc=='itm' else [k for k in g if k>S]
    return arr[d-1] if len(arr)>=d else None
def build_cycles(hold):
    cyc=[]; y,m=2023,11
    while True:
        prev=ym_str(y,m)
        od=next_tday(all_exp[prev],1) if prev in all_exp else None
        ty,tm=ym_add(y,m,hold); targ=ym_str(ty,tm); E=all_exp.get(targ)
        if od is None or E is None or E>CUTOFF: break
        cyc.append({'od':od,'E':E,'targ':targ[2:]}); y,m=ty,tm
    return cyc

# 期权日线缓存
SER={}
def get_series(sym,mk):
    key=(mk,sym)
    if key in SER: return SER[key]
    try:
        fn=ak.option_cffex_sz50_daily_sina if mk=='50' else ak.option_cffex_hs300_daily_sina
        dd=fn(symbol=sym)
        SER[key]={ (r['date'].date() if hasattr(r['date'],'date') else r['date']):float(r['close']) for _,r in dd.iterrows()}
    except Exception:
        SER[key]={}
    return SER[key]
def prem_at(ser,day):
    v=ser.get(day)
    if v is None:
        pv=[dt for dt in ser if dt<=day]
        v=ser[max(pv)] if pv else None
    return v
def resolve(sym,K,od,mk,opt,direc):
    """返回 (prem_open, used_sym, usedK, series); 无价则相邻行权价回退"""
    ser=get_series(sym,mk); v=prem_at(ser,od)
    if v is not None: return v,sym,K,ser
    pre='ho' if mk=='50' else 'io'
    offs=[25,-25,50,-50,75,-75,100,-100,150,-150,200,-200,250,-250,300,-300]
    for ex in offs:
        k2=K+ex
        if k2<=0: continue
        s2=f'{pre}{sym[2:6]}{opt}{k2}'
        se2=get_series(s2,mk); v2=prem_at(se2,od)
        if v2 is not None: return v2,s2,k2,se2
    return None,sym,K,ser

# ------- 策略族定义 -------
# 每个策略 = list of cycle: {'od','E','legs':[(sym,K,opt,pos)]}  pos:+1买 -1卖
def leg_sym(mk,targ,opt,K):
    return ('ho' if mk=='50' else 'io')+targ+opt+str(K)

def gen_single(mk,opt,direc,d,hold):
    out=[]
    for c in build_cycles(hold):
        od=c['od']; S=PX[mk][od]; K=pick(S,d,direc,opt)
        if K is None: continue
        sym=leg_sym(mk,c['targ'],opt,K)
        out.append({'od':od,'E':c['E'],'legs':[(sym,K,opt,1)]})
    return out

def gen_spread(bd,hold=1):
    """卖3档实值P + 买bd档虚值P(bd=None为裸卖)"""
    out=[]
    for c in build_cycles(hold):
        od=c['od']; S=PX['50'][od]
        Ks=pick(S,3,'itm','P');
        if Ks is None: continue
        legs=[(leg_sym('50',c['targ'],'P',Ks),Ks,'P',1)]
        if bd is not None:
            Kb=pick(S,bd,'otm','P')
            if Kb is not None: legs.append((leg_sym('50',c['targ'],'P',Kb),Kb,'P',-1))
        out.append({'od':od,'E':c['E'],'legs':legs})
    return out

GROUPS={}
# 组1: 12策略矩阵 (上证50 实/虚 P/C 1/2/3档, 持1月)
for opt in ['P','C']:
    for direc in ['itm','otm']:
        for d in [1,2,3]:
            lab=('实' if direc=='itm' else '虚')+opt+str(d)+'档'
            GROUPS['矩阵_'+lab]=('50',gen_single('50',opt,direc,d,1))
# 组2: 上证50 实值P 1-5档 持1月
for d in [1,2,3,4,5]:
    GROUPS[f'50实P{d}档']=('50',gen_single('50','P','itm',d,1))
# 组3: 沪深300 实值P 1-5档 持1月
for d in [1,2,3,4,5]:
    GROUPS[f'300实P{d}档']=('300',gen_single('300','P','itm',d,1))
# 组4: 上证50 三档P 移仓节奏 持1/2/3月
for hold in [1,2,3]:
    GROUPS[f'三档P_持{hold}月']=('50',gen_single('50','P','itm',3,hold))
# 组5: 垂直价差
for bd,lab in [(None,'裸卖'),(1,'买1虚'),(3,'买3虚'),(5,'买5虚')]:
    GROUPS[f'价差_卖3实P_{lab}']=('50',gen_spread(bd))
# 组6: Put全网格 实/虚 1-5档 持1/2/3月
for direc in ['itm','otm']:
    for d in [1,2,3,4,5]:
        for hold in [1,2,3]:
            lab=('实' if direc=='itm' else '虚')+f'P{d}档_持{hold}月'
            GROUPS[lab]=('50',gen_single('50','P',direc,d,hold))

print('策略总数',len(GROUPS),flush=True)
# 预收集sym
need=set()
for mk,cycs in GROUPS.values():
    for c in cycs:
        for sym,K,opt,pos in c['legs']: need.add((mk,sym))
print('需抓合约',len(need),flush=True)
for i,(mk,sym) in enumerate(sorted(need)):
    get_series(sym,mk)
    if (i+1)%100==0: print('抓取',i+1,'/',len(need),flush=True)
print('缓存完成',len(SER),flush=True)

# ------- 逐日盯市计算 -------
def calc(cycs,mk):
    equity=[]   # (date, eq, phase)
    settle=[]   # (date, eq)
    realized=0.0
    trades=[]
    for c in cycs:
        od=c['od']; E=c['E']
        legs=[]
        ok=True
        for sym,K,opt,pos in c['legs']:
            prem,usym,uK,ser=resolve(sym,K,od,mk,opt,'itm' if pos<0 else 'otm')
            if prem is None: ok=False; break
            legs.append({'prem':prem,'K':uK,'opt':opt,'pos':pos,'ser':ser})
        if not ok: continue
        hold_days=[t for t in tdays if od<=t<=E]
        for t in hold_days:
            fl=0.0
            for lg in legs:
                cur=prem_at(lg['ser'],t)
                if cur is None: cur=lg['prem']
                fl+=(lg['prem']-cur)*MULT*lg['pos']
            equity.append((t,realized+fl,'持仓'))
        ST=PX[mk].get(E) or PX[mk][[t for t in tdays if t<E][-1]]
        net=0.0; detail=[]
        for lg in legs:
            intr=max(lg['K']-ST,0) if lg['opt']=='P' else max(ST-lg['K'],0)
            pl=(lg['prem']-intr)*MULT*lg['pos']
            realized+=pl; net+=pl
            detail.append({'K':lg['K'],'prem':round(lg['prem'],1),'intr':round(intr,1),'pos':lg['pos']})
        equity.append((E,realized,'结算'))
        settle.append((E,realized))
        trades.append({'od':str(od),'E':str(E),'ST':round(ST,1),'net':round(net),'legs':detail})
    # 按日盯市回撤
    peak=-1e18; pk_dt=None; mdd=0; info=None; dd_series=[]
    for t,eq,ph in equity:
        if eq>peak: peak=eq; pk_dt=t
        dd=eq-peak; dd_series.append((str(t),round(dd)))
        if dd<mdd: mdd=dd; info={'peak':str(pk_dt),'trough':str(t),'pv':round(peak),'tv':round(eq)}
    # 结算点回撤
    pk=-1e18; mdd_s=0
    for t,eq in settle:
        if eq>pk: pk=eq
        mdd_s=max(mdd_s,pk-eq)
    win=sum(1 for t in trades if t['net']>0)
    return {'total':round(realized),'mdd_daily':round(abs(mdd)),'mdd_settle':round(mdd_s),
            'info':info,'n':len(trades),'win':win,'equity':[(str(t),round(e),p) for t,e,p in equity],
            'dd_series':dd_series,'trades':trades}

RES={}
for name,(mk,cycs) in GROUPS.items():
    r=calc(cycs,mk); RES[name]=r
    mag=r['mdd_daily']/r['mdd_settle'] if r['mdd_settle'] else float('inf')
    print(f'{name:20s} 收益{r["total"]:>9,} 日盯回撤{r["mdd_daily"]:>8,} 结算回撤{r["mdd_settle"]:>8,} 放大{mag:5.2f}x 比{r["total"]/r["mdd_daily"] if r["mdd_daily"] else 0:5.2f} 胜{r["win"]}/{r["n"]}',flush=True)

json.dump({'groups':{k:v[0] for k,v in GROUPS.items()},'res':RES},
          open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_all_daily.json','w'),ensure_ascii=False)
print('DONE',flush=True)
