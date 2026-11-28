# -*- coding: utf-8 -*-
import json
d=json.load(open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data12.json'))
names=d['strats']; recs=d['records']; n=len(recs)

def calc(name):
    vals=[r['pnl'][name] for r in recs]
    cum=[]; s=0
    for v in vals: s+=v; cum.append(s)
    peak=cum[0]; dd=[]
    for v in cum: peak=max(peak,v); dd.append(v-peak)
    mdd=min(dd)
    win=sum(1 for v in vals if v>0)
    return {'vals':vals,'cum':cum,'dd':dd,'total':cum[-1],'mdd':mdd,'win':win,
            'ratio':cum[-1]/abs(mdd) if mdd else 0,'avg':round(cum[-1]/n)}
S={name:calc(name) for name in names}

# 排序: 按收益/回撤比
ranked=sorted(names,key=lambda x:S[x]['ratio'],reverse=True)

# ---- 对比矩阵表 ----
def cell(v, mdd=False):
    if mdd:
        return f'<td class="mono" style="color:#1a9c5b">{v:,.0f}</td>'
    c='#d9363e' if v>0 else '#1a9c5b'
    return f'<td class="mono" style="color:{c};font-weight:600">{v:+,.0f}</td>'

matrix=''
for opt,optname in [('P','Put (认沽)'),('C','Call (认购)')]:
    for direction,label in [('itm','实值'),('otm','虚值')]:
        matrix+=f'<tr class="group"><td colspan="7">{optname} · {label}</td></tr>'
        for dnum in [1,2,3]:
            name=f'{label}{opt}{dnum}档'; s=S[name]
            matrix+=f'''<tr><td class="mono">{name}</td>{cell(s['total'])}{cell(s['mdd'],True)}
<td class="mono">{s['win']}/36</td><td class="mono">{s['avg']:+,}</td>
<td class="mono" style="color:{'#d9363e' if s['ratio']>=1 else '#1a9c5b'};font-weight:600">{s['ratio']:.2f}</td>
<td class="mono">{s['vals'][27]:+,}</td></tr>'''

# ---- 多策略资金曲线 (前6名 + 全部16色) ----
colors=['#d9363e','#e8792b','#c9a227','#1a9c5b','#2e8b9e','#3b6fd4','#7c5cbf','#b0568a',
        '#8a8f98','#c0553f','#5a9e6f','#4a7fb5','#9a7bb8','#c99a4a','#6fae9e','#a05a7a']
w,h=1080,380; pl,pr,pt,pb=66,150,20,42; pw=w-pl-pr; ph=h-pt-pb
allv=[v for name in names for v in S[name]['cum']]+[0]
vmin=min(allv);vmax=max(allv);rng=vmax-vmin or 1
def X(i): return pl+pw*i/(n-1)
def Y(v): return pt+ph*(vmax-v)/rng
grid=''
for gv in [vmin,0,vmax, vmax/2, vmin/2]:
    gy=Y(gv)
    grid+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="#eceff3" stroke-width="1" stroke-dasharray="4 4"/>'
    grid+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#9ca3af">{gv:,.0f}</text>'
xl=''
for i,r in enumerate(recs):
    if i%5==0 or i==n-1:
        xl+=f'<text x="{X(i):.1f}" y="{h-pb+18}" text-anchor="middle" font-size="9.5" fill="#9ca3af">{r["ym"][2:4]}/{r["ym"][4:]}</text>'
lines=''
for idx,name in enumerate(names):
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(S[name]['cum']))
    lines+=f'<polyline points="{pts}" fill="none" stroke="{colors[idx]}" stroke-width="2" opacity="0.85"/>'
legend=''
for idx,name in enumerate(ranked):
    ly=pt+8+idx*20
    legend+=f'<line x1="{w-pr+8}" y1="{ly:.1f}" x2="{w-pr+28}" y2="{ly:.1f}" stroke="{colors[names.index(name)]}" stroke-width="2.5"/>'
    legend+=f'<text x="{w-pr+34}" y="{ly+4:.1f}" font-size="11" fill="#4b5563">{name} <tspan fill="#9ca3af">({S[name]["total"]:+,})</tspan></text>'
curve_svg=f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{lines}{xl}{legend}</svg>'

# ---- 回撤对比条形 (最深回撤) ----
w2,h2=1080,340; pl2=110; barX=pl2; barMax=680
ddrows=''
ddmax=max(abs(S[name]['mdd']) for name in names)
for idx,name in enumerate(ranked):
    v=abs(S[name]['mdd']); y=16+idx*26
    bw=barMax*v/ddmax
    c=colors[names.index(name)]
    ddrows+=f'<text x="{pl2-10}" y="{y+12}" text-anchor="end" font-size="11" fill="#4b5563">{name}</text>'
    ddrows+=f'<rect x="{barX}" y="{y}" width="{bw:.1f}" height="17" fill="{c}" opacity="0.8" rx="3"/>'
    ddrows+=f'<text x="{barX+bw+8:.1f}" y="{y+13}" font-size="10.5" fill="#6b7280">{v:,.0f}</text>'
dd_svg=f'<svg viewBox="0 0 {w2} {h2}" width="100%" style="display:block">{ddrows}</svg>'

# ---- 最佳策略明细(虚值P3档 收益最高, 实值P3档) ----
best_name=ranked[0]
# 展示收益/回撤比最高的 实值P1 或 虚值P3, 这里给出 虚值P3 (收益回撤比3.99最高)
detail_name='虚值P3档'
detail_rows=''
cumd=[];s=0
for i,r in enumerate(recs):
    v=r['pnl'][detail_name]; s+=v; cumd.append(s)
    c='#d9363e' if v>0 else '#1a9c5b'
    detail_rows+=f'''<tr><td class="mono">{i+1:02d}</td><td class="mono">{r['ym']}</td>
<td class="mono">{r['S']:.0f}</td><td class="mono">{r['ST']:.0f}</td>
<td class="mono" style="color:{c};font-weight:600">{v:+,.0f}</td>
<td class="mono" style="color:{c}">{cumd[i]:+,.0f}</td></tr>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50股指期权 12策略对比回测（3年）</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1160px;margin:0 auto}}
h1{{font-size:25px;font-weight:700}}
.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}
.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11.5px;padding:9px 8px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:8px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}
tr.group td{{background:#f3f5f8;color:#374151;font-weight:600;text-align:left;font-size:12.5px}}
.mono{{font-variant-numeric:tabular-nums}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:7px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
.badge{{display:inline-block;padding:2px 9px;border-radius:10px;font-size:11px;font-weight:600;margin-right:6px}}
.b-red{{background:#fdecec;color:#d9363e}}.b-green{{background:#eaf7f0;color:#1a9c5b}}
@media(max-width:760px){{.two{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">

<h1>上证50股指期权 · 12策略对比回测</h1>
<div class="sub">回测区间 2023-12 → 2026-11（3年·36期）　|　到期次日开仓　|　1手/月·持有到期　|　卖方面　|　合约乘数 100 元/点</div>

<div class="card">
<h2>策略总览（按收益/回撤比排序）</h2>
<div class="note">实值/虚值 × Put/Call × 1/2/3档　·　"净盈亏"为3年累计，"最大回撤"为资金曲线峰值回落，"收益/回撤比"越高越优</div>
<table><thead><tr><th>策略</th><th>3年净盈亏</th><th>最大回撤</th><th>胜率</th><th>月均</th><th>收益/回撤比</th><th>2026年3月</th></tr></thead>
<tbody>{matrix}</tbody></table>
</div>

<div class="card">
<h2>12策略资金曲线叠加</h2>
<div class="note">三条Put曲线全部稳步上行；Call曲线（尤其实值）深度下探</div>
{curve_svg}
</div>

<div class="card">
<h2>最大回撤对比</h2>
<div class="note">按回撤绝对值排序，越短越稳</div>
{dd_svg}
</div>

<div class="card">
<h2>核心结论</h2>
<ul>
<li><span class="badge b-red">卖Put全面盈利</span>过去3年上证50从2405涨到2786，卖方Put全部正收益。<b>实值P3档</b>累计最高（+78,585元），<b>虚值P3档</b>收益/回撤比最优（3.99）且回撤最小（6,889元）。</li>
<li><span class="badge b-green">卖Call几乎亏损</span>指数上行让Call卖方承压：<b>实值C3档</b>累计亏损−28,193元、回撤高达64,673元；只有虚值Call浅档（C1/C2）小幅盈利。这与Put方向完全镜像。</li>
<li><b>档位越深并非越好：</b>Put实值从1档到3档，收益升（6.7万→7.9万）但回撤也放大（1.8万→2.2万）；虚值Put则相反——档位越深越保守（P3回撤仅6,889元），收益递减（5.9万→2.7万）。</li>
<li><b>风险收益权衡：</b>追求绝对收益选实值P3档；追求稳健（低回撤、高夏普）选虚值P3档或虚值P2档；实值Call深档在本轮上涨行情中是明确的反例。</li>
<li><b>2026年3月急跌</b>是共同的压力测试点：实值P1档单月−14,894元，而虚值P3档该月仍接近打平或小幅亏损，体现深度虚值的缓冲价值。</li>
</ul>
<div class="hl2"><b>为什么Put全胜、Call全败：</b>卖方的盈亏取决于标的的净方向。3年上证50累计上涨约16%，卖Put=赌"不跌"，时间价值衰减站在卖方一边；卖Call=赌"不涨"，恰好逆势。这提醒：期权卖方策略的胜负手是<b>方向判断</b>，而非策略本身优劣——若行情换成单边下跌，结论将完全反转。</div>
</div>

<div class="card">
<h2>稳健之选：虚值P3档 逐月明细</h2>
<div class="note">累计 {S['虚值P3档']['total']:+,} 元 · 回撤 {abs(S['虚值P3档']['mdd']):,.0f} 元 · 胜率 {S['虚值P3档']['win']}/36</div>
<table><thead><tr><th>#</th><th>合约月</th><th>开仓指数</th><th>到期指数</th><th>净盈亏</th><th>累计</th></tr></thead>
<tbody>{detail_rows}</tbody></table>
</div>

<div class="card">
<h2>数据说明</h2>
<ul>
<li>行权价网格：指数&lt;2500取25点档、≥2500取50点档；实值Put=K&gt;S、虚值Put=K&lt;S、实值Call=K&lt;S、虚值Call=K&gt;S，1/2/3档为距S的第1/2/3个档位。</li>
<li>权利金取开仓日收盘价，到期盈亏=权利金−内在价值（Put: max(K−S_T,0)；Call: max(S_T−K,0)），×100元/点。</li>
<li>到期结算价以指数收盘价近似，遇节假日顺延；未计手续费、保证金成本与滑点，为毛收益。</li>
<li>数据源：新浪财经（中金所HO期权日线 + 上证50指数日线），经 AkShare 获取。</li>
</ul>
</div>

<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50股指期权_12策略对比回测_3年.html','w',encoding='utf-8').write(html)
print('written bytes',len(html),'best ratio',ranked[0],S[ranked[0]]['ratio'])
