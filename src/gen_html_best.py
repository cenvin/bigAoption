# -*- coding: utf-8 -*-
import json
base='/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d81-baf1a92ff000/'
S=json.load(open(base+'summary_best.json'))
years={'1年':1,'2年':2,'3年':3}

data=[]
for name in S['3年']:
    if name not in S['1年'] or name not in S['2年']: continue
    s3=S['3年'][name]
    anns=[S[w][name]['total']/years[w] for w in ['1年','2年','3年']]
    data.append({'name':name,'tot3':s3['total'],'ratio3':s3['ratio'],'mdd3':s3['mdd'],
                 'win3':s3['win'],'n3':s3['n'],'amin':min(anns),'anns':anns})
maxt=max(d['tot3'] for d in data); maxr=max(d['ratio3'] for d in data); maxa=max(d['amin'] for d in data)
for d in data:
    sw=min(d['n3']/36,1)
    d['score']=30*d['tot3']/maxt + 35*min(d['ratio3']/10,1) + 35*(d['amin']/maxa)*sw

def sname(name):
    direc=name[0]; d=name[1]; hold=name.split('持')[1][0]
    return f'{"实值" if direc=="实" else "虚值"}{d}档·持{hold}月'

# 三维度最佳
best_return=max(data,key=lambda x:x['tot3'])
best_ratio=max(data,key=lambda x:x['ratio3'])
best_stable=max(data,key=lambda x:x['amin'])
best_score=data[0]

# 综合评分表TOP15
data_sorted=sorted(data,key=lambda x:x['score'],reverse=True)
score_rows=''
for i,d in enumerate(data_sorted[:15],1):
    hl=' style="background:#fff8ec"' if d['name']==best_score['name'] else ''
    score_rows+=f'''<tr{hl}><td class="mono">{i}</td><td class="mono" style="text-align:left">{sname(d['name'])}</td>
<td class="mono" style="font-weight:700;color:#d9363e">{d['score']:.1f}</td>
<td class="mono">{d['tot3']:+,}</td><td class="mono" style="color:#1a9c5b">-{d['mdd3']:,.0f}</td>
<td class="mono">{d['ratio3']:.2f}</td><td class="mono">{d['win3']}/{d['n3']}</td>
<td class="mono">{d['amin']:,.0f}</td></tr>'''

# 全策略矩阵 (30种) - 按 档位×节奏 排列
matrix_rows=''
for direc in ['实','虚']:
    for hold in [1,2,3]:
        for d in range(1,6):
            name=f'{direc}{d}档_持{hold}月'
            s3=S['3年'].get(name); s1=S['1年'].get(name); s2=S['2年'].get(name)
            if not s3: continue
            def fmt(s,w):
                if not s: return '<td class="mono">-</td>'
                tot=s['total']; c='#d9363e' if tot>0 else '#1a9c5b'
                return f'<td class="mono" style="color:{c}">{tot:+,}</td>'
            tag=' ★' if name==best_score['name'] else ''
            matrix_rows+=f'''<tr><td class="mono" style="text-align:left">{sname(name)}{tag}</td>
{fmt(s1,'1年')}{fmt(s2,'2年')}{fmt(s3,'3年')}
<td class="mono" style="color:#1a9c5b">-{s3['mdd']:,.0f}</td><td class="mono">{s3['ratio']:.2f}</td>
<td class="mono">{s3['win']}/{s3['n']}</td></tr>'''

# 最佳策略资金曲线(用data_best)
R=json.load(open(base+'data_best.json'))
def curve_for(name):
    recs=R[name]['recs']; cum=[];s=0; ptsdata=[]
    for r in recs:
        if r['net'] is None: continue
        s+=r['net']; cum.append(s)
        ptsdata.append((r['ym'],s))
    return cum

w,h=1060,360; pl,pr,pt,pb=60,150,20,42; pw=w-pl-pr; ph=h-pt-pb
selected=[best_return['name'],best_score['name'],best_stable['name'],'实1档_持1月']
selected=list(dict.fromkeys(selected))
allv=[]
for name in selected: allv+=curve_for(name)
allv+=[0]
vmin=min(allv);vmax=max(allv);rng=vmax-vmin or 1
def X(i,n): return pl+pw*i/(n-1)
def Y(v): return pt+ph*(vmax-v)/rng
grid=''
for gv in [vmin,0,vmax,vmax/2]:
    gy=Y(gv)
    grid+=f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="#eceff3" stroke-dasharray="4 4"/>'
    grid+=f'<text x="{pl-8}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#9ca3af">{gv:,.0f}</text>'
colors=['#d9363e','#3b6fd4','#e8792b','#7c5cbf']
lines=''; legend=''
for idx,name in enumerate(selected):
    cum=curve_for(name); n=len(cum)
    pts=' '.join(f'{X(i,n):.1f},{Y(v):.1f}' for i,v in enumerate(cum))
    lines+=f'<polyline points="{pts}" fill="none" stroke="{colors[idx%4]}" stroke-width="2.5" opacity="0.9"/>'
    ly=pt+14+idx*28
    legend+=f'<line x1="{w-pr+8}" y1="{ly}" x2="{w-pr+28}" y2="{ly}" stroke="{colors[idx%4]}" stroke-width="3"/>'
    legend+=f'<text x="{w-pr+34}" y="{ly+4}" font-size="10.5" fill="#4b5563">{sname(name)}</text>'
curve=f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block">{grid}{lines}{legend}</svg>'

html=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>裸卖上证50Put 最优机械策略筛选</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f6f8;color:#1f2329;line-height:1.6;padding:32px 20px}}
.wrap{{max-width:1200px;margin:0 auto}}
h1{{font-size:25px;font-weight:700}}.sub{{color:#6b7280;font-size:13px;margin-top:6px}}
.card{{background:#fff;border:1px solid #e8eaed;border-radius:14px;padding:24px 26px;margin-top:20px;box-shadow:0 1px 3px rgba(0,0,0,.03)}}
h2{{font-size:17px;font-weight:650;margin-bottom:4px}}.note{{font-size:12px;color:#9ca3af;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}}
th{{background:#fafbfc;color:#6b7280;font-weight:600;font-size:11px;padding:9px 6px;text-align:center;border-bottom:1px solid #e8eaed;white-space:nowrap}}
td{{padding:7px 6px;text-align:center;border-bottom:1px solid #f0f1f3;white-space:nowrap}}
tr:hover td{{background:#fafbfc}}.mono{{font-variant-numeric:tabular-nums}}
ul{{margin-left:20px;font-size:13.5px;color:#374151}}li{{margin:7px 0}}
.hl{{background:#fff7f7;border-left:3px solid #d9363e;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.hl2{{background:#f0faf4;border-left:3px solid #1a9c5b;padding:12px 16px;border-radius:0 8px 8px 0;font-size:13.5px;margin-top:14px}}
.winners{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-top:18px}}
.win{{border:1px solid #e8eaed;border-radius:12px;padding:18px 20px;background:#fafbfc}}
.win .t{{font-size:12px;color:#6b7280}}.win .n{{font-size:19px;font-weight:700;margin:6px 0}}
.win .v{{font-size:13px;color:#374151;font-variant-numeric:tabular-nums}}
.foot{{text-align:center;color:#9ca3af;font-size:11px;margin-top:28px}}
@media(max-width:760px){{.winners{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">

<h1>裸卖上证50 Put · 最优机械策略筛选</h1>
<div class="sub">候选池30种 = 实值/虚值 × 1-5档 × 按月/隔月/隔两月移仓　|　评估窗口1年/2年/3年　|　单手·持有到期次日开新仓　|　2023-12 → 2026-11</div>

<div class="card">
<h2>四个维度的最佳策略</h2>
<div class="note">"最好"取决于目标——绝对收益、风险调整后收益、跨年稳定性，三者并不指向同一策略</div>
<div class="winners">
<div class="win"><div class="t">🏆 3年绝对收益最高</div><div class="n" style="color:#d9363e">{sname(best_return['name'])}</div>
<div class="v">累计 <b>{best_return['tot3']:+,}</b> 元 · 回撤 {best_return['mdd3']:,.0f} · 收益/回撤比 <b>{best_return['ratio3']:.2f}</b> · 胜率 {best_return['win3']}/{best_return['n3']}</div></div>
<div class="win"><div class="t">⚖️ 收益/回撤比最高</div><div class="n" style="color:#d9363e">{sname(best_ratio['name'])}</div>
<div class="v">累计 {best_ratio['tot3']:+,} 元 · 回撤仅 <b>{best_ratio['mdd3']:,.0f}</b> · 比 <b>{best_ratio['ratio3']:.2f}</b> · 胜率 {best_ratio['win3']}/{best_ratio['n3']}</div></div>
<div class="win"><div class="t">🛡️ 跨年最稳(最小年化最高)</div><div class="n" style="color:#1a9c5b">{sname(best_stable['name'])}</div>
<div class="v">1/2/3年年化 {best_stable['anns'][0]:,.0f}/{best_stable['anns'][1]:,.0f}/{best_stable['anns'][2]:,.0f} · 回撤 {best_stable['mdd3']:,.0f}</div></div>
<div class="win" style="background:#fff8ec;border-color:#f0d9a0"><div class="t">⭐ 综合评分最高(推荐)</div><div class="n" style="color:#d9363e">{sname(best_score['name'])}</div>
<div class="v">收益30%+风险调整35%+稳健35%加权 · 累计 {best_score['tot3']:+,} · 回撤 {best_score['mdd3']:,.0f} · 比 {best_score['ratio3']:.2f}</div></div>
</div>
</div>

<div class="card">
<h2>候选策略资金曲线（关键策略）</h2>
<div class="note">横轴为交易序号（非时间，因各策略交易频率不同），纵轴为累计盈亏</div>
{curve}
</div>

<div class="card">
<h2>综合评分 TOP15</h2>
<div class="note">评分 = 3年收益(30%) + 收益/回撤比(35%) + 跨年最小年化(35%，按样本量加权)。样本量小的长周期策略在稳健项打折</div>
<table><thead><tr><th>#</th><th>策略</th><th>综合分</th><th>3年累计</th><th>最大回撤</th><th>收益/回撤</th><th>胜率</th><th>最小年化</th></tr></thead>
<tbody>{score_rows}</tbody></table>
</div>

<div class="card">
<h2>全策略矩阵（30种）</h2>
<div class="note">各窗口累计收益（元）。注意：持2月/3月策略在1年窗口只有6/4笔交易，短窗口数据仅供参考</div>
<table><thead><tr><th style="text-align:left">策略</th><th>近1年</th><th>近2年</th><th>近3年</th><th>3年回撤</th><th>3年比</th><th>胜率</th></tr></thead>
<tbody>{matrix_rows}</tbody></table>
</div>

<div class="card">
<h2>结论：什么是"最好的机械策略"</h2>
<ul>
<li><b>若只看绝对收益：</b>{sname(best_return['name'])}，3年 {best_return['tot3']:+,}元、回撤仅 {best_return['mdd3']:,.0f}——这是"高收益+低回撤"的最佳组合，收益/回撤比高达 {best_return['ratio3']:.2f}。代价是每月只交易1次（一年4次），单笔金额大、持仓周期长。</li>
<li><b>风险调整后最优：{sname(best_ratio['name'])}</b>，收益/回撤比 {best_ratio['ratio3']:.2f} 全场最高，回撤仅 {best_ratio['mdd3']:,.0f}元、胜率 {best_ratio['win3']}/{best_ratio['n3']}。但需注意：它3年只赚 {best_ratio['tot3']:+,}元（月均约400元），高比值来自"几乎不赔付"的极小回撤，属于极端保守型——适合当" enhancement 增强"而非主策略。真正在"可观收益+低回撤"间平衡的是实3档持3月（比10.42、收益8.3万）。</li>
<li><b>若要跨年一致稳定：</b>{sname(best_stable['name'])}，1/2/3年年化收益都在 {best_stable['amin']:,.0f}以上，是唯一在三个窗口都不"挑行情"的策略。</li>
<li><b>综合推荐：</b>{sname(best_score['name'])}。它在收益、回撤、稳定性上取得最佳平衡。</li>
</ul>
<div class="hl"><b>规律总结：</b>①<b>拉长周期 > 增加档位</b>——持有的3月策略普遍比按月策略的收益/回撤比高2-3倍，因theta衰减更充分、过滤月度噪音；②<b>实值深档配长周期</b>（实3/4档持3月）是收益与回撤的最佳组合；③<b>虚值档回撤极小但收益天花板低</b>，适合保守账户；④过度深实值（5档）在按月时因赔付概率高反而收益崩塌，但配长周期能改善。</div>
<div class="hl2"><b>重要提醒：</b>长周期策略（持3月）在1年窗口只有4笔交易，统计意义弱——其"高收益/回撤比"部分是短样本偶然性。真正的信心来自3年11笔的稳健表现。且所有结论建立在过去3年指数上行背景下，遇趋势性大跌长周期单笔亏损更大。实盘的流动性、保证金占用、手续费未计入。</div>
</div>

<div class="card">
<h2>数据说明</h2>
<ul>
<li>档位：实值d档=指数上方第d个行权价，虚值d档=指数下方第d个行权价；网格≤2500取25点、>2500取50点。</li>
<li>移仓：单仓位滚动，持有到期后次日开新仓。按月=持1月(36期/3年)、隔月=持2月(18期)、隔两月=持3月(12期)。</li>
<li>盈亏=权利金−max(K−到期指数,0)，×100元/点；到期结算价以指数收盘价近似；权利金取开仓日收盘价。</li>
<li>年化收益=窗口累计收益/窗口年数；未计手续费、保证金成本与滑点，为毛收益。数据源：新浪财经，经 AkShare 获取。</li>
</ul>
</div>
<div class="foot">回测生成于 2026-11-27 · 仅供研究参考，不构成投资建议</div>
</div></body></html>'''
open('/workspace/裸卖上证50Put_最优机械策略筛选.html','w',encoding='utf-8').write(html)
print('written bytes',len(html))
print('best_return',best_return['name'],best_return['tot3'])
print('best_ratio',best_ratio['name'],best_ratio['ratio3'])
print('best_stable',best_stable['name'],best_stable['amin'])
print('best_score',best_score['name'],best_score['score'])
