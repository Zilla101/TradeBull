from portfolio import *
from generate import prepare,D
def classify(side,close,bid,ask,extreme,atr):
 spread=ask-bid
 return (side*(extreme-bid)>=max(.55*atr,3*(spread+.10)),min(side*(close-extreme),side*(bid-extreme))>=spread)
def test():
 assert classify(1,101,101,102,100,10)==(False,True)
 assert classify(-1,99,99,100,100,10)==(False,True)
 assert classify(-1,99,99.1,100.1,100,10)==(False,False)
 assert classify(1,93,94,95,100,10)==(True,False)
def run(tags):
 outputrows=[];combined=collections.defaultdict(list)
 for tag in tags:
  arr,*_=prepare(D/f'BTCUSDm-{tag}.npz')
  m,z,t,_,ix,f,l=arr
  sets={'original':[],'requireBreakOrRoom':[],'onlyBreak':[]}
  for r in candidates(tag)['230']:
   if r['symbol']!='BTCUSDm' or r['mode']!='normal' or r['gate']!='pass':continue
   sets['original'].append(r)
   k=r['tick'];i=ix[k];side=r['side'];prior=m[i-13:i-1]
   assert t[k]['time_msc']==r['start'] and len(prior)==12
   threshold=max(prior['high']) if side>0 else min(prior['low'])
   room,br=classify(side,m[i-1]['close'],t[k]['bid'],t[k]['ask'],threshold,z[i,2])
   if r['setup']=='pullback' or room or br:sets['requireBreakOrRoom'].append(r)
   if r['setup']=='strong' and br:sets['onlyBreak'].append(r)
  for key,events in sets.items():
   trades,skips=policy(events,True)
   outputrows.append([tag,key,*stats(trades),skips['gap']])
   combined[key].extend(trades)
  del m,z,t,arr,ix,f,l
 for key,rows in combined.items():
  outputrows.append(['pooled',key,*stats(sorted(rows)),sum(r[-1] for r in outputrows if r[1]==key)])
 output('breakout','tag experiment trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',outputrows)
if __name__=='__main__':
 test()
 run(['prior10','prior11','prior12'])
