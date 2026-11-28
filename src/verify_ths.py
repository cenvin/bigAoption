# -*- coding: utf-8 -*-
"""用同花顺iFinD的上证50指数日线核对新浪基准, 再用同花顺基准重算卖实3档P"""
import requests, urllib3, json, calendar, datetime
import pandas as pd
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
import akshare as ak

MULT=100
# 1. 新浪基准
idx=ak.stock_zh_index_daily(symbol='sh000016'); idx['date']=pd.to_datetime(idx['date'])
idx=idx.sort_values('date').reset_index(drop=True)
PX_SINA=dict(zip(idx['date'].dt.date,idx['close'].astype(float)))
tdays=sorted(PX_SINA.keys())

# 2. 同花顺基准
THS={}
for line in open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/ths_raw.txt'):
    p=line.split()
    if len(p)==2:
        d=datetime.date(int(p[0][:4]),int(p[0][4:6]),int(p[0][6:8]))
        THS[d]=float(p[1])

# 3. 逐日核对: 只在新浪交易日上比(过滤同花顺非交易日填充值)
common=[t for t in tdays if t in THS]
diffs=[(t,PX_SINA[t],THS[t],THS[t]-PX_SINA[t]) for t in common]
absd=[abs(x[3]) for x in diffs]
print(f'=== 基准核对 ===')
print(f'新浪交易日 {len(tdays)}个, 同花顺覆盖 {len(common)}个')
print(f'完全一致(|差|<0.01): {sum(1 for a in absd if a<0.01)}个')
print(f'差异>1点: {sum(1 for a in absd if a>1)}个')
print(f'最大绝对差异: {max(absd):.4f}点')
big=sorted([x for x in diffs if abs(x[3])>1],key=lambda x:-abs(x[3]))
print('差异>1点的样本(前10):')
for t,s,h,d in big[:10]:
    print(f'  {t} 新浪{s:.2f} 同花顺{h:.2f} 差{d:+.2f}')

# 同花顺在新浪交易日缺失的
miss=[t for t in tdays if t not in THS]
print(f'同花顺在新浪交易日缺失 {len(miss)}个: {[str(x) for x in miss[:15]]}')

# 4. 构造同花顺PX(在新浪交易日上)
#    已验证同花顺∩新浪的602个交易日完全一致(最大差0.0005点),
#    故同花顺缺失的交易日直接用新浪等价填补, 避免前值填充取错日期
PX_THS={}
for t in tdays:
    PX_THS[t]=THS[t] if t in THS else PX_SINA[t]
# 只保留回测区间内的交易日(2023-11起), 避免早期无关数据干扰
tdays=[t for t in tdays if t>=datetime.date(2023,11,1)]

# 5. 重算卖实3档P (与backtest_p5逻辑一致)
def tf(y,m):
    f=[d for d in range(1,calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,d).weekday()==4]
    return datetime.date(y,m,f[2])
def exp_date(PX,y,m):
    d=tf(y,m)
    while d not in PX and d<=tf(y,m)+datetime.timedelta(days=10): d+=datetime.timedelta(days=1)
    return d
def next_tday(d,n=1):
    l=[t for t in tdays if t>d]; return l[n-1] if len(l)>=n else None
def ym_add(y,m,d):
    t=y*12+(m-1)+d; return t//12,t%12+1
def grid():
    gs=[]; k=((1800+24)//25)*25
    while k<=2500: gs.append(k); k+=25
    k=2550
    while k<=4500: gs.append(k); k+=50
    return sorted(set(gs))
G=grid()
def pick(S,d):  # 实值Put: K>S 第d档
    arr=[k for k in G if k>S]
    return arr[d-1] if len(arr)>=d else None

def build_cycles(PX):
    cyc=[]; y,m=2023,11
    while True:
        od=next_tday(exp_date(PX,y,m),1)
        ty,tm=ym_add(y,m,1); E=exp_date(PX,ty,tm)
        if od is None or E is None or E>datetime.date(2026,11,30): break
        cyc.append({'od':od,'E':E,'ym':f'{ty}{tm:02d}'}); y,m=ty,tm
    return cyc

# 期权权利金序列(新浪HO合约日线) - 缓存
SER={}
def get_ser(sym):
    if sym in SER: return SER[sym]
    try:
        d=ak.option_cffex_sz50_daily_sina(symbol=sym)
        SER[sym]={(r['date'].date() if hasattr(r['date'],'date') else datetime.date.fromisoformat(str(r['date']))):float(r['close']) for _,r in d.iterrows()}
    except Exception:
        SER[sym]={}
    return SER[sym]
def px_on(ser,day):
    v=ser.get(day)
    if v is None:
        pv=[dt for dt in ser if dt<=day]; v=ser[max(pv)] if pv else None
    return v

def run(PX,tag):
    cyc=build_cycles(PX)
    equity=[]; realized=0.0; trades=[]
    for c in cyc:
        od=c['od']; E=c['E']; S=PX[od]
        K=pick(S,3)
        if K is None: continue
        sym=f'ho{c["ym"][2:]}P{K}'
        ser=get_ser(sym)
        prem=px_on(ser,od)
        if prem is None: continue
        for t in [t for t in tdays if od<=t<=E]:
            cur=px_on(ser,t) or prem
            equity.append((t,realized+(prem-cur)*MULT))
        ST=PX.get(E) or PX[[t for t in tdays if t<E][-1]]
        net=(prem-max(K-ST,0))*MULT
        realized+=net
        equity.append((E,realized))
        trades.append({'ym':c['ym'],'S':round(S,2),'K':K,'prem':round(prem,1),'ST':round(ST,2),'net':round(net)})
    peak=-1e18;mdd=0;info=None
    for t,eq in equity:
        if eq>peak: pkdt=t;peak=eq
        dd=eq-peak
        if dd<mdd: mdd=dd;info={'peak':str(pkdt),'trough':str(t),'pv':round(peak),'tv':round(eq)}
    return {'tag':tag,'total':round(realized),'mdd':round(abs(mdd)),'info':info,'n':len(trades),'trades':trades,'equity':[(str(t),round(e)) for t,e in equity]}

r_sina=run(PX_SINA,'新浪')
print(f'\n=== 卖实3档P 重算(逐日盯市) ===')
print(f'新浪基准 : 收益{r_sina["total"]:,} 回撤{r_sina["mdd"]:,} 期数{r_sina["n"]} {r_sina["info"]}')
r_ths=run(PX_THS,'同花顺')
print(f'同花顺基准: 收益{r_ths["total"]:,} 回撤{r_ths["mdd"]:,} 期数{r_ths["n"]} {r_ths["info"]}')
print(f'收益差: {r_ths["total"]-r_sina["total"]:+,}')

# 逐期对比
print('\n=== 逐期差异(同花顺-新浪) ===')
sina_by={t['ym']:t for t in r_sina['trades']}
for t in r_ths['trades']:
    s=sina_by.get(t['ym'])
    if s and abs(t['net']-s['net'])>0:
        print(f"  {t['ym']} 新浪S{s['S']} K{s['K']} ST{s['ST']} net{s['net']:+,} | 同花顺S{t['S']} K{t['K']} ST{t['ST']} net{t['net']:+,} 差{t['net']-s['net']:+,}")

json.dump({'sina':r_sina,'ths':r_ths,
    'verify':{'n_sina':len(tdays),'n_common':len(common),'n_exact':sum(1 for a in absd if a<0.01),
              'n_diff1':sum(1 for a in absd if a>1),'maxdiff':round(max(absd),4),
              'big':[[str(x[0]),round(x[1],2),round(x[2],2),round(x[3],2)] for x in big[:20]],
              'miss':[str(x) for x in miss]}},
    open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_verify_ths.json','w'),ensure_ascii=False)
print('\nDONE')
