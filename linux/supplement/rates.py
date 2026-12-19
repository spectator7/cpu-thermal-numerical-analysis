"""Profile linear drivers at each candidate rate pair with cached modal moments."""
from evaluate import *
from functools import lru_cache
from math import exp,log,sqrt

def prepare(g):
    return [(float(v['sec'])-float(u['sec']),int(u['nA']),3+int(u['nB']),
             float(v['Tccd1']),float(v['Tccd2'])) for u,v in zip(g,g[1:])]

def fit(runs):
    sets=[(response(g)[0],prepare(g)) for g in runs]
    @lru_cache(None)
    def moments(sign,rate):
        # Design columns for each mode omit the multiplier a/r until assembly.
        M=[[0.]*6 for _ in range(6)];d=[0.]*6;ss=0
        for (A,B),obs in sets:
            z=A+sign*B
            v=[0.]*6
            for dt,i,j,x,y in obs:
                q=exp(-rate*dt)
                z*=q
                v=[q*e for e in v]
                v[i]+=1-q;v[j]+=sign*(1-q)
                diff=x+sign*y-z
                ss+=diff*diff
                for l,u in enumerate(v):
                    d[l]+=diff*u
                    row=M[l]
                    for k in range(l+1):row[k]+=u*v[k]
        return M,d,ss

    def objective(a,b):
        U,x,s=moments(1,a);V,y,w=moments(-1,b)
        f=a/b
        mat=[[U[max(i,j)][min(i,j)]+f*f*V[max(i,j)][min(i,j)] for i in range(6)] for j in range(6)]
        rhs=[u+f*v for u,v in zip(x,y)]
        E=solve(mat,rhs)
        loss=s+w-sum(l*v for l,v in zip(E,rhs))
        return loss,a,b,E
    grid=[.1*exp(i*log(1000)/24) for i in range(25)]+[12.]
    def search(cap):
        best=min(objective(a,b) for b in grid if b<=cap for a in grid if a<=b)
        for step in (.10,.03,.01):
            _,a,b,_=best
            best=min([best]+[objective(x,y) for x in {a*exp(i*step) for i in range(-2,3)}
                       for y in {b*exp(i*step) for i in range(-2,3)} if .1<=x<=y<=cap])
        return best
    return [search(12),search(100)]

def static_test(runs):
    train=[g for g in runs if int(g[0]['block'])<=7]
    held=[g for g in runs if int(g[0]['block'])>7]
    lookup={}
    for j,key in enumerate(('Tccd1','Tccd2')):
        for n in range(3):
            lookup[j,n]=mean(float(v[key]) for g in train for l,v in zip(g,g[1:])
                             if int(l[('nA','nB')[j]])==n)
    # Same samples and same one-interval input as the dynamic model.
    rows=[]
    for block in [8,9,10,0]:
        z=[g for g in held if block==0 or int(g[0]['block'])==block]
        errors=[lookup[j,int(l[col])]-float(v[key]) for g in z for l,v in zip(g[50:],g[51:])
               for j,(col,key) in enumerate([('nA','Tccd1'),('nB','Tccd2')])]
        rows.append(dict(block=block,rmse=sqrt(mean(e*e for e in errors)),n=len(errors)))
    save('static.csv',rows)

def score(runs,p,start):
    ss=0;n=0
    for g in runs:
        for obs,pred in zip(response(g)[start:],replay(g,p)[start:]):
            ss+=sum((x-y)**2 for x,y in zip(obs,pred));n+=2
    return sqrt(ss/n)

def estimate(runs):
    rows=[]
    for ms in (500,200,100,50,20):
        train=[samples(g,ms) for g in runs if int(g[0]['block'])<=7]
        test=[g for g in runs if int(g[0]['block'])>7]
        for cap,(loss,a,b,E) in zip([12,100],fit(train)):
            p=a,b,E
            rmse=score(train,p,1)
            assert abs(rmse-sqrt(loss/(4*len(train)*(len(train[0])-1))))<1e-7
            row=dict(ms=ms,cap=cap,a=a,b=b,c=(b-a)/2,tau_sum=1/a,tau_diff=1/b,
                     train_rmse=rmse,test20=score(test,p,51),test500=score([samples(g,500) for g in test],p,3),
                     **dict(zip(('A0','A1','A2','B0','B1','B2'),E)))
            rows.append(row)
            print(ms,cap,*[round(row[k],4) for k in ['a','b','c','train_rmse','test20']],flush=True)
    save('rates.csv',rows)

if __name__=='__main__':
    runs=list(groups())
    assert len(runs)==80
    estimate(runs)
    static_test(runs)
