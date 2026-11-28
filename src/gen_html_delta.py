import json, base64, io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ART = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
D = json.load(open(ART + 'data_all_daily.json'))['res']
real = D['实P3档_持1月']
d020 = json.load(open(ART + 'data_delta020.json'))
d020d = json.load(open(ART + 'data_delta020_daily.json'))

# 权益曲线: 同日取最后一点
def curve(eq):
    m = {}
    for item in eq:
        if len(item) >= 2: m[item[0]] = item[1]
    return sorted(m.items())
c_real = curve(real['equity'])
c_020 = curve(d020['equity'])

# 画图
plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.plot([x[0] for x in c_real], [x[1] for x in c_real], color='#e74c3c', lw=1.6, label='ITM-3 Put (1/month)')
ax.plot([x[0] for x in c_020], [x[1] for x in c_020], color='#3498db', lw=1.6, label='0.20 Delta Put (1/month)')
ax.axhline(0, color='#999', lw=0.8)
ax.legend(loc='upper left', fontsize=9)
ax.set_title('3Y Equity: ITM-3 vs 0.20 Delta (same monthly rhythm)', fontsize=11)
ax.grid(alpha=0.25)
step = max(1, len(c_real) // 12)
ax.set_xticks([c_real[i][0] for i in range(0, len(c_real), step)])
ax.tick_params(axis='x', rotation=45, labelsize=7)
plt.tight_layout()
buf = io.BytesIO(); plt.savefig(buf, format='png', dpi=110); plt.close()
img = base64.b64encode(buf.getvalue()).decode()

# 逐期对比表
t_real = {t['E'][:7].replace('-', ''): t for t in real['trades']}
t_020 = {t['ym']: t for t in d020['trades']}
rows = []
for ym in sorted(set(t_real) | set(t_020)):
    a = t_real.get(ym); b = t_020.get(ym)
    if not a or not b: continue
    ka = a['legs'][0]['K']; pa = a['legs'][0]['prem']; na = a['net']
    kb = b['K']; pb = b['prem']; nb = b['net']; dl = b['delta']
    rows.append(f"<tr><td class='mono'>{ym}</td><td class='mono'>{ka}</td><td class='mono'>{pa:.1f}</td>"
                f"<td class='mono' style='color:{'#c0392b' if na>0 else '#27ae60'}'>{na:+,}</td>"
                f"<td class='mono'>{kb}</td><td class='mono'>{pb:.1f}</td><td class='mono'>{dl:.2f}</td>"
                f"<td class='mono' style='color:{'#c0392b' if nb>0 else '#27ae60'}'>{nb:+,}</td></tr>")

tr = real['total']; mr = real['mdd_daily']; wr = real['win']
t2 = d020['total']; m2 = d020['mdd']; w2 = d020['win']
r2 = t2 / m2 if m2 else 0
rr = tr / mr if mr else 0

html = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>
<title>0.20 Delta vs 三档实值Put 三年对比</title>
<style>
body{{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;max-width:1000px;margin:0 auto;padding:28px;color:#2c3e50;line-height:1.65}}
h1{{font-size:24px;border-bottom:3px solid #e74c3c;padding-bottom:10px}}
h2{{font-size:18px;margin-top:32px;border-left:4px solid #3498db;padding-left:10px}}
.kpi{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:20px 0}}
.card{{background:#f8f9fa;border-radius:10px;padding:16px;text-align:center;border-top:3px solid #3498db}}
.card.red{{border-top-color:#e74c3c}}
.card .v{{font-size:22px;font-weight:700;margin:6px 0}}
.card .l{{font-size:12px;color:#7f8c8d}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin:14px 0}}
th,td{{border:1px solid #e1e4e8;padding:7px 10px;text-align:right}}
th{{background:#34495e;color:#fff;font-weight:500}}
td.mono{{font-family:'SF Mono',Consolas,monospace}}
tr:nth-child(even){{background:#fafbfc}}
.note{{background:#fff8e6;border-left:4px solid #f39c12;padding:12px 16px;margin:16px 0;font-size:13px}}
.crit{{background:#fdecea;border-left:4px solid #e74c3c;padding:12px 16px;margin:16px 0;font-size:13px}}
img{{width:100%;border-radius:8px;border:1px solid #eee}}
.small{{font-size:12px;color:#7f8c8d}}
</style></head><body>
<h1>0.20 Delta Put vs 三档实值Put · 三年收益对比</h1>
<p class='small'>同为上证50股指期权 · 36期月度滚动 · 到期次日开仓持1月 · 权利金取真实合约收盘价 · 逐日盯市回撤 · 2023-11 至 2026-11</p>

<div class='kpi'>
<div class='card red'><div class='l'>三档实值 3年收益</div><div class='v' style='color:#c0392b'>+{tr:,}</div><div class='l'>名义敞口收益率 29.2%</div></div>
<div class='card'><div class='l'>0.20 Delta 3年收益</div><div class='v' style='color:#2980b9'>+{t2:,}</div><div class='l'>名义敞口收益率 7.7%</div></div>
<div class='card red'><div class='l'>收益 / 回撤比</div><div class='v'>{rr:.2f} <span style='font-size:13px;color:#7f8c8d'>vs</span> {r2:.2f}</div><div class='l'>实3档 / 0.20delta</div></div>
<div class='card'><div class='l'>胜率</div><div class='v'>{wr}/36 <span style='font-size:13px;color:#7f8c8d'>vs</span> {w2}/36</div><div class='l'>实3档 / 0.20delta</div></div>
</div>

<h2>一、同频率对比（都是每月1张）</h2>
<table>
<tr><th>指标</th><th>三档实值Put</th><th>0.20 Delta Put</th><th>差异</th></tr>
<tr><td style='text-align:left'>3年累计收益</td><td class='mono'>+{tr:,}</td><td class='mono'>+{t2:,}</td><td class='mono'>实值多 {tr-t2:,}</td></tr>
<tr><td style='text-align:left'>真实最大回撤（日盯）</td><td class='mono'>-{mr:,}</td><td class='mono'>-{m2:,}</td><td class='mono'>实值深 {mr-m2:,}</td></tr>
<tr><td style='text-align:left'>收益/回撤</td><td class='mono'>{rr:.2f}</td><td class='mono'>{r2:.2f}</td><td class='mono'>实值更优</td></tr>
<tr><td style='text-align:left'>名义敞口收益率</td><td class='mono'>29.24%</td><td class='mono'>{d020['ret_avg']}%</td><td class='mono'>实值 3.8倍</td></tr>
<tr><td style='text-align:left'>胜率</td><td class='mono'>{wr}/36 ({wr/36*100:.0f}%)</td><td class='mono'>{w2}/36 ({w2/36*100:.0f}%)</td><td class='mono'>0.20delta 更高</td></tr>
<tr><td style='text-align:left'>平均权利金</td><td class='mono'>134.4 点</td><td class='mono'>{sum(x['prem'] for x in d020['trades'])/len(d020['trades']):.1f} 点</td><td class='mono'>实值厚 9倍</td></tr>
<tr><td style='text-align:left'>实际平均delta</td><td class='mono'>≈0.75</td><td class='mono'>{sum(x['delta'] for x in d020['trades'])/len(d020['trades']):.2f}</td><td class='mono'>—</td></tr>
</table>

<div class='crit'><b>核心结论：</b>同样是每月卖1张，三档实值收益是0.20 delta的 <b>3.8倍</b>（7.86万 vs 2.08万），收益/回撤比也更高（{rr:.2f} vs {r2:.2f}）。0.20 delta 唯一的优点是胜率高（86% vs 67%）、回撤小，但代价是权利金太薄——平均只收15点（1500元），而实3档收134点（1.34万）。这与美股研究结论一致：<b>深度虚值"安全档"的高胜率是幻觉，薄权利金覆盖不了偶发的大跌</b>。</div>

<h2>二、权益曲线对比</h2>
<img src='data:image/png;base64,{img}' alt='权益曲线'>

<h2>三、为什么"0.20 delta是甜点档"的说法在这里不成立</h2>
<p>雪球上流传的"五年0.20 delta赚30万、是甜点档"，和我的结果看似矛盾，其实是<b>三个口径差异</b>造成的：</p>
<table>
<tr><th>差异</th><th>雪球那篇</th><th>本回测（月度口径）</th></tr>
<tr><td style='text-align:left'>开仓频率</td><td style='text-align:left'>每交易日1张（约1240笔）</td><td style='text-align:left'>每月1张（36笔）</td></tr>
<tr><td style='text-align:left'>同时持仓</td><td style='text-align:left'>峰值约34张叠加</td><td style='text-align:left'>始终1张</td></tr>
<tr><td style='text-align:left'>定档方法</td><td style='text-align:left'>BS模型 + 假设IV（HV60倍数）</td><td style='text-align:left'>真实合约收盘价反推IV</td></tr>
<tr><td style='text-align:left'>标的</td><td style='text-align:left'>上证50 + 沪深300 两个品种</td><td style='text-align:left'>仅上证50</td></tr>
</table>
<p>我按雪球口径（每日1张30DTE、持有到期）也跑了一遍上证50：<b>3年收益 +{d020d['total']:,}，{d020d['n']}笔交易，胜率{d020d['win']/d020d['n']*100:.1f}%，峰值同时持仓{d020d['peak_pos']}张</b>。这个数字看着吓人，但它是<b>34张叠加</b>堆出来的——资金占用是月度策略的34倍，年化收益率其实普通，且完全依赖2024-2026的上涨行情。雪球那篇自己也在文末承认："绝对值对IV假设极敏感，悲观假设下0.30五年只赚7.7万，乐观假设下赚69.8万。"——用模型假设IV，数字可以差10倍。</p>

<div class='note'><b>频率才是决策关键：</b>如果你想要"低回撤、高胜率、心理压力小"，0.20 delta月度策略（回撤1.77万、胜率86%）确实更舒服；如果你追求绝对收益且能扛住3万回撤，三档实值明显更划算。<b>两者不是"谁更好"，而是资金规模和风险偏好的选择。</b></div>

<h2>四、36期逐期明细对比</h2>
<table>
<tr><th>合约月</th><th>实3档K</th><th>实3档权利金</th><th>实3档净盈亏</th><th>0.20d的K</th><th>0.20d权利金</th><th>实际delta</th><th>0.20d净盈亏</th></tr>
{''.join(rows)}
</table>
<p class='small'>注：0.20 delta档位按开仓日真实期权链用Black-Scholes反推隐含波动率后选最接近0.20的行权价；实3档按交易所真实行权价网格取现价上方第3档。两策略权利金均为合约当日收盘价。回撤按逐日盯市（权益=已实现+浮盈）计算。未计手续费、滑点、保证金资金成本。</p>
</body></html>"""

open('/workspace/0.20delta对比三档实值Put_三年.html', 'w', encoding='utf-8').write(html)
print('报告生成:', '/workspace/0.20delta对比三档实值Put_三年.html')
print('实3档', tr, mr, wr, '| 0.20delta', t2, m2, w2, '| 日频', d020d['total'], d020d['n'])
