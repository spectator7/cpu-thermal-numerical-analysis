from analysis import *
rows=[]
for stride in (1,2,4):
 train=raw[:409:stride]
 test=raw[408:]
 p=fit2(train,True)
 _,y,_=data(test)
 z=predict2(test,p)
 err=rmse([x-v for A,B in zip(z[1:],y[1:]) for x,v in zip(A,B)])
 rows.append(dict(dt=.5*stride,tau=1/p[0],tau_diff=1/p[1],exchange=(p[1]-p[0])/2,rmse=err))
print(rows)
save('sensitivity.csv',rows)
