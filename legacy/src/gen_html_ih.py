# -*- coding: utf-8 -*-
import json, datetime
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_ih.json'))
L=D['做多']; S=D['做空']

def line_chart(series_list, colors, labels, w=1080, h=340):
    pl,pr,pt,pb=64,180,20,42; pw=w-pl-pr; ph=h-pt-pb
    allv=[v for s in series_list for _,v in s]+[0]
    vmin=min(allv);vmax=max(allv);rng=vmax-vmin or 1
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
    for yy,mm in [(2023,12),(2024,4),(2024,8),(2024,12),(2025,4),(2025,8),(2025,12),(2026,4),(2026,8),(2026,11)]:
        dt=datetime.date(yy,mm,15)
        if tmin<=dt<=tmax:
            x=pl+pw*(dt-tmin).days/span
            xl+=f'<text x="{x:.1f}" y="{h-pb+18}" text-anchor="middle" font-size="9.5" fill="#9ca3af">{yy%100}/{mm:02d}</text>'
    lines=''
    for idx,s in enumerate(series_list):
        pts=' '.join(f'{X(d):.1f},{Y(v):.1f}' for d,v in s)
        lines+=f'<polyline points="{pts}" fill="none" stroke="{colors[idx]}" stroke-width="1.8" opacity="0.85"/>'
    legend=''
    for i,lab in enumerate(labels):
        ly=pt+12+i*22
        legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{colors[i]}" stroke-width="3"/>'
        legend+=f'<text x="{w-pr+34}" y="{ly+4}" font-size="10" fill="#4b5563">{lab}</text>'
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{xl}{lines}{legend}</svg>'

eq_chart=line_chart([[(d,e) for d,e,p in L['equity']]],['#d9363e'],['做多IH 逐日盯市'],h=330)
dd_chart=line_chart([L['dd_series']],['#d9363e'],['做多IH 回撤'],h=270)

# 交易明细
trs=''
for r in L['trades']:
    c='#d9363e' if r['net']>0 else '#1a9c5b'
    trs+=f'''<tr><td class="mono">{r['ym']}</td><td class="mono sm">{r['od']}</td><td class="mono sm">{r['E']}</td>
<td class="mono">{r['open']:.1f}</td><td class="mono">{r['close']:.1f}</td>
<td class="mono" style="color:{c};font-weight:600">{r['net']:+,}</td></tr>'''

info=L['info']
html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50股指期货IH 月度滚动回测</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1160px;margin:0 auto}}
h1{{font-size:24px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:22px 24px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11px;padding:9px 6px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:7px 6px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:10px;color:#6b7280}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:20px;font-weight:700;margin-top:4px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
.scroll{{max-height:420px;overflow-y:auto;margin-top:10px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>上证50股指期货（IH）月度滚动回测</h1>
<div class="sub">规则：每月到期日次日开仓下月IH合约，持有1个月至到期平仓，单仓位滚动36期。合约乘数300元/点。逐日盯市计算回撤</div>

<div class="card">
<h2>做多 IH：3年结果</h2>
<div class="kpis">
<div class="kpi"><div class="lab">3年累计收益</div><div class="val" style="color:#d9363e">+{L['total']:,}</div></div>
<div class="kpi"><div class="lab">真实最大回撤</div><div class="val" style="color:#1a9c5b">-{L['mdd_daily']:,}</div></div>
<div class="kpi"><div class="lab">收益/回撤</div><div class="val">{L['total']/L['mdd_daily']:.2f}</div></div>
<div class="kpi"><div class="lab">胜率</div><div class="val">{L['win']}/{L['n']}</div></div>
</div>
<div class="hl"><b>回撤区间：</b>{info['peak']} 峰值 {info['pv']:,} → {info['trough']} 谷底 {info['tv']:,}。这是2024年9月底暴涨后、2025年4月关税暴跌前的完整回吐。</div>
</div>

<div class="card">
<h2>与裸卖Put策略对比（同为看多方向，3年）</h2>
<div class="note">注意：期货1手名义敞口约82.6万，期权1手约27.5万——期货敞口是期权的3倍。要公平比较需按敞口缩放</div>
<table><thead><tr><th>策略</th><th>3年收益</th><th>真实回撤</th><th>收益/回撤</th><th>1手名义敞口</th><th>单位敞口收益</th></tr></thead><tbody>
<tr><td>做多IH期货（月度滚动）</td><td class="mono" style="color:#d9363e">+163,860</td><td class="mono">-130,740</td><td class="mono">1.25</td><td class="mono">82.6万</td><td class="mono">19.8%</td></tr>
<tr><td>裸卖实3档Put（月度）</td><td class="mono" style="color:#d9363e">+78,584</td><td class="mono">-30,624</td><td class="mono" style="font-weight:700;color:#d9363e">2.57</td><td class="mono">27.5万</td><td class="mono">28.6%</td></tr>
<tr><td>裸卖实1档Put（月度）</td><td class="mono" style="color:#d9363e">+67,208</td><td class="mono">-24,464</td><td class="mono" style="font-weight:700;color:#d9363e">2.75</td><td class="mono">27.5万</td><td class="mono">24.4%</td></tr>
</tbody></table>
<div class="hl2"><b>结论：</b>期货做多虽然绝对收益更高（+163,860），但那是3倍敞口换来的。按单位敞口看，卖Put（19.8% vs 24.4–28.6%）和收益/回撤比（1.25 vs 2.57–2.75）都明显占优。期货是纯线性beta，涨跌全吃；卖Put赚的是时间价值衰减，震荡市也能盈利，天然抗跌。</div>
</div>

<div class="card">
<h2>做空 IH（对照）</h2>
<div class="note">期货线性，做空收益与做多严格镜像</div>
<div class="kpis">
<div class="kpi"><div class="lab">3年累计收益</div><div class="val" style="color:#1a9c5b">{S['total']:+,}</div></div>
<div class="kpi"><div class="lab">最大回撤</div><div class="val" style="color:#1a9c5b">-{S['mdd_daily']:,}</div></div>
<div class="kpi"><div class="lab">胜率</div><div class="val">{S['win']}/{S['n']}</div></div>
<div class="kpi"><div class="lab">回撤区间</div><div class="val sm" style="font-size:12px">{S['info']['peak']}→{S['info']['trough']}</div></div>
</div>
</div>

<div class="card">
<h2>做多权益曲线（逐日盯市）</h2>
{eq_chart}
</div>

<div class="card">
<h2>回撤曲线</h2>
{dd_chart}
</div>

<div class="card">
<h2>36期交易明细</h2>
<div class="note">开仓价/平仓价均为IH合约当日收盘价，净盈亏=(平−开)×300</div>
<div class="scroll"><table><thead><tr><th>合约</th><th>开仓日</th><th>到期日</th><th>开仓价</th><th>平仓价</th><th>净盈亏</th></tr></thead><tbody>{trs}</tbody></table></div>
</div>

<div class="card">
<h2>方法论与数据说明</h2>
<ul>
<li>开仓日 = 上一合约到期日（第三个周五，节假日顺延）的次一交易日；平仓日 = 本合约到期日。</li>
<li>逐日盯市：每日浮盈 =（当日收盘价 − 开仓价）×300；到期按收盘价平仓结算。</li>
<li>最大回撤按每日权益曲线相对历史峰值计算（非仅结算点）。</li>
<li>未计手续费、滑点、保证金资金成本。IH期货手续费约0.23‱，36期双边影响有限。</li>
<li>数据源：新浪财经IH期货日线 + 上证50指数，经 AkShare 获取。合约代码IH+年月4位。</li>
</ul>
<div class="hl3"><b>风险提示：</b>期货到期平仓价用收盘价近似，实盘流动性冲击可能有偏差；期货逐日无负债结算，保证金占用与追保机制与期权卖方不同，回撤对账户的实际冲击需结合保证金比例评估。</div>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50期货IH_月度滚动回测_3年.html','w',encoding='utf-8').write(html)
print('written',len(html))
