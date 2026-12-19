"""Build a self-contained study page and reusable vector figures."""
from math import log10
from pathlib import Path
from statistics import mean
from model import load

labels = ['AA','BB','AB','M2','M4']
methods = ['Euler','BE','Heun','RK4']
colors = ['#146d68','#b44a24','#3957a0','#773881']
rows = load('schedule_validation.csv')
choices = load('schedule_choices.csv')
solvers = load('solver_comparison.csv')
scan = load('migration_scan.csv')
profile = load('rate_profile.csv')


def table(head, body):
    return ('<div><table><thead><tr>'+''.join(f'<th>{x}</th>' for x in head.split())+
            '</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in row)+
            '</tr>' for row in body)+'</tbody></table></div>')


def figure(file, title, xs, series, ticks, xlabel, bars=False):
    lo,hi = ticks[0],ticks[-1]
    def y(v):
        return 277-208*(v-lo)/(hi-lo)
    def x(i):
        return 66+724*(i+.5*bars)/(len(xs)-1+bars)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 345" role="img" aria-label="{title}" style="font:14px sans-serif;fill:#193650">',
           '<rect width="840" height="345" fill="white"/>',
           f'<text x="16" y="23" font-size="17" font-weight="bold">{title}</text>']
    for v in ticks:
        svg.append(f'<path d="M66 {y(v)}h724" stroke="#dce6e9"/><text x="56" y="{y(v)+5}" text-anchor="end">{v:g}</text>')
    for i,label in enumerate(xs):
        svg.append(f'<text x="{x(i)}" y="300" text-anchor="middle">{label}</text>')
    for j,(name,values) in enumerate(series):
        color = colors[j]
        assert len(values)==len(xs) and all(lo<=v<=hi for v in values)
        svg.append(f'<text x="{66+j*183}" y="50" fill="{color}">■ {name}</text>')
        if bars:
            for i,v in enumerate(values):
                svg.append(f'<rect x="{x(i)+(j-1)*30-13}" y="{y(v)}" width="26" height="{277-y(v)}" fill="{color}"/>')
        else:
            points = ' '.join(f'{x(i):.2f},{y(v):.2f}' for i,v in enumerate(values))
            svg.append(f'<polyline points="{points}" stroke="{color}" stroke-width="2.4" fill="none"/>')
            for i,v in enumerate(values):
                svg.append(f'<circle cx="{x(i)}" cy="{y(v)}" r="3.6" fill="{color}"/>')
    svg.append(f'<text x="428" y="330" text-anchor="middle">{xlabel}</text></svg>')
    content = ''.join(svg)
    Path(file+'.svg').write_text(content,encoding='utf-8')
    return content


def mae(key,metric):
    return mean(abs(float(r[key+'_'+metric])-float(r['obs_'+metric])) for r in rows)


def select(pct,metric='gap',model='rk'):
    return [r for r in choices if (r['pct'],r['metric'],r['model'])==(str(pct),metric,model)]


html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>双芯粒调度实验 · 温差与峰值</title>
<style>body{max-width:910px;margin:38px auto;padding:0 20px;color:#193650;font:16px/1.8 system-ui}
h1{font-size:clamp(24px,4vw,36px);line-height:1.35}h2{margin-top:40px;border-top:2px solid #146d68;padding-top:12px;font-size:22px}
aside{background:#ebf5f3;padding:16px;border-left:4px solid #146d68}b,a,small{color:#146d68}
div{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font:14px/1.7 system-ui;font-variant-numeric:tabular-nums}
td,th{padding:7px;border-bottom:1px solid #dce6e9}th{background:#edf5f4}td:first-child,th:first-child{text-align:left}
svg{width:100%;margin-top:16px} @media print{body{font-size:12px}table,svg,aside{break-inside:avoid}h2{break-after:avoid}}</style>
<small>AMD Ryzen 9 5900X　/　双进程连续负载　/　每段 8 秒</small>
<h1>均分任务能缩小芯粒温差，能否同时降低峰值？</h1>
<aside>三轮留出验证中，均分方案 AB 每次都取得了五种方案中最小的实测平均温差。集中到 B 的实测芯粒峰值最低，但其训练吞吐量在三折中均未达到 98% 门槛。改变目标或门槛会改变选择。</aside>
<p>AA、BB 分别把两个进程集中到芯粒 A、B，AB 各放一个。M2、M4 将两个进程每隔 2、4 秒整体迁移。所有温度指标均取两路 Tccd 读数，和原实验的 Tctl 分开统计。<a href="结果.html">查看原始实验汇总</a></p>
<h2>01　从预测到选择</h2>
<p>每次留出一整轮，另外两轮分别初始化、联合拟合。留出轮仅用首个温度初始化，按实际任务顺序和时间间隔连续推演，包含冷却段。RK4 将每个间隔均分成 8 步。每个任务取启动后 16 个采样点，计算两路温度绝对差的均值，以及两路中最高的读数。静态查表按训练集上各芯粒的进程数取下一时刻平均温度。</p>"""
html += figure('schedule_gap','平均绝对温差 / ℃　·　三轮均值',labels,
               [(name,[mean(float(r[key+'_gap']) for r in rows if r['mode']==m) for m in labels])
                for key,name in [('obs','实测'),('rk','耦合模型 + RK4'),('static','静态查表')]],
               [0,10,20,30,40,50],'双进程分配方式',True)
html += table('15段预测的平均绝对误差 温差/℃ 芯粒峰值/℃',
              [[name]+[f'{mae(key,k):.3f}' for k in ('gap','peak')]
               for key,name in [('rk','耦合模型 + RK4'),('static','静态查表')]])
delta = max(abs(float(r['rk_'+k])-float(r['exact_'+k])) for r in rows for k in ('gap','peak'))
html += f'<p>用分段解析传播替代 RK4，两项指标最多变化 {delta:.5f} ℃。模型对实测的偏差大得多，继续缩短积分步长的收益有限。</p>'
html += """<h3>吞吐量门槛改变时，哪种方案合适？</h3>
<p>先按两轮训练平均吞吐量筛选，门槛为训练最快方案的指定百分比。在入选方案中最小化预测温差或峰值。预测值四舍五入到 0.01 ℃ 后并列时，优先训练吞吐量较高者，再按名称排序。留出轮的实际吞吐量只用于复核。98% 是探索性设定。</p>"""
html += table('门槛 温差优先·第1轮 第2轮 第3轮 留出吞吐达标',
              [[str(p)+'%']+[r['chosen'] for r in select(p)]+[str(sum(int(r['rate_pass']) for r in select(p)))+'/3']
               for p in (95,97,98,99,100)])
html += table('98%门槛下的目标 RK4选择 查表选择 候选中实测最低 RK4平均多出/℃',
              [[name]+[' / '.join(r[col] for r in select(98,k,m)) for m,col in
                       [('rk','chosen'),('static','chosen'),('rk','best')]]+
               [f"{mean(float(r['excess']) for r in select(98,k)):.2f}"]
               for k,name in [('gap','平均温差'),('peak','芯粒峰值')]])
html += """<p>各列按留出轮 1 / 2 / 3 排列。两种方法都能选中最低温差方案。峰值方面，耦合模型虽有更低的平均绝对误差，三次均未选中候选中的最低峰值。少量策略的微小预测差别不足以可靠排序。三折训练数据相互重叠，结果限于这三轮回放。</p>
<h2>02　步长决定数值解能否使用</h2>
<p>令两芯粒均从 30 ℃ 出发，负载固定为 AA，计算至 1/b 秒。以分段解析解为基准，误差取两个节点绝对误差的最大值。下图横轴每前进一格，步长减半。</p>"""
names = ['显式 Euler','隐式 Euler','改进 Euler','RK4']
html += figure('solver_order','log₁₀（最大绝对误差 / ℃）',[2,4,8,16,32,64],
               [(name,[log10(float(r['error'])) for r in solvers if r['method']==m])
                for m,name in zip(methods,names)],[-9,-7,-5,-3,-1,1],'固定时长内的步数（按倍数加密）')
html += table('方法 末级观测阶 h≈0.5秒 h≈0.125秒 h≈0.0625秒 h≈0.015625秒',
              [[name,f"{float(rr[-1]['order']):.3f}"]+[f"{float(rr[i]['replay_error']):.4g}" for i in (0,2,3,5)]
               for m,name in zip(methods,names) for rr in [[r for r in solvers if r['method']==m]]])
html += """<p>表中后四列为第三轮实际调度回放相对解析解的最大偏差（℃）。极大值表示数值发散。隐式 Euler 的模态放大因子 1/(1+rh) 在 r、h 为正时小于 1，但在 0.5 秒步长下仍有约 7.09 ℃ 的偏差。稳定性不能保证精度。</p>
<h2>03　采样能否区分快速衰减率？</h2>
<p>沿用原始前两轮拟合与第三轮验证的切分。固定差模态衰减率 b，重新搜索和模态衰减率 a 并拟合六个驱动项。每个点均由训练集确定参数。</p>"""
html += figure('rate_loss','温度预测 RMSE / ℃',[r['b'] for r in profile],
               [(name,[float(r[key]) for r in profile]) for key,name in [('train','训练'),('test','留出')]],
               [7,8,9,10,11],'固定的差模态衰减率 b / s⁻¹')
html += table('b/s⁻¹ a/s⁻¹ c/s⁻¹ 训练RMSE/℃ 留出RMSE/℃',
              [[r['b']]+[f'{float(r[k]):.4f}' for k in ('a','exchange','train','test')] for r in profile[7:]])
html += """<p>当 b 从 8 增到 12 s⁻¹，交换系数明显改变，训练 RMSE 变化不足 0.004 ℃。0.5 秒采样难以区分快速瞬态，不能由这组数据唯一反推热阻或热容。</p>
<h2>04　迁移周期扫描（仅仿真）</h2>
<p>固定两节点初温为 30 ℃，总时长 8 秒。分别从 A 和 B 开始，每隔指定周期整体切换两个进程。RK4 步长 0.0625 秒，按 0.5 秒采样。8 秒周期相当于全程未切换。</p>"""
html += figure('migration_gap','平均绝对温差 / ℃',[f"{float(r['period']):g}" for r in scan[::2]],
               [(name,[float(r['gap']) for r in scan if r['start']==key]) for key,name in [('A','从 A 开始'),('B','从 B 开始')]],
               [28,30,32,34,36,38],'迁移周期 / 秒')
html += """<p>长周期下，起始位置会改变两个芯粒各自承担任务的时长。未建模迁移成本、实际功耗及传感器刷新，也没有这些新周期的实测吞吐量，不能据此推荐硬件上的最优迁移周期。</p></html>"""
Path('调度验证.html').write_text(html,encoding='utf-8')
