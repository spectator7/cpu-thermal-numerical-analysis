"""Run only on the idle Ryzen 5900X test host. Writes CSV to stdout."""
import os,sys,time,csv,subprocess
from pathlib import Path
from datetime import datetime,timezone
if '5900X' not in Path('/proc/cpuinfo').read_text() or os.getloadavg()[0]>1.5:sys.exit('skip')
def sensor(name):
 return next(f.parent for f in Path('/sys/class/hwmon').glob('*/name') if f.read_text().strip()==name)
root=sensor('k10temp')
temps={p.read_text().strip():root/p.name.replace('label','input') for p in root.glob('temp*_label')}
fan=sensor('it8792')/'fan1_input'
def stats():
 x=list(map(int,open('/proc/stat').readline().split()[1:9]))
 return sum(x),x[3]+x[4]
code="""import os,time
os.nice(19)
end=time.monotonic()+10
n=0
while time.monotonic()<end:
 tick=time.monotonic()
 while time.monotonic()<tick+.008:
  sum(range(50000))
  n+=1
  if n%100==0:print(n,flush=True)
 time.sleep(max(0,tick+.020-time.monotonic()))
"""
# Only count complete batches. Use a bounded lifetime even if the observer exits.
jobs=[]
def stop():
 for p in jobs:p.terminate()
 total=0
 for p in jobs:
  raw=p.communicate(timeout=2)[0].splitlines()
  if raw:total+=int(raw[-1])
 jobs.clear()
 return total
# Verify that we are using 12 separate physical cores in the intended groups.
def topo(k,item):return Path('/sys/devices/system/cpu/cpu%d/'%k+item).read_text().strip()
if len({topo(i,'topology/core_id') for i in range(12)})!=12:raise RuntimeError('core map')
for i in range(12):
 if topo(i,'cache/index3/shared_cpu_list')!=('0-5,12-17' if i<6 else '6-11,18-23'):raise RuntimeError('L3 map')
blocks=['40 04 22 60 06 33 44 66','33 06 60 22 04 40 66 44','44 66 04 22 40 06 33 60']
def targets(label,b,t):
 return [(j+2*b-2)%6+6*k for k,v in enumerate(label) for j in range(int(v))]
out=csv.writer(sys.stdout)
out.writerow('sec block mode phase cpu_list nA nB Tctl Tccd1 Tccd2 busy_pct fan1_rpm khz0 khz1 khz6 khz7 batches_x100_done'.split())
start=time.monotonic()
a,b=stats()
try:
 for i in range(2*(8+24*10)+1):
  time.sleep(max(0,start+i*.5-time.monotonic()))
  now=time.monotonic()-start
  if now-i*.5>.45:raise RuntimeError('late')
  ts=[int(temps[k].read_text())/1000 for k in ('Tctl','Tccd1','Tccd2')]
  c,d=stats()
  busy=100*(1-(d-b)/max(1,c-a)) if i else 0
  a,b=c,d
  if max(ts)>=80 or busy>20+len(jobs)*100/24 or os.getloadavg()[0]>9:raise RuntimeError(('guard',ts,busy))
  ix,phase=divmod(i*.5-8,10)
  block=int(ix//8)+1
  label=blocks[block-1].split()[int(ix)%8] if 0<=ix<24 else 'idle'
  cpus=targets(label,block,phase) if phase<6 and label!='idle' else []
  if any(p.poll()!=None for p in jobs):raise RuntimeError('worker exited')
  done=''
  if cpus:
   if not jobs:
    for cpu in cpus:
     jobs.append(subprocess.Popen([sys.executable,'-c',code],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,preexec_fn=lambda:os.sched_setaffinity(0,{cpu})))
   for cpu,p in zip(cpus,jobs):
    if os.sched_getaffinity(p.pid)!={cpu}:os.sched_setaffinity(p.pid,{cpu})
  elif jobs:done=stop()//100
  freq=[int(Path('/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq'%k).read_text()) for k in (0,1,6,7)]
  out.writerow([round(now,5),block,label,phase,'+'.join(map(str,cpus)),sum(k<6 for k in cpus),sum(k>=6 for k in cpus),*ts,round(busy,2),int(fan.read_text()),*freq,done])
  sys.stdout.flush()
finally:stop()
