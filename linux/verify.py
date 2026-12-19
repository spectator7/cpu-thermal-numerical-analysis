"""Local audit of recorded observations, interval alignment and ODE solver."""
from model import *
from pathlib import Path
from collections import Counter
import json
p=json.loads(Path('parameters.json').read_text(encoding='utf-8'))['dual']
a,b,E=p
def rhs(x,u):
 c=(b-a)/2
 return [a*(E[i*3+u[i]]-x[i])+c*(x[1-i]-x[i]) for i in (0,1)]
def inc(x,v,h):return [z+h*k for z,k in zip(x,v)]
for u in ((2,0),(0,2),(1,1),(0,0)):
 x=(56,39);h=.03125
 k1=rhs(x,u);k2=rhs(inc(x,k1,h/2),u);k3=rhs(inc(x,k2,h/2),u);k4=rhs(inc(x,k3,h),u)
 for m,v in [(1,k1),(2,[(j+k)/2 for j,k in zip(k1,rhs(inc(x,k1,h),u))]),(4,[(j+2*k+2*l+r)/6 for j,k,l,r in zip(k1,k2,k3,k4)])]:
  assert max(abs(j-k) for j,k in zip(inc(x,v,h),step2(x,u,h,p,m)))<1e-10
print('直接分级计算与模态求解一致，12 项误差均小于 1e-10。')
for file,n,d in [('main.csv',605,8),('scale.csv',497,6)]:
 r=load(file)
 assert len(r)==n and len(set(q['sec'] for q in r))==n
 for q in r:
  cpus=[int(x) for x in q['cpu_list'].split('+') if x]
  assert len(set(cpus))==len(cpus) and set(cpus)<=set(range(12))
  assert sum(i<6 for i in cpus)==int(q['nA']) and sum(i>=6 for i in cpus)==int(q['nB'])
  if d==6 and cpus:assert q['mode']==q['nA']+q['nB']
  if q['batches_x100_done']:assert float(q['phase'])==d and int(q['batches_x100_done'])>0
 z=Counter(q['mode'] for q in r if q['batches_x100_done'])
 assert set(z.values())=={3} and len(z)==(7 if d==8 else 8)
 dt=[float(y['sec'])-float(x['sec']) for x,y in zip(r,r[1:])]
 print(file,len(r),'行，间隔范围 %.4f–%.4f 秒。'%(min(dt),max(dt)),len(z),'种配置各三轮。')
assert len(load('trials.csv'))==45
assert len(load('predictions.csv'))==254
assert all(abs(float(r['observed'])-int(r['order']))<.05 for r in load('convergence.csv') if r['n']=='64')
s=Path('结果.html').read_text(encoding='utf-8')
assert s.count('<svg')==s.count('</svg>')==5 and s.count('<table')==s.count('</table>')==8
print('45 段正式实验，15 种配置。收敛阶检查通过，图表数量已核对。')
