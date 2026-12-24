"""Retrospective guard experiment. Use previous observed long break only.
Does not access future gaps or the terminal's current session schedule."""
from portfolio import *
from generate import D
import numpy as np
def guard(m,now):
 i=m.searchsorted(now//60*60,side='right')
 ts=m[max(0,i-3000):i]
 gaps=np.flatnonzero(np.diff(ts)>1800)
 if not len(gaps):return False
 stop=int(ts[gaps[-1]])+60
 return 0<=(stop-now)%86400<=960
def run():
 summary=[];blocked=[];pooled=[]
 for n in range(1,9):
  tag='public%02d'%n
  m=np.load(D/f'XAUUSDm-{tag}.npz')['bars']['time']
  rows=[]
  for r in candidates(tag)['230']:
   if r['symbol']!='XAUUSDm' or r['mode']!='normal' or r['gate']!='pass':continue
   now=r['start']//1000
   skip=guard(m,now)
   assert guard(m[m<=now],now)==skip
   if skip:blocked.append([tag,str(dt.datetime.fromtimestamp(now,dt.timezone.utc)),r['reason'],r['pnl']])
   else:rows.append(r)
  trades,c=policy(rows,True);pooled.extend(trades)
  summary.append([tag,*stats(trades),c['gap']])
 summary.append(['pooled',*stats(pooled),sum(r[-1] for r in summary)])
 output('session_test','tag trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',summary)
 output('session_blocked','tag UTC exit rawUSD',blocked)
 print(summary[-1],len(blocked))
if __name__=='__main__':run()
