"""Single visible trend rule from the screenshots. No assumptions about omitted code."""
from run import *
import numpy as np
def compare(tags,name):
 out=[]
 for s in symbols:
  totals={}
  for tag in tags:
   with np.load(g.D/f'{s}-{tag}.npz') as z:h=z['h']
   trend=g.ema(h['close'],9)-g.ema(h['close'],21)
   pool=p.candidates(tag)
   for version in ('230','231','momentum','reversion'):
    base=[x for x in pool['230' if version=='230' else '231'] if x['symbol']==s and (version in ('230','231') or x['setup']==version)]
    aligned=[]
    for r in base:
     k=h['time'].searchsorted(r['start']//900000*900)-1
     assert k>=21 and h['time'][k]*1000+900000<=r['start']
     if trend[k]*r['side']>0:aligned.append(r)
    for label,events in [('base',base),('aligned',aligned)]:
     trades,skips=p.policy(events,True)
     out.append([tag,s,version,label,*p.stats(trades),skips['gap']])
     totals.setdefault((version,label),[]).extend(trades)
  for (v,l),t in totals.items():
   out.append(['total',s,v,l,*p.stats(sorted(t)),sum(q[-1] for q in out if q[0]!='total' and q[1:4]==[s,v,l])])
   print(s,v,l,len(t),p.stats(sorted(t))[3],out[-1][-1])
 p.output(name+'_trend','window symbol version filter trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',out)
if __name__=='__main__':compare(sys.argv[2:],sys.argv[1])

