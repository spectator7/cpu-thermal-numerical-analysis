"""Read-only CPU telemetry. No workload or GPU queries."""
from pathlib import Path
import csv,sys,time
from datetime import datetime,timezone
root=next(p.parent for p in Path('/sys/class/hwmon').glob('*/name') if p.read_text().strip()=='coretemp')
s={p.read_text().strip():root/p.name.replace('label','input') for p in root.glob('temp*_label')}
cores=sorted([int(k.split()[1]) for k in s if k.startswith('Core ')])
mapping={i:[] for i in cores}
for p in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/topology/core_id'):
    mapping[int(p.read_text())].append('cpu'+p.parents[1].name[3:])
assert len(cores)==18 and all(len(v)==2 for v in mapping.values())
def stats():
    a={}
    for line in Path('/proc/stat').read_text().splitlines():
        if line.startswith('cpu'):
            k,*v=line.split()
            v=list(map(int,v[:8]))
            a[k]=(sum(v),v[3]+v[4])
    return a
out=csv.writer(sys.stdout)
out.writerow(['elapsed_s','package_C','busy_pct']+[f'core{i}_C' for i in cores]+[f'core{i}_busy_pct' for i in cores])
start=time.monotonic()
prev=stats()
for j in range(1,17):
    time.sleep(max(0,start+2*j-time.monotonic()))
    now=stats()
    def busy(keys):
        dt,idle=[sum(now[k][n]-prev[k][n] for k in keys) for n in (0,1)]
        return round(100*(1-idle/dt),2)
    def temp(k):return int(s[k].read_text())/1000
    out.writerow([round(time.monotonic()-start,3),temp('Package id 0'),busy(['cpu'])]+[temp(f'Core {i}') for i in cores]+[busy(mapping[i]) for i in cores])
    prev=now
