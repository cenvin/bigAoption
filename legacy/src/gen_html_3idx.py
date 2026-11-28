# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D=json.load(open(base+'data_3idx_p.json'))
MKNAME={'50':'上证50','300':'沪深300','1000':'中证1000'}
order=['虚5档','虚4档','虚3档','虚2档','虚1档','实1档','实2档','实3档','实4档','实5档']

def table(mk):
    rows=''
    for nm in order:
        v=D[mk][nm]
        ret=v['ret_avg']; rp=v['ret_period']
        warn=' <span style="color:#e8792b;font-size:9px">缺期</span>' if v['n']<36 else ''
        # 高亮该品种最高ret_avg
        hl=' style="background:#fff7f7;font-weight:700"' if ret==max(x['ret_avg'] for x in D[mk].values()) else ''
        rows+=f'''<tr{hl}><td class="mono">{nm}{warn}</td>
<td class="mono" style="color:{'#d9363e' if v['total']>0 else '#1a9c5b'}">{v['total']:+,}</td>
<td class="mono" style="color:#1a9c5b">-{v['mdd']:,}</td>
<td class="mono">{v['n']}</td>
<td class="mono" style="font-weight:700;color:#d9363e">{ret:.2f}%</td>
<td class="mono">{rp:.2f}%</td><td class="mono sm">{v['cagr']:.2f}%</td></tr>'''
    return '''<table><thead><tr><th>档位</th><th>3年收益(元)</th><th>真实回撤(元)</th><th>期数</th><th>名义敞口收益率</th><th>逐期累加</th><th>年化</th></tr></thead><tbody>'''+rows+'</tbody></table>'

best={}
for mk in D:
    b=max(D[mk].items(),key=lambda x:x[1]['ret_avg'])
    best[mk]=(b[0],b[1]['ret_avg'])

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>三品种Put按月滚动 虚5-实5档对比</title>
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
.kpis{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:16px}}
.kpi{{background:#fafbfc;border:1px solid #e8eaed;border-radius:10px;padding:14px;text-align:center}}
.kpi .lab{{font-size:11px;color:#6b7280}}.kpi .val{{font-size:18px;font-weight:700;margin-top:4px}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.kpis{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">

<h1>三品种 Put 按月滚动：虚5–实5档三年对比</h1>
<div class="sub">上证50 / 沪深300 / 中证1000，各10个档位，到期次日开仓、持1月。回撤按日盯市；名义敞口收益率=3年累计收益÷平均名义敞口（开仓指数点位×100元）</div>

<div class="card">
<h2>各品种名义敞口收益率最高档位</h2>
<div class="kpis">
<div class="kpi"><div class="lab">上证50</div><div class="val" style="color:#d9363e">{best['50'][0]}</div><div class="sm">{best['50'][1]:.2f}% / 3年</div></div>
<div class="kpi"><div class="lab">沪深300</div><div class="val" style="color:#d9363e">{best['300'][0]}</div><div class="sm">{best['300'][1]:.2f}% / 3年</div></div>
<div class="kpi"><div class="lab">中证1000</div><div class="val" style="color:#d9363e">{best['1000'][0]}</div><div class="sm">{best['1000'][1]:.2f}% / 3年</div></div>
</div>
<div class="hl"><b>规律：</b>三个品种最优档位都落在<b>实值偏深</b>区域（上证50实3、沪深300实5、中证1000实1/实4）。说明适度实值——权利金厚、时间价值衰减收益大——是名义敞口收益率最大化的共同选择，但代价是回撤也更深。</div>
</div>

<div class="card">
<h2>① 上证50（36期完整）</h2>
<div class="note">实3档收益率最高（29.24%，年化9.49%），也是绝对收益最高（+78,584）。三个品种中数据最完整</div>
{table('50')}
</div>

<div class="card">
<h2>② 沪深300</h2>
<div class="note">虚值档36期完整；实值档因深度合约数据缺失仅23-25期，收益率与回撤的绝对金额仅供参考，但逐期收益率口径可用</div>
{table('300')}
</div>

<div class="card">
<h2>③ 中证1000</h2>
<div class="note">波动最大——回撤普遍10万以上，远超另两个品种。实1档收益率最高（29.15%）且收益绝对额最大（+178,739），实4档逐期累加最高（30.28%）</div>
{table('1000')}
</div>

<div class="card">
<h2>横向对比与结论</h2>
<ul>
<li><b>收益率最高的档位：</b>上证50是实3档（29.24%），沪深300是实5档（25.52%，但仅23期），中证1000是实1档（29.15%）。共同点是都偏实值。</li>
<li><b>风险差异巨大：</b>中证1000的回撤（8.8万–15万）是上证50（0.9万–3.3万）的4–10倍，虽然名义敞口收益率相近，但单位收益承担的风险完全不同。中证1000波动率高，卖方权利金厚但尾部风险也大。</li>
<li><b>沪深300表现偏弱：</b>名义敞口收益率最高25.52%，低于上证50和中证1000的29%——近3年沪深300波动偏低、时间价值衰减收益有限。</li>
<li><b>档位与收益非单调：</b>每个品种都是"先升后降"——从虚5到实3/实4递增，最实档（实5）反而回落（除沪深300外）。过度实值 Delta接近1，权利金的时间价值成分变薄，性价比下降。</li>
</ul>
<div class="hl3"><b>数据说明：</b>①沪深300实值档仅23-25期、中证1000实值档23-30期，因新浪深度合约日线缺失，用相邻行权价回退后仍有部分期无数据；表中收益率按有效交易日计算，期数已标注。②中证1000行权价间距：5000以下50点、5000以上100点；上证50/沪深300：≤2500用25点、>2500用50点，均按交易所真实网格。③回撤按日盯市（浮盈=开仓权利金−当日权利金）。④未计手续费与滑点。</div>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/三品种Put虚5实5档_三年对比.html','w',encoding='utf-8').write(html)
print('written',len(html))
