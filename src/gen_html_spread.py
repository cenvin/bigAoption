# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
recs=json.load(open(base+'data_spread.json'))
summ=json.load(open(base+'summary_spread.json'))
n=len(recs)
names=['裸卖','买1档虚值','买3档虚值','买5档虚值']
cols={'裸卖':'#d9363e','买1档虚值':'#3b6fd4','买3档虚值':'#e8792b','买5档虚值':'#c9a227'}
labels={'裸卖':'裸卖3档实值P(基准)','买1档虚值':'卖3实值+买1虚值','买3档虚值':'卖3实值+买3虚值','买5档虚值':'卖3实值+买5虚值'}

# 成本与宽度
cost={}; width={}
for name in names[1:]:
    cb=[r['legs'][name]['prem_b'] for r in recs if name in r.get('legs',{}) and r['legs'][name]['prem_b'] is not None]
    wd=[r['Ks']-r['legs'][name]['Kb'] for r in recs if name in r.get('legs',{}) and r['legs'][name]['Kb']]
    cost[name]={'avg':sum(cb)/len(cb),'total':sum(cb)*100}
    width[name]=sum(wd)/len(wd)

# 资金曲线
w,h=1080,410; pl,pr,pt,pb=66,185,20,42; pw=w-pl-pr; ph=h-pt-pb
allv=[v for name in names for v in summ[name]['cum']]+[0]
vmin=min(allv);vmax=max(allv);rng=vmax-vmin or 1
def X(i): return pl+pw*i/(n-1)
def Y(v): return pt+ph*(vmax-v)/rng
grid=''
for gv in [vmin,0,vmax,vmax/2]:
    gy=Y(gv)
    grid+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="#eceff3" stroke-dasharray="4 4"/>'
    grid+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#9ca3af">{gv:,.0f}</text>'
xl=''
for i,r in enumerate(recs):
    if i%5==0 or i==n-1:
        xl+=f'<text x="{X(i):.1f}" y="{h-pb+18}" text-anchor="middle" font-size="9.5" fill="#9ca3af">{r["ym"][2:4]}/{r["ym"][4:]}</text>'
lines=''
for name in names:
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(summ[name]['cum']))
    dash=' stroke-dasharray="6 3"' if name!='裸卖' else ''
    lines+=f'<polyline points="{pts}" fill="none" stroke="{cols[name]}" stroke-width="2.5" opacity="0.9"{dash}/>'
legend=''
for i,name in enumerate(names):
    ly=pt+14+i*30; s=summ[name]
    legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{cols[name]}" stroke-width="3"/>'
    legend+=f'<text x="{w-pr+34}" y="{ly-3}" font-size="11" fill="#4b5563">{labels[name]}</text>'
    legend+=f'<text x="{w-pr+34}" y="{ly+11}" font-size="10" fill="#9ca3af">{s["total"]:+,} / 回撤{abs(s["mdd"]):,.0f}</text>'
curve=f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{xl}{lines}{legend}</svg>'

# 汇总表
rows=''
for name in names:
    s=summ[name]
    if name=='裸卖':
        coststr='—'; wstr='—'
    else:
        coststr=f'{cost[name]["avg"]:.1f}点 / {cost[name]["total"]:,.0f}元'
        wstr=f'~{width[name]:.0f}点'
    tag=' (基准)' if name=='裸卖' else (' ← 指定策略' if name=='买5档虚值' else '')
    rows+=f'''<tr><td class="mono" style="font-weight:700;color:{cols[name]}">{labels[name]}{tag}</td>
<td class="mono">{wstr}</td><td class="mono">{coststr}</td>
<td class="mono" style="color:#d9363e;font-weight:600">{s['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{abs(s['mdd']):,.0f}</td><td class="mono">{s['win']}/{n}</td>
<td class="mono" style="font-weight:700;color:{'#d9363e' if s['ratio']>=3 else '#374151'}">{s['ratio']:.2f}</td>
<td class="mono" style="color:#1a9c5b">{s['worst']:,.0f}</td></tr>'''

# 暴跌月份保护效果对比
crisis=[r for r in recs if r['ym'] in ['202312','202406','202409','202603','202610']]
crisis_rows=''
for r in crisis:
    cells=''
    for name in names:
        v=r['pnl'][name]; c='#d9363e' if v>0 else '#1a9c5b'
        cells+=f'<td class="mono" style="color:{c}">{v:+,.0f}</td>'
    crisis_rows+=f'''<tr><td class="mono">{r['ym']}</td><td class="mono">{r['S']:.0f}</td><td class="mono">{r['ST']:.0f}</td><td class="mono">{r['S']-r['ST']:.0f}</td>{cells}</tr>'''

# 买5档逐月明细
d5=''; cum=[];s=0
for i,r in enumerate(recs):
    v=r['pnl']['买5档虚值']; s+=v; cum.append(s)
    c='#d9363e' if v>0 else '#1a9c5b'
    triggered='触发' if r.get('legs',{}).get('买5档虚值',{}).get('Kb',0) and r['legs']['买5档虚值']['Kb']>r['ST'] else '未触发'
    d5+=f'''<tr><td class="mono">{i+1:02d}</td><td class="mono">{r['ym']}</td>
<td class="mono">{r['S']:.0f}</td><td class="mono">{r['Ks']}</td><td class="mono">{r['prem_s']:.1f}</td>
<td class="mono">{r.get('legs',{}).get('买5档虚值',{}).get('Kb','-')}</td>
<td class="mono">{r.get('legs',{}).get('买5档虚值',{}).get('prem_b',0) or 0:.1f}</td>
<td class="mono">{r['ST']:.0f}</td><td class="sm">{triggered}</td>
<td class="mono" style="color:{c};font-weight:600">{v:+,.0f}</td>
<td class="mono" style="color:{c}">{cum[i]:+,.0f}</td></tr>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>垂直价差回测 - 卖3档实值P买5档虚值P</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1180px;margin:0 auto}}
h1{{font-size:25px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11px;padding:9px 6px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:8px 6px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:10.5px;color:#6b7280}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:7px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
</style></head><body><div class="wrap">

<h1>上证50 · 垂直价差策略回测（卖3档实值P + 买虚值P）</h1>
<div class="sub">回测区间 2023-12 → 2026-11（3年·36期）　|　按月移仓·到期次日开仓　|　卖腿固定3档实值Put　|　1手·持有到期　|　合约乘数 100元/点</div>

<div class="card">
<h2>四种配置对比</h2>
<div class="note">同一卖腿（3档实值P），叠加不同距离的买入保护腿。价差宽度=卖腿行权价−买腿行权价，越宽保护越远、成本越低</div>
<table><thead><tr><th>配置</th><th>平均价差宽度</th><th>买腿成本(单期/累计)</th><th>3年累计收益</th><th>最大回撤</th><th>胜率</th><th>收益/回撤比</th><th>最差单月</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>

<div class="card">
<h2>资金曲线对比</h2>
<div class="note">裸卖(红实线) vs 三种垂直价差(虚线)。买1档成本最高、曲线最低但最平滑</div>
{curve}
</div>

<div class="card">
<h2>暴跌月份：保护腿到底有没有用？</h2>
<div class="note">选取5个显著下跌月，对比四种配置的当月盈亏（元）</div>
<table><thead><tr><th>合约月</th><th>开仓指数</th><th>到期指数</th><th>跌幅(点)</th><th>裸卖</th><th>买1虚值</th><th>买3虚值</th><th>买5虚值</th></tr></thead>
<tbody>{crisis_rows}</tbody></table>
<div class="hl"><b>反直觉发现：</b>在2026年3月（跌171点，全期最惨），买5档虚值竟亏 <b>−16,934元</b>，比裸卖的 −16,574元还多。原因：该期保护行权价在2850，而指数跌到2884就到期了——<b>保护腿没触发，权利金白付</b>。价差太宽（平均292点）时，保护形同虚设。</div>
</div>

<div class="card">
<h2>核心结论</h2>
<ul>
<li><b>用户指定策略（卖3实值+买5虚值）不划算：</b>累计收益从裸卖的 +78,585 降到 +63,514（少赚15,071元），但最大回撤没降反升（21,854→22,396），收益/回撤比从3.60降到2.84。<b>花了成本却没买到保护</b>。</li>
<li><b>问题根源是价差太宽：</b>3档实值与5档虚值平均相距292点（最高350点），而过去3年单月最大跌幅仅171点。保护腿大部分时间处于深度虚值，从不触发赔付，纯粹消耗权利金（累计付出22,320元）。</li>
<li><b>买1档虚值保护最有效但太贵：</b>价差宽度仅129点，暴跌月亏损被压到−5,000以内（最差单月−5,400 vs 裸卖−16,574），回撤降到18,310。但权利金成本高达累计148,540元，吃掉绝大部分利润，累计只剩+19,994，收益/回撤比1.09。</li>
<li><b>买3档虚值是折中：</b>成本55,620元，累计+54,823，回撤21,586，收益/回撤比2.54。保护效果有限（跌幅超213点才触发），性价比仍不如裸卖。</li>
<li><b>本质：垂直价差是"用收益换确定性"：</b>买腿越近，尾部亏损越小但收益越低。三条虚线都低于裸卖红线——<b>在指数整体上行、暴跌不 frequent 的行情里，买保护是负期望的</b>。</li>
</ul>
<div class="hl3"><b>关键判断：</b>垂直价差的性价比取决于<b>价差宽度与标的波动的匹配</b>。5档虚值太远（292点 width > 171点最大跌幅），保护从未兑现；1档虚值太近（成本吃掉利润）。若要真正控制尾部风险，应该选<b>价差宽度略大于典型单月跌幅</b>的档位（本例约150-200点，即买1~2档虚值），而非盲目买最深的虚值。</div>
<div class="hl2"><b>为何裸卖仍最优：</b>过去3年上证50没有出现超过卖腿行权价（指数上方第3档，约100-150点）的持续暴跌，时间价值衰减完全主导。买保护的价值只有在"尾部风险真实发生"时才体现——这需要更长的历史（如2015/2018）或更极端的行情来验证。</div>
</div>

<div class="card">
<h2>买5档虚值 逐月明细（用户指定策略）</h2>
<div class="note">累计 {summ['买5档虚值']['total']:+,} 元 · 回撤 {abs(summ['买5档虚值']['mdd']):,.0f} 元 · 胜率 {summ['买5档虚值']['win']}/36 · "触发"=到期指数低于买腿行权价（保护兑现）</div>
<table><thead><tr><th>#</th><th>合约月</th><th>开仓指数</th><th>卖腿K</th><th>卖腿权利金</th><th>买腿K(5虚)</th><th>买腿权利金</th><th>到期指数</th><th>保护状态</th><th>净盈亏</th><th>累计</th></tr></thead>
<tbody>{d5}</tbody></table>
</div>

<div class="card">
<h2>数据说明</h2>
<ul>
<li>卖腿=大于开仓指数的第3个行权价；买腿=小于开仓指数的第1/3/5个行权价。网格：≤2500取25点、>2500取50点。</li>
<li>组合到期盈亏 =（卖腿权利金−买腿权利金）−（卖腿赔付−买腿赔付），×100元/点。买腿赔付=max(买腿K−到期指数,0)。</li>
<li>权利金取开仓日收盘价，个别缺失合约取相邻有价合约；到期结算价以指数收盘价近似。</li>
<li>未计手续费、保证金成本与滑点，为毛收益；数据源：新浪财经HO期权日线 + 上证50指数，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/垂直价差_卖3实值P买5虚值P_3年.html','w',encoding='utf-8').write(html)
print('written bytes',len(html))
