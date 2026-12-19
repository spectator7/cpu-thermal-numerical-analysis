"""Produce a self-contained HTML report from the recomputed tables."""
from evaluate import *
from collections import Counter
tr=load('trials.csv');summary=load('summary.csv')
obs=load('observations.csv')
migration=load('migration.csv');decisions=load('decisions.csv')
dec={tuple(r[k] for k in ('modes','held','pct','metric','model','method')):r for r in decisions}
def vals(rows,k):return [float(r[k]) for r in rows]
def avg(rows,k):return mean(vals(rows,k))
def get(m,k):return float(next(r[k] for r in summary if r['mode']==m))
def between(a,b,k):
    return next(r for r in load('paired.csv') if r['mode']==a and r['reference']==b and r['metric']==k)
def ci(r):
    return f"{float(r['mean']):+.2f} [{float(r['lo']):+.2f}, {float(r['hi']):+.2f}]"
def tab(labels,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in labels.split())+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(c)+'</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def cells(r,cols,digits=2):
    return [f'{float(r[k]):.{digits}f}' for k in cols.split()]
def pairedplot():
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 352" font-family="sans-serif" font-size="14">'
    svg+='<rect width="940" height="352" fill="white"/>'
    for n,(key,title,low,high) in enumerate([('gap','平均绝对温差 (℃)',0,45),('peak','芯粒采样峰值 (℃)',60,82)]):
        offset=80+450*n
        def X(x):return offset+365*(x-low)/(high-low)
        svg+=f'<text x="{offset}" y="22" font-weight="bold">{title}</text>'
        for i in range(5):
            x=low+(high-low)*i/4
            svg+=f'<path d="M{X(x)} 35v280" stroke="#d5e1ea"/><text x="{X(x)}" y="340" text-anchor="middle">{x:g}</text>'
        for i,m in enumerate(MODES):
            q=[r for r in tr if r['mode']==m]
            y=52+35*i
            svg+=f'<text x="{offset-60}" y="{y+5}">{m}</text>'
            for j,v in enumerate(vals(q,key)):
                svg+=f'<circle cx="{X(v)}" cy="{y+(j-4.5)*1.65}" r="3" fill="#387a96" opacity=".7"/>'
            svg+=f'<path d="M{X(get(m,key))} {y-10}v20" stroke="#b84815" stroke-width="3"/>'
    svg+='</svg>'
    Path('spread.svg').write_text(svg,encoding='utf-8')
    return svg
def tally(n,pct,k='gap',model='observed',method='rate'):
    return [dec[str(n),str(i),str(pct),k,model,method] for i in range(1,11)]
def counts(seq):
    return '、'.join(f'{k} × {n}' for k,n in Counter(r['selected'] for r in seq).most_common())
def changed(a,b,k):return sum(i[k]!=j[k] for i,j in zip(a,b))
hot=min(MODES,key=lambda m:get(m,'peak'))
gap=min(MODES,key=lambda m:get(m,'gap'))
fast=max(MODES,key=lambda m:get(m,'rate'))
s="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>双芯粒调度的独立实测验证</title>
<style>body{max-width:1020px;margin:38px auto;padding:0 18px;color:#162f42;font:16px/1.75 system-ui}h1{font-size:clamp(24px,4vw,38px);line-height:1.3}h2{margin-top:36px;border-top:2px solid #106a70;padding-top:12px;font-size:21px}small,b{color:#076864}table{width:100%;white-space:nowrap;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums;font-size:14px}tr{border-bottom:1px solid #ddd}td,th{padding:6px}td:first-child,th:first-child{text-align:left}th,aside{background:#edf6f5}aside{padding:16px}svg{width:100%}.scroll{overflow:auto}@media print{body{font-size:12px}table{font-size:11px}svg,table{break-inside:avoid}h2{break-after:avoid}}</style>
<small>AMD Ryzen 9 5900X　 /　独立重复实验　 /　双进程、每段 8 秒</small>
<h1>缩小芯粒温差和降低峰值，应选同一种调度吗？</h1>"""
s+=f"""<aside>不限定吞吐量时，<b>{gap}</b> 的平均绝对温差最低（{get(gap,'gap'):.2f}℃），<b>{hot}</b> 的平均峰值最低（{get(hot,'peak'):.2f}℃），<b>{fast}</b> 的平均吞吐量最高（{get(fast,'rate'):.0f} 次/秒）。施加吞吐门槛后，选择见第 3 节。</aside>
<p>共 10 轮，每轮随机运行 8 种策略。AA、BB 表示两个进程集中在 A、B，AB 为各一个。M 后是两个进程一起跨芯粒迁移的周期（秒），每种周期从两侧各启动 5 次。每一段先读 1 秒基线，再运行 8 秒。这里的峰值取 Tccd1 和 Tccd2 两者的最大采样值，与 Tctl 的定义不同。</p>
<h2>01　每个点是一段任务</h2><p>蓝点为十次实测，橙线为均值。下表温度单位均为 ℃，± 为样本标准差。起温取任务开始处 Tctl。速率按两进程完整求和次数除以实际运行窗口计算。</p>"""
s+='<p>AA 与 M6 的吞吐均值只相差约 0.26 次/秒，不能据此断定谁更快。校正起温后，温差与峰值的最优策略分别仍为 AB 与 BB。</p>'
s+=pairedplot()
def pm(r,key):return f"{float(r[key]):.2f} ± {float(r[key+'_sd']):.2f}"
s+=tab('策略 起温 平均绝对温差 峰值 吞吐均值 吞吐中位数',[ [r['mode'],*cells(r,'initial_ctl'),pm(r,'gap'),pm(r,'peak'),round(float(r['rate'])),round(median(vals([v for v in tr if v['mode']==r['mode']],'rate')))] for r in summary])
s+='<h3>同一轮做差</h3><p>下表为左侧策略减右侧策略，括号内为逐项 95% 配对 t 区间（9 个自由度）。十轮样本有限，未做多重比较校正。初温、频率和背景任务没有完全固定。</p>'
s+=tab('对照 温差变化（℃） 峰值变化（℃） 吞吐变化（次/秒）',[[a+' − '+b]+[ci(between(a,b,k)) for k in ('gap','peak','rate')] for a,b in [('AB','AA'),('AB','BB'),('M2','M0.5'),('M4','M2'),('M6','M4')]])
s+='<h2>02　用原模型预测新实验</h2><p>沿用原仓库 migration_scan.csv（初温 30℃，RK4 步长 0.0625 秒）。8 秒为不迁移对照。为匹配原扫描，实测每 0.5 秒取一点。另列 20 毫秒实测峰值，展示采样遗漏。未在新数据上重新调参。初温不同，因此偏差包含工况差异。</p>'
s+=tab('周期/s 起侧 次数 仿真温差 实测温差 仿真峰值 实测峰值 高频峰值',[[r['period'],r['start'],r['n']]+cells(r,'scan_gap gap500 scan_peak peak500 peak20') for r in migration])
moving=[x for x in migration if float(x['period'])<8]
s+=f"""<p>50 段迁移任务的温差、峰值平均绝对误差分别为 {avg(moving,'mae_gap'):.2f}℃ 和 {avg(moving,'mae_peak'):.2f}℃。全 80 段中，20 毫秒比 500 毫秒采样的平均峰值高 {avg(tr,'peak')-avg(tr,'peak500'):.2f}℃。实际切换命令完成相对名义时刻最大延迟为 {max(vals(tr,'max_switch_ms')):.2f} 毫秒。</p>"""
s+='<h2>03　吞吐门槛与计数精度</h2><p>每次留出一轮，按其余九轮各策略平均吞吐量中最大值的指定比例筛选，再按训练轮平均实测指标最小选择。实测指标沿用 500 毫秒口径。留出轮不参与选择。下表比较 AA、BB、AB、M2、M4 五项及增加三种新周期后的八项结果。</p>'
rows=[]
for n in [5,8]:
    for pct in [95,97,98,99,100]:
        old,nom,real=[tally(n,pct,method=k) for k in ('batches','nominal','rate')]
        rows.append([n,str(pct)+'%',changed(old,nom,'pool'),changed(old,nom,'selected'),changed(nom,real,'pool'),counts(real),sum(int(v['passed']) for v in real)])
s+='<p>整百截断改为完整计数时，先统一除以 8 秒。再用实际时长替换 8 秒。变化列均为十折中的次数，选择目标为温差。</p>'
s+=tab('范围 门槛 补尾后候选变化 选择变化 校时后候选变化 最终选择 达标次数',rows)
s+=f"<p>每段每秒因截断平均少记 {avg(tr,'nominal')-avg(tr,'batches'):.2f} 次，最多少记 {max(float(x['nominal'])-float(x['batches']) for x in tr):.2f} 次。旧记录的尾数无法恢复，这里在同一批新任务上模拟截断。计数与背景负载造成的波动应分开理解。</p>"
s+='<p>按训练实测温差筛选，八项策略的 98% 门槛下，留出第 9 轮时，补回计数尾数使训练门槛从 5591.44 升至 5603.78 次/秒，AB 不再入围，选择从 AB 变为 M6。使用完整计数和实际时长后，留出轮仅 6/10 达到该门槛。对原结论应保留吞吐波动的限制。</p>'
s+='<h3>八种策略，98% 门槛</h3><p>另用冻结的旧模型从各段基线初温回放，仍仅以训练九轮的预测均值选择。额外温度是留出轮所选策略比同一候选集中实测最低值多出的量，不代表所有策略的全局最小值。</p>'
rows=[]
for k in ('gap','peak'):
    for model in ('observed','frozen'):
        ds=tally(8,98,k,model)
        rows.append(['温差' if k=='gap' else '峰值','训练实测' if model=='observed' else '冻结模型',counts(ds),sum(int(x['passed']) for x in ds),f"{avg(ds,'excess'):.2f}"])
s+=tab('目标 依据 选择 实际达标次数 平均额外温度/℃',rows)
s+='<h2>04　采样分辨率与参数辨识</h2><p>温度通道共 36,080 行。变化比例为相邻读数不同的占比，不能直接等同于硬件刷新频率。50 毫秒档用最近样本近似，实际名义间隔为 40 和 60 毫秒交替。比较时各段独立初始化。</p>'
freq=load('refresh.csv')
s+=tab('目标间隔/ms Tctl变值比例 Tccd1变值比例 Tccd2变值比例',[[ms]+[f"{float(x['fraction']):.1%}" for x in freq if int(x['ms'])==ms] for ms in [20,50,100,200,500]])
s+='<p>重新拟合只使用前 7 轮，后 3 轮统一在 20 毫秒实测序列上计算双通道 RMSE。对照原范围上限 12 和扩展上限 100（单位 s⁻¹）。a、b 是和、差模态衰减率，交换系数 c=(b−a)/2。时间常数单位为秒。训练误差包含基线，验证误差只取工作段。</p>'
rates=load('rates.csv')
s+=tab('拟合间隔/ms 上限 a b c 和τ 差τ 训练RMSE 验证RMSE',[[v['ms'],v['cap']]+cells(v,'a b c tau_sum tau_diff train_rmse test20',3) for v in rates])
s+='<p>这些参数为传感器响应的等效拟合值。采样粗于时间常数、最优速率接近边界或改变上限后误差相近时，不能把某个最优值解释为硬件的真实热学常数。各折共享数据，不能视为独立的十次验证。实验没有测量独立芯粒功耗。</p></html>'
static=float(load('static.csv')[-1]['rmse'])
s=s.replace('<p>这些参数',f'<p>20 毫秒拟合的差模态衰减率两次均达到搜索上限，不能把上限当作实测物性。对照：只凭芯粒进程数查前七轮的下一时点均温，最后三轮 20 毫秒工作段 RMSE 为 {static:.3f}℃。比较时应对照上表验证列。</p><p>这些参数')
adj=load('adjusted.csv')
sensitivity='<h3>起温校正</h3><p>模型控制轮次、策略与启动时的 Tctl、Tccd1、Tccd2，把每种策略的平均起温校正到全体均值。各格为原始均值 → 校正均值。该线性敏感性分析无法消除未观测的后台任务差异。</p>'
sensitivity+=tab('策略 温差℃ 峰值℃ 吞吐量',[[m]+[f"{float(r['raw']):.2f} → {float(r['adjusted']):.2f}" for r in adj if r['mode']==m] for m in MODES])
s=s.replace('<h2>02',sensitivity+'<h2>02')
Path('补充实验.html').write_text(s,encoding='utf-8')
