# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_c_buy.json'))
S=json.load(open(base+'data_c.json'))
order=['虚5档','虚4档','虚3档','虚2档','虚1档','实1档','实2档','实3档','实4档','实5档']
col=lambda x:'#d9363e' if x>0 else '#1a9c5b'

def table():
    rows=''
    for nm in order:
        v=D[nm]
        hl=' style="background:#fff7f7;font-weight:700"' if nm=='虚3档' else ''
        rows+=f'''<tr{hl}><td class="mono">{nm}</td>
<td class="mono" style="color:{col(v['total'])}">{v['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{v['mdd']:,}</td>
<td class="mono">{v['mdd_settle']:,}</td>
<td class="mono">{v['n']}</td>
<td class="mono" style="font-weight:700;color:{col(v['ret_avg'])}">{v['ret_avg']:.2f}%</td>
<td class="mono">{v['ret_period']:.2f}%</td><td class="mono sm">{v['cagr']:.2f}%</td>
<td class="mono sm" style="color:{col(S[nm]['total'])}">{S[nm]['total']:+,}</td></tr>'''
    return '<table><thead><tr><th>档位</th><th>买入3年收益</th><th>真实回撤(日盯)</th><th>结算口径回撤</th><th>期数</th><th>名义敞口收益率</th><th>逐期累加</th><th>年化</th><th>对照:卖出收益</th></tr></thead><tbody>'+rows+'</tbody></table>'

def curve(nm):
    eq=D[nm]['equity']
    if not eq: return ''
    vals=[e[1] for e in eq]; n=len(vals)
    W,H=980,280; pad=40
    vmin=min(vals+[0]); vmax=max(vals+[0]); span=vmax-vmin if vmax>vmin else 1
    def X(i): return pad+(W-2*pad)*i/(n-1)
    def Y(v): return H-pad-(H-2*pad)*(v-vmin)/span
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(vals))
    zero=Y(0)
    info=D[nm]['info']; marks=''
    for lab,key in [('峰','peak'),('谷','trough')]:
        ds=info[key]; idx=None
        for i,e in enumerate(eq):
            if e[0][:10]==ds: idx=i;break
        if idx is not None:
            marks+=f'<line x1="{X(idx):.1f}" y1="{pad}" x2="{X(idx):.1f}" y2="{H-pad}" stroke="#e8792b" stroke-width="1" stroke-dasharray="3 3"/>'
            marks+=f'<text x="{X(idx):.1f}" y="{pad-8}" font-size="9" fill="#e8792b" text-anchor="middle">{lab}{ds[5:]}</text>'
    return f'''<svg viewBox="0 0 {W} {H}" style="width:100%;height:auto;background:#fff;border:1px solid #e8eaed;border-radius:8px">
<line x1="{pad}" y1="{zero:.1f}" x2="{W-pad}" y2="{zero:.1f}" stroke="#d9363e" stroke-width="1" stroke-dasharray="4 4"/>
{marks}<polyline points="{pts}" fill="none" stroke="#2b6cb0" stroke-width="1.6"/>
<text x="{pad}" y="{pad-8}" font-size="10" fill="#6b7280">{vmax:+,}</text>
<text x="{pad}" y="{H-pad+16}" font-size="10" fill="#6b7280">{vmin:+,}</text></svg>'''

v=D['虚3档']; info=v['info']
best_buy=max(order,key=lambda k:D[k]['total'])
html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上证50 买入Call 全档位按月滚动 3年回测</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1120px;margin:0 auto}}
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
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>上证50 买入 Call · 全档位按月滚动 3年回测</h1>
<div class="sub">买入认购期权（虚值=行权价高于现价，实值=低于现价），到期次日开仓、持1月到期，滚动36期。回撤按日盯市；名义敞口收益率 = 3年累计收益 ÷ 平均名义敞口（开仓指数点位×100元）</div>

<div class="card">
<h2>你关注的虚3档 · 买入结果</h2>
<div class="kpis">
<div class="kpi"><div class="lab">3年累计收益</div><div class="val" style="color:{col(v['total'])}">{v['total']:+,}</div><div class="sm">36期 · 3年</div></div>
<div class="kpi"><div class="lab">真实最大回撤(日盯)</div><div class="val" style="color:#1a9c5b">-{v['mdd']:,}</div><div class="sm">结算口径 {v['mdd_settle']:,}</div></div>
<div class="kpi"><div class="lab">名义敞口收益率</div><div class="val" style="color:{col(v['ret_avg'])}">{v['ret_avg']:.2f}%</div><div class="sm">年化 {v['cagr']:.2f}%</div></div>
<div class="kpi"><div class="lab">收益/回撤</div><div class="val">{v['total']/v['mdd']:.2f}</div><div class="sm">逐期累加 {v['ret_period']:.2f}%</div></div>
</div>
<div class="hl"><b>买入 = 卖出的镜像：</b>虚3档卖出3年 +6,990，买入恰好 −6,990，所有档位买卖收益和恒为0（同一价格序列的对手方）。<b>但回撤不镜像</b>——回撤是相对历史峰值的路径依赖指标：买入方权益先亏后回，峰值卡在起点附近，回撤 58,402 比卖出方的 55,652 略深。</div>
</div>

<div class="card">
<h2>虚3档买入 · 逐日权益曲线</h2>
<div class="note">蓝线为逐日盯市权益（已实现+浮动）</div>
{curve('虚3档')}
</div>

<div class="card">
<h2>全档位对比 · 买入 vs 卖出</h2>
<div class="note">买入认购：实值档（K&lt;S）Delta高、权利金贵；虚值档（K&gt;S）权利金便宜、需大涨才获利。高亮为虚3档</div>
{table()}
</div>

<div class="card">
<h2>结论</h2>
<ul>
<li><b>买入Call全档位表现：</b>赚钱的是深虚和实值档——实5档 +39,364、实4档 +38,993、实3档 +32,053（这三个恰是卖出亏损最多的档）；虚5档 +8,386、虚4档 +3,603。亏钱的是浅虚档：虚1 −12,494、虚2 −14,296、虚3 −6,990。</li>
<li><b>最优档位是{best_buy}（+{D[best_buy]['total']:,}）</b>，名义敞口收益率 {D[best_buy]['ret_avg']:.2f}%、年化 {D[best_buy]['cagr']:.2f}%。但即便最优，年化也不到6%，且要扛4–5万回撤，性价比一般。</li>
<li><b>为什么浅虚档买入亏、深虚/实值反而赚：</b>近三年上证50急涨集中在2024年9月底、2025年中，且是脉冲式。浅虚档（虚1–虚3）权利金不算便宜却常到期归零，反复磨损；深虚档（虚4–虚5）权利金极薄（几元），偶尔一次暴涨就能翻倍覆盖成本；实值档Delta接近1，相当于用期权替代期货做多，吃到指数上涨的beta。</li>
<li><b>买卖严格镜像，但经济意义不同：</b>买入方最大损失锁定在权利金（有限风险），无需保证金；卖出方收益有限（最多收权利金）却要扛无限/巨大尾部风险。这是期权买卖方的结构性差异，盈亏数字镜像不代表风险特征相同。</li>
<li><b>口径提醒：</b>买入方"逐期累加收益率"与"名义敞口收益率"符号可能相反（如虚3档逐期+0.76%但绝对收益−6,990），因为逐期累加用每期净盈亏÷当期敞口，敞口随指数点位变化导致权重不同。以绝对收益和名义敞口收益率为准。</li>
</ul>
<div class="hl3"><b>数据说明：</b>①行权价网格：≤2500用25点、>2500用50点，按交易所真实网格。②合约缺失用相邻行权价回退，36期全部有效。③回撤按日盯市（买方浮盈=当日权利金−开仓权利金）。④到期价用指数收盘近似，未计手续费、滑点。买方可当日平仓，若采用动态止盈止损结果会显著不同，本回测为纯持有到期规则。</div>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/上证50买入Call_全档位按月滚动_3年回测.html','w',encoding='utf-8').write(html)
print('written',len(html))
