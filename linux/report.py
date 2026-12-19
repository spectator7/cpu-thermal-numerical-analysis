from model import *
from pathlib import Path
import json
p=json.loads(Path('parameters.json').read_text(encoding='utf-8'))
g=load('groups.csv')
labels=dict(A='单核 A',B='单核 B',AA='集中 A',BB='集中 B',AB='均分',M2='迁移 2 s',M4='迁移 4 s')
groups={r['mode']:r for r in g}
def table(headers,rows):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+v+'</th>' for v in headers.split())+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(c)+'</td>' for c in r)+'</tr>' for r in rows)+'</tbody></table></div>'
def fmt(x):return f'{float(x):.2f}'
def series(k,v):
 return [float(r[k]) for r in v]
def chart(rows,keys,names,time='sec',lo=20,hi=80):
 t=series(time,rows);colors=['#007666','#e16c36','#344875']
 X=lambda x:50+750*(x-t[0])/(t[-1]-t[0])
 Y=lambda v:225-190*(v-lo)/(hi-lo)
 s='<svg viewBox="0 0 840 270" role="img" aria-label="'+'、'.join(names)+'">'
 for j in range(5):
  x=t[0]+(t[-1]-t[0])*j/4;v=lo+(hi-lo)*j/4
  s+=f'<path stroke="#dce2e7" d="M50 {Y(v)}h750"/><text x="4" y="{Y(v)+4}">{v:g}</text><text x="{X(x)}" y="253" text-anchor="middle">{x:.0f}s</text>'
 for i,(key,name) in enumerate(zip(keys,names)):
  points=' '.join(f'{X(x):.2f},{Y(y):.2f}' for x,y in zip(t,series(key,rows)))
  s+=f'<text x="{50+225*i}" y="19" fill="{colors[i]}">{name}</text><polyline fill="none" stroke="{colors[i]}" stroke-width="1.8" points="{points}"/>'
 return s+'</svg>'
def group_table(rows):
 def pm(r,k):return fmt(r[k])+' ± '+fmt(r[k+'_sd'])
 return table('分配 线程 起温 峰值±标准差 平均温度 CCD峰值 CCD温差 求和次数/秒',[[labels.get(r['mode'],'+'.join(r['mode'])),r['threads'],fmt(r['start']),pm(r,'peak'),fmt(r['avg']),fmt(r['maxccd']),fmt(r['gap']),round(float(r['rate']))] for r in rows])
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>任务调度与双芯粒温度响应</title>
<style>body{margin:36px auto;padding:0 20px;max-width:960px;color:#183047;font:16px/1.8 system-ui}h1{font-size:clamp(26px,4vw,38px);line-height:1.35}h2{margin:38px 0 10px;border-top:2px solid #14786d;padding-top:12px;font-size:22px}small,b{color:#007666}table{border-collapse:collapse;width:100%;text-align:right;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}th,td{padding:6px;border-bottom:1px solid #dce2e7}th{background:#edf5f4}td:first-child,th:first-child{text-align:left}.scroll{overflow:auto}svg{width:100%;font-size:14px}aside{padding:15px;background:#eef6f3} @media print{body{font-size:12px}table{font-size:11px}svg{max-height:210px}table,svg,aside{break-inside:avoid}h2{break-after:avoid}}</style>
<small>数值分析课程实验　/　实测　/　AMD Ryzen 9 5900X</small>
<h1>同样数量的线程，分散到两个芯粒会更凉吗？</h1>"""
def difference(a,b,key='peak'):return float(groups[a][key])-float(groups[b][key])
html+=f"""<aside>双线程均分的平均峰值比集中在 A 低 {abs(difference('AB','AA')):.2f}℃，比集中在 B 高 {difference('AB','BB'):.2f}℃。2、4、6 核三档共 9 次同轮对照中，均分的峰值全部高于集中 B。6 核均分的平均起温也比集中 B 高 3.17℃，单位时间完成量高约 5.9%，因此不能把全部差异归于调度。以下数据来自短时测试，每种配置重复三次，不能外推为持续满载结果。</aside>
<h2>01　先比较同等并发下的调度策略</h2>
<p>处理器有两个各含 6 个物理核心的芯粒 A 和 B。每个进程占一个独立物理核心，各自反复求和。各段从启动后第一个样本开始统计。温度单位为 ℃，峰值为各段 Tctl 最大读数的均值，± 后为三次样本标准差。CCD 温差取两路温度差的绝对值再平均。</p>
<h3>单、双线程 · 运行 8 秒，间歇 6 秒</h3>"""+group_table(g[:7])
html+='<p>每 2 秒迁移和每 4 秒迁移均未低于集中在 B 的平均峰值。B 的单位时间完成量也稍低，未控制实际功耗。</p>'
if len(g)>7:
 html+='<h3>多核扩展 · 约 40% 占空比，运行 6 秒，间歇 4 秒</h3><p>首次连续计算尝试在 6 核集中 A 时触发 80℃ 实验停止条件（Tccd1 80.5℃），未纳入汇总。重新统一采用每周期约 8 毫秒计算、余下时间等待至 20 毫秒。下表分配为 A+B 的工作进程数。起温随测试顺序变化，表中提供起温均值供检查。8、12 核只列均分配置。</p>'+group_table(g[7:])
 for x,y,z in [('40','04','22'),('60','06','33')]:
  html+=f"<p>{groups[z]['threads']} 核均分的平均峰值相对集中 A 为 {difference(z,x):+.2f}℃，相对集中 B 为 {difference(z,y):+.2f}℃。均分每秒求和次数相对两者分别变化 {100*difference(z,x,'rate')/float(groups[x]['rate']):+.1f}% 和 {100*difference(z,y,'rate')/float(groups[y]['rate']):+.1f}%。</p>"
 html+='<h3>多核实测全程 · 秒 / ℃</h3>'+chart(load('scale.csv'),['Tctl','Tccd1','Tccd2'],['控制温度','芯粒 A','芯粒 B'])
from paired import contrasts
html+='<h3>把三轮拆开看</h3><p>每轮计算均分峰值减去同轮集中峰值（℃）。负值代表均分较低。2 核是连续计算，4、6 核为间歇计算，跨行比较需注意负载区别。</p>'
html+=table('并发数 集中位置 第一轮 第二轮 第三轮 平均差值',[[r['threads'],r['reference']]+[f"{r[k]:+.2f}" for k in ['d1','d2','d3','average']] for r in contrasts()])
html+='<h2>02　芯粒温度能否用双节点方程预测？</h2>'
a,b,E=p['dual']
html+=f"""<p>只在单、双线程系列拟合。以 nᵢ ∈ {{0,1,2}} 表示本芯粒进程数，Eᵢ(nᵢ) 是负载对应的驱动温度。对 i、j 两个不同芯粒，假设对称交换，两个节点具有相同的衰减率。</p>
<aside>dTᵢ/dt = a [Eᵢ(nᵢ) − Tᵢ] + c (Tⱼ − Tᵢ)<br>
a = {a:.3f} s⁻¹，c = {(b-a)/2:.3f} s⁻¹。和、差模态衰减率分别为 a 与 b = a + 2c = {b:.3f} s⁻¹。</aside>
<p>将和与差记作 S、D，每段输入不变时有 S∞ = E₁ + E₂、D∞ = a(E₁ − E₂)/b。用 z(t+h) = z∞ + [z(t) − z∞] exp(−rh) 逐段精确推进。训练集从 0 到 204 秒，给定衰减率后以最小二乘估计驱动项。</p>"""
html+=table('驱动项 空闲 单进程 双进程',[[k]+list(map(fmt,E[i:i+3])) for i,k in [(0,'A'),(3,'B')]])
html+='<p>第三轮用第 204 秒实测值初始化，后续 196 个时点只输入分配计划，不回填温度。单节点以有无任务预测两路均温并给出相同读数，静态查表按各自进程数取训练均温，独立双节点令 c = 0。误差不含初值。</p>'
names={'static':'静态查表','dual':'耦合双节点','independent':'独立双节点','single':'单节点'}
scores=load('errors.csv')
html+=table('方法 联合RMSE A路RMSE B路RMSE 联合MAE',[[names[r['model']]]+[fmt(r[k]) for k in ['rmse','A','B','mae']] for r in scores[:4]])
pred=[r for r in load('predictions.csv') if r['dataset']=='test']
for k in ['A','B']:html+=chart(pred,[k,'dual'+k],[k+' 实测 / ℃','耦合模型预测 / ℃'])
html+='<p>保留芯粒位置有助于减少误差，但耦合模型相对静态查表的改善不足 0.1℃。图中未分配实验任务的芯粒的短时尖峰难以预测，不能仅凭温度变化判断热传导方向。</p>'
html+='<h3>将训练样本抽稀，验证集保持不变</h3>'+table('训练间隔/s 和模态τ/s 差模态τ/s c/s⁻¹ 验证RMSE/℃',[[f'{float(x):.3f}' for x in r.values()] for r in load('sensitivity.csv')])
html+='<p>时间常数短于原采样间隔，抽稀时拟合速率接近搜索上界。拟合值仅描述这一组读数的快速响应，无法据此确定材料热参数。未经标定的功率与频率变化、后台进程及传感器刷新也可能影响读数。</p>'
html+=f"""<h2>03　数值验证与稳定性</h2>
<p>用拟合方程的解析传播做基准。两节点从 30℃ 启动，A 上两个进程、B 空闲，在 1/b = {1/b:.4f} 秒时比较最大绝对误差。观测阶 p = log₂(eₙ/e₂ₙ)。</p>"""
conv=load('convergence.csv')
def cell(r):
 return f"{float(r['error']):.2e} / "+(fmt(r['observed']) if r['observed'] else '—')
html+=table('步数 Euler误差/阶 改进Euler误差/阶 RK4误差/阶',[[conv[i]['n']]+[cell(conv[i+k]) for k in [0,6,12]] for i in range(6)])
html+=f'<h3>真实调度序列上的积分误差</h3><p>对同一模型和第三轮输入，列出与分段解析解之间的最大温度偏差。Euler 在差模态上的放大因子为 1 − bh，故需 h &lt; 2/b ≈ {2/b:.3f} 秒。采样间隔 0.5 秒直接作为 Euler 步长会失稳。极大数值是算法发散，并非实际温度。</p>'
comp=load('integration.csv')
html+=table('名义步长/s Euler 改进Euler RK4',[[comp[i]['h']]+[f"{float(comp[i+k]['maxerror']):.3g}" for k in [0,6,12]] for i in range(6)])
html+='<p>缩小步长可减少积分误差，无法消除模型对真实温度的预测偏差。</p>'
html+='<h2>04　两组独立辅助观测</h2>'
intel=load('passive_intel.csv')
keys=[k for k in intel[0] if k.endswith('_C') and k.startswith('core')]
mx=max(max(float(r[k]) for k in keys)-min(float(r[k]) for k in keys) for r in intel)
html+=f'<p>Intel · Intel i9-10980XE。沿用此前 32 秒、16 次被动观测。全机平均忙碌率 {mean(series("busy_pct",intel)):.2f}%，最大同时核温差 {mx:g}℃。每个小格对应一个温度样本，横向间隔 2 秒。仅按编号排列，不能据此推断芯片空间分布或把温差归因于某个进程。</p>'
html+='<svg viewBox="0 0 840 430"><text x="12" y="18">物理核</text><text x="100" y="18">2 秒 → 32 秒　 蓝绿为低温，橙色为高温　/ ℃</text>'
for j,k in enumerate(keys):
 y=30+22*j
 html+=f'<text x="12" y="{y+15}">#{k[4:-2]}</text>'
 for i,v in enumerate(series(k,intel)):
  x=100+i*45
  q=min(1,max(0,(v-30)/30))
  html+=f'<rect x="{x}" y="{y}" width="44" height="21" fill="rgb({round(170+85*q)},{round(226-65*q)},{round(224-110*q)})"/><text x="{x+12}" y="{y+16}">{v:g}</text>'
html+='</svg>'
mac=load('mac.csv')[80:]
t=series('sec',mac);y=series('tdie_mean',mac)
z=predict1(t,y,series('next_load',mac),p['mac'])
for r,v in zip(mac,z):r['pred']=v
html+=f"""<p>Mac · Apple M6。以先前 PMU tdie 通道均值为观测，按前 80 个样本拟合单节点模型，在第 80 秒重新初始化。第二段预测 RMSE 为 {p['mac_rmse']:.2f}℃。通道位置不同，不与 AMD 直接比较绝对温度。</p>"""
html+=chart(mac,['tdie_mean','pred'],['PMU 均值 / ℃','预测 / ℃'],lo=32,hi=48)
html+='<h2>05　结果适用范围</h2><p>结论限于该台 5900X 的短时 Python 整数任务。不同核心的频率和后台负载、残余热量与风扇变化均可能影响结果。各策略仅三次，未测任务功耗，不能给出等功耗结论、长期散热能力排名或精确热阻。</p></html>'
Path('结果.html').write_text(html,encoding='utf-8')
