"""Offline summaries. Run from linux/supplement. No remote access or workloads."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from model import load,save,mean,step2,solve
import json, math, statistics, itertools
from statistics import stdev,median
MODES=['AA','BB','AB','M0.5','M1','M2','M4','M6']
OLD=['AA','BB','AB','M2','M4']
def groups(file='observations.csv'):
    for _,g in itertools.groupby(load(file),lambda r:(r['block'],r['position'])):
        yield list(g)

def samples(g,ms):
    # Use the nearest nominal tick; for 50ms alternate 40 and 60 ms.
    return [g[(i*ms+10)//20] for i in range(9000//ms+1)]

def response(g):
    return [(float(r['Tccd1']),float(r['Tccd2'])) for r in g]

def metrics(z):
    return mean(abs(x-y) for x,y in z),max(max(x,y) for x,y in z)

def replay(g,p):
    z=response(g)[0]
    path=[z]
    for l,r in zip(g,g[1:]):
        h=float(r['sec'])-float(l['sec'])
        z=step2(z,(int(l['nA']),int(l['nB'])),h,p)
        path.append(z)
    return path

def summarize(g,params):
    r=g[-1];m=r['mode']
    work=g[51:]
    c=[int(float(r[k])) for k in ('count1','count2')]
    elapsed=max(float(r[k]) for k in ('end1','end2'))-min(float(r[k]) for k in ('begin1','begin2'))
    gap,peak=metrics(response(work))
    slow_gap,slow_peak=metrics(response(work[24::25]))
    # Independent validation from the original training data.
    fgap,fpeak=metrics(replay(g,params)[75::25])
    active=[w for w in work if w['busy_pct']]
    return dict(block=int(r['block']),position=int(r['position']),mode=m,start=r['start'],
                wait=float(r['wait_s']),initial_ctl=float(g[50]['Tctl']),
                initial_A=float(g[50]['Tccd1']),initial_B=float(g[50]['Tccd2']),
                seconds=elapsed,calls=sum(c),rate=sum(c)/elapsed,nominal=sum(c)/8,
                batches=sum(v//100*100 for v in c)/8,
                gap=gap,peak=peak,ctl=max(float(w['Tctl']) for w in work),
                gap500=slow_gap,peak500=slow_peak,frozen_gap=fgap,frozen_peak=fpeak,
                busy=mean(float(w['busy_pct']) for w in active),fan=mean(float(w['fan1_rpm']) for w in active),
                max_switch_ms=max([0]+[1000*float(w['switch_sec'])-20*int(w['tick']) for w in work if w['switch_sec']]))
def interval(values):
    # Paired t intervals across ten complete blocks, pointwise.
    m=mean(values);d=2.262157*stdev(values)/math.sqrt(10)
    return dict(mean=m,sd=stdev(values),lo=m-d,hi=m+d)

def comparisons(trials):
    by={(r['block'],r['mode']):r for r in trials}
    summary=[];contrasts=[]
    for m in MODES:
        z=[by[i,m] for i in range(1,11)]
        row={'mode':m}
        for k in ['rate','gap','peak','ctl','initial_ctl','initial_A','initial_B','gap500','peak500','busy','fan']:
            for name,x in interval([r[k] for r in z]).items():
                row[k if name=='mean' else k+'_'+name]=x
        summary.append(row)
        for ref in MODES[:MODES.index(m)]:
            for key in ('rate','gap','peak','ctl','initial_ctl'):
                v=[r[key]-by[r['block'],ref][key] for r in z]
                contrasts.append(dict(mode=m,reference=ref,metric=key,**interval(v),negative=sum(x<0 for x in v)))
    save('summary.csv',summary);save('paired.csv',contrasts)

def scan(trials):
    scan={(float(x['period']),x['start']):x for x in load('../migration_scan.csv')}
    rows=[]
    for (period,side),v in scan.items():
        m=('AA' if side=='A' else 'BB') if period==8 else f'M{period:g}'
        z=[r for r in trials if r['mode']==m and r['start']==side]
        if not z:continue
        q=dict(period=period,start=side,n=len(z),rate=mean(r['rate'] for r in z))
        for k in ['gap','peak']:
            pred=float(v[k])
            q['scan_'+k]=pred
            q[k+'500']=mean(r[k+'500'] for r in z)
            q[k+'20']=mean(r[k] for r in z)
            q['bias_'+k]=q[k+'500']-pred
            q['mae_'+k]=mean(abs(r[k+'500']-pred) for r in z)
        rows.append(q)
    save('migration.csv',rows)

def choices(trials):
    # Compare the legacy five and the extended eight on the very same blocks.
    rows=[]
    for modes in (OLD,MODES):
        for h in range(1,11):
            train={m:[r for r in trials if r['block']!=h and r['mode']==m] for m in modes}
            test={r['mode']:r for r in trials if r['block']==h}
            for pct in (95,97,98,99,100):
                for method in ('batches','nominal','rate'):
                    rates={m:mean(r[method] for r in train[m]) for m in modes}
                    cut=max(rates.values())*(pct/100)
                    pool=[m for m in modes if rates[m]>=cut]
                    for goal in ('gap','peak'):
                        for model in ['observed','frozen']:
                            key=goal+'500' if model=='observed' else 'frozen_'+goal
                            # Training-only averages, no observations from the held-out block.
                            selected=min(pool,key=lambda m:(round(mean(r[key] for r in train[m]),2),-rates[m],m))
                            value=test[selected][goal+'500']
                            rows.append(dict(modes=len(modes),held=h,pct=pct,method=method,metric=goal,
                                model=model,pool=' '.join(pool),selected=selected,threshold=cut,
                                actual=test[selected][method],passed=int(test[selected][method]>=cut),
                                temperature=value,excess=value-min(test[m][goal+'500'] for m in pool)))
    save('decisions.csv',rows)

def refresh(runs):
    z=[]
    for key in ('Tctl','Tccd1','Tccd2'):
        for ms in (20,50,100,200,500):
            n=changed=0;spans=[];intervals=[]
            for g in runs:
                r=samples(g,ms)
                prev=None
                for x,y in zip(r,r[1:]):
                    n+=1;intervals.append(float(y['sec'])-float(x['sec']))
                    if x[key]!=y[key]:
                        changed+=1
                        if prev is not None:spans.append(float(y['sec'])-prev)
                        prev=float(y['sec'])
            z.append(dict(channel=key,ms=ms,n=n,changed=changed,fraction=changed/n,
                          mean_step_ms=mean(intervals)*1000,median_change_ms=median(spans)*1000))
    save('refresh.csv',z)

if __name__=='__main__':
    runs=list(groups())
    assert len(runs)==80 and all(len(g)==451 for g in runs)
    original=json.loads(Path('../parameters.json').read_text())['dual']
    trials=[summarize(g,original) for g in runs]
    save('trials.csv',trials)
    comparisons(trials);scan(trials);choices(trials);refresh(runs)
