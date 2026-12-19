from model import load,save,mean
def contrasts():
 trials=load('trials.csv')
 v={(x['mode'],i):float(x['peak']) for x in trials for i in [int(x['block'])]}
 out=[]
 for n,xa,xb,s in [(2,'AA','BB','AB'),(4,'40','04','22'),(6,'60','06','33')]:
  for k,x in [('A',xa),('B',xb)]:
   d=[v[s,i]-v[x,i] for i in (1,2,3)]
   out.append(dict(threads=n,reference=k,d1=d[0],d2=d[1],d3=d[2],average=mean(d)))
 save('contrasts.csv',out)
 return out
