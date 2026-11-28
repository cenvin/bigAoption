# -*- coding: utf-8 -*-
import json, datetime
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_all_daily.json'))
R=D['res']

def fmt(v): return f'{v:+,}'
def row(k):
    d=R[k]
    mag=d['mdd_daily']/d['mdd_settle'] if d['mdd_settle'] else 0
    ratio=d['total']/d['mdd_daily'] if d['mdd_daily'] else 0
    info=d['info']
    c_total='#d9363e' if d['total']>0 else '#1a9c5b'
    return f'''<tr><td class="mono" style="text-align:left">{k}</td>
<td class="mono" style="color:{c_total};font-weight:600">{fmt(d['total'])}</td>
<td class="mono">-{d['mdd_settle']:,}</td>
<td class="mono" style="color:#d9363e;font-weight:700">-{d['mdd_daily']:,}</td>
<td class="mono" style="font-weight:700">{mag:.2f}x</td>
<td class="mono">{ratio:.2f}</td>
<td class="mono sm">{d['win']}/{d['n']}</td>
<td class="mono sm">{info['peak']}<br>→{info['trough']}</td></tr>'''

def table(keys):
    return '''<table><thead><tr><th>策略</th><th>3年累计</th><th>旧回撤<br>(结算点)</th><th>真实回撤<br>(按日盯市)</th><th>低估<br>倍数</th><th>收益/<br>回撤</th><th>胜率</th><th>最大回撤区间</th></tr></thead><tbody>'''+''.join(row(k) for k in keys)+'</tbody></table>'

# 分组
g12=[f'{lab}{opt}{d}档' for opt in ['P','C'] for lab in ['实','虚'] for d in [1,2,3]]
g12=['矩阵_'+x for x in g12]
g50=[f'50实P{d}档' for d in range(1,6)]
g300=[f'300实P{d}档' for d in range(1,6)]
groll=[f'三档P_持{h}月' for h in [1,2,3]]
gspread=[f'价差_卖3实P_{x}' for x in ['裸卖','买1虚','买3虚','买5虚']]
# 全网格 按真实比值排序
grid_keys=[k for k in R if ('档_持' in k and 'P' in k)]
grid_keys.sort(key=lambda k:-R[k]['total']/R[k]['mdd_daily'] if R[k]['mdd_daily'] else 0)

# 卖put top
put_keys=[k for k in R if k.startswith('实P') or k.startswith('虚P') or k.startswith('矩阵_实P') or k.startswith('矩阵_虚P') or k.startswith('50实P') or k.startswith('三档P')]
put_top=sorted(put_keys,key=lambda k:-(R[k]['total']/R[k]['mdd_daily'] if R[k]['mdd_daily'] else 0))[:8]

# 核心对比: 实1档持1月 vs 实3档持3月
k1='实P1档_持1月'; k3='实P3档_持3月'
d1,d3=R[k1],R[k3]

# 回撤曲线对比图(复用)
def line_chart(series_list, colors, labels, w=1080, h=340, title=''):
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
        pts=' '.join(f'{X(dd):.1f},{Y(v):.1f}' for dd,v in s)
        lines+=f'<polyline points="{pts}" fill="none" stroke="{colors[idx]}" stroke-width="1.8" opacity="0.85"/>'
    legend=''
    for i,lab in enumerate(labels):
        ly=pt+12+i*22
        legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{colors[i]}" stroke-width="3"/>'
        legend+=f'<text x="{w-pr+34}" y="{ly+4}" font-size="10" fill="#4b5563">{lab}</text>'
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{xl}{lines}{legend}</svg>'

eq_series=[[(dd,e) for dd,e,ph in R[k]['equity']] for k in [k1,k3]]
eq_chart=line_chart(eq_series,['#d9363e','#3b6fd4'],['实1档 持1月(日盯)','实3档 持3月(日盯)'],h=320)

# 两组回撤曲线
dd_series=[R[k]['dd_series'] for k in [k1,k3]]
dd_chart=line_chart(dd_series,['#d9363e','#3b6fd4'],['实1档 持1月','实3档 持3月'],h=280)

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>全策略按日盯市回撤重算</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1240px;margin:0 auto}}
h1{{font-size:25px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:22px 24px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:10.5px;padding:9px 5px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:7px 5px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:10px;color:#6b7280}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:20px;font-weight:700;margin-top:4px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
.tag{{display:inline-block;background:#eef2ff;color:#4f46e5;font-size:10px;padding:2px 8px;border-radius:10px;margin-left:8px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>全策略按日盯市回撤重算<span class="tag">59 个策略</span></h1>
<div class="sub">用统一引擎把所有策略的回撤从「到期结算点」口径改为「每个交易日盯市」口径重算。浮盈 = Σ(开仓权利金 − 当日权利金)×100×方向；到期按指数收盘结算。所有收益数字与之前专项回测完全一致，仅回撤口径修正</div>

<div class="card">
<h2>核心结论：你抓到了一个系统性低估</h2>
<div class="note">期权是日结品种，账户权益每天随权利金波动。旧口径只在到期日记账，把持仓途中的浮亏完全抹掉了</div>
<div class="kpis">
<div class="kpi"><div class="lab">重算策略数</div><div class="val">59</div></div>
<div class="kpi"><div class="lab">回撤被低估的策略</div><div class="val" style="color:#d9363e">全部</div></div>
<div class="kpi"><div class="lab">月度策略典型低估</div><div class="val">1.1–1.5x</div></div>
<div class="kpi"><div class="lab">持3月策略低估</div><div class="val" style="color:#d9363e">最高3.15x</div></div>
</div>
<div class="hl"><b>关键发现：</b>回撤低估幅度与持仓周期强相关。持1月的月度策略，真实回撤约为旧口径的 1.1–1.5 倍；<b>持3月的策略被低估 2.9–3.2 倍</b>——持仓越久，中途经历的大跌越多，结算点越看不到。之前"隔两月移仓最优"的结论，正是建立在这个被严重压缩的回撤之上。</div>
</div>

<div class="card">
<h2>① 12 策略矩阵：实/虚 × Put/Call × 1/2/3 档（持1月，3年）</h2>
<div class="note">卖 Put 全部盈利；卖 Call 在上涨市里多数亏损。所有策略回撤均上修</div>
{table(g12)}
</div>

<div class="card">
<h2>② 上证50 实值 Put 1–5 档（持1月，3年）</h2>
<div class="note">3档收益最高（+78,584），但5档真实回撤最大、收益/回撤比最差（1.48）</div>
{table(g50)}
</div>

<div class="card">
<h2>③ 沪深300 实值 Put 1–5 档（持1月）</h2>
<div class="note">深度合约数据缺失较多，有效交易期数偏少（12–20期），结论仅供参考。3档收益/回撤比最优（1.30）</div>
{table(g300)}
</div>

<div class="card">
<h2>④ 上证50 三档 Put 移仓节奏（持1/2/3月）</h2>
<div class="note">重点：持3月的结算回撤仅9,655，按日盯市飙升到30,428——低估3.15倍，是全部策略里最典型的失真案例</div>
{table(groll)}
</div>

<div class="card">
<h2>⑤ 垂直价差：卖3档实值Put + 买虚值Put（3年）</h2>
<div class="note">买1/3/5档虚值都降低了回撤，但买5虚（+63,514，比值2.33）性价比最高；裸卖收益高但回撤也最大</div>
{table(gspread)}
</div>

<div class="card">
<h2>⑥ Put 全网格（实/虚 1–5档 × 持1/2/3月）— 按真实收益/回撤比排序 TOP12</h2>
<div class="note">按修正后的风险调整收益重新排名。完整30策略见下表前12</div>
{table(grid_keys[:12])}
</div>

<div class="card">
<h2>⑦ 卖 Put 类最优 TOP8（按真实收益/回撤比）</h2>
<div class="note">修正口径后，虚值2/3档持3月与实值1档持3月跃居前列——它们的低回撤这次是"真实扛出来的"，而非记账遗漏</div>
{table(put_top)}
</div>

<div class="card">
<h2>每日权益曲线：实1档持1月 vs 实3档持3月</h2>
<div class="note">按交易日盯市。蓝线在2026年3月的深V是持仓途中浮亏，结算点口径下完全不可见</div>
{eq_chart}
</div>

<div class="card">
<h2>回撤曲线（相对历史峰值）</h2>
<div class="note">两条曲线都在2025年4月与2026年3月出现深谷，对应两次市场大跌</div>
{dd_chart}
</div>

<div class="card">
<h2>修正后的判断</h2>
<ul>
<li><b>所有策略的回撤都被低估了，没有例外。</b>这与"期权日结、最大回撤在交易日"的常识完全一致。旧口径把持仓过程当成黑箱，只看到期那一刻。</li>
<li><b>持仓周期是低估的放大器。</b>持1月低估1.1–1.5倍，持3月低估约3倍。道理很简单：合约拿得越久，撞上大跌的概率和幅度都越大，而这些波动在结算点被一笔勾销。</li>
<li><b>风险调整后最优策略换人了。</b>按真实收益/回撤比，虚P2档持3月、虚P3档持3月（约3.06）、实P1档持3月（3.03）排在前面。它们在低回撤的同时保住了收益，且这次的回撤数字是真实的。</li>
<li><b>裸卖3档实值Put依然收益最高</b>（+78,584），但真实回撤30,624、比值2.57，风险调整后不如虚值浅档。追求绝对收益可选它，追求稳定性应选虚值档或买保护腿。</li>
<li><b>买虚值保护腿确实有效：</b>买5档虚值把回撤从30,624降到27,267，收益仍有63,514，比值2.33——用一小段权利金换掉了尾部风险，是裸卖的稳健替代。</li>
</ul>
<div class="hl3"><b>数据瑕疵说明：</b>①"低估倍数"榜首的几个虚值5档策略（如7.77x）是因为其结算口径回撤基数极小，倍数虚高，不代表风险更大，请结合绝对回撤金额看；②部分日期新浪日线缺失，用前向填充，恰在大跌低点附近，真实回撤可能更深；③权利金用收盘价、未计买卖价差与滑点，实盘盯市波动更大；④沪深300深度合约数据缺失，有效期数偏少。</div>
</div>

<div class="card">
<h2>方法论</h2>
<ul>
<li>每日权益 = 累计已实现盈亏 + Σ(开仓权利金 − 当日权利金)×合约乘数100×方向（卖方+1、买方−1）。</li>
<li>到期结算：Put赔付=max(K−S<sub>T</sub>,0)，Call赔付=max(S<sub>T</sub>−K,0)，S<sub>T</sub>取到期日指数收盘。</li>
<li>最大回撤：按每日权益曲线相对历史峰值的最大回落；旧口径仅用到期结算点序列计算，用于对比。</li>
<li>59个策略、721个期权合约日线，统一引擎重算。数据源：新浪财经HO/IO期权日线 + 上证50/沪深300指数，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/全策略按日盯市回撤重算.html','w',encoding='utf-8').write(html)
print('written',len(html))
