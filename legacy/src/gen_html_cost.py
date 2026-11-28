# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_settle_impact.json'))

def table():
    rows=''
    for r in D['records']:
        dc='#d9363e' if r['diff']>0 else ('#1a9c5b' if r['diff']<0 else '#9ca3af')
        src_col='#2b6cb0' if r['src']=='IH结算价' else '#9ca3af'
        rows+=f'''<tr><td class="mono">{r['E']}</td><td class="mono">{r['K']}</td><td class="mono">{r['close']}</td>
<td class="mono" style="color:{src_col}">{r['ST']}</td><td class="mono sm" style="color:{src_col}">{r['src']}</td>
<td class="mono" style="color:{dc}">{r['orig']:+,}</td><td class="mono" style="color:{dc}">{r['new']:+,}</td><td class="mono" style="color:{dc}">{r['diff']:+,}</td></tr>'''
    return '<table><thead><tr><th>到期日</th><th>行权价K</th><th>指数收盘</th><th>交割结算价</th><th>来源</th><th>原净盈亏</th><th>修正净盈亏</th><th>差异</th></tr></thead><tbody>'+rows+'</tbody></table>'

diff=D['diff']; pct=diff/D['total_orig']*100
html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>指数点位算成本的三层准确性核查</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:30px 18px}}
.wrap{{max-width:1080px;margin:0 auto}}
h1{{font-size:24px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:22px 24px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:11.5px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:10px;padding:8px 4px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:6px 4px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
.mono{{font-variant-numeric:tabular-nums}}.sm{{font-size:10px}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:8px 0}}
.ok{{background:#e8f7ee;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.warn{{background:#fff4e5;border-left:3px solid #e8792b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.bad{{background:#fdecec;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.tiers{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:16px}}
.tier{{border:1px solid #e8eaed;border-radius:10px;padding:16px}}
.tier .h{{font-size:13px;font-weight:700;margin-bottom:8px}}
.tier .st{{font-size:11px;display:inline-block;padding:2px 8px;border-radius:10px;margin-bottom:8px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:18px;font-weight:700;margin-top:4px}}
.scroll{{max-height:560px;overflow-y:auto}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.tiers,.kpis{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">

<h1>用指数点位算成本，准确吗？</h1>
<div class="sub">拆解回测中指数点位的三个用途，逐层核查准确性。以卖实3档Put（3年+78,585）为例</div>

<div class="card">
<h2>结论速览：三个用途，两个准确，一个有偏差</h2>
<div class="tiers">
<div class="tier"><div class="h">① 开仓权利金</div><div class="st" style="background:#e8f7ee;color:#1a9c5b">准确 ✓</div>
<div style="font-size:12px;color:#4b5563">用的是期权合约<b>真实收盘价</b>（如76.8点、93.4点），不是指数点位推算的。权利金由市场供需与波动率决定，与指数无固定比例。唯一误差是收盘价vs实际成交价的滑点。</div></div>
<div class="tier"><div class="h">② 选档位/行权价</div><div class="st" style="background:#e8f7ee;color:#1a9c5b">准确 ✓</div>
<div style="font-size:12px;color:#4b5563">用开仓日指数点位S确定"上方第3档"行权价K。交易所本就按标的指数收盘价挂盘行权价，此口径与规则一致。同花顺与新浪点位已核对完全一致。</div></div>
<div class="tier"><div class="h">③ 到期结算价</div><div class="st" style="background:#fdecec;color:#d9363e">有偏差 ✗</div>
<div style="font-size:12px;color:#4b5563">此前用<b>指数收盘价</b>算内在价值，但中金所规则是<b>到期日最后2小时指数均价</b>。11个样本平均偏差9.12点（912元/手），个别达26点。</div></div>
</div>
</div>

<div class="card">
<h2>关键问题：到期结算价用错了</h2>
<div class="bad"><b>中金所《股指期权合约交易细则》第二十二条：</b>"股指期权合约交割结算价为最后交易日标的指数最后2小时的算术平均价。" 而此前回测到期内在价值 = max(K − 指数收盘价, 0)，用的是收盘价。<b>这是口径错误，不是数据错误。</b></div>
<div class="note" style="margin-top:14px">用IH股指期货到期日结算价作为代理（期货交割结算价规则相同，均为最后2小时均价），核对11个到期日：</div>
<div class="kpis">
<div class="kpi"><div class="lab">样本数</div><div class="val">11</div><div class="sm">到期日</div></div>
<div class="kpi"><div class="lab">平均绝对偏差</div><div class="val" style="color:#e8792b">9.12点</div><div class="sm">912元/手</div></div>
<div class="kpi"><div class="lab">最大偏差</div><div class="val" style="color:#d9363e">26.64点</div><div class="sm">2024-11-15</div></div>
<div class="kpi"><div class="lab">偏差方向</div><div class="val">双向</div><div class="sm">有正有负</div></div>
</div>
<div class="warn"><b>为什么偏差双向：</b>尾盘涨则均价&lt;收盘（结算价偏低），尾盘跌则均价&gt;收盘（结算价偏高）。例：2024-11-15指数收在当日最低2671.45，但最后2小时均价2698.09，差+26.64点——全天单边下跌、尾盘跳水造成。2024-05-17则相反，收盘2524但均价2501.52，差−22.65点。</div>
</div>

<div class="card">
<h2>对收益的实际影响</h2>
<div class="note">11期用精确IH结算价，其余25期用全天均价(O+H+L+C)/4代理（介于收盘与最后2小时均价之间，为近似估算）</div>
<div class="kpis">
<div class="kpi"><div class="lab">原口径收益</div><div class="val">+{D['total_orig']:,}</div><div class="sm">指数收盘结算</div></div>
<div class="kpi"><div class="lab">修正后(估算)</div><div class="val" style="color:#d9363e">+{D['total_new']:,}</div><div class="sm">最后2小时均价</div></div>
<div class="kpi"><div class="lab">差异</div><div class="val" style="color:{('#d9363e' if diff>0 else '#1a9c5b')}">{diff:+,}</div><div class="sm">约{pct:+.1f}%</div></div>
<div class="kpi"><div class="lab">单期最大差异</div><div class="val">4,438</div><div class="sm">元/手</div></div>
</div>
<div class="ok"><b>影响有限且方向随机：</b>36期中12期收益上修、20期下修，正负抵消后净影响约 {diff:+,} 元（{pct:+.1f}%）。对<b>累计收益</b>的结论（卖实3档P是收益最高的档位）不构成反转；但对<b>单期盈亏</b>和<b>按日盯市回撤的峰值时点</b>有实质影响——到期日那一天的权益会因结算价口径不同而跳变。</div>
</div>

<div class="card">
<h2>逐期影响明细（36期）</h2>
<div class="note">蓝色为精确IH结算价，灰色为全天均价代理。修正净盈亏 = (权利金 − max(K − 交割结算价,0))×100</div>
<div class="scroll">{table()}</div>
</div>

<div class="card">
<h2>如何彻底修正</h2>
<ul>
<li><b>理想方案：</b>取每个到期日13:00–15:00的指数1分钟线，按秒/分钟算术平均算交割结算价。新浪与东财的分钟接口在当前环境连不上或仅覆盖近1个月，无法回溯3年全历史。</li>
<li><b>可行替代：</b>用IH期货当月合约到期日的交易所结算价（iFinD可取，规则等同指数最后2小时均价）。本报告11期已用此法，其余受限于免费额度未逐期取全。</li>
<li><b>实务提示：</b>若是实盘交易，到期日可按行权结算价直接了结，或提前在14:57前平仓规避结算价不确定性——机械持有到期的回测本身就假设了接受这个结算价。</li>
<li><b>其他未计成本：</b>手续费（约0.23‱）、买卖价差滑点、保证金资金成本、深度实值合约的流动性折价——这些对小资金量的影响可能比结算价偏差更大。</li>
</ul>
</div>
<div class="foot">核查生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/指数点位算成本_准确性核查.html','w',encoding='utf-8').write(html)
print('written',len(html))
