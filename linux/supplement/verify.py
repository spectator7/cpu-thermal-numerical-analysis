"""Check completeness and recalculate the critical metrics from recorded channels."""
from evaluate import *
from collections import Counter
from math import isclose

runs=list(groups())
assert len(runs)==80
trials=load('trials.csv')
assert len(trials)==len(runs)
assert all(len(g)==451 for g in runs)
for i,(g,r) in enumerate(zip(runs,trials)):
    b,j=divmod(i,8)
    assert all((int(x['block']),int(x['position']),int(x['tick']))==(b+1,j+1,k-50)
               for k,x in enumerate(g))
    assert all(float(v['sec'])>float(u['sec']) for u,v in zip(g,g[1:]))
    assert max(float(x[key]) for x in g for key in ['Tctl','Tccd1','Tccd2'])<80
    assert len([x for x in g if x['busy_pct']])==19
    w=g[50:450]
    m=r['mode']
    for k,x in enumerate(w):
        a=int(x['nA']);d=int(x['nB'])
        assert a+d==2
        if m.startswith('M'):
            n=int(float(m[1:])*50)
            assert a==2*((k//n+int(r['start']=='B'))%2==0)
            assert bool(x['switch_sec'])==(k>0 and k%n==0)
        else:assert a==m.count('A')
    assert isclose(float(r['gap500']),metrics(response(g[75::25]))[0])
    assert float(r['peak'])>=float(r['peak500'])
    assert -.0001<=float(r['nominal'])-float(r['batches'])<=24.751
    assert 7.9<float(r['seconds'])<8.1
    assert float(r['max_switch_ms'])<20
for i in range(10):
    assert sorted(x['mode'] for x in trials[8*i:8*i+8])==sorted(MODES)
for m in MODES[3:]:
    assert Counter(x['start'] for x in trials if x['mode']==m)=={'A':5,'B':5}
for row in load('paired.csv'):
    a,b,k=row['mode'],row['reference'],row['metric']
    d=mean(float(x[k]) for x in trials if x['mode']==a)-mean(float(x[k]) for x in trials if x['mode']==b)
    assert isclose(d,float(row['mean']),abs_tol=1e-9)
d=load('decisions.csv')
assert len(d)==1200
for r in d:
    h=r['held'];key=r['method'];modes=OLD if r['modes']=='5' else MODES
    rates={m:mean(float(x[key]) for x in trials if x['mode']==m and x['block']!=h) for m in modes}
    cutoff=max(rates.values())*(int(r['pct'])/100)
    assert r['pool'].split()==[m for m in modes if rates[m]>=cutoff]
    assert r['selected'] in r['pool'].split()
    assert int(r['passed'])==int(float(r['actual'])>=cutoff)
assert len(load('rates.csv'))==10 and len(load('migration.csv'))==12
assert len(load('refresh.csv'))==15
print('Verified 80 trials, 36080 observations, balanced directions, 1200 selection scenarios and 10 sample-rate fits.')
