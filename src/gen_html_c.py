# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_c.json'))
order=['虚5档','虚4档','虚3档','虚2档','虚1档','实1档','实2档','实3档','实4档','实5档']

def table():
    rows=''
    for nm in order:
        v=D[nm]
        hl=' style="background:#fff7f7;font-weight:700"' if nm=='虚3档' else ''
        rows+=f'''<tr{hl}><td class="mono">{nm}</td>
<td class="mono" style="color:{'#d9363e' if v['total']>0 else '#1a9c5b'}">{v['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{v['mdd']:,}</td>
<td class="mono">{v['mdd_settle']:,}</td>
<td class="mono">{v['n']}</td>
<td class="mono" style="font-weight:700;color:{'#d9363e' if v['ret_avg']>0 else '#1a9c5b'}">{v['ret_avg']:.2f}%</td>
<td class="mono">{v['ret_period']:.2f}%</td><td class="mono sm">{v['cagr']:.2f}%</td></tr>'''
    return '<table><thead><tr><th>档位</th><th>3年收益(元)</th><th>真实回撤(日盯)</th><th>结算口径回撤</th><th>期数</th><th>名义敞口收益率</th><th>逐期累加</th><th>年化</th></tr></thead><tbody>'+rows+'</tbody></table>'

# 逐期明细 for 虚3档
def detail():
    rows=''
    for r in D['虚3档']['trades']:
        net=r['net']
        rows+=f'''<tr><td class="mono">{r['ym']}</td><td class="mono">{r['S']}</td><td class="mono">{r['K']}</td><td class="mono">{r['prem']}</td><td class="mono" style="color:{'#d9363e' if net>0 else '#1a9c5b'}">{net:+,}</td></tr>'''
    return '<table><thead><tr><th>合约月</th><th>开仓指数S</th><th>行权价K(虚3档)</th><th>开仓权利金</th><th>到期净盈亏(元)</th></tr></thead><tbody>'+rows+'</tbody></table>'

# 权益曲线 SVG
def curve():
    eq=D['虚3档']['equity']
    if not eq: return ''
    vals=[e[1] for e in eq]; n=len(vals)
    W,H=980,300; pad=40
    vmin=min(vals); vmax=max(vals); span=vmax-vmin if vmax>vmin else 1
    def X(i): return pad+(W-2*pad)*i/(n-1)
    def Y(v): return H-pad-(H-2*pad)*(v-vmin)/span
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(vals))
    zero=Y(0)
    # 回撤区间竖线
    info=D['虚3档']['info']
    marks=''
    for lab,key in [('峰','peak'),('谷','trough')]:
        ds=info[key]
        idx=None
        for i,e in enumerate(eq):
            if e[0][:10]==ds: idx=i;break
        if idx is not None:
            marks+=f'<line x1="{X(idx):.1f}" y1="{pad}" x2="{X(idx):.1f}" y2="{H-pad}" stroke="#e8792b" stroke-width="1" stroke-dasharray="3 3"/>'
            marks+=f'<text x="{X(idx):.1f}" y="{pad-8}" font-size="9" fill="#e8792b" text-anchor="middle">{lab}{ds[5:]}</text>'
    # 月度刻度
    ticks=''
    seen=set()
    for i,e in enumerate(eq):
        ym=e[0][:7]
        if ym not in seen:
            seen.add(ym)
            ticks+=f'<line x1="{X(i):.1f}" y1="{H-pad}" x2="{X(i):.1f}" y2="{H-pad+4}" stroke="#bbb"/>'
    return f'''<svg viewBox="0 0 {W} {H}" style="width:100%;height:auto;background:#fff;border:1px solid #e8eaed;border-radius:8px">
<line x1="{pad}" y1="{zero:.1f}" x2="{W-pad}" y2="{zero:.1f}" stroke="#d9363e" stroke-width="1" stroke-dasharray="4 4"/>
<text x="{pad+4}" y="{zero-4:.1f}" font-size="9" fill="#d9363e">0轴</text>
{marks}{ticks}
<polyline points="{pts}" fill="none" stroke="#2b6cb0" stroke-width="1.6"/>
<text x="{pad}" y="{pad-8}" font-size="10" fill="#6b7280">{vmax:+,}</text>
<text x="{pad}" y="{H-pad+16}" font-size="10" fill="#6b7280">{vmin:+,}</text>
</svg>'''

v=D['虚3档']
info=v['info']
col=lambda x:'#d9363e' if x>0 else '#1a9c5b'
html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50虚3档Call按月滚动 3年回测</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1060px;margin:0 auto}}
h1{{font-size:24px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:22px 24px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:10.5px;padding:9px 5px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:7px 5px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:10px;color:#6b7280}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:18px;font-weight:700;margin-top:4px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
.scroll{{max-height:520px;overflow-y:auto}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>上证50 虚3档 Call 按月滚动 · 3年回测</h1>
<div class="sub">卖出虚三档认购期权（行权价 = 现价上方第3档），到期次日开仓、持有1月到期平仓，滚动36期。回撤按日盯市；名义敞口收益率 = 3年累计收益 ÷ 平均名义敞口（开仓指数点位×100元）</div>

<div class="card">
<h2>核心结果 · 虚3档 Call</h2>
<div class="kpis">
<div class="kpi"><div class="lab">3年累计收益</div><div class="val" style="color:{col(v['total'])}">{v['total']:+,}</div><div class="sm">36期 · 3年</div></div>
<div class="kpi"><div class="lab">真实最大回撤(日盯)</div><div class="val" style="color:#1a9c5b">-{v['mdd']:,}</div><div class="sm">结算口径仅 {v['mdd_settle']:,}</div></div>
<div class="kpi"><div class="lab">名义敞口收益率</div><div class="val" style="color:{col(v['ret_avg'])}">{v['ret_avg']:.2f}%</div><div class="sm">年化 {v['cagr']:.2f}%</div></div>
<div class="kpi"><div class="lab">收益/回撤</div><div class="val">{v['total']/v['mdd']:.2f}</div><div class="sm">逐期累加 {v['ret_period']:.2f}%</div></div>
</div>
<div class="hl"><b>回撤区间：</b>峰值 {info['peak']}（权益 {info['pv']:+,}）→ 谷底 {info['trough']}（权益 {info['tv']:+,}）。回撤发生在交易日而非结算日——2024年9月底暴涨行情中，虚值Call权利金被快速推高，浮亏最深达约 {v['mdd']:,} 元，但到期多数回归虚值、权利金回落，结算口径只看到 {v['mdd_settle']:,}。</div>
</div>

<div class="card">
<h2>逐日权益曲线 · 虚3档 Call</h2>
<div class="note">蓝线为逐日盯市权益（已实现+浮动），橙线标注回撤峰值/谷底</div>
{curve()}
</div>

<div class="card">
<h2>全档位对比 · 上证50 Call</h2>
<div class="note">虚值=行权价高于现价（Call虚值向下保护），实值=行权价低于现价。高亮行为虚3档</div>
{table()}
</div>

<div class="card">
<h2>结论</h2>
<ul>
<li><b>虚3档Call三年仅小赚 {v['total']:+,} 元</b>，名义敞口收益率 {v['ret_avg']:.2f}%（年化 {v['cagr']:.2f}%），远不如同品种卖Put（实3档 +78,584 / 29.24%）。</li>
<li><b>卖Call在近三年是弱策略。</b>除虚1、虚2档小幅盈利外，实值各档全面亏损（实5档 -39,364）。原因：近三年上证50整体震荡下行但期间有2024年9月、2025年中的急涨，虚值Call虽多数到期归零收权利金，但权利金本身很薄（虚3档多在6–23点，即600–2,300元/手），几次急涨的赔付就吃掉大半利润。</li>
<li><b>档位越实亏越多。</b>实值Call Delta高、方向风险大，急涨时深度实值Call赔付远超收取的权利金，实3/实4/实5档分别亏 3.2万/3.9万/3.9万。</li>
<li><b>回撤被结算口径系统性低估。</b>虚3档真实回撤 {v['mdd']:,}，结算口径只 {v['mdd_settle']:,}——持仓途中的浮亏（急涨时权利金飙升）在结算点完全看不到。这与之前卖Put的发现一致。</li>
<li><b>对比卖Put：</b>卖虚3档Call收的权利金（十几元）远低于卖实3档Put（权利金厚），承担的方向风险却相似。在震荡偏弱市里，卖Put天然占优——赚时间价值衰减且有下跌缓冲；卖Call则暴露在尾部上涨风险中。</li>
</ul>
<div class="hl3"><b>数据说明：</b>①行权价网格：≤2500用25点、>2500用50点，按交易所真实网格（跨2500边界用2550起）。②合约缺失时用相邻行权价回退，本期全部36期有效。③回撤按日盯市（浮盈=开仓权利金−当日权利金）。④到期价用指数收盘近似，未计手续费、滑点与保证金成本。</div>
</div>

<div class="card">
<h2>逐期明细 · 虚3档 Call（36期）</h2>
<div class="note">开仓权利金为虚3档Call当日收盘；到期净盈亏 =(权利金 − max(S_T−K,0))×100</div>
<div class="scroll">{detail()}</div>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50虚3档Call_按月滚动_3年回测.html','w',encoding='utf-8').write(html)
print('written',len(html))
