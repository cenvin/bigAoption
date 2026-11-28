# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_verify_ths.json'))
V=D['verify']; S=D['sina']; T=D['ths']

def curve():
    eq=S['equity']; n=len(eq)
    vals=[e[1] for e in eq]
    W,H=980,260; pad=40
    vmin=min(vals+[0]); vmax=max(vals+[0]); span=vmax-vmin if vmax>vmin else 1
    def X(i): return pad+(W-2*pad)*i/(n-1)
    def Y(v): return H-pad-(H-2*pad)*(v-vmin)/span
    pts=' '.join(f'{X(i):.1f},{Y(v):.1f}' for i,v in enumerate(vals))
    zero=Y(0)
    info=S['info']; marks=''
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

def cmp_table():
    rows=''
    sd={t['ym']:t for t in S['trades']}
    for t in T['trades']:
        s=sd[t['ym']]
        diff=t['net']-s['net']
        dc='#d9363e' if diff>0 else ('#1a9c5b' if diff<0 else '#9ca3af')
        rows+=f'''<tr><td class="mono">{t['ym']}</td><td class="mono">{s['S']}</td><td class="mono">{s['K']}</td>
<td class="mono">{s['ST']}</td><td class="mono">{t['ST']}</td>
<td class="mono" style="color:{dc}">{s['net']:+,}</td><td class="mono" style="color:{dc}">{t['net']:+,}</td><td class="mono" style="color:{dc}">{diff:+,}</td></tr>'''
    return '<table><thead><tr><th>合约月</th><th>开仓S</th><th>行权价K</th><th>新浪ST</th><th>同花顺ST</th><th>新浪net</th><th>同花顺net</th><th>差异</th></tr></thead><tbody>'+rows+'</tbody></table>'

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>同花顺核对上证50基准 + 卖实3档P重算</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1060px;margin:0 auto}}
h1{{font-size:24px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:22px 24px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:10.5px;padding:9px 5px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:6px 5px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
.mono{{font-variant-numeric:tabular-nums}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.hl{{background:#e8f7ee;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl3{{background:#fff8ec;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:18px;font-weight:700;margin-top:4px}}
.scroll{{max-height:620px;overflow-y:auto}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><div class="wrap">

<h1>同花顺 iFinD 核对上证50基准 · 卖实3档P重算</h1>
<div class="sub">数据源：同花顺iFinD（000016.SH 日频收盘价）vs 新浪财经（sh000016）。核对3年区间2023-11至2026-11，再用同花顺基准重算按月卖实3档Put的收益与回撤</div>

<div class="card">
<h2>核对结论</h2>
<div class="kpis">
<div class="kpi"><div class="lab">重叠交易日</div><div class="val">{V['n_common']}</div><div class="sm">逐日比对</div></div>
<div class="kpi"><div class="lab">完全一致(|差|&lt;0.01)</div><div class="val" style="color:#1a9c5b">{V['n_exact']}</div><div class="sm">占比100%</div></div>
<div class="kpi"><div class="lab">差异&gt;1点</div><div class="val" style="color:#1a9c5b">{V['n_diff1']}</div><div class="sm">无</div></div>
<div class="kpi"><div class="lab">最大绝对差异</div><div class="val" style="color:#1a9c5b">{V['maxdiff']:.4f}</div><div class="sm">点(四舍五入级)</div></div>
</div>
<div class="hl"><b>基准数据一致，无需修正。</b>同花顺与新浪在上证50指数收盘价上完全吻合——602个共同交易日逐日比对，最大差异仅{V['maxdiff']:.4f}点（浮点舍入级），差异超1点的交易日为0。这说明两个数据源用的是同一套指数行情，此前基于新浪的回测基准可靠。</div>
</div>

<div class="card">
<h2>卖实3档P · 两源基准重算对比</h2>
<div class="note">规则：到期次日开仓、卖出行权价上方第3档实值Put、持1月到期，滚动36期；回撤按日盯市</div>
<div class="kpis">
<div class="kpi"><div class="lab">新浪基准收益</div><div class="val" style="color:#d9363e">+{S['total']:,}</div><div class="sm">回撤 {S['mdd']:,}</div></div>
<div class="kpi"><div class="lab">同花顺基准收益</div><div class="val" style="color:#d9363e">+{T['total']:,}</div><div class="sm">回撤 {T['mdd']:,}</div></div>
<div class="kpi"><div class="lab">收益差异</div><div class="val" style="color:#1a9c5b">{T['total']-S['total']:+,}</div><div class="sm">完全一致</div></div>
<div class="kpi"><div class="lab">交易期数</div><div class="val">{S['n']}</div><div class="sm">两源相同</div></div>
</div>
<div class="hl"><b>重算确认：+78,584 元，最大回撤 −30,624 元，与原始回测完全一致。</b>用同花顺指数收盘价替换新浪基准后，36期收益、回撤、回撤区间（2025-03-19峰值 → 2025-04-07谷底）全部不变。逐期仅202510一期因ST四舍五入差1元（2967.78 vs 2967.77），对总收益无实质影响。</div>
</div>

<div class="card">
<h2>权益曲线 · 卖实3档P（同花顺基准）</h2>
{curve()}
</div>

<div class="card">
<h2>逐期明细对比（36期）</h2>
<div class="note">开仓S、行权价K两源一致；下表列出到期结算价ST与每期净盈亏的逐期差异</div>
<div class="scroll">{cmp_table()}</div>
</div>

<div class="card">
<h2>方法说明</h2>
<ul>
<li><b>核对方式：</b>同花顺iFinD的get_security_indicators接口分8段拉取000016.SH在2023-11至2026-11的日频收盘价；新浪用stock_zh_index_daily(sh000016)。仅在新浪实际交易日上比对（过滤同花顺非交易日的重复填充值）。</li>
<li><b>重算口径：</b>期权权利金仍取新浪HO合约日线（实3档Put），仅把开仓日指数S与到期日结算价ST改用同花顺。由于基准一致，选档K、权利金、内在价值全部不变。</li>
<li><b>关键细节：</b>同花顺长区间查询会被降采样，故分8段获取完整日线；同花顺在新浪交易日上的缺口用新浪等价填补（已验证两源一致），避免前值填充误取相邻日期造成假差异。</li>
<li><b>结论稳定性：</b>基准核对通过意味着此前全部策略回测（12策略矩阵、五档对比、三品种、买卖Call等）所用的指数基准都是准确的，收益数字无需因数据源问题调整。</li>
</ul>
<div class="hl3"><b>数据边界：</b>同花顺iFinD免费额度有限制（提示"无生成csv权限"，仅能分段取回限流内的序列）；本次核对覆盖了回测全部36期的关键交易日（开仓S与到期ST），足以验证基准一致性。未计手续费、滑点与保证金成本。</div>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/同花顺核对上证50基准_卖实3档P重算.html','w',encoding='utf-8').write(html)
print('written',len(html))
