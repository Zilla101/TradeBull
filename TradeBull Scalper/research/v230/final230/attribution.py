"""Diagnostics only. Do not optimize using the scored windows."""
from diagnose import tags
from portfolio import *
from generate import D
import numpy as np
def run():
 out=[];modes=[];coverage=[]
 groups={t:candidates(t)['230'] for t in tags}
 for s in ['BTCUSDm','XAUUSDm']:
  for tag in tags:
   with np.load(D/f'{s}-{tag}.npz') as z:
    end=min(int(z['end']),1774828800) if tag=='public03' else int(z['end'])
    ms=z['ticks']['time_msc']
    lo,hi=ms.searchsorted([int(z['start'])*1000,end*1000])
    coverage.append([tag,s,hi-lo,int(ms[lo]),int(ms[hi-1])])
  for mode,gate in [('normal','pass'),('oldExits','pass'),('oldTP','pass'),('oldTrail','pass'),('normal','room'),('normal','all')]:
   rows=[];inc=0
   for tag,v in groups.items():
    deals,skips=policy(v,True,mode=mode,symbol=s,gate=gate)
    rows.extend(deals);inc+=skips['gap']
   modes.append([s,mode,gate,*stats(sorted(rows)),inc])
   if (mode,gate)!=('normal','pass'):continue
   for setup in sorted(set(r[4] for r in rows)):
    for side in (0,1,-1):
     sub=[r for r in rows if r[4]==setup and side in (0,r[6])]
     out.append([s,setup,side,*stats(sorted(sub)),sum(r[5]=='TP' for r in sub),sum(r[5]=='SL' and r[3]>0 for r in sub)])
 h=' trades wins winPct net mean closedDD PF activeDays positiveDays exBest'
 output('attribution','symbol setup side'+h+' targets trailingWins',out)
 output('variants','symbol mode gate'+h+' unresolved',modes)
 output('coverage','window symbol ticks firstMs lastMs',coverage)
 print('Scored ticks',sum(r[2] for r in coverage))
if __name__=='__main__':run()
