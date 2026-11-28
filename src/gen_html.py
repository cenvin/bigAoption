# -*- coding: utf-8 -*-
import json
d=json.load(open('/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/data.json'))
main=d['main']; alt=d['alt']

def metrics(r):
    cum=[]; s=0
    for x in r: s+=x['net']; cum.append(s)
    peak=cum[0]; mdd=0
    for v in cum: peak=max(peak,v); mdd=max(mdd,peak-v)
    return cum, cum[-1], sum(1 for x in r if x['net']>0), mdd
cum,total,win,mdd=metrics(main)
mm_avg=round(total/12)
best=max(x['net'] for x in main)
worst=min(x['net'] for x in main)

# 计算保证金基准(粗略): 按行权价*10% 作为近似保证金占用, 单手
# 收益率用最大单期占用资金近似
capital=max(x['K']*MULT*0.12 for x in main) if False else 0

rows=[]
for i,x in enumerate(main):
    net=x['net']
    color='#d9363e' if net>0 else ('#1a9c5b' if net<0 else '#888')
    sign='+' if net>0 else ''
    intr_note = '虚值(未被行权)' if x['intr']==0 else f'实值 内在{x["intr"]}点'
    rows.append(f'''<tr>
      <td class="mono">{i+1:02d}</td>
      <td class="mono">{x['ym']}</td>
      <td class="mono">{x['od']}</td>
      <td class="mono">{x['S']:.0f}</td>
      <td class="mono">{x['K']}</td>
      <td class="mono">{x['prem']:.1f}</td>
      <td class="mono">{x['E']}</td>
      <td class="mono">{x['ST']:.0f}</td>
      <td class="small">{intr_note}</td>
      <td class="mono" style="color:{color};font-weight:600">{sign}{net:,.0f}</td>
      <td class="mono" style="color:{color}">{sign}{cum[i]:,.0f}</td>
    </tr>''')

# 资金曲线 SVG
w,h=1000,300
pad_l,pad_r,pad_t,pad_b=60,20,20,40
pw=w-pad_l-pad_r; ph=h-pad_t-pad_b
allv=cum+[0]
vmin=min(allv); vmax=max(allv)
if vmin>0: vmin=0
if vmax<0: vmax=0
rng=vmax-vmin or 1
def X(i): return pad_l + pw*i/(len(cum)-1)
def Y(v): return pad_t + ph*(vmax-v)/rng
pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(cum))
area=f'{pad_l},{Y(0):.1f} '+pts+f' {X(len(cum)-1):.1f},{Y(0):.1f}'
zeroY=Y(0)
gridlines=''
for gv in [vmin,0,vmax]:
    gy=Y(gv)
    gridlines+=f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w-pad_r}" y2="{gy:.1f}" stroke="#e5e7eb" stroke-width="1" stroke-dasharray="4 4"/>'
    gridlines+=f'<text x="{pad_l-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{gv:,.0f}</text>'
xlabels=''
for i,x in enumerate(main):
    if i%2==0 or i==len(main)-1:
        xlabels+=f'<text x="{X(i):.1f}" y="{h-pad_b+20}" text-anchor="middle" font-size="10" fill="#6b7280">{x["ym"][2:]}</text>'
circles=''
for i,v in enumerate(cum):
    c='#d9363e' if v>=0 else '#1a9c5b'
    circles+=f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3.5" fill="#fff" stroke="{c}" stroke-width="2"/>'

svg=f'''<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">
<defs><linearGradient id="ga" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="#d9363e" stop-opacity="0.25"/>
<stop offset="100%" stop-color="#d9363e" stop-opacity="0.02"/></linearGradient></defs>
{gridlines}
<polygon points="{area}" fill="url(#ga)"/>
<polyline points="{pts}" fill="none" stroke="#d9363e" stroke-width="2.5"/>
{circles}
{xlabels}
</svg>'''

# 月度柱状图
w2,h2=1000,260
pad_l2,pad_r2,pad_t2,pad_b2=60,20,20,40
pw2=w2-pad_l2-pad_r2; ph2=h2-pad_t2-pad_b2
nets=[x['net'] for x in main]
vmax2=max(nets+[0]); vmin2=min(nets+[0]); rng2=vmax2-vmin2 or 1
def Y2(v): return pad_t2+ph2*(vmax2-v)/rng2
bw=pw2/len(nets)*0.6
bars=''
zY=Y2(0)
for i,v in enumerate(nets):
    cx=pad_l2+pw2*(i+0.5)/len(nets)
    y=Y2(v); y0=Y2(0)
    c='#d9363e' if v>0 else '#1a9c5b'
    top=min(y,y0); hh=abs(y-y0)
    bars+=f'<rect x="{cx-bw/2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(hh,1):.1f}" fill="{c}" opacity="0.85" rx="2"/>'
    bars+=f'<text x="{cx:.1f}" y="{(y-6) if v>0 else (y+14):.1f}" text-anchor="middle" font-size="10" fill="{c}">{v:,.0f}</text>'
grid2=''
for gv in [vmin2,0,vmax2]:
    gy=Y2(gv)
    grid2+=f'<line x1="{pad_l2}" y1="{gy:.1f}" x2="{w2-pad_r2}" y2="{gy:.1f}" stroke="#e5e7eb" stroke-width="1" stroke-dasharray="4 4"/>'
    grid2+=f'<text x="{pad_l2-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{gv:,.0f}</text>'
xlab2=''
for i,x in enumerate(main):
    cx=pad_l2+pw2*(i+0.5)/len(nets)
    xlab2+=f'<text x="{cx:.1f}" y="{h2-pad_b2+20}" text-anchor="middle" font-size="10" fill="#6b7280">{x["ym"][2:]}</text>'
svg2=f'''<svg viewBox="0 0 {w2} {h2}" width="100%" style="display:block">
{grid2}{bars}{xlab2}</svg>'''

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50股指期权 卖实值Put 策略回测</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1120px;margin:0 auto}}
h1{{font-size:26px;font-weight:700;letter-spacing:-.3px}}
.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
.kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-top:22px}}
.kpi{{background:#fff;border:1px solid #e8eaed;border-radius:12px;padding:18px 16px;text-align:center}}
.kpi .lab{{font-size:12px;color:#6b7280}}
.kpi .val{{font-size:26px;font-weight:700;margin-top:6px;font-variant-numeric:tabular-nums}}
.red{{color:#d9363e}}.green{{color:#1a9c5b}}.dark{{color:#1f2329}}
h2{{font-size:17px;font-weight:650;margin-bottom:6px}}
.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:12px;padding:10px 8px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:9px 8px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}
.mono{{font-variant-numeric:tabular-nums}}
.small{{font-size:11px;color:#6b7280}}
.legend{{display:flex;gap:18px;font-size:12px;color:#6b7280;margin-top:4px}}
.dot{{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:middle}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}} li{{margin:7px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}.card{{padding:18px 14px}}}}
</style></head><body><div class="wrap">

<h1>上证50股指期权 · 卖出一档实值Put 策略回测</h1>
<div class="sub">回测区间 2025-11 → 2026-11（近12个到期月）　|　标的：上证50指数(000016)　|　合约乘数 100 元/点　|　1手/月，持有到期不平移</div>

<div class="kpis">
  <div class="kpi"><div class="lab">累计净盈亏</div><div class="val red">+{total:,.0f}</div></div>
  <div class="kpi"><div class="lab">胜率</div><div class="val dark">{win}/{len(main)}</div></div>
  <div class="kpi"><div class="lab">月均盈亏</div><div class="val red">+{mm_avg:,.0f}</div></div>
  <div class="kpi"><div class="lab">最大单月回撤</div><div class="val green">{mdd:,.0f}</div></div>
  <div class="kpi"><div class="lab">最好 / 最差月</div><div class="val dark" style="font-size:17px"><span class="red">+{best:,.0f}</span> / <span class="green">{worst:,.0f}</span></div></div>
</div>

<div class="card">
  <h2>累计资金曲线</h2>
  <div class="note">按到期结算时点记账，逐月累加（元）</div>
  {svg}
  <div class="legend"><span><i class="dot" style="background:#d9363e"></i>盈利累积</span><span><i class="dot" style="background:#1a9c5b"></i>亏损月回撤</span></div>
</div>

<div class="card">
  <h2>逐月盈亏分布</h2>
  <div class="note">单位：元（红色=盈利，绿色=亏损）</div>
  {svg2}
</div>

<div class="card">
  <h2>逐笔明细</h2>
  <div class="note">开仓 = 上一到期月后第2个交易日；行权价 = 大于开仓指数的最小50点档位</div>
  <table>
  <thead><tr><th>#</th><th>合约月</th><th>开仓日</th><th>指数</th><th>行权价</th><th>权利金(点)</th><th>到期日</th><th>到期指数</th><th>到期状态</th><th>本月净盈亏</th><th>累计</th></tr></thead>
  <tbody>{''.join(rows)}</tbody></table>
</div>

<div class="card">
  <h2>关键结论与策略特征</h2>
  <ul>
    <li><b>净结果：</b>近12个月卖出并持有到期，累计盈利 <span class="red">+{total:,.0f} 元</span>，胜率 {win}/{len(main)}（{win/len(main)*100:.0f}%）。</li>
    <li><b>盈利来源：</b>卖方面临的是"小幅震荡/上涨赚权利金，大跌亏内在价值"的偏态结构。赢面多、单笔小赚；输面少、单笔大亏。</li>
    <li><b>最大风险点：</b>2026年3月（指数从3050跌至2884）单月亏损 <span class="green">-11,974 元</span>，一次吞掉前3个月全部利润——这是卖Put策略的典型尾部风险。</li>
    <li><b>逐月节奏：</b>前期(2025-12~2026-01)平稳收权利金；2026年2~3月急跌造成回撤；4~6月反弹修复并创新高；7~10月再度震荡下行；11月小赚收官。</li>
    <li><b>一档实值的代价：</b>行权价恒大于开仓指数约 30~50 点，权利金更厚(40~110点)，但一旦到期指数低于行权价即产生真金白银赔付，杠铃效应明显。</li>
  </ul>
  <div class="hl"><b>关于"行权第二日"的口径差异：</b>本表按"到期后第2个交易日"开仓（累计 +16,184 元）。若按"到期次日(第1个交易日)"开仓，累计为 <b>+21,104 元</b>、胜率 9/12。差异主要来自2026年3月：早开仓一日行权价选在3100，暴跌时赔得更多（单月 -14,894 元）；晚开仓一日行权价降至3050，亏损略小。两口径结论方向一致：<b>策略全年小幅盈利，但3月的深跌是唯一显著拖累。</b></div>
</div>

<div class="card">
  <h2>数据说明与假设</h2>
  <ul>
    <li>到期结算价以<b>到期日上证50指数收盘价</b>近似（股指期权实际为现金交割，交割结算价为到期日现货指数最后2小时算术均价，与收盘价略有差异，通常几个点以内）。</li>
    <li>权利金取开仓日该合约<b>收盘价</b>；成交量为0时取最近有价日。实盘按对手价成交会有滑点。</li>
    <li>未计入交易手续费、保证金资金成本与税费；盈利为毛收益。保证金占用约每手数万元，实际资金收益率需按占用资金折算。</li>
    <li>到期日遇法定假日按交易日历顺延（如2026-02顺延至2/24、2026-06顺延至6/22）。</li>
    <li>数据源：新浪财经（中金所HO期权日线 + 上证50指数日线），经 AkShare 获取。</li>
  </ul>
</div>

<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''

open('/workspace/上证50股指期权_卖实值Put策略回测.html','w',encoding='utf-8').write(html)
print('HTML written, bytes',len(html))
