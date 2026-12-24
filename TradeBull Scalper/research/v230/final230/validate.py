from portfolio import *
from generate import D
import hashlib,json
import numpy as np
def verify_rows(tag):
 pool=candidates(tag)
 for v,rows in pool.items():
  for pause in [True,False]:
   full,cnt=policy(rows,pause)
   by=collections.defaultdict(list)
   for e,start,s,pnl,pattern,why,side,mfe,mae in full:
    assert e>start and p(v),v
    by[s].append((start,e))
    assert float(mae)<=.000001 and float(mfe)>=-.000001
   for s,events in by.items():
    assert all(events[j][1]<=events[j+1][0] for j in range(len(events)-1))
   if pause and not cnt['daily']:
    separate=sorted(q for s in ('BTCUSDm','XAUUSDm') for q in policy(rows,pause,symbol=s)[0])
    assert full==separate,(tag,v)
   if full:
    cutoff=full[len(full)//2][0]
    prefix=[t for t in rows if t['start']<=cutoff]
    assert [t for t in full if t[0]<=cutoff]==[t for t in policy(prefix,pause)[0] if t[0]<=cutoff]
 return len(pool)
def p(v):return v in VERSIONS
if __name__=='__main__':
 ts=sys.argv[1:]
 for tag in ts: print(tag,verify_rows(tag),'versions checked')
 for f in sorted(root.glob('*.mq5')):
  s=f.read_text()
  assert not any(k in s for k in ('OrderSend','CTrade','PositionClose','trade.Buy','trade.Sell','#import','#include'))
 for f in ('comparison.csv','trades.csv','breakdown.csv','byday.csv','sensitivity.csv'):
  assert (root/f).exists()
 print('No overlapping executions within one symbol, prefix and isolation checks passed')
