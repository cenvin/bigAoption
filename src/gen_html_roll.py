# -*- coding: utf-8 -*-
import json
R=json.load(open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_roll.json'))
stats={}
for h in ['1','2','3']:
    rs=[r for r in R[h] if r['net'] is not None]
    cum=[];s=0
    for r in rs: s+=r['net']; cum.append(s)
    peak=cum[0];dd=[]
    for v in cum: peak=max(peak,v); dd.append(v-peak)
    win=sum(1 for r in rs if r['net']>0)
    stats[h]={'rs':rs,'cum':cum,'dd':dd,'total':cum[-1],'mdd':min(dd),'win':win,
              'cnt':len(rs),'ratio':cum[-1]/abs(min(dd)),'avg':round(cum[-1]/len(rs))}

# 按到期时间对齐的资金曲线: x轴=到期日(作为时间轴)
import datetime
def d(s): return datetime.date.fromisoformat(s)
all_dates=[d(r['E']) for h in ['1','2','3'] for r in stats[h]['rs']]
tmin=min(all_dates); tmax=max(all_dates)

def series_by_time(h):
    pts=[(d(r['E']),) for r in stats[h]['rs']]
    cum=[];s=0
    for r in stats[h]['rs']: s+=r['net']; cum.append((d(r['E']),s))
    return cum

w,hgt=1080,400; pl,pr,pt,pb=66,180,20,42; pw=w-pl-pr; ph=hgt-pt-pb
span=(tmax-tmin).days or 1
def X(dt): return pl+pw*(dt-tmin).days/span
allv=[v for h in ['1','2','3'] for _,v in series_by_time(h)]+[0]
vmin=min(allv);vmax=max(allv);rng=vmax-vmin or 1
def Y(v): return pt+ph*(vmax-v)/rng
cols={'1':'#d9363e','2':'#e8792b','3':'#3b6fd4'}
grid=''
for gv in [vmin,0,vmax,vmax/2]:
    gy=Y(gv)
    grid+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="#eceff3" stroke-dasharray="4 4"/>'
    grid+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#9ca3af">{gv:,.0f}</text>'
# 时间刻度
xl=''
import calendar
for yy,mm in [(2023,12),(2024,3),(2024,6),(2024,9),(2024,12),(2025,3),(2025,6),(2025,9),(2025,12),(2026,3),(2026,6),(2026,9),(2026,11)]:
    dt=datetime.date(yy,mm,15)
    if tmin<=dt<=tmax:
        x=X(dt)
        xl+=f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{hgt-pb}" stroke="#f3f4f6"/>'
        xl+=f'<text x="{x:.1f}" y="{hgt-pb+18}" text-anchor="middle" font-size="9.5" fill="#9ca3af">{yy%100}/{mm:02d}</text>'
lines=''
for hh in ['1','2','3']:
    ser=[(tmin,0)]+series_by_time(hh)
    pts=' '.join(f'{X(dt):.1f},{Y(v):.1f}' for dt,v in ser)
    lines+=f'<polyline points="{pts}" fill="none" stroke="{cols[hh]}" stroke-width="2.5" opacity="0.9"/>'
legend=''
labels={'1':'按月移仓(持1月)','2':'隔月移仓(持2月)','3':'隔两月移仓(持3月)'}
for i,hh in enumerate(['1','2','3']):
    ly=pt+12+i*28
    s=stats[hh]
    legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{cols[hh]}" stroke-width="3"/>'
    legend+=f'<text x="{w-pr+34}" y="{ly-3}" font-size="11" fill="#4b5563">{labels[hh]}</text>'
    legend+=f'<text x="{w-pr+34}" y="{ly+11}" font-size="10" fill="#9ca3af">{s["total"]:+,} / 回撤{abs(s["mdd"]):,.0f}</text>'
curve=f'<svg viewBox="0 0 {w} {hgt}" width="100%" style="display:block">{grid}{xl}{lines}{legend}</svg>'

# 对比表
rows=''
for hh in ['1','2','3']:
    s=stats[hh]
    best=' ← 收益/回撤最优' if hh=='3' else ''
    rows+=f'''<tr><td class="mono" style="font-weight:700;color:{cols[hh]}">{labels[hh]}{best}</td>
<td class="mono">{s['cnt']}</td><td class="mono" style="color:#d9363e;font-weight:600">{s['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{abs(s['mdd']):,.0f}</td><td class="mono">{s['win']}/{s['cnt']}</td>
<td class="mono">{s['avg']:+,}</td><td class="mono" style="font-weight:700;color:{'#d9363e' if s['ratio']>5 else '#374151'}">{s['ratio']:.2f}</td></tr>'''

# 逐节奏明细表(各列并排)
def mini_table(hh):
    s=stats[hh]; rows2=''
    for i,r in enumerate(s['rs']):
        v=r['net']; c='#d9363e' if v>0 else '#1a9c5b'
        rows2+=f'''<tr><td class="mono">{i+1:02d}</td><td class="mono">{r['od']}</td><td class="mono">{r['targ'][2:]}</td>
<td class="mono">{r['usedK']}</td><td class="mono">{r['prem']:.1f}</td><td class="mono">{r['ST']:.0f}</td>
<td class="mono" style="color:{c}">{v:+,.0f}</td></tr>'''
    return rows2
tables=''
for hh in ['1','2','3']:
    tables+=f'''<div class="card"><h2 style="color:{cols[hh]}">{labels[hh]} · 逐笔明细</h2>
<div class="note">累计 {stats[hh]['total']:+,} 元 · 回撤 {abs(stats[hh]['mdd']):,.0f} 元 · 胜率 {stats[hh]['win']}/{stats[hh]['cnt']}</div>
<table><thead><tr><th>#</th><th>开仓日</th><th>到期月</th><th>行权价</th><th>权利金</th><th>到期指数</th><th>净盈亏</th></tr></thead>
<tbody>{mini_table(hh)}</tbody></table></div>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50三档P 移仓节奏对比（3年）</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1160px;margin:0 auto}}
h1{{font-size:25px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11.5px;padding:10px 8px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:9px 8px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:7px 0}}
.hl{{background:#f0f5ff;border-left:3px solid #3b6fd4;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
</style></head><body><div class="wrap">

<h1>上证50三档实值Put · 移仓节奏对比</h1>
<div class="sub">回测区间 2023-12 → 2026-11（3年）　|　标的：上证50指数　|　行权价：开仓日指数上方第3档　|　1手·持有到期后次日开新仓</div>

<div class="card">
<h2>三种移仓节奏总览</h2>
<div class="note">单仓位滚动：每次持有到期结算后，次日才开下一仓（无重叠持仓）。三种节奏交易次数不同但覆盖同一3年区间。</div>
<table><thead><tr><th>节奏</th><th>交易次数</th><th>3年累计收益</th><th>最大回撤</th><th>胜率</th><th>单笔均值</th><th>收益/回撤比</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>

<div class="card">
<h2>资金曲线对比（按到期时间对齐）</h2>
<div class="note">横轴为时间，纵轴为累计盈亏。三条曲线覆盖同一3年，交易频率不同</div>
{curve}
</div>

<div class="card">
<h2>核心结论</h2>
<ul>
<li><b>隔两月移仓综合最优：</b>累计 +73,317 元，最大回撤仅 9,655 元（三种中最小），收益/回撤比 <b>7.59</b>，远超按月（3.60）和隔月（3.43）。用更少的交易次数（12次 vs 36次）拿到相近收益，且回撤大幅降低。</li>
<li><b>按月移仓绝对收益最高但效率最低：</b>+78,585 元略高于隔两月，但要操作36次、承担21,854元回撤。多做的24次交易只多赚5,268元，性价比明显不足。</li>
<li><b>隔月移仓是三者中最差的平衡点：</b>累计 +65,166 元最低，回撤18,995元，收益/回撤比3.43，不如按月也不如隔两月——处于"高不成低不就"的中间地带。</li>
<li><b>为什么长周期更稳：</b>持有3个月能获得更厚的时间价值衰减（权利金更高），同时"过滤"掉月度级别的短期波动。三档实值+长周期，相当于用更宽的缓冲垫吸收阶段性下跌，回撤自然更小。</li>
<li><b>代价是胜率下降：</b>按月胜率24/36（67%）→ 隔两月9/12（75%）其实不降反升；但单笔波动更大（长周期累计涨跌更充分），需要更强的持仓定力。</li>
</ul>
<div class="hl"><b>关键洞察：</b>在这个标的、这个档位、这三年行情下，<b>降低交易频率反而提升了风险调整后收益</b>。这与"勤移仓择时"的直觉相反——因为卖实值Put赚的是时间价值，拉长单笔期限能让theta衰减更充分，同时避免在震荡中被反复止损/承受多次月度回撤。隔两月移仓以1/3的操作次数实现了94%的按月收益，且回撤只有其44%。</div>
<div class="hl2"><b>使用建议：</b>若追求稳健与低回撤，选<b>隔两月移仓</b>（持3个月）；若追求绝对收益且不介意频繁操作，选按月。需注意：长周期策略在趋势性下跌行情中，单笔亏损会更大且无法快速止损，本结论建立在过去3年指数整体上行的背景下。</div>
</div>
{tables}
<div class="card">
<h2>数据说明</h2>
<ul>
<li>行权价网格：≤2500取25点、>2500取50点；三档实值=开仓指数上方第3个行权价。个别合约数据源缺失时取相邻有价合约。</li>
<li>权利金取开仓日收盘价，到期盈亏=权利金−max(K−S_T,0)，×100元/点；到期结算价以指数收盘价近似。</li>
<li>未计手续费、保证金成本与滑点；三种节奏均为单仓位（无重叠），覆盖同一3年区间但交易次数不同。</li>
<li>数据源：新浪财经HO期权日线 + 上证50指数，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50三档P_移仓节奏对比_3年.html','w',encoding='utf-8').write(html)
print('written bytes',len(html))
