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
def itm_strike(S,d):
    return [k for k in full_grid(S) if k>S][d-1]
def ym_add(y,m,delta):
    tot=y*12+(m-1)+delta; return tot//12, tot%12+1
def ym_str(y,m): return f'{y}{m:02d}'

all_exp={}
y,m=2023,1
for _ in range(54):
    all_exp[ym_str(y,m)]=exp_date(y,m); y,m=ym_add(y,m,1)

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

# 缓存每个合约的完整日线: sym -> {date: close}
daily={}
def get_series(sym):
    if sym not in daily:
        try:
            dd=ak.option_cffex_sz50_daily_sina(symbol=sym)
            daily[sym]={row['date']:float(row['close']) for _,row in dd.iterrows()}
        except Exception:
            daily[sym]={}
    return daily[sym]

# 策略: (实值档位, 持有月数)
configs=[('实1档_持1月',1,1),('实3档_持3月',3,3)]

all_result={}
for label,d,hold in configs:
    cyc=build_cycles(hold)
    equity=[]          # 每日权益: (date, equity, phase)
    realized=0.0
    trade_log=[]
    for c in cyc:
        od=c['od']; S=px[od]; E=c['E']; targ=c['targ'][2:]
        K=itm_strike(S,d)
        sym=f'ho{targ}P{K}'
        ser=get_series(sym)
        # 开仓权利金: 开仓日收盘价, 缺失取最近
        def prem_on(day,series):
            v=series.get(day)
            if v is None:
                prev=[dt for dt in series if dt<=day]
                v=series[max(prev)] if prev else None
            return v
        prem=prem_on(od,ser); usedK=K
        if prem is None:
            for ex in [25,-25,50,-50,75,-75,100,-100]:
                k2=K+ex
                if k2<=0: continue
                s2=f'ho{targ}P{k2}'
                v=prem_on(od,get_series(s2))
                if v is not None:
                    prem=v; usedK=k2; sym=s2; ser=get_series(s2); break
        if prem is None:
            continue
        # 持仓期每个交易日盯市
        hold_days=[t for t in tdays if od<=t<=E]
        peak_in_trade=-1e18; worst_in_trade=0
        for t in hold_days:
            cur=prem_on(t,ser)
            if cur is None: cur=prem
            # 卖方浮盈 = 开仓权利金 - 当前权利金 (收盘价)
            float_pnl=(prem-cur)*MULT
            eq=realized+float_pnl
            equity.append((t,eq,'持仓'))
        # 到期结算 (用指数收盘价近似内在价值)
        ST=px.get(E) or px[[t for t in tdays if t<E][-1]]
        intr=max(usedK-ST,0)
        realized+=(prem-intr)*MULT
        equity.append((E,realized,'结算'))
        trade_log.append({'ym':c['targ'],'od':str(od),'E':str(E),'K':usedK,'prem':prem,
                          'ST':round(ST,2),'intr':round(intr,2),'net':round((prem-intr)*MULT,0)})

    # 按日权益曲线 -> 最大回撤
    peak=-1e18; peak_date=None; mdd=0; dd_info=None
    dd_series=[]
    for t,eq,phase in equity:
        if eq>peak: peak=eq; peak_date=t
        dd=eq-peak  # <=0
        dd_series.append((t,dd))
        if dd<mdd:
            mdd=dd; dd_info={'peak_date':str(peak_date),'trough_date':str(t),'peak':peak,'trough':eq}

    # 对比: 只看结算点
    settle_eq=[(t,eq) for t,eq,ph in equity if ph=='结算']
    pk=-1e18; mdd_settle=0
    for t,eq in settle_eq:
        if eq>pk: pk=eq
        mdd_settle=max(mdd_settle,pk-eq)

    all_result[label]={
        'equity':[(str(t),round(eq,0),ph) for t,eq,ph in equity],
        'dd_series':[(str(t),round(dd,0)) for t,dd in dd_series],
        'mdd_daily':round(abs(mdd),0),'mdd_settle':round(mdd_settle,0),
        'dd_info':dd_info,'total':round(realized,0),'trades':trade_log,
        'n_trades':len(trade_log)
    }
    print(f'{label}: 按日盯市最大回撤={abs(mdd):,.0f}  按结算点回撤={mdd_settle:,.0f}  放大={abs(mdd)/mdd_settle if mdd_settle else float("inf"):.2f}x')
    print(f'   回撤区间: 峰值{dd_info["peak_date"]}({dd_info["peak"]:,.0f}) -> 谷底{dd_info["trough_date"]}({dd_info["trough"]:,.0f})')
    print(f'   交易{len(trade_log)}期, 累计{realized:,.0f}, 权益点数{len(equity)}')

json.dump(all_result,open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_daily.json','w'),ensure_ascii=False)
print('\n缓存合约',len(daily))
