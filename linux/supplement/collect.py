"""Linux / Ryzen 5900X only. Pass pilot or a range of blocks on stdin invocation."""
import csv,os,sys,subprocess,time,random
from pathlib import Path
clock=time.monotonic
def sensor(name):
 return next(p.parent for p in Path('/sys/class/hwmon').glob('*/name') if p.read_text().strip()==name)
root=sensor('k10temp')
channels={p.read_text().strip():root/p.name.replace('label','input') for p in root.glob('temp*_label')}
paths=[channels[k] for k in ['Tctl','Tccd1','Tccd2']]
fan=sensor('it8792')/'fan1_input'
def stats():
 with open('/proc/stat') as f:x=list(map(int,f.readline().split()[1:9]))
 return sum(x),x[3]+x[4]
def temps():return [int(p.read_text())/1000 for p in paths]
def wait(t):time.sleep(max(0,t-clock()))
def plan():
 rng=random.Random(59002026)
 modes=['AA','BB','AB','M0.5','M1','M2','M4','M6']
 starts={m:list('AB'*5) for m in modes[3:]}
 for v in starts.values():rng.shuffle(v)
 for block in range(1,11):
  for pos,m in enumerate(rng.sample(modes,len(modes)),1):
   yield block,pos,m,starts[m][block-1] if m.startswith('M') else m[0]
worker="""import os,time,sys
os.nice(19)
t=float(sys.argv[1])
time.sleep(max(0,t-time.monotonic()))
s=time.monotonic()
n=0
while time.monotonic()<t+8:
 sum(range(50000))
 n+=1
print(n,s-t,time.monotonic()-t,time.process_time())
"""
def targets(m,start,k):
 if m=='AB':return [0,6]
 flip=(k//int(float(m[1:])*50))%2 if m.startswith('M') else 0
 return [6,7] if (start=='B')^bool(flip) else [0,1]
def trial(b,pos,m,start):
 jobs=[];rows=[];prior=stats();base=clock()
 try:
  # At least 4 s rest plus a 1 s baseline. Allow up to 20 s extra.
  for i in range(49):
   wait(base+i*.5)
   v=temps()
   if max(v)>=80 or os.getloadavg()[0]>4:raise RuntimeError(('guard',v))
   if i>=8 and v[0]<=57 and max(v[1:])<=50:break
  else:raise RuntimeError(('baseline',v))
  t=clock()+1
  for k in range(-50,401):
   wait(t+k*.02)
   before=clock()
   v=temps()
   stamp=clock()-t
   if max(v)>=80 or stamp-k*.02>.20:raise RuntimeError(('guard',k,v,stamp))
   if k%25==0:
    s=stats();busy=100*(1-(s[1]-prior[1])/max(s[0]-prior[0],1));prior=s
    if busy>32 or os.getloadavg()[0]>4:raise RuntimeError(('busy',busy))
    aux=[round(busy,3),int(fan.read_text())]+[int(Path('/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq'%j).read_text()) for j in (0,1,6,7)]
   else:aux=['']*6
   if k==-15:
    for cpu in targets(m,start,0):
     jobs.append(subprocess.Popen([sys.executable,'-c',worker,str(t)],stdout=subprocess.PIPE,stdin=subprocess.DEVNULL,preexec_fn=lambda:os.sched_setaffinity(0,{cpu})))
   cpus=targets(m,start,k) if 0<=k<400 else []
   switch=''
   if k>0 and cpus and cpus!=targets(m,start,k-1):
    for p,cpu in zip(jobs,cpus):os.sched_setaffinity(p.pid,{cpu})
    switch=round(clock()-t,6)
   rows.append([b,pos,m,start,k,round(stamp,6),round((clock()-before)*1e6),*v,sum(j<6 for j in cpus),sum(j>=6 for j in cpus),switch,*aux])
  vals=[]
  for p in jobs:
   txt=p.communicate(timeout=2)[0].split()
   if p.returncode or len(txt)!=4:raise RuntimeError('worker')
   vals+=list(map(float,txt))
  for j,r in enumerate(rows):out.writerow(r+(vals+[round(t-base,3)] if j==450 else ['']*9))
  sys.stdout.flush()
 finally:
  for p in jobs:
   if p.poll() is None:p.terminate()
   p.wait()
if __name__=='__main__':
 if '5900X' not in Path('/proc/cpuinfo').read_text() or os.getloadavg()[0]>2.5:sys.exit('skip busy or wrong model')
 out=csv.writer(sys.stdout,lineterminator='\n')
 out.writerow('block position mode start tick sec read_us Tctl Tccd1 Tccd2 nA nB switch_sec busy_pct fan1_rpm khz0 khz1 khz6 khz7 count1 begin1 end1 cpu1 count2 begin2 end2 cpu2 wait_s'.split())
 if sys.argv[1]=='pilot':trial(0,0,'M2','A')
 else:
  for i,row in enumerate(plan(),1):
   if int(sys.argv[1])<=i<=int(sys.argv[2]):trial(*row)
