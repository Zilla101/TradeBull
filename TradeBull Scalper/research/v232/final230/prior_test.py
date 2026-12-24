from session_check import *
import diagnose
def run_prior():
 tags=['prior10','prior11','prior12']
 groups={tag:candidates(tag) for tag in tags}
 diagnose.output=lambda name,*args:output('prior_'+name,*args)
 diagnose.summarize(groups)
 rows=[];blocked=[]
 for guard_on in (False,True):
  all_trades=[];inc=0
  for tag,pool in groups.items():
   with np.load(D/f'XAUUSDm-{tag}.npz') as z:m=z['bars']['time']
   signals=[]
   for r in pool['230']:
    if r['symbol']!='XAUUSDm' or r['mode']!='normal' or r['gate']!='pass':continue
    now=r['start']//1000
    if guard_on and guard(m,now):
     blocked.append([tag,str(dt.datetime.fromtimestamp(now,dt.timezone.utc)),r['reason'],r['pnl']])
    else:signals.append(r)
   trades,c=policy(signals,True)
   all_trades.extend(trades);inc+=c['gap']
   rows.append([tag,int(guard_on),*stats(trades),c['gap']])
  rows.append(['pooled',int(guard_on),*stats(all_trades),inc])
 output('prior_guard','tag guard trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',rows)
 output('prior_blocked','tag UTC exit rawUSD',blocked)
if __name__=='__main__':run_prior()
