import os,time,glob,csv,sys,subprocess
from pathlib import Path
from datetime import datetime,timezone
root=next(p.parent for p in Path('/sys/class/hwmon').glob('*/name') if p.read_text().strip()=='k10temp')
s={p.read_text().strip():root/p.name.replace('label','input') for p in root.glob('temp*_label')}
keys=['Tctl','Tccd1','Tccd2']
def stats():
    a=list(map(int,open('/proc/stat').readline().split()[1:9]))
    return sum(a),a[3]+a[4]
def heat(cpu):
    global worker

    code="""import os,time
os.nice(19)
os.sched_setaffinity(0,{%d})
end=time.monotonic()+30
while time.monotonic()<end:
    sum(range(50000))
"""%cpu
    worker=subprocess.Popen([sys.executable,'-c',code],stdin=subprocess.DEVNULL)
def stop():
    global worker
    if worker is not None:
        worker.terminate()
        worker.wait()
        worker=None
fan=next(p.parent/"fan1_input" for p in Path("/sys/class/hwmon").glob("*/name") if p.read_text().strip()=="it8792")
if os.getloadavg()[0]>=2: raise RuntimeError("busy")
worker=None
out=csv.writer(sys.stdout)
out.writerow(['sec','next_load','busy_pct','Tctl','Tccd1','Tccd2','next_cpu','cpu0_khz','cpu6_khz','fan1_rpm'])
start=time.monotonic()
a,b=stats()
try:
    for i in range(57):
        time.sleep(max(0,start+i-time.monotonic()))
        temp=[int(s[k].read_text())/1000 for k in keys]
        c,d=stats()
        busy=100*(1-(d-b)/max(1,c-a)) if i else 0
        a,b=c,d
        if max(temp)>=78 or busy>35 or os.getloadavg()[0]>3: raise RuntimeError('stop guard')
        cpu=next((x for j,x in enumerate([0,6,6,0]) if 6+12*j<=i<12+12*j),-1)
        load=int(cpu>=0)
        if load and worker is None: heat(cpu)
        if not load: stop()
        if worker and worker.poll()!=None: raise RuntimeError('worker exited')
        out.writerow([round(time.monotonic()-start,4),load,round(busy,2),*temp,cpu,*[int(Path(f"/sys/devices/system/cpu/cpu{x}/cpufreq/scaling_cur_freq").read_text()) for x in (0,6)],int(fan.read_text())])
        sys.stdout.flush()
finally: stop()
