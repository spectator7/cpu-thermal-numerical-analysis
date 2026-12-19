import time,subprocess,csv,sys
from datetime import datetime,timezone
out=csv.writer(sys.stdout)
out.writerow(['sec','next_load','tdie_mean','tdie_max','n'])
start=time.monotonic()
p=None
try:
 for i in range(141):
    time.sleep(max(0,start+i-time.monotonic()))
    ts=[float(x.split(',')[-1]) for x in subprocess.check_output(['./sensors'],text=True).splitlines() if ' tdie' in x]
    if max(ts)>=75: raise RuntimeError('temperature guard')
    load=int(20<=i<45 or 80<=i<100)
    if load and p is None:
        p=subprocess.Popen(['nice','-n','15',sys.executable,'-c','import time\nend=time.monotonic()+30\nwhile time.monotonic()<end: sum(range(50000))'])
    if not load and p:
        p.terminate()
        p.wait()
        p=None
    if p and p.poll()!=None: raise RuntimeError('worker stopped')
    out.writerow([round(time.monotonic()-start,4),load,round(sum(ts)/len(ts),4),max(ts),len(ts)])
    sys.stdout.flush()
finally:
 if p: p.terminate();p.wait()
