import subprocess as sp,sys,time,csv,os
from datetime import datetime,timezone
from statistics import mean
worker="""import os,time,sys
os.nice(18)
t=time.monotonic()+(float(sys.argv[1])-time.time())
time.sleep(max(0,t-time.monotonic()))
start=time.process_time()
n=0
while time.monotonic()<t+6:
 tick=time.monotonic()
 while time.monotonic()<tick+.008:
  sum(range(50000))
  n+=1
 time.sleep(max(0,tick+.020-time.monotonic()))
print(n,time.process_time()-start)
"""
order=[[1,2,4,6,8,12],[12,8,6,4,2,1],[4,8,1,12,2,6]]
out=csv.writer(sys.stdout)
out.writerow('t block workers phase mean_C max_C count thermal calls cpu_s'.split())
jobs=[]
def observe(b,n,phase):
 lines=sp.check_output(['./readtemp'],text=True,timeout=2).splitlines()
 state=int(lines[0].split(',')[1])
 ts=[float(x.split(',')[-1]) for x in lines if ' tdie' in x]
 if len(ts)!=27 or min(ts)<5 or max(ts)>=72 or state>=2:raise RuntimeError((state,ts))
 counts=cpu=''
 if phase==6 and jobs:
  res=[p.communicate(timeout=1)[0].split() for p in jobs]
  counts=sum(int(a) for a,c in res);cpu=sum(float(c) for a,c in res)
  jobs.clear()
 out.writerow([round(time.monotonic()-start,5),b,n,phase,mean(ts),max(ts),len(ts),state,counts,cpu])
 sys.stdout.flush()
def wait(t):
 time.sleep(max(0,t-time.monotonic()))
start=time.monotonic()
try:
 for i in range(10):
  wait(start+i*.5);observe(0,0,-5+i*.5)
 for j,n in enumerate(sum(order,[])):
  t=start+5+j*11
  wait(t-.3)
  for k in range(n):jobs.append(sp.Popen([sys.executable,'-c',worker,str(time.time()+t-time.monotonic())],stdout=sp.PIPE))
  for k in range(22):
   wait(t+k*.5);observe(j//6+1,n,k*.5)
 for i in range(41):
  wait(start+203+i*.5);observe(4,0,i*.5)
finally:
 for p in jobs:
  if p.poll() is None:p.terminate()
  p.wait()
