"""Sensitivity to unequal initial temperatures in the balanced block design."""
from evaluate import *

def demean(values):
    overall=mean(values.values())
    mb={i:mean(values[i,m] for m in MODES) for i in range(1,11)}
    mm={m:mean(values[i,m] for i in range(1,11)) for m in MODES}
    return {k:v-mb[k[0]]-mm[k[1]]+overall for k,v in values.items()}

def adjusted(tr):
    def field(name):
        return {(int(r['block']),r['mode']):float(r[name]) for r in tr}
    def avg_by(v,m):
        return mean(v[i,m] for i in range(1,11))
    controls=['initial_ctl','initial_A','initial_B']
    X=[field(k) for k in controls]
    Z=list(map(demean,X))
    def dot(l,r):return sum(l[k]*r[k] for k in l)
    M=[[dot(z,t) for t in Z] for z in Z]
    rows=[]
    for metric in ('gap','peak','rate'):
        y=field(metric)
        beta=solve(M,[dot(z,demean(y)) for z in Z])
        adj={k:y[k]-sum(b*(v[k]-mean(v.values())) for b,v in zip(beta,X)) for k in y}
        assert abs(mean(adj.values())-mean(y.values()))<1e-7
        for m in MODES:
            rows.append(dict(metric=metric,mode=m,raw=avg_by(y,m),adjusted=avg_by(adj,m),
                        **dict(zip(controls,beta))))
    return rows
if __name__=='__main__':
    save('adjusted.csv',adjusted(load('trials.csv')))
