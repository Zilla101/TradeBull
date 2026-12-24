"""Post-primary diagnostic. No order API. Decisions only on pre-specified BTC setups."""
from generate import D,root,prepare,proposals,exitpath
import sys,numpy as np,collections,csv
from portfolio import policy,stats
def touch(arr,k,side):
 m,z,t,_,ix,f,l=arr
 ms=t['time_msc'];vol=z[ix[k],2];signal=m[ix[k]-1]
 bid=t['bid'];ask=t['ask']
 limit=(ask[k] if side>0 else bid[k])-side*.25*vol
 for j in range(k+1,len(ms)):
  if ms[j]-ms[k]>30000:break
  if ask[j]-bid[j]+.1>.18*vol or ask[j]-bid[j]>30.000000001:return 'spread',None,None
  if (side>0 and bid[j]<signal['low']) or (side<0 and bid[j]>signal['high']):return 'invalidated',None,None
  if (side>0 and ask[j]<=limit) or (side<0 and bid[j]>=limit):return 'touched',j,limit
 return 'missed',None,None
def diagnostic(tag):
 s='BTCUSDm';arr,_,end,_=prepare(D/f'{s}-{tag}.npz')
 m,z,t,_,ix,_,_=arr
 if tag=='public03':end=1774828800
 records=[];counts=collections.Counter()
 for e,decision,dist in proposals(s,arr):
  now,_,kind,k,side=e
  if decision!='pass' or now>=(end-900)*1000:continue
  name,j,price=touch(arr,k,side);counts[name]+=1
  if j is None:continue
  assert ix[k]==ix[j]
  result=exitpath(s,arr,j,side,dist,.8,price)
  records.append(dict(start=now,fill=int(t['time_msc'][j]),exit=result[0],symbol=s,side=side,setup=kind,gate='pass',mode='normal',pnl=result[1],reason=result[2],mfe=result[3],mae=result[4]))
 for fee in ('budget','0.05'):
  deals,_=policy(records,True,fee)
  yield [tag,fee,sum(counts.values()),counts['touched'],counts['spread'],counts['invalidated'],counts['missed'],*stats(deals)]
if __name__=='__main__':
 with (root/'touch.csv').open('w',newline='') as fp:
  wr=csv.writer(fp);wr.writerow('tag fee setups touches spread invalidated missed trades wins winPct net mean closedDD PF days posDays exBest'.split())
  for tag in sys.argv[1:]:
   for row in diagnostic(tag):wr.writerow(row);print(*row,flush=True)
