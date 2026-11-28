# -*- coding: utf-8 -*-
import json, datetime
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
R=json.load(open(base+'data_daily.json'))

def line_chart(series_list, colors, labels, w=1060, h=380, title='', pct=False):
    pl,pr,pt,pb=64,175,20,42; pw=w-pl-pr; ph=h-pt-pb
    # series_list: list of [(date_str, value)]
    allv=[v for s in series_list for _,v in s]+[0]
    vmin=min(allv);vmax=max(allv);rng=vmax-vmin or 1
    # x by date
    alld=[datetime.date.fromisoformat(d) for s in series_list for d,_ in s]
    tmin=min(alld);tmax=max(alld); span=(tmax-tmin).days or 1
    def X(ds): return pl+pw*(datetime.date.fromisoformat(ds)-tmin).days/span
    def Y(v): return pt+ph*(vmax-v)/rng
    grid=''
    for gv in [vmin,0,vmax,vmax/2]:
        gy=Y(gv)
        grid+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="#eceff3" stroke-dasharray="4 4"/>'
        grid+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#9ca3af">{gv:,.0f}</text>'
    xl=''
    import calendar
    for yy,mm in [(2023,12),(2024,3),(2024,6),(2024,9),(2024,12),(2025,3),(2025,6),(2025,9),(2025,12),(2026,3),(2026,6),(2026,9),(2026,11)]:
        dt=datetime.date(yy,mm,15)
        if tmin<=dt<=tmax:
            x=pl+pw*(dt-tmin).days/span
            xl+=f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{h-pb}" stroke="#f3f4f6"/>'
            xl+=f'<text x="{x:.1f}" y="{h-pb+18}" text-anchor="middle" font-size="9.5" fill="#9ca3af">{yy%100}/{mm:02d}</text>'
    lines=''
    for idx,s in enumerate(series_list):
        pts=' '.join(f'{X(d):.1f},{Y(v):.1f}' for d,v in s)
        lines+=f'<polyline points="{pts}" fill="none" stroke="{colors[idx]}" stroke-width="2" opacity="0.9"/>'
    legend=''
    for i,lab in enumerate(labels):
        ly=pt+12+i*24
        legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{colors[i]}" stroke-width="3"/>'
        legend+=f'<text x="{w-pr+34}" y="{ly+4}" font-size="10.5" fill="#4b5563">{lab}</text>'
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{xl}{lines}{legend}</svg>'

# 权益曲线对比
eq_series=[]; colors=['#d9363e','#3b6fd4']
labels=[]
for k in ['实1档_持1月','实3档_持3月']:
    eq_series.append([(d,e) for d,e,ph in R[k]['equity']])
    labels.append(f'{k} (按日)')
eq_chart=line_chart(eq_series,colors,labels,h=360)

# 回撤曲线对比
dd_series=[R[k]['dd_series'] for k in ['实1档_持1月','实3档_持3月']]
dd_chart=line_chart(dd_series,colors,labels,h=300)

# 对比表
rows=''
for k in ['实1档_持1月','实3档_持3月']:
    d=R[k]
    ratio_daily=d['total']/d['mdd_daily']
    ratio_settle=d['total']/d['mdd_settle']
    info=d['dd_info']
    magnify=d['mdd_daily']/d['mdd_settle']
    rows+=f'''<tr><td class="mono" style="font-weight:700;color:{'#d9363e' if '1档_持1' in k else '#3b6fd4'}">{k}</td>
<td class="mono">{d['n_trades']}</td><td class="mono" style="color:#d9363e">{d['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{d['mdd_settle']:,.0f}</td>
<td class="mono" style="color:#1a9c5b;font-weight:700">-{d['mdd_daily']:,.0f}</td>
<td class="mono" style="font-weight:700;color:#d9363e">{magnify:.2f}x</td>
<td class="mono">{ratio_settle:.2f}</td><td class="mono" style="font-weight:700">{ratio_daily:.2f}</td>
<td class="mono sm">{info['peak_date']} → {info['trough_date']}</td></tr>'''

# 谷底案例明细
d5=R['实3档_持3月']
detail=''
# 展示202605合约持仓期的权益轨迹(2/25到5/15)的关键点
eq=d5['equity']
sel=[(dt,e) for dt,e,ph in eq if '2026-02-25'<=dt<='2026-05-15']
# 采样: 每5个点取1 + 极值
if sel:
    step=max(1,len(sel)//18)
    sample=sel[::step]
    for dt,e in sample:
        c='#1a9c5b' if e<0 else '#d9363e'
        detail+=f'<tr><td class="mono">{dt}</td><td class="mono" style="color:{c}">{e:,.0f}</td></tr>'

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>按日盯市重算回撤 - 实1档持1月 vs 实3档持3月</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1180px;margin:0 auto}}
h1{{font-size:24px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11px;padding:9px 6px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:8px 6px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:10px;color:#6b7280}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.two{{display:grid;grid-template-columns:1.4fr 1fr;gap:18px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:21px;font-weight:700;margin-top:4px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.two{{grid-template-columns:1fr}}.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>按日盯市重算回撤：验证你的质疑</h1>
<div class="sub">原回测按到期结算点记账，忽略持仓期浮动盈亏。本页按每个交易日盯市重算（浮盈=开仓权利金−当日权利金），对比两种口径</div>

<div class="card">
<h2>你的判断完全正确：回撤被严重低估</h2>
<div class="note">期权每日盯市，账户权益随权利金波动；最大回撤发生在持仓途中的交易日，而非到期日</div>
<table><thead><tr><th>策略</th><th>交易期数</th><th>3年累计</th><th>旧口径回撤<br>(按结算)</th><th>真实回撤<br>(按日盯市)</th><th>低估倍数</th><th>旧收益/回撤</th><th>真实收益/回撤</th><th>最大回撤区间</th></tr></thead>
<tbody>{rows}</tbody></table>
<div class="hl"><b>结论反转：</b>实3档持3月的回撤从看似漂亮的 9,655 元飙升到真实的 <b>30,428 元</b>（低估3.15倍），真实收益/回撤比从 7.59 掉到 <b>2.41</b>。而实1档持1月回撤从18,194修正到24,464（低估1.34倍），真实比值2.75。<b>按日盯市后，实1档持1月的风险调整后收益反而优于实3档持3月</b>——与之前结论完全相反。</div>
</div>

<div class="card">
<h2>每日权益曲线（红=实1档持1月，蓝=实3档持3月）</h2>
<div class="note">按交易日盯市，横轴为时间。注意蓝色曲线在2026年3月的深V——这是持仓途中的浮亏，结算点完全看不到</div>
{eq_chart}
</div>

<div class="card">
<h2>回撤曲线（相对历史峰值的权益回落）</h2>
<div class="note">真实回撤深度远超结算点口径，且随时可能发生</div>
{dd_chart}
</div>

<div class="two">
<div class="card">
<h2>案例：202605合约的浮亏全过程</h2>
<div class="note">实3档持3月，2026-02-25开仓卖K3200 Put，收权利金162.8点</div>
<table><thead><tr><th>日期</th><th>账户权益(元)</th></tr></thead><tbody>{detail}</tbody></table>
</div>
<div class="card">
<h2>关键价格验证</h2>
<div class="note">ho2605P3200 新浪真实日线</div>
<ul style="font-size:12.5px">
<li>开仓日 <b>2026-02-25</b>：权利金 <b>162.8</b> 点（成交17手）</li>
<li>暴跌日 <b>2026-03-23</b>：权利金飙到 <b>436.0</b> 点（成交8手）</li>
<li>卖方浮亏 = (162.8−436)×100 = <b style="color:#1a9c5b">−27,320元</b></li>
<li>到期日 <b>2026-05-15</b>：指数反弹回K3200上方，期权归零，最终净赚 <b style="color:#d9363e">+7,960元</b></li>
</ul>
<div class="hl3" style="font-size:12.5px">权利金3月内暴涨2.7倍，卖方账面巨亏，虽有惊无险，但过程中的资金曲线波动是真实且必须承受的。</div>
</div>
</div>

<div class="card">
<h2>修正后的结论</h2>
<ul>
<li><b>你的方法论质疑是对的：</b>期权卖方策略的回撤必须按日盯市计算。按到期结算会系统性低估回撤，因为完全忽略持仓期的浮动盈亏。长周期策略（持3月）被低估得更严重（3.15x vs 1.34x）——持仓越久，中途经历的价格波动越大。</li>
<li><b>最优策略结论反转：</b>按日盯市后，实1档持1月（真实比值2.75）优于实3档持3月（2.41）。之前"隔两月移仓最优"的推荐建立在错误的回撤口径上，应予以纠正。</li>
<li><b>实3档持3月的真实风险：</b>深度实值Put在标的大跌时权利金弹性极大（本例162→436点），即使最终结算盈利，过程中的浮亏可达3万——对保证金账户可能触发追保，对心理承受力是巨大考验。</li>
<li><b>为何短周期反更稳：</b>持1月策略持仓短，单个合约暴露于暴跌的时间窗口小，且每月换仓能更快"重置"；持3月虽theta衰减更充分，但把3个月内的所有波动都扛在身上。</li>
</ul>
<div class="hl2"><b>数据瑕疵说明：</b>3月18-20日该合约无成交记录（新浪日线缺失），我用前向填充处理，这几天恰是指数最低点附近，真实浮亏可能比30,428更深——即修正后的回撤仍是<b>保守估计</b>。另外，权利金用收盘价、未计买卖价差与滑点，实盘盯市波动可能更大。</div>
</div>

<div class="card">
<h2>方法论说明</h2>
<ul>
<li>每日权益 = 累计已实现盈亏 + Σ(开仓权利金 − 当日权利金)×100。当日权利金取该合约当日收盘价，缺失时前向填充。</li>
<li>最大回撤 = 每日权益曲线相对历史峰值的最大回落（按日计算）。</li>
<li>对比口径：旧口径仅在到期结算点记录盈亏，形成36/12个点的资金曲线；新口径在每个交易日记录，形成764/740个点的曲线。</li>
<li>数据源：新浪财经HO期权日线 + 上证50指数，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/按日盯市回撤重算_实1档vs实3档.html','w',encoding='utf-8').write(html)
print('written bytes',len(html))
