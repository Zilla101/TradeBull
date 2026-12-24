from generate import *
from portfolio import output
from collections import Counter
s='BTCUSDm'
arr,*_=prepare(D/(s+'-fresh255.npz'));m,z,t,_,ix,f,l=arr
k=np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]])[:240]
remaining=Counter()
for i in ix[k]:
 j=i-1;a=m[j];o,h,lo,c=[a[key] for key in ('open','high','low','close')]
 _,r,v,bias,slope=z[i];d=1 if c>o else -1;tail=lo if d==1 else h
 checks={'minutes':True,'volatility':8<=v<=150 and 0<h-lo<=1.8*v,'M15 trend':d*bias>0 and d*slope>=.05*v,'M1 trend':d*(f[j]-l[j])>=.1*v and d*(f[j]-f[j-1])>0,'RSI and candle close':5<=d*(r-50)<=22 and d*(c-tail)>=.65*(h-lo),'EMA pullback':d*(tail-f[j])<=.12*v and .1*v<=d*(c-f[j])<=.9*v,'continuation':d*(c-m[j-1]['close'])>=.15*v and d*(c-o)>=.20*v}
 for label,ok in checks.items():
  remaining[label]+=0
  if not ok:break
  remaining[label]+=1
print(remaining)
assert not any(e[0] < 1798045200000 for e,_,_ in proposals(s,arr)) and remaining['continuation']==0
output('fresh_BTC','condition remaining',remaining.items())
