from model import load,save,fit1,predict1,mean,rmse
from statistics import stdev
from pathlib import Path
from collections import Counter
import math
r=load('mac_multi.csv')
t=[float(x['t']) for x in r]
y=[float(x['mean_C']) for x in r]
mx=[float(x['max_C']) for x in r]
assert len(r)==447 and all(x['count']=='27' for x in r)
dt=[b-a for a,b in zip(t,t[1:])]
assert all(0<d<1 for d in dt)
trials=[]
for i,x in enumerate(r):
 if not x['calls']:continue
 n=int(x['workers']);j=i-12
 assert float(r[j]['phase'])==0 and float(x['phase'])==6
 trials.append(dict(block=int(x['block']),workers=n,start=y[j],end=y[i],rise=y[i]-y[j],
    max_sensor=max(mx[j+1:i+1]),rate=int(x['calls'])/6,cpu=float(x['cpu_s'])/6))
assert Counter(v['workers'] for v in trials)=={n:3 for n in (1,2,4,6,8,12)}
save('trials.csv',trials)
rows=[]
for n in (1,2,4,6,8,12):
 seg=[s for s in trials if s['workers']==n]
 q=dict(workers=n)
 for k in list(trials[0])[2:]:
  vals=[v[k] for v in seg]
  q[k]=mean(vals);q[k+'_sd']=stdev(vals)
 q['speedup']=q['rate']/rows[0]['rate'] if rows else 1
 rows.append(q)
 print(n,*[round(q[k],3) for k in ['rise','rise_sd','rate','speedup','cpu','max_sensor']])
save('summary.csv',rows)
# Nominal half-second clock aligned to load switching.
z=[i*.5 for i in range(len(r))]
u=[int(x['workers']) if float(x['phase'])<6 else 0 for x in r]
j=next(i for i,x in enumerate(r) if x['block']=='3')
assert j==274
models=[]
pred=[dict(t=a,observed=b,workers=c) for a,b,c in zip(z[j:],y[j:],u[j:])]
for name,input_values in [('linear',u),('sqrt',list(map(math.sqrt,u)))]:
 p=fit1(z[:j+1],y[:j+1],input_values[:j+1])
 yh=predict1(z[j:],y[j:],input_values[j:],p)
 err=[v-w for v,w in zip(yh[1:],y[j+1:])]
 models.append(dict(model=name,tau=p[0],base=p[1],gain=p[2],rmse=rmse(err),mae=mean(map(abs,err))))
 for row,v in zip(pred,yh):row[name]=v
base=rmse([v-y[j] for v in y[j+1:]])
save('models.csv',models);save('predictions.csv',pred)
print(models,base,'initial, final, peak',y[0],y[-1],max(mx),'dt',min(dt),max(dt),'thermal',Counter(x['thermal'] for x in r))
def table(h,rows):
 return '<div style="overflow:auto"><table><tr>'+''.join('<th>'+s+'</th>' for s in h.split())+'</tr>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in row)+'</tr>' for row in rows)+'</table></div>'
def chart(clock,lines,labels):
 lo=int(min(map(min,lines)))-1;hi=int(max(map(max,lines)))+2
 def X(t):return 48+(t-clock[0])*796/(clock[-1]-clock[0])
 def Y(v):return 220-182*(v-lo)/(hi-lo)
 s='<svg role="img" aria-label="'+'，'.join(labels)+'" viewBox="0 0 890 259">'
 for k in range(18):
  x=5+11*k
  if x<clock[0]:continue
  s+=f'<rect x="{X(x)}" y="38" width="{X(x+6)-X(x)}" height="182" fill="#e4eef2"/><text x="{X(x+3)}" y="51" text-anchor="middle" font-size="11">{u[x*2]}</text>'
 for k in range(5):
  v=lo+(hi-lo)*k/4;x=clock[0]+(clock[-1]-clock[0])*k/4
  s+=f'<path d="M48 {Y(v)}h796" stroke="#c5d5d8"/><text x="1" y="{Y(v)+4}">{v:.1f}</text><text x="{X(x)}" y="243" text-anchor="middle">{x:g}s</text>'
 for i,(line,name,col) in enumerate(zip(lines,labels,['#00716a','#ba4d25','#4357a0'])):
  pts=' '.join(f'{X(x):.2f},{Y(v):.2f}' for x,v in zip(clock,line))
  s+=f'<text x="{50+210*i}" y="21" fill="{col}">{name}</text><polyline points="{pts}" stroke="{col}" fill="none" stroke-width="2"/>'
 return s+'</svg>'
s="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Mac 多进程实测</title><style>body{max-width:960px;padding:0 16px;margin:36px auto;color:#1f3448;font:16px/1.8 system-ui}h2{margin-top:36px;border-top:2px solid #00716a;padding-top:12px}small,b{color:#00716a}aside{padding:16px;background:#eef7f4}table{width:100%;white-space:nowrap;border-collapse:collapse;text-align:right;font:14px/1.8 system-ui;font-variant-numeric:tabular-nums}td,th{padding:7px;border-bottom:1px solid #d7e2e4}th{background:#eaf2f3}svg{width:100%;font-size:14px}svg,table{break-inside:avoid}</style>
<small>数值分析课程实验　/　Mac18,5　/　实测</small>
<h1>Mac 增加并发后，吞吐量和温度如何变化？</h1>
<p>Apple M6，12 个物理核心，16 GiB。每档三次，程序由 macOS 调度，每个工作进程每 20 毫秒计算约 8 毫秒。温度来自 27 个 PMU tdie 条目，仅用于观察本机变化。</p>"""
s+=f'<aside>12 进程平均吞吐量为单进程的 <b>{rows[-1]["speedup"]:.2f} 倍</b>，工作进程合计平均占用 {rows[-1]["cpu"]:.2f} 个逻辑 CPU。该档 6 秒内的 PMU 均值平均变化 {rows[-1]["rise"]:+.2f}℃。</aside>'
s+='<h2>01　六档并发的实际表现</h2>'+table('进程数 平均CPU占用（核） 求和次数/秒 加速比 起温℃ 6秒温升±标准差℃',[[q['workers'],f"{q['cpu']:.2f}",round(q['rate']),f"{q['speedup']:.2f}×",f"{q['start']:.2f}",f"{q['rise']:+.2f} ± {q['rise_sd']:.2f}"] for q in rows])
s+='<p>每次求和计算 0 至 49999 的整数和。各档间歇 5 秒，初温和系统调度不同。温升指第 6 秒和第 0 秒的通道均值之差。阴影为工作窗口，上方数字是进程数。</p>'+chart(z,[y,mx],['通道均值 / ℃','最高通道 / ℃'])
s+=f'<p>共 {len(r)} 次观测，间隔 {min(dt):.3f} 至 {max(dt):.3f} 秒。最高通道读数 {max(mx):.2f}℃。热状态代码及次数为 {dict(Counter(x["thermal"] for x in r))}，其中 0 表示正常。</p>'
s+='<h2>02　用前两轮预测第三轮及冷却段</h2><p>采用一阶方程 dT/dt = [B + G f(n) − T] / τ。n 是正在工作的进程数。两种模型均采用分段解析解，预测从第 137 秒开始，只在该时刻给定初始温度。</p>'
s+=table('输入 τ（秒） B（℃） G RMSE（℃） MAE（℃）',[[name]+[f'{v[key]:.3f}' for key in ('tau','base','gain','rmse','mae')] for name,v in zip(['n','√n'],models)])
s+=f'<p>一直维持初值的基准预测 RMSE 为 {base:.3f}℃。验证期共 {len(pred)-1} 个预测点。两种输入只在本次留出轮中比较。</p>'
s+=chart(z[j:],[y[j:]]+[[v[k] for v in pred] for k in ['linear','sqrt']],['PMU 均值 / ℃','线性输入','平方根输入'])
s+='<h2>03　结果边界</h2><p>进程数与物理核心占用不等价。读数包含同名传感器，未确认其具体位置，不能用来判定 CPU 结温、分核热耦合或与服务器之间的散热优劣。未测功耗，模型系数也不能直接换算成热阻。</p></html>'
# Cross-check scalar ODE on the complete holdout horizon, aligned to input jumps.
errors=[]
for m in models:
 tau,B,G=m['tau'],m['base'],m['gain']
 for n in (1,2,4,8):
  h=.5/n
  v=[y[j]]*3
  err=[0.]*3
  for left,right in zip(pred,pred[1:]):
   inp=left['workers']
   target=B+G*(inp if m['model']=='linear' else math.sqrt(inp))
   def f(a):return (target-a)*h/tau
   for _ in range(n):
    v[0]+=f(v[0])
    a=v[1];v[1]+=(f(a)+f(a+f(a)))/2
    a=v[2];k=f(a);l=f(a+k/2);o=f(a+l/2)
    v[2]+=(k+2*l+2*o+f(a+o))/6
   err=[max(e,abs(x-right[m['model']])) for x,e in zip(v,err)]
  errors.append(dict(model=m['model'],h=h,Euler=err[0],Heun=err[1],RK4=err[2]))
save('integration.csv',errors)
extra='<h2>03　步长减半检验</h2><p>用线性输入拟合参数求解同一验证序列。下表列出相对分段解析解的最大绝对误差（℃）。每个输入切换点都落在步长网格上。该检验只反映积分精度。</p>'+table('步长（秒） Euler 改进Euler RK4',[[v['h']]+[f"{v[m]:.3e}" for m in ['Euler','Heun','RK4']] for v in errors[:4]])
s=s.replace('<h2>03　结果边界',extra+'<h2>04　结果边界')
Path('结果.html').write_text(s,encoding='utf-8')
