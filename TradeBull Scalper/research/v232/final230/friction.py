"""Decompose identical filled ticket paths. Midpoint proxy holds exit timing fixed."""
from portfolio import *
from generate import D
import numpy as np
def run():
 with (root/'trades.csv').open() as f:
  trades=[r for r in csv.DictReader(f) if r['version']=='230' and r['window'].startswith(('prior','public'))]
 out=[]
 for s in ('BTCUSDm','XAUUSDm'):
  for tag in sorted({x['window'] for x in trades}):
   with np.load(D/f'{s}-{tag}.npz') as z:t=z['ticks']
   data=[r for r in trades if r['symbol']==s and r['window']==tag]
   ms=t['time_msc'];unit=.01 if s.startswith('B') else 1.
   entry=ms.searchsorted([int(r['entryMs']) for r in data])
   leave=ms.searchsorted([int(r['exitMs']) for r in data])
   # When multiple quotes share a millisecond, use the first quote as an approximation.
   raw={r['start']:r for r in candidates(tag)['230'] if r['mode']=='normal' and r['symbol']==s and r['gate']=='pass'}
   cost=sum(float(raw[int(r['entryMs'])]['spread'])*unit/2 for r in data)+float((t['ask'][leave]-t['bid'][leave]).sum()*unit/2)
   net=sum(round(100*float(r['USD'])) for r in data)/100
   gross=sum(float(raw[int(r['entryMs'])]['pnl']) for r in data)
   out.append([tag,s,len(data),round(gross+cost,4),round(cost,4),round(gross-net,4),net])
   del t,ms
 output('friction','tag symbol trades midpointProxy halfSpreads allowanceAndRounding net',out)
 for s in ('BTCUSDm','XAUUSDm','pair'):
  values=np.array([r[2:] for r in out if s in ('pair',r[1])])
  rng=np.random.default_rng(230)
  monthly=np.array([sum(r[-1] for r in out if r[0]==tag and s in ('pair',r[1])) for tag in sorted({r[0] for r in out})])
  print(s,values.sum(axis=0),np.quantile(rng.choice(monthly,(10000,len(monthly))).sum(axis=1),[.025,.975]))
if __name__=='__main__':run()
