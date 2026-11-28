# -*- coding: utf-8 -*-
import json, datetime
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_ih.json'))
B=json.load(open(base+'data_ih_basis.json'))
L=D['做多']; S=D['做空']

def line_chart(series_list, colors, labels, w=1080, h=330):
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
        lines+=f'<polyline points="{pts}" fill="none" stroke="{colors[idx]}" stroke-width="1.9" opacity="0.85"/>'
    legend=''
    for i,lab in enumerate(labels):
        ly=pt+12+i*22
        legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{colors[i]}" stroke-width="3"/>'
        legend+=f'<text x="{w-pr+34}" y="{ly+4}" font-size="10" fill="#4b5563">{lab}</text>'
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{xl}{lines}{legend}</svg>'

# 做多做空权益镜像叠加
eq_chart=line_chart([[(d,e) for d,e,p in L['equity']],[(d,e) for d,e,p in S['equity']]],
                    ['#d9363e','#3b6fd4'],['做多IH','做空IH'],h=340)
# 贴水贡献逐期柱状(用SVG)
def bar_chart(recs,w=1080,h=280):
    pl,pr,pt,pb=60,30,20,52; pw=w-pl-pr; ph=h-pt-pb
    vals=[r['basis'] for r in recs]
    vmax=max(vals); vmin=min(vals); rng=max(abs(vmax),abs(vmin)) or 1
    Y0=pt+ph*(vmax)/rng if vmin<0 else pt+ph
    def Y(v): return pt+ph*(vmax-v)/rng
    bw=pw/len(recs)*0.72
    bars=''
    for i,r in enumerate(recs):
        x=pl+i*(pw/len(recs))+(pw/len(recs)-bw)/2
        v=r['basis']; y=Y(v); y0=Y(0)
        c='#d9363e' if v>0 else '#1a9c5b'
        bars+=f'<rect x="{x:.1f}" y="{min(y,y0):.1f}" width="{bw:.1f}" height="{abs(y-y0):.1f}" fill="{c}" opacity="0.8"/>'
    grid=f'<line x1="{pl}" y1="{Y(0):.1f}" x2="{w-pr}" y2="{Y(0):.1f}" stroke="#9ca3af"/>'
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{bars}<text x="{pl}" y="{h-8}" font-size="10" fill="#9ca3af">红=贴水收敛正贡献, 绿=负贡献</text></svg>'
bar=bar_chart(B['records'])

# 明细表
trs=''
for r in B['records']:
    c='#d9363e' if r['basis']>0 else '#1a9c5b'
    trs+=f'''<tr><td class="mono">{r['ym']}</td><td class="mono">{r['od']}</td><td class="mono">{r['So']:.1f}</td>
<td class="mono">{r['Fo']:.1f}</td><td class="mono" style="color:{'#1a9c5b' if r['disc']>0 else '#d9363e'}">{r['disc']:+.2f}%</td>
<td class="mono">{r['fut']:+,}</td><td class="mono">{r['spot']:+,}</td>
<td class="mono" style="color:{c};font-weight:600">{r['basis']:+,}</td></tr>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IH期货贴水与镜像分析</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1160px;margin:0 auto}}
h1{{font-size:24px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:22px 24px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:10.5px;padding:9px 5px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:7px 5px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:20px;font-weight:700;margin-top:4px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
.scroll{{max-height:440px;overflow-y:auto;margin-top:10px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>IH期货：镜像、贴水与回撤的三层拆解</h1>
<div class="sub">针对"收益不是严格镜像吧？有贴水"的质疑，逐层验证</div>

<div class="card">
<h2>第一层：收益确实严格镜像（数学必然）</h2>
<div class="note">同一条期货价格序列，做多与做空是同一笔交易的的反面</div>
<div class="kpis">
<div class="kpi"><div class="lab">做多收益</div><div class="val" style="color:#d9363e">+{L['total']:,}</div></div>
<div class="kpi"><div class="lab">做空收益</div><div class="val" style="color:#1a9c5b">{S['total']:,}</div></div>
<div class="kpi"><div class="lab">每日权益点对点和</div><div class="val" style="color:#1a9c5b">0</div></div>
<div class="kpi"><div class="lab">验证点数</div><div class="val">764/764</div></div>
</div>
<div class="hl"><b>为什么镜像：</b>做多在开仓日买入、到期日卖出；做空在同一天卖出、同一天买回。两笔交易的现金流逐笔相反，因此764个交易日的权益序列逐点相加恒等于0，累计收益必然严格相反。这与贴水无关——贴水已经体现在期货价格里，多空双方都面对同一个价格。</div>
{eq_chart}
<div class="note" style="margin-top:10px">上图两条曲线关于0轴完全对称（逐点相加=0）。</div>
</div>

<div class="card">
<h2>第二层：回撤并不镜像（这是关键）</h2>
<div class="note">做多最大回撤130,740，做空最大回撤307,380——差2.35倍</div>
<table><thead><tr><th>方向</th><th>累计收益</th><th>真实回撤(逐日)</th><th>回撤区间</th></tr></thead><tbody>
<tr><td>做多</td><td class="mono" style="color:#d9363e">+163,860</td><td class="mono">-130,740</td><td class="mono">2024-09-30 → 2025-04-07</td></tr>
<tr><td>做空</td><td class="mono" style="color:#1a9c5b">-163,860</td><td class="mono" style="font-weight:700;color:#d9363e">-307,380</td><td class="mono">2024-01-17 → 2026-07-09</td></tr>
</tbody></table>
<div class="hl2"><b>原因：</b>回撤是相对"历史峰值"的回落，是一个路径依赖的非线性指标。做多时权益一路创新高，峰值不断抬升，回撤从高位回落；做空时权益持续为负，峰值卡在接近0的低位（甚至就是起点），之后的每一点亏损都从低位继续往下累计，形成长达2年半的持续回撤。<b>镜像变换保收益、不保回撤</b>——这是回撤指标本身的性质，跟贴水也无关。</div>
</div>

<div class="card">
<h2>第三层：贴水——你的直觉指向的真正不对称</h2>
<div class="note">期货长期贴水（期货价低于现货指数），到期时基差收敛到0。做多吃到这段收敛收益，做空则承担反向成本</div>
<div class="kpis">
<div class="kpi"><div class="lab">期货滚动累计</div><div class="val" style="color:#d9363e">+{B['tot_fut']:,}</div></div>
<div class="kpi"><div class="lab">现货同点数敞口</div><div class="val">+{B['tot_spot']:,}</div></div>
<div class="kpi"><div class="lab">贴水收敛贡献</div><div class="val" style="color:#d9363e">+{B['tot_basis']:,}</div></div>
<div class="kpi"><div class="lab">占总收益</div><div class="val">{B['tot_basis']/B['tot_fut']*100:.0f}%</div></div>
</div>
<div class="hl3"><b>这才是真正的不对称：</b>相对现货基准，做多IH期货3年多赚了 <b>{B['tot_basis']:,}</b> 元（占总收益{B['tot_basis']/B['tot_fut']*100:.0f}%），这是贴水收敛的"展期收益"；做空IH则相对现货多亏同样金额。所以虽然期货多空收益数字镜像，但<b>相对现货指数这个基准，多空的经济意义完全不对称</b>——长期贴水结构天然利好多头、惩罚空头。</div>
{bar}
</div>

<div class="card">
<h2>逐期贴水分解</h2>
<div class="note">贴水% = (现货开仓价 − 期货开仓价)/现货；贴水贡献 = 期货收益 − 现货同点数收益</div>
<div class="scroll"><table><thead><tr><th>合约</th><th>开仓日</th><th>现货</th><th>期货</th><th>贴水%</th><th>期货收益</th><th>现货收益</th><th>贴水贡献</th></tr></thead><tbody>{trs}</tbody></table></div>
</div>

<div class="card">
<h2>三层结论汇总</h2>
<ul>
<li><b>收益镜像</b>：+163,860 / −163,860，764个权益点逐点相加为0。数学必然，与贴水无关。</li>
<li><b>回撤不镜像</b>：130,740 vs 307,380。回撤是路径依赖的非线性指标，镜像变换不保回撤。</li>
<li><b>相对现货不对称</b>：贴水收敛贡献 +57,741（占期货总收益35%）。做多吃到、做空付出——这是长期贴水结构带来的真实经济不对称，也是"股指期货长期做空难赚钱"的根源。</li>
<li><b>对你的策略启示</b>：裸卖实值Put本质上也是"做多beta + 收时间价值"，与做多IH期货同向。若用IH期货对冲卖Put的delta，需注意IH贴水会让对冲成本随时间推移而上升（贴水收敛对空头不利）——这是设计对冲方案时必须计入的隐性成本。</li>
</ul>
<div class="hl"><b>一句话：</b>你说"不完全镜像"是对的——只不过不镜像的是<b>回撤</b>和<b>相对现货的经济收益</b>，而不是绝对收益数字本身。这三层我上一版混在一起了，现在拆开。</div>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/IH期货_贴水与镜像分析.html','w',encoding='utf-8').write(html)
print('written',len(html))
