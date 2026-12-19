from model import *
from statistics import stdev
from pathlib import Path
import json
raw=load('main.csv')
def check(r,n):
 assert len(r)==n
 assert all(abs(float(x['sec'])-i*.5)<.45 for i,x in enumerate(r))
 assert all(len(x['cpu_list'].split('+'))==int(x['nA'])+int(x['nB']) for x in r if x['cpu_list'])
def summarize(r,d):
 res=[]
 for i,x in enumerate(r):
  if not x['cpu_list'] or float(x['phase'])!=0:continue
  seg=r[i+1:i+1+2*d]
  if len(seg)<2*d:continue
  assert int(seg[-1]['batches_x100_done'])>0
  temps=[float(v['Tctl']) for v in seg]
  pair=[(float(v['Tccd1']),float(v['Tccd2'])) for v in seg]
  res.append(dict(block=int(x['block']),mode=x['mode'],threads=int(x['nA'])+int(x['nB']),
      start=float(x['Tctl']),peak=max(temps),avg=mean(temps),maxccd=max(map(max,pair)),
      gap=mean(abs(a-b) for a,b in pair),rate=int(seg[-1]['batches_x100_done'])*100/d,
      busy=mean(float(v['busy_pct']) for v in seg)))
 return res
def group(rows):
 g=[]
 for k in dict.fromkeys(v['mode'] for v in rows):
  z=[x for x in rows if x['mode']==k]
  item=dict(mode=k,threads=z[0]['threads'],n=len(z))
  for field in ['start','peak','avg','maxccd','gap','rate','busy']:
   q=[x[field] for x in z]
   item[field]=mean(q);item[field+'_sd']=stdev(q) if len(q)>1 else 0
  g.append(item)
 return g
def experiment():
 check(raw,605)
 train=raw[:409];test=raw[408:]
 assert test[0]['block']=='3' and test[0]['phase']=='0.0'
 t,y,u=data(train)
 lookup=[[mean(v[i] for v,w in zip(y[1:],u) if w[i]==j) for j in range(3)] for i in range(2)]
 single=fit1(t,[mean(v) for v in y],[int(sum(v)>0) for v in u])
 independent=fit2(train,False);dual=fit2(train,True)
 params=dict(single=single,independent=independent,dual=dual)
 print(params)
 scores=[];out=[]
 for name,rows in [('test',test),('probe',load('probe.csv'))]:
  if name=='probe':
   for r in rows:r.update(nA=int(r['next_cpu']=='0'),nB=int(r['next_cpu']=='6'))
  t,y,u=data(rows)
  z=predict1(t,[mean(q) for q in y],[int(sum(q)>0) for q in u],single)
  preds={'static':[y[0]]+[(lookup[0][j],lookup[1][k]) for j,k in u[:-1]],'single':[(q,q) for q in z],'independent':predict2(rows,independent),'dual':predict2(rows,dual)}
  for key,p in preds.items():
   e=[[a[i]-b[i] for a,b in zip(y[1:],p[1:])] for i in [0,1]]
   scores.append(dict(dataset=name,model=key,rmse=rmse(e[0]+e[1]),A=rmse(e[0]),B=rmse(e[1]),mae=mean(map(abs,e[0]+e[1]))))
  for i,r in enumerate(rows):
   v=dict(dataset=name,sec=t[i]-t[0],A=y[i][0],B=y[i][1])
   for k,p in preds.items():v[k+'A'],v[k+'B']=p[i]
   out.append(v)
 save('predictions.csv',out)
 mac=load('mac.csv')
 t=[float(r['sec']) for r in mac];y=[float(r['tdie_mean']) for r in mac];u=[float(r['next_load']) for r in mac]
 params['mac']=fit1(t[:80],y[:80],u[:80])
 z=predict1(t[80:],y[80:],u[80:],params['mac'])
 params['mac_rmse']=rmse([a-b for a,b in zip(y[81:],z[1:])])
 Path('parameters.json').write_text(json.dumps(params,indent=2))
 save('errors.csv',scores);print(scores)
 # Refinement test over fixed duration with constant forcing and nonzero difference mode.
 a,b,E=dual
 x=(30.,30.);v=(2,0)
 T=1/b
 target=step2(x,v,T,dual)
 conv=[]
 for m in [1,2,4]:
  prev=None
  for n in [2,4,8,16,32,64]:
   z=x
   for i in range(n):z=step2(z,v,T/n,dual,m)
   error=max(abs(p-q) for p,q in zip(z,target))
   conv.append(dict(order=m,n=n,h=T/n,error=error,observed=log(prev/error,2) if prev else ''))
   prev=error
 save('convergence.csv',conv)
 truth=predict2(test,dual)
 compare=[]
 for m in [1,2,4]:
  for n in [1,2,4,8,16,32]:
   z=predict2(test,dual,m,n)
   err=max(abs(p-q) for l,r in zip(z,truth) for p,q in zip(l,r))
   compare.append(dict(order=m,n=n,h=.5/n,maxerror=err))
 save('integration.csv',compare)
 print(compare)
if __name__=='__main__':
 experiment()
 trials=summarize(raw,8)
 if Path('scale.csv').exists():
  more=load('scale.csv')
  check(more,497)
  trials+=summarize(more,6)
  assert len(trials)==45
 save('trials.csv',trials);save('groups.csv',group(trials))
