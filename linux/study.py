"""Offline 5900X experiment. Run after analysis.py, from this directory."""
import json
from math import log2
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from model import load, save, data, fit2, predict2, step2, solve

METHODS = [(1, 'Euler'), ('backward', 'BE'), (2, 'Heun'), (4, 'RK4')]
MODES = ('AA', 'BB', 'AB', 'M2', 'M4')
raw = load('main.csv')
params = json.loads(Path('parameters.json').read_text())['dual']


def distance(x, y):
    return max(abs(a-b) for a,b in zip(x,y))


def solvers():
    a,b,E = params
    x, u = (30.,30.), (2,0)
    target = step2(x,u,1/b,params)
    test = raw[408:]
    ref = predict2(test,params)
    rows = []
    for method,name in METHODS:
        previous = None
        for n in (2,4,8,16,32,64):
            z = x
            for _ in range(n):
                z = step2(z,u,1/(b*n),params,method)
            err = distance(z,target)
            sub = n//2
            pred = predict2(test,params,method,sub)
            worst = max(map(distance,ref,pred))
            rows.append(dict(method=name,n=n,constant_h=1/(b*n),error=err,
                             order=log2(previous/err) if previous else '',
                             replay_h=.5/sub,replay_error=worst))
            previous = err
        assert abs(rows[-1]['order'] - (1 if name=='BE' else method)) < .05
        # Timings are local and deliberately excluded from the archived CSV.
        times = []
        for _ in range(7):
            start = perf_counter()
            predict2(test,params,method,8)
            times.append(1000*(perf_counter()-start))
        print(name, 'median ms (196 x 8 steps):', round(median(times),3))
    # Independent backward solve in physical coordinates, including large h.
    c = (b-a)/2
    for h in (.01,.125,.5,2.):
        for j,k in ((0,0),(2,0),(0,2),(1,1)):
            d = 1+h*(a+c)
            z = solve([[d,-h*c],[-h*c,d]],[56+h*a*E[j],39+h*a*E[3+k]])
            assert distance(z,step2((56,39),(j,k),h,params,'backward')) < 1e-10
    save('solver_comparison.csv',rows)


def metrics(points):
    return mean(abs(a-b) for a,b in points), max(map(max,points))


def cross_validate():
    # No shared boundary sample. Each run ends just before the next block.
    blocks = {i:[r for r in raw if r['block']==str(i)] for i in (1,2,3)}
    results, choices, fits = [], [], []
    for held,test in blocks.items():
        first,second = [v for i,v in blocks.items() if i!=held]
        train = first+second
        p = fit2(train,True,starts=(len(first),))
        fits.append(dict(held=held,a=p[0],b=p[1],c=(p[1]-p[0])/2,
                         **dict(zip(('A0','A1','A2','B0','B1','B2'),p[2]))))
        # Baseline uses only within-run transitions.
        pairs = [(r,s) for run in (first,second) for r,s in zip(run,run[1:])]
        lookup = [{j:mean(float(s[key]) for r,s in pairs if int(r[col])==j)
                   for j in range(3)} for col,key in [('nA','Tccd1'),('nB','Tccd2')]]
        _,obs,u = data(test)
        baseline = [obs[0]]+[(lookup[0][j],lookup[1][k]) for j,k in u[:-1]]
        rk = predict2(test,p,4,8)
        exact = predict2(test,p)
        fold = []
        for i,r in enumerate(test):
            mode = r['mode']
            if mode not in MODES or float(r['phase'])!=0:
                continue
            stop = i+16
            assert float(test[stop]['phase'])==8 and test[stop]['mode']==mode
            rates = [int(v['batches_x100_done'])*100/8 for v in train
                     if v['mode']==mode and v['batches_x100_done']]
            assert len(rates)==2
            row = dict(held=held,mode=mode,train_rate=mean(rates),
                       test_rate=int(test[stop]['batches_x100_done'])*100/8)
            for name,arr in [('rk',rk),('exact',exact),('static',baseline),('obs',obs)]:
                row[name+'_gap'],row[name+'_peak'] = metrics(arr[i+1:stop+1])
            fold.append(row)
        assert sorted(r['mode'] for r in fold)==sorted(MODES)
        results.extend(fold)
        for pct in (95,97,98,99,100):
            threshold = max(r['train_rate'] for r in fold)*pct/100
            feasible = [r for r in fold if r['train_rate']>=threshold]
            for metric in ('gap','peak'):
                best = min(feasible,key=lambda r:r['obs_'+metric])
                for model in ('rk','static'):
                    chosen = min(feasible,key=lambda r:(round(r[model+'_'+metric],2),-r['train_rate'],r['mode']))
                    choices.append(dict(held=held,pct=pct,threshold=threshold,metric=metric,
                                        model=model,chosen=chosen['mode'],best=best['mode'],
                                        excess=chosen['obs_'+metric]-best['obs_'+metric],
                                        rate_pass=int(chosen['test_rate']>=threshold)))
    save('fold_parameters.csv',fits)
    save('schedule_validation.csv',results)
    save('schedule_choices.csv',choices)


def migration():
    # Same initial state and load duration. Average BOTH start directions.
    out = []
    for ticks in range(1,17):
        for start in (0,1):
            x = (30.,30.)
            path = []
            for j in range(16):
                u = [(2,0),(0,2)][(start+j//ticks)%2]
                for _ in range(8):
                    x = step2(x,u,.0625,params,4)
                path.append(x)
            gap,peak = metrics(path)
            out.append(dict(period=ticks/2,start='AB'[start],switches=15//ticks,
                            gap=gap,peak=peak))
    save('migration_scan.csv',out)


def profile():
    train,test = raw[:409],raw[408:]
    out = []
    for b in (1,2,3,4,5,6,7,8,9,10,11,12):
        p = fit2(train,True,fixed_b=b)
        row = dict(b=b,a=p[0],exchange=(b-p[0])/2)
        for name,run in [('train',train),('test',test)]:
            pred = predict2(run,p)
            obs = data(run)[1]
            row[name] = mean((x-y)**2 for v,w in zip(pred[1:],obs[1:])
                             for x,y in zip(v,w))**.5
        out.append(row)
    save('rate_profile.csv',out)


if __name__=='__main__':
    profile()
    solvers()
    cross_validate()
    migration()
