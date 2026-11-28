# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
recs=json.load(open(base+'data_p5_hs300.json'))
summ=json.load(open(base+'summary_p5_hs300.json' if False else base+'summary_p5_hs300.json'))
sum50=json.load(open(base+'summary_p5.json'))
n=len(recs)
S={int(k):v for k,v in summ.items()}
S50={int(k):v for k,v in sum50.items()}
cols={1:'#d9363e',2:'#e8792b',3:'#c9a227',4:'#2e8b9e',5:'#3b6fd4'}

# 资金曲线
w,h=1080,400; pl,pr,pt,pb=66,175,20,42; pw=w-pl-pr; ph=h-pt-pb
allv=[v for d in S for v in S[d]['cum']]+[0]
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
for d in range(1,6):
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(S[d]['cum']))
    lines+=f'<polyline points="{pts}" fill="none" stroke="{cols[d]}" stroke-width="2.5" opacity="0.9"/>'
legend=''
for d in range(1,6):
    ly=pt+10+d*26
    legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{cols[d]}" stroke-width="3"/>'
    legend+=f'<text x="{w-pr+34}" y="{ly+4}" font-size="11.5" fill="#4b5563">{d}档 <tspan fill="#9ca3af">({S[d]["total"]:+,})</tspan></text>'
curve=f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{lines}{xl}{legend}</svg>'

# 双标的对比表
rows=''
for d in range(1,6):
    s=S[d]; s5=S50[d]
    rows+=f'''<tr><td class="mono" style="font-weight:700">{d}档</td>
<td class="mono" style="color:#d9363e">{s['total']:+,}</td><td class="mono" style="color:#1a9c5b">-{s['mdd']:,.0f}</td>
<td class="mono">{s['win']}/36</td><td class="mono" style="font-weight:600;color:{'#d9363e' if s['ratio']>=1 else '#1a9c5b'}">{s['ratio']:.2f}</td>
<td class="mono">{s['prem']:.0f}</td>
<td style="border-left:2px solid #e5e7eb" class="mono" style="color:#d9363e">{s5['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{s5['mdd']:,.0f}</td><td class="mono" style="font-weight:600;color:#d9363e">{s5['ratio']:.2f}</td></tr>'''

# 收益回撤双柱
w2,h2=1080,300; pl2=60; pw2=740
maxv=max(S[d]['total'] for d in S); maxdd=max(S[d]['mdd'] for d in S)
bars=''
for d in range(1,6):
    bx=pl2+(d-1)*150
    th=180*S[d]['total']/maxv; dh=180*S[d]['mdd']/maxdd
    bars+=f'<rect x="{bx+15}" y="{210-th:.1f}" width="42" height="{th:.1f}" fill="{cols[d]}" rx="3"/>'
    bars+=f'<text x="{bx+36}" y="{204-th:.1f}" text-anchor="middle" font-size="10.5" fill="#d9363e">{S[d]["total"]:+,}</text>'
    bars+=f'<rect x="{bx+62}" y="{210-dh:.1f}" width="42" height="{dh:.1f}" fill="{cols[d]}" opacity="0.45" rx="3"/>'
    bars+=f'<text x="{bx+83}" y="{204-dh:.1f}" text-anchor="middle" font-size="10.5" fill="#1a9c5b">{S[d]["mdd"]:,.0f}</text>'
    bars+=f'<text x="{bx+50}" y="235" text-anchor="middle" font-size="12" fill="#374151" font-weight="600">{d}档</text>'
    bars+=f'<text x="{bx+50}" y="252" text-anchor="middle" font-size="10" fill="#9ca3af">权利金{S[d]["prem"]:.0f}点</text>'
bars_svg=f'''<svg viewBox="0 0 {w2} {h2}" width="100%" style="display:block">
<line x1="{pl2}" y1="210" x2="{pl2+pw2+80}" y2="210" stroke="#e5e7eb"/>{bars}
<rect x="{pl2+840}" y="40" width="12" height="12" fill="#d9363e" rx="2"/><text x="{pl2+858}" y="51" font-size="11" fill="#6b7280">累计收益</text>
<rect x="{pl2+840}" y="62" width="12" height="12" fill="#1a9c5b" opacity="0.45" rx="2"/><text x="{pl2+858}" y="73" font-size="11" fill="#6b7280">最大回撤</text></svg>'''

# 5档逐月
detail=''; cumd=[];s=0
for i,r in enumerate(recs):
    v=r['net']['5']; s+=v; cumd.append(s)
    c='#d9363e' if v>0 else '#1a9c5b'
    detail+=f'''<tr><td class="mono">{i+1:02d}</td><td class="mono">{r['ym']}</td>
<td class="mono">{r['S']:.0f}</td><td class="mono">{r['K']['5']}</td><td class="mono">{r['prem']['5']:.1f}</td>
<td class="mono">{r['ST']:.0f}</td><td class="mono" style="color:{c};font-weight:600">{v:+,.0f}</td>
<td class="mono" style="color:{c}">{cumd[i]:+,.0f}</td></tr>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>沪深300股指期权 实值Put 1-5档对比（3年）</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1160px;margin:0 auto}}
h1{{font-size:25px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11px;padding:9px 6px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:8px 6px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}
.gh{{background:#f3f5f8;color:#374151;font-weight:700;text-align:center;font-size:11.5px}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:7px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
</style></head><body><div class="wrap">

<h1>沪深300股指期权 · 实值Put 1–5档对比</h1>
<div class="sub">回测区间 2023-12 → 2026-11（3年·36期）　|　到期次日开仓　|　1手/月·持有到期　|　标的：沪深300指数(000300)　|　合约乘数 100 元/点</div>

<div class="card">
<h2>五档总览 + 与上证50对比</h2>
<div class="note">沪深300期权(IO) vs 上证50期权(HO)，同为卖实值Put、同期口径</div>
<table><thead>
<tr><th rowspan="2">档位</th><th colspan="5" class="gh">沪深300 (IO)</th><th colspan="3" class="gh">上证50 (HO)</th></tr>
<tr><th>累计收益</th><th>最大回撤</th><th>胜率</th><th>收益/回撤</th><th>权利金</th><th>累计收益</th><th>最大回撤</th><th>收益/回撤</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>

<div class="card">
<h2>沪深300 五档资金曲线</h2>
<div class="note">深档(4/5档)后期领跑，但全程波动更剧烈</div>
{curve}
</div>

<div class="card">
<h2>收益 vs 回撤（沪深300）</h2>
<div class="note">实心=累计收益，浅色=最大回撤</div>
{bars_svg}
</div>

<div class="card">
<h2>核心结论</h2>
<ul>
<li><b>与上证50完全相反的档位特征：</b>沪深300收益随档位加深<b>单调递增</b>——1档+4.9万 → 5档+12.1万，5档最优；而上证50是3档见顶、5档崩塌。</li>
<li><b>但回撤代价高昂：</b>沪深300五档回撤普遍在5-7.4万（上证50仅1.8-2.3万），收益/回撤比只有0.99~1.64，远低于上证50的2.08~3.69。<b>同样1手，沪深300的风险敞口是上证50的2-3倍。</b></li>
<li><b>为什么深档在沪深300更赚：</b>过去3年沪深300指数点位更高（4900 vs 上证50的2800）、权利金更厚（5档265点 vs 212点），且2024年9月那波大涨（沪深300弹性更大）让深档Put卖方赚到更厚的绝对权利金。</li>
<li><b>胜率都不高：</b>沪深300各档胜率20-24/36，低于上证50的22-28/36，说明沪深300波动更大、方向判断更容易出错。</li>
<li><b>性价比排序：</b>沪深300内部5档最优（比1.64），但仍显著低于上证50任意档。若目标是"收益/回撤比"，上证50明显更优；若追求绝对收益且能承受大回撤，沪深300深档可选。</li>
</ul>
<div class="hl"><b>两标的对比的关键洞察：</b>同样"卖实值Put"，上证50收益/回撤比3-4，沪深300仅1-1.6。差异来自两点——①沪深300指数点位高、1手合约的名义敞口大（4900点×100 vs 2800点×100），绝对盈亏被放大；②沪深300过去3年波动更剧烈（2024年9月暴涨、2025-2026震荡），卖方更容易遭遇深跌赔付。这说明<b>策略的风险收益特性高度依赖标的选择</b>。</div>
<div class="hl2"><b>实操建议：</b>若在这两个标的间选择，<b>上证50的2-3档</b>是更稳健的选择（收益/回撤比3.5+，回撤2万内）；沪深300适合风险偏好更高、追求绝对收益的账户，优先考虑5档但需准备承受7万级回撤。</div>
</div>

<div class="card">
<h2>沪深300 5档逐月明细（该标的收益最高档）</h2>
<div class="note">累计 {S[5]['total']:+,} 元 · 回撤 {S[5]['mdd']:,.0f} 元 · 胜率 {S[5]['win']}/36</div>
<table><thead><tr><th>#</th><th>合约月</th><th>开仓指数</th><th>行权价</th><th>权利金</th><th>到期指数</th><th>净盈亏</th><th>累计</th></tr></thead>
<tbody>{detail}</tbody></table>
</div>

<div class="card">
<h2>数据说明</h2>
<ul>
<li>行权价网格：≤2500取25点、>2500取50点；实值Put第d档=大于开仓指数的第d个行权价。个别数据源缺失的档位自动取相邻有价合约。</li>
<li>权利金取开仓日收盘价，到期盈亏=权利金−max(K−S_T,0)，×100元/点；到期结算价以指数收盘价近似。</li>
<li>未计手续费、保证金成本与滑点；数据源：新浪财经IO期权日线 + 沪深300指数，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/沪深300股指期权_实值Put五档对比_3年.html','w',encoding='utf-8').write(html)
print('written bytes',len(html))
