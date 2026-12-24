from report import *
# Secondary analysis using full candidate ledgers before occupancy and recovery.
# Earlier limits close at first available quote. An existing stop or target on that quote wins.
dataset=sys.argv[1];p.root=r
allrows=collections.defaultdict(list)
s='XAUUSDm'
for tag in sys.argv[2:]:
 rows=[x for x in p.candidates(tag)['234'] if x['symbol']==s]
 with np.load(r.parent/'hold230'/f'{s}-{tag}.npz') as z:
  t=z['ticks'];t=t[t['time_msc'].searchsorted(int(z['start'])*1000):]
 ms=t['time_msc']
 for seconds in [30,180,420]:
  fresh=[]
  for orig in rows:
   q=orig.copy();fresh.append(q)
   if q['gate']!='pass' or q['exit']-q['start']<seconds*1000:continue
   j=ms.searchsorted(q['start']+seconds*1000)
   if j>=len(ms) or ms[j]>=q['exit']:continue
   if ms[j]-ms[j-1]>60000:continue
   d=q['side'];quote=t['bid' if d==1 else 'ask'][j]
   q.update(exit=int(ms[j]),reason='time',pnl=round(d*(quote-float(q['entry'])),8))
  for fee in ['budget','0.05']:
   d,skips=p.policy(fresh,True,fee)
   allrows[seconds,fee]+=d
 del ms,t
out=[]
for (sec,fee),d in allrows.items():
 stats=p.stats(sorted(d));times=[x[3] for x in d if x[5]=='time']
 out.append([sec,fee,*stats,len(times),sum(times)/100]);print(*out[-1])
 if sec==420 and fee=='budget':
  reference=next(x for x in csv.DictReader(open(r/(dataset+'.csv'))) if x['window']=='all' and x['version']=='234' and x['scope']==s and x['allowance']=='budget')
  assert stats[3]==float(reference['net'])
p.output(dataset+'_timeouts','seconds cost trades wins winPct net mean closedDD PF activeDays positiveDays exBest timeouts timeoutNet',out)
