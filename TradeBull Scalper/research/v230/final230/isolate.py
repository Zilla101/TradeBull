"""Compare signal versions under identical conditions and price delay for 230.
Entry latency only. Hold SL and TP distances fixed at signal. No improved fill assumptions."""
from generate import *
from portfolio import policy,stats,output,candidates
from diagnose import tags
from confirm import extra
def run():
 rows=[];timing=[]
 for tag in sorted(tags+extra):
  pool=candidates(tag)
  for s in ('BTCUSDm','XAUUSDm'):
   for v in ('229','230'):
    for pause in (False,True):
     deals,skips=policy(pool[v],pause,symbol=s)
     rows.append([tag,s,v,int(pause),*stats(deals),skips['gap']])
   arr,*_=prepare(D/f'{s}-{tag}.npz')
   t=arr[2];ms=t['time_msc']
   for lag in (0,250,1000):
    observations=[];missing=0
    for r in pool['230']:
     if r['symbol']!=s or r['gate']!='pass' or r['mode']!='normal':continue
     k=r['tick'] if lag==0 else ms.searchsorted(r['start']+lag)
     if k>=len(t) or ms[k]-r['start']>5000:
      missing+=1;continue
     assert arr[4][k]==arr[4][r['tick']]
     x=r.copy();x['start']=int(ms[k])
     x['exit'],x['pnl'],x['reason'],x['mfe'],x['mae']=exitpath(s,arr,k,r['side'],abs(float(r['tp'])-float(r['entry'])),float(r['trail']))[:5]
     observations.append(x)
    deals,skips=policy(observations,True)
    if not lag:assert stats(deals)==rows[-1][4:-1]
    timing.append([tag,s,lag,*stats(deals),skips['gap'],missing])
   del arr,t,ms
 metrics=' trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved'
 output('isolated','tag symbol version pause'+metrics,rows)
 output('latency','tag symbol delayMs'+metrics+' missing',timing)
 for records,n in [(rows,4),(timing,3)]:
  for key in sorted(set(tuple(r[1:n]) for r in records)):
   group=[r for r in records if tuple(r[1:n])==key]
   print(key,sum(r[n] for r in group),round(sum(r[n+3] for r in group),2),sum(r[-1] for r in group))
if __name__=='__main__':run()
