"""Two-channel piecewise constant ODE. No third-party dependencies."""
from math import exp,log,sqrt
from statistics import mean
import csv
def load(file):
 with open(file) as f:return list(csv.DictReader(f))
def save(file,rows):
 with open(file,'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]))
  w.writeheader();w.writerows(rows)
def rmse(e):return sqrt(mean(v*v for v in e))
def solve(M,b):
 # Pivoted elimination for the small normal equations.
 n=len(b);A=[row+[v] for row,v in zip(M,b)]
 for i in range(n):
  j=max(range(i,n),key=lambda k:abs(A[k][i]))
  A[i],A[j]=A[j],A[i]
  p=A[i][i]
  if abs(p)<1e-10:raise ValueError('rank')
  A[i]=[x/p for x in A[i]]
  for k in range(n):
   if k==i:continue
   v=A[k][i]
   A[k]=[x-v*y for x,y in zip(A[k],A[i])]
 return [r[-1] for r in A]
def fit1(t,y,u):
 def fit(tau):
  z=y[0];a=b=aa=ab=bb=ad=bd=dd=0
  for i,v in enumerate(u[:-1]):
   q=exp((t[i]-t[i+1])/tau)
   z*=q;a=q*a+1-q;b=q*b+(1-q)*v
   d=y[i+1]-z
   aa+=a*a;ab+=a*b;bb+=b*b;ad+=a*d;bd+=b*d;dd+=d*d
  B,G=solve([[aa,ab],[ab,bb]],[ad,bd])
  return dd-ad*B-bd*G,tau,B,G
 return min(fit(.05*10**(i/80)) for i in range(281))[1:]
def predict1(t,y,u,p):
 tau,B,G=p;z=[y[0]]
 for i,v in enumerate(u[:-1]):
  e=B+G*v;z.append(e+(z[-1]-e)*exp((t[i]-t[i+1])/tau))
 return z
def data(rows):
 t=[float(r['sec']) for r in rows]
 y=[(float(r['Tccd1']),float(r['Tccd2'])) for r in rows]
 u=[(int(r['nA']),int(r['nB'])) for r in rows]
 return t,y,u
def fit2(rows,coupled,starts=(),fixed_b=None):
 # Linear superposition in the sum (+) and difference (-) eigenspaces.
 t,y,u=data(rows)
 def fit(a,b):
  M=[[0.]*6 for _ in range(6)];rhs=[0.]*6
  ss=0
  for sign,rate in [(1,a),(-1,b)]:
   z=y[0][0]+sign*y[0][1];v=[0.]*6
   for i,(j,k) in enumerate(u[:-1]):
    # Independent training runs: restart at the observed initial condition.
    if i+1 in starts:
     z=y[i+1][0]+sign*y[i+1][1]
     v=[0.]*6
     continue
    q=exp((t[i]-t[i+1])*rate);g=(1-q)*a/rate
    z*=q
    v=[q*x for x in v];v[j]+=g;v[k+3]+=sign*g
    d=y[i+1][0]+sign*y[i+1][1]-z
    ss+=d*d
    for l,x in enumerate(v):
     rhs[l]+=x*d
     for h in range(l+1):M[l][h]+=x*v[h]
  for i in range(6):
   for j in range(i):M[j][i]=M[i][j]
  E=solve(M,rhs)
  return ss-sum(x*d for x,d in zip(E,rhs)),a,b,E
 if fixed_b is not None:
  # Profile the loss at fixed difference-mode rate, refitting a and E.
  assert coupled and .1 <= fixed_b <= 12
  r=min(fit(.1*(fixed_b/.1)**(i/40),fixed_b) for i in range(41))
  for step in (.03,.005,.001):
   r=min([r]+[fit(r[1]*exp(i*step),fixed_b) for i in range(-6,7)
              if .1<=r[1]*exp(i*step)<=fixed_b])
  return r[1:]
 r=min(fit(a,a) for a in [0.1*1.25**i for i in range(22)])
 for step in [.3,.14,.065,.03,.015]:
  _,a,b,_=r
  r=min([r]+[fit(a*exp(i*step),b*exp(j*step)) for i in range(-2,3) for j in range(-2,3)
      if (i==j or coupled) and .1<=a*exp(i*step)<=b*exp(j*step)<=12])
 return r[1:]
def step2(y,u,h,p,method='exact'):
 a,b,E=p
 A,B=E[u[0]],E[3+u[1]]
 def step(z,L,r):
  w=r*h
  if method=='backward':
   return L+(z-L)/(1+w)
  if method not in ('exact',1,2,4):
   raise ValueError(method)
  q=exp(-w) if method=='exact' else sum([1,-w,w*w/2,-w**3/6,w**4/24][:method+1])
  return L+(z-L)*q
 s=step(y[0]+y[1],A+B,a)
 d=step(y[0]-y[1],a*(A-B)/b,b)
 return (s+d)/2,(s-d)/2
def predict2(rows,p,method='exact',n=1):
 t,y,u=data(rows);z=[y[0]]
 for i,v in enumerate(u[:-1]):
  x=z[-1]
  for _ in range(n): x=step2(x,v,(t[i+1]-t[i])/n,p,method)
  z.append(x)
 return z
