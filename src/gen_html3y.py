# -*- coding: utf-8 -*-
import json
r=json.load(open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data3y.json'))
cum=[];s=0
for x in r: s+=x['net']; cum.append(s)
peak=cum[0]; dd=[]
for v in cum:
    peak=max(peak,v); dd.append(v-peak)   # <=0 回撤
total=cum[-1]; mdd=min(dd); win=sum(1 for x in r if x['net']>0)
n=len(r); avg=round(total/n)

def line_chart(vals, color, w=1060, h=300, fill=True, title=''):
    pl,pr,pt,pb=64,24,18,42; pw=w-pl-pr; ph=h-pt-pb
    vmin=min(vals+[0]); vmax=max(vals+[0])
    if vmin==vmax: vmax=vmin+1
    rng=vmax-vmin
    def X(i): return pl+pw*i/(len(vals)-1)
    def Y(v): return pt+ph*(vmax-v)/rng
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(vals))
    area=f'{pl},{Y(0):.1f} '+pts+f' {X(len(vals)-1):.1f},{Y(0):.1f}'
    grid=''
    for gv in [vmin,0,vmax]:
        gy=Y(gv)
        grid+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="#e8eaed" stroke-width="1" stroke-dasharray="4 4"/>'
        grid+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#8b93a1">{gv:,.0f}</text>'
    xl=''
    for i,x in enumerate(r):
        if i%4==0 or i==n-1:
            xl+=f'<text x="{X(i):.1f}" y="{h-pb+20}" text-anchor="middle" font-size="10" fill="#8b93a1">{x["ym"][2:4]}/{x["ym"][4:]}</text>'
    fillsvg=f'<polygon points="{area}" fill="url(#g1)" opacity="0.9"/>' if fill else ''
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">
<defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{color}" stop-opacity="0.28"/><stop offset="100%" stop-color="{color}" stop-opacity="0.02"/></linearGradient></defs>
{grid}{fillsvg}<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"/>{xl}</svg>'''

# 回撤曲线(转成负值显示,越深越低)
dd_chart=line_chart(dd,'#1a9c5b',h=240)

# 月度柱状
w2,h2=1060,240; pl,pr,pt,pb=64,24,18,42; pw=w2-pl-pr; ph=h2-pt-pb
nets=[x['net'] for x in r]; vmax2=max(nets+[0]); vmin2=min(nets+[0]); rng2=vmax2-vmin2 or 1
def Y2(v): return pt+ph*(vmax2-v)/rng2
bw=pw/n*0.58; bars=''; zY=Y2(0)
for i,v in enumerate(nets):
    cx=pl+pw*(i+0.5)/n; y=Y2(v); y0=Y2(0); c='#d9363e' if v>0 else '#1a9c5b'
    top=min(y,y0); hh=max(abs(y-y0),1)
    bars+=f'<rect x="{cx-bw/2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{hh:.1f}" fill="{c}" opacity="0.85" rx="1.5"/>'
grid2=''
for gv in [vmin2,0,vmax2]:
    gy=Y2(gv)
    grid2+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w2-pr}" y2="{gy:.1f}" stroke="#e8eaed" stroke-width="1" stroke-dasharray="4 4"/>'
    grid2+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#8b93a1">{gv:,.0f}</text>'
xl2=''
for i,x in enumerate(r):
    if i%4==0 or i==n-1:
        cx=pl+pw*(i+0.5)/n
        xl2+=f'<text x="{cx:.1f}" y="{h2-pb+20}" text-anchor="middle" font-size="10" fill="#8b93a1">{x["ym"][2:4]}/{x["ym"][4:]}</text>'
bar_svg=f'<svg viewBox="0 0 {w2} {h2}" width="100%" style="display:block">{grid2}{bars}{xl2}</svg>'

rows=''
cum2=[];s=0
for i,x in enumerate(r):
    s+=x['net']; cum2.append(s); v=x['net']
    c='#d9363e' if v>0 else '#1a9c5b'
    sign='+' if v>0 else ''
    state='虚值·未行权' if x['intr']==0 else f'实值·赔付{x["intr"]:.0f}点'
    rows+=f'''<tr><td class="mono">{i+1:02d}</td><td class="mono">{x['ym']}</td><td class="mono">{x['od']}</td>
<td class="mono">{x['S']:.0f}</td><td class="mono">{x['K']}</td><td class="mono">{x['prem']:.1f}</td>
<td class="mono">{x['E']}</td><td class="mono">{x['ST']:.0f}</td><td class="sm">{state}</td>
<td class="mono" style="color:{c};font-weight:600">{sign}{v:,.0f}</td>
<td class="mono" style="color:{c}">{sign}{cum2[i]:,.0f}</td></tr>'''

# 关键段落定位
dd_idx=dd.index(mdd)
worst=min(r,key=lambda x:x['net'])
best=max(r,key=lambda x:x['net'])

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50股指期权 卖实值Put 策略回测（3年）</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1140px;margin:0 auto}}
h1{{font-size:25px;font-weight:700;letter-spacing:-.3px}}
.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
.kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-top:22px}}
.kpi{{background:#fff;border:1px solid #e8eaed;border-radius:12px;padding:18px 14px;text-align:center}}
.kpi .lab{{font-size:12px;color:#6b7280}}
.kpi .val{{font-size:25px;font-weight:700;margin-top:6px;font-variant-numeric:tabular-nums}}
.red{{color:#d9363e}}.green{{color:#1a9c5b}}.dark{{color:#1f2329}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}
.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11.5px;padding:9px 6px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:8px 6px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}
.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:11px;color:#6b7280}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:7px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}.card{{padding:18px 14px}}}}
</style></head><body><div class="wrap">

<h1>上证50股指期权 · 卖出一档实值Put 策略回测</h1>
<div class="sub">回测区间 2023-12 → 2026-11（近3年，36个到期月）　|　开仓：到期次日　|　标的：上证50指数(000016)　|　合约乘数 100 元/点　|　1手/月，持有到期不平移</div>

<div class="kpis">
<div class="kpi"><div class="lab">累计净盈亏</div><div class="val red">+{total:,.0f}</div></div>
<div class="kpi"><div class="lab">胜率</div><div class="val dark">{win}/{n}</div></div>
<div class="kpi"><div class="lab">月均盈亏</div><div class="val red">+{avg:,.0f}</div></div>
<div class="kpi"><div class="lab">最大回撤</div><div class="val green">-{abs(mdd):,.0f}</div></div>
<div class="kpi"><div class="lab">收益/回撤比</div><div class="val dark">{total/abs(mdd):.2f}</div></div>
</div>

<div class="card">
<h2>累计资金曲线</h2>
<div class="note">按到期结算时点逐月记账（元）· 起点 2023-11，终点 2026-11</div>
{line_chart(cum,'#d9363e',h=310)}
</div>

<div class="card">
<h2>回撤曲线</h2>
<div class="note">相对历史峰值的资金回落（元）· 最深回撤 {abs(mdd):,.0f} 元，发生于 {r[dd_idx]['ym']} 到期</div>
{dd_chart}
</div>

<div class="card">
<h2>逐月盈亏分布</h2>
<div class="note">单位：元（红=盈利，绿=亏损）</div>
{bar_svg}
</div>

<div class="card">
<h2>逐笔明细</h2>
<div class="note">一档实值行权价：指数&lt;2500取25点档、≥2500取50点档；权利金取开仓日收盘价</div>
<table><thead><tr><th>#</th><th>合约月</th><th>开仓日</th><th>开仓指数</th><th>行权价</th><th>权利金</th><th>到期日</th><th>到期指数</th><th>到期状态</th><th>净盈亏</th><th>累计</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>

<div class="card">
<h2>关键结论</h2>
<ul>
<li><b>净结果：</b>近3年卖出并持有到期，累计盈利 <span class="red">+{total:,.0f} 元</span>，胜率 {win}/{n}（{win/n*100:.0f}%），月均 +{avg:,.0f} 元。</li>
<li><b>最大回撤：</b><span class="green">-{abs(mdd):,.0f} 元</span>，收益/回撤比 {total/abs(mdd):.2f}。主要两次深跌：2023年12月（指数2405→2245，单月 -13,751）与2026年3月（3055→2884，单月 -14,894）。</li>
<li><b>盈利结构：</b>典型的"高胜率+尖尾亏损"——28个月小赚（多为+3,000~8,000元），少数月份因指数急跌一次性吞掉数月利润。最差单月 {worst['net']:,.0f} 元，最好单月 +{best['net']:,.0f} 元。</li>
<li><b>三段行情：</b>①2023-12~2024-10 震荡筑底，多次深跌回撤、累计在零轴附近反复；②2024-11~2025-12 单边上行，连续14个月几乎全胜，资金曲线陡峭爬升；③2026年高位震荡，3月与10月两次急跌回吐部分利润。</li>
<li><b>核心风险：</b>策略本质是在"卖保险"——平震荡与温和上涨时稳定收租，一旦标的单月跌破行权价（实值一档缓冲仅约30~50点），赔付可达权利金的数倍。指数<2500时行权价间距缩至25点，实值缓冲更薄。</li>
</ul>
<div class="hl2"><b>为何能盈利：</b>过去3年上证50指数从约2405点涨至2786点（累计上行约16%），且多数月份波动温和、未持续单边暴跌，卖方的时间价值衰减占据主导。若遇到类似2015/2018年的连续单边大跌，该策略会出现远超本回测的回撤。</div>
</div>

<div class="card">
<h2>数据说明与假设</h2>
<ul>
<li>到期结算价以<b>到期日上证50指数收盘价</b>近似（实际现金交割按到期日现货指数最后2小时算术均价，差异通常几个点内）。</li>
<li>权利金取开仓日<b>收盘价</b>，无成交时取最近有价日；到期日遇节假日顺延（如2026-02顺延至2/24、2026-06顺延至6/22）。</li>
<li>未计手续费、保证金资金成本与滑点，为毛收益。1手合约占用保证金约数万元，实际资金收益率需按占用资金折算。</li>
<li>数据源：新浪财经（中金所HO期权日线 + 上证50指数日线），经 AkShare 获取。2023-12之前新浪无HO期权日线数据，故回测起点为2023-12。</li>
</ul>
</div>

<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50股指期权_卖实值Put策略回测_3年.html','w',encoding='utf-8').write(html)
print('written, bytes',len(html),'total',total,'mdd',mdd,'win',win,'dd_idx',r[dd_idx]['ym'])
