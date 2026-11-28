# -*- coding: utf-8 -*-
"""上证50股指期货IH: 到期次日开仓下月合约, 持有到期, 逐日盯市回测"""
import requests, urllib3, json, calendar, datetime
import pandas as pd
urllib3.disable_warnings()
_o=requests.get
requests.get=lambda *a,**k: _o(*a,verify=False,**{x:y for x,y in k.items() if x!='verify'})
import akshare as ak

MULT=300
CUTOFF=datetime.date(2026,11,30)

idx=ak.stock_zh_index_daily(symbol='sh000016'); idx['date']=pd.to_datetime(idx['date'])
idx=idx.sort_values('date').reset_index(drop=True)
PX=dict(zip(idx['date'].dt.date, idx['close']))
tdays=sorted(idx['date'].dt.date.tolist())
def next_tday(d,n=1):
    l=[t for t in tdays if t>d]; return l[n-1] if len(l)>=n else None
def tf(y,m):
    f=[dd for dd in range(1,calendar.monthrange(y,m)[1]+1) if datetime.date(y,m,dd).weekday()==4]
    return datetime.date(y,m,f[2])
def exp_date(y,m):
    d=tf(y,m)
    while d not in PX and d<=tf(y,m)+datetime.timedelta(days=10): d+=datetime.timedelta(days=1)
    return d
def ym_add(y,m,delta):
    tot=y*12+(m-1)+delta; return tot//12,tot%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}
y,m=2023,1
for _ in range(56):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

# 开仓序列: 上一到期日次日开仓, 持有1月至本合约到期
cycles=[]
y,m=2023,11
while True:
    prev=ym_str(y,m)
    od=next_tday(all_exp[prev],1) if prev in all_exp else None
    ty,tm=ym_add(y,m,1); targ=ym_str(ty,tm); E=all_exp.get(targ)
    if od is None or E is None or E>CUTOFF: break
    cycles.append({'od':od,'E':E,'ym':targ})
    y,m=ty,tm
print('交易期数',len(cycles),'  首期',cycles[0]['od'],'->',cycles[0]['E'],'  末期',cycles[-1]['od'],'->',cycles[-1]['E'],flush=True)

# 抓每个合约日线
SER={}
for c in cycles:
    sym='IH'+c['ym'][2:]
    if sym not in SER:
        try:
            df=ak.futures_zh_daily_sina(symbol=sym)
            SER[sym]={ (r['date'].date() if hasattr(r['date'],'date') else datetime.date.fromisoformat(str(r['date']))):float(r['close']) for _,r in df.iterrows()}
        except Exception:
            SER[sym]={}
print('缓存合约',len(SER),flush=True)

def px_on(ser,day):
    v=ser.get(day)
    if v is None:
        pv=[dt for dt in ser if dt<=day]
        v=ser[max(pv)] if pv else None
    return v

def run(direction):
    """direction: +1 做多, -1 做空"""
    equity=[]; settle=[]; realized=0.0; trades=[]
    for c in cycles:
        sym='IH'+c['ym'][2:]; ser=SER[sym]; od=c['od']; E=c['E']
        op=px_on(ser,od)
        if op is None: continue
        for t in [t for t in tdays if od<=t<=E]:
            cur=px_on(ser,t) or op
            fl=(cur-op)*MULT*direction
            equity.append((t,realized+fl,'持仓'))
        cl=px_on(ser,E) or op
        net=(cl-op)*MULT*direction
        realized+=net
        equity.append((E,realized,'结算'))
        settle.append((E,realized))
        trades.append({'ym':c['ym'],'od':str(od),'E':str(E),'open':round(op,1),'close':round(cl,1),'net':round(net)})
    # 按日回撤
    peak=-1e18;pkdt=None;mdd=0;info=None;dd=[]
    for t,eq,ph in equity:
        if eq>peak: peak=eq;pkdt=t
        d=eq-peak; dd.append((str(t),round(d)))
        if d<mdd: mdd=d;info={'peak':str(pkdt),'trough':str(t),'pv':round(peak),'tv':round(eq)}
    pk=-1e18;mdd_s=0
    for t,eq in settle:
        if eq>pk: pk=eq
        mdd_s=max(mdd_s,pk-eq)
    win=sum(1 for t in trades if t['net']>0)
    return {'total':round(realized),'mdd_daily':round(abs(mdd)),'mdd_settle':round(mdd_s),
            'info':info,'n':len(trades),'win':win,'equity':[(str(t),round(e),p) for t,e,p in equity],
            'dd_series':dd,'trades':trades}

RES={'做多':run(1),'做空':run(-1)}
for k,v in RES.items():
    mag=v['mdd_daily']/v['mdd_settle'] if v['mdd_settle'] else 0
    tot=v['total']; md=v['mdd_daily']; ms=v['mdd_settle']; ratio=tot/md if md else 0
    print(f'{k}: 收益{tot:+,} 日盯回撤{md:,} 结算回撤{ms:,} 放大{mag:.2f}x 比{ratio:.2f} 胜{v["win"]}/{v["n"]}')
    print('   回撤区间',v['info'])
json.dump(RES,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_ih.json','w'),ensure_ascii=False)
print('DONE',flush=True)

# ===== 追加: 贴水分解 =====
import akshare as ak2
idx2=ak2.stock_zh_index_daily(symbol='sh000016'); idx2['date']=pd.to_datetime(idx2['date'])
px2=dict(zip(idx2['date'].dt.date, idx2['close']))
basis_recs=[]; tot_fut=0; tot_spot=0; tot_basis=0
for r in RES['做多']['trades']:
    od=datetime.date.fromisoformat(r['od']); E=datetime.date.fromisoformat(r['E'])
    So=px2.get(od); Se=px2.get(E)
    if So is None or Se is None: continue
    Fo=r['open']; Fc=r['close']
    fut=(Fc-Fo)*MULT; spot=(Se-So)*MULT; basis=fut-spot
    tot_fut+=fut; tot_spot+=spot; tot_basis+=basis
    basis_recs.append({'ym':r['ym'],'od':str(od),'So':round(So,1),'Fo':Fo,
        'disc':round((So-Fo)/So*100,2),'fut':round(fut),'spot':round(spot),'basis':round(basis)})
json.dump({'records':basis_recs,'tot_fut':round(tot_fut),'tot_spot':round(tot_spot),'tot_basis':round(tot_basis)},
          open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_ih_basis.json','w'),ensure_ascii=False)
print('贴水分解: 期货',round(tot_fut),'现货',round(tot_spot),'贴水贡献',round(tot_basis))
