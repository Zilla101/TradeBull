from generate import D
import numpy as np
import datetime as dt
p=np.load(D/'BTCUSDm-public08.npz')['ticks']
for window in ('aug2','aug3'):
 with np.load(D/('BTCUSDm-'+window+'.npz')) as z:
  k=z['start'].item()*1000;l=z['end'].item()*1000
  a=z['ticks'];a=a[(a['time_msc']>=k)&(a['time_msc']<l)]
  b=p[(p['time_msc']>=k)&(p['time_msc']<l)]
  print(window,'demo/public',len(a),len(b),'identical',np.array_equal(a,b))
  for n,t in [('demo',a),('public',b)]:
   print(n,'spread median p95',np.percentile(t['ask']-t['bid'],[50,95]))
  stamp,i,j=np.intersect1d(a['time_msc'],b['time_msc'],return_indices=True)
  if len(i):print('same times',len(i),'same prices',sum((a['bid'][i]==b['bid'][j])&(a['ask'][i]==b['ask'][j])))

  def prices(t):
   times=t['time_msc']//60000
   mins,j=np.unique(times,return_index=True)
   return mins,t['bid'][np.r_[j[1:]-1,len(times)-1]]
  ta,x=prices(a);tb,y=prices(b);u,i,j=np.intersect1d(ta,tb,return_indices=True)
  x=x[i];y=y[j];print('aligned minutes',len(u),'median abs gap',np.median(abs(x-y)),'delta correlation',np.corrcoef(np.diff(x),np.diff(y))[0,1],x[:2],y[:2])
