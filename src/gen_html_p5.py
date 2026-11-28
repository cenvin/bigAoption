# -*- coding: utf-8 -*-
import json
recs=json.load(open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data_p5.json'))
summ=json.load(open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/summary_p5.json'))
n=len(recs)
S={int(k):v for k,v in summ.items()}
cols={1:'#d9363e',2:'#e8792b',3:'#c9a227',4:'#2e8b9e',5:'#3b6fd4'}

# 资金曲线
w,h=1080,400; pl,pr,pt,pb=66,170,20,42; pw=w-pl-pr; ph=h-pt-pb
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

# 收益vs回撤 双柱图
w2,h2=1080,300; pl2=60; pw2=740
maxv=max(S[d]['total'] for d in S); maxdd=max(S[d]['mdd'] for d in S)
bars=''
for d in range(1,6):
    bx=pl2+(d-1)*150
    bh=(pw2/5)*0.5
    th=180*S[d]['total']/maxv; dh=180*S[d]['mdd']/maxdd
    bars+=f'<rect x="{bx+15}" y="{210-th:.1f}" width="42" height="{th:.1f}" fill="{cols[d]}" rx="3"/>'
    bars+=f'<text x="{bx+36}" y="{204-th:.1f}" text-anchor="middle" font-size="10.5" fill="#d9363e">{S[d]["total"]:+,}</text>'
    bars+=f'<rect x="{bx+62}" y="{210-dh:.1f}" width="42" height="{dh:.1f}" fill="{cols[d]}" opacity="0.45" rx="3"/>'
    bars+=f'<text x="{bx+83}" y="{204-dh:.1f}" text-anchor="middle" font-size="10.5" fill="#1a9c5b">{S[d]["mdd"]:,.0f}</text>'
    bars+=f'<text x="{bx+50}" y="235" text-anchor="middle" font-size="12" fill="#374151" font-weight="600">{d}档</text>'
    bars+=f'<text x="{bx+50}" y="252" text-anchor="middle" font-size="10" fill="#9ca3af">权利金{S[d]["prem"]:.0f}点</text>'
bars_svg=f'''<svg viewBox="0 0 {w2} {h2}" width="100%" style="display:block">
<line x1="{pl2}" y1="210" x2="{pl2+pw2+80}" y2="210" stroke="#e5e7eb"/>
{bars}
<rect x="{pl2+840}" y="40" width="12" height="12" fill="#d9363e" rx="2"/><text x="{pl2+858}" y="51" font-size="11" fill="#6b7280">3年累计收益</text>
<rect x="{pl2+840}" y="62" width="12" height="12" fill="#1a9c5b" opacity="0.45" rx="2"/><text x="{pl2+858}" y="73" font-size="11" fill="#6b7280">最大回撤</text>
</svg>'''

# 汇总表
rows=''
for d in range(1,6):
    s=S[d]
    c='#d9363e' if s['ratio']>=3.5 else ('#c9a227' if s['ratio']>=3 else '#1a9c5b')
    tag=' ← 最优' if d==3 else ''
    rows+=f'''<tr><td class="mono" style="font-weight:700">{d}档{tag}</td>
<td class="mono" style="color:#d9363e;font-weight:600">{s['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{s['mdd']:,.0f}</td>
<td class="mono">{s['win']}/36</td><td class="mono">{s['avg']:+,}</td>
<td class="mono">{s['prem']:.1f}</td>
<td class="mono" style="color:{c};font-weight:700">{s['ratio']:.2f}</td></tr>'''

# 3档逐月明细
detail=''; cumd=[];s=0
for i,r in enumerate(recs):
    v=r['net']['3']; s+=v; cumd.append(s)
    c='#d9363e' if v>0 else '#1a9c5b'
    detail+=f'''<tr><td class="mono">{i+1:02d}</td><td class="mono">{r['ym']}</td>
<td class="mono">{r['S']:.0f}</td><td class="mono">{r['K']['3']}</td><td class="mono">{r['prem']['3']:.1f}</td>
<td class="mono">{r['ST']:.0f}</td><td class="mono" style="color:{c};font-weight:600">{v:+,.0f}</td>
<td class="mono" style="color:{c}">{cumd[i]:+,.0f}</td></tr>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>实值Put 1-5档对比回测（3年）</title>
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
.hl{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
</style></head><body><div class="wrap">

<h1>上证50股指期权 · 实值Put 1–5档对比</h1>
<div class="sub">回测区间 2023-12 → 2026-11（3年·36期）　|　到期次日开仓　|　1手/月·持有到期　|　行权价随指数分档（≤2500取25点、>2500取50点）</div>

<div class="card">
<h2>五档对比总表</h2>
<div class="note">档位越深=行权价越高=实值程度越深；权利金越厚但赔付门槛也越高</div>
<table><thead><tr><th>档位</th><th>3年累计收益</th><th>最大回撤</th><th>胜率</th><th>月均收益</th><th>平均权利金(点)</th><th>收益/回撤比</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>

<div class="card">
<h2>五档资金曲线叠加</h2>
<div class="note">3档（黄）后期反超并领跑；5档（蓝）始终落后</div>
{curve}
</div>

<div class="card">
<h2>收益 vs 回撤</h2>
<div class="note">实心=累计收益，浅色=最大回撤；同档对比</div>
{bars_svg}
</div>

<div class="card">
<h2>核心结论</h2>
<ul>
<li><b>3档是甜蜜点：</b>累计收益最高（+78,585元），收益/回撤比3.60，胜率24/36。相比1档多赚11,376元，回撤仅多3,661元。</li>
<li><b>收益呈倒U型：</b>从1档到3档收益递增（6.7万→7.9万），但4档开始回落（7.6万），5档大幅下滑至4.9万。实值太深反而拖累——权利金虽厚（5档平均212点 vs 1档65点），但高行权价意味着到期被行权赔付概率大增，侵蚀净收益。</li>
<li><b>回撤随档位单调放大：</b>1档18,193 → 5档23,314元。档位越深，单月潜在赔付越大，尾部风险越高。</li>
<li><b>胜率随档位递减：</b>1档28/36 → 5档22/36。浅档更容易在指数小幅波动时全身而退，深档需要指数持续上涨才能不赔付。</li>
<li><b>性价比排序：</b>1档（3.69）≈ 3档（3.60）> 2档（3.53）> 4档（3.56）>> 5档（2.08）。若只看收益/回撤比，1档与3档接近；若要绝对收益，选3档。</li>
</ul>
<div class="hl"><b>为何5档崩了：</b>2024年9月（指数跌到2233）和2026年3月（跌到2884）这类深跌月，3档赔付尚可承受，但5档因行权价高出指数200-250点，单次赔付可达权利金的数倍，把前期厚权利金积累的利润大量回吐。</div>
<div class="hl2"><b>实操建议：</b>在卖实值Put上，<b>2-3档是均衡区间</b>——既有可观权利金，又不至于承担过重的方向性赔付。1档胜率高但收益天花板低；4-5档属于"高权利金陷阱"，除非对标的单边上涨有强判断，否则不建议。</div>
</div>

<div class="card">
<h2>3档逐月明细（推荐档位）</h2>
<div class="note">累计 {S[3]['total']:+,} 元 · 回撤 {S[3]['mdd']:,.0f} 元 · 胜率 {S[3]['win']}/36</div>
<table><thead><tr><th>#</th><th>合约月</th><th>开仓指数</th><th>行权价</th><th>权利金</th><th>到期指数</th><th>净盈亏</th><th>累计</th></tr></thead>
<tbody>{detail}</tbody></table>
</div>

<div class="card">
<h2>数据说明</h2>
<ul>
<li>行权价网格按交易所规则：指数&lt;2500取25点档、≥2500取50点档；实值Put第d档=大于开仓指数S的第d个行权价。</li>
<li>权利金取开仓日收盘价，到期盈亏=权利金−max(K−S_T,0)，×100元/点；到期结算价以指数收盘价近似。</li>
<li>未计手续费、保证金成本与滑点，为毛收益；数据源：新浪财经HO期权日线 + 上证50指数，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50股指期权_实值Put五档对比_3年.html','w',encoding='utf-8').write(html)
print('written bytes',len(html))
