from replay232 import *
from collections import Counter
def report(tags,dataset):
 stats=[];ledger=[];count=[];daily=[];uncertainty=[]
 variants=['230','231','231momentum','232','fib','reclaim','control']
 pools={}
 for tag in tags:
  p.root=prior.root
  old=p.candidates(tag);p.root=root
  new=p.candidates(tag)['232']
  assert all(set(r['symbol'] for r in entries)==set(symbols) for entries in [old['230'],old['231'],new])
  pools[tag]={'230':old['230'],'231':old['231'],'231momentum':[r for r in old['231'] if r['setup']=='momentum'],'232':[r for r in new if r['setup']!='outside'],'fib':[r for r in new if r['setup'] in ('both','fib')],'reclaim':[r for r in new if r['setup'] in ('both','reclaim')],'control':new}
  for s in symbols:
   data=[r for r in new if r['symbol']==s]
   count.append([tag,s,*[sum(r['setup']==label for r in data) for label in ['fib','reclaim','both','outside']]])
 for v in variants:
  for fee in ['budget','0','0.05']:
   total=[];missing=Counter()
   for tag in tags:
    rows=pools[tag][v]
    deals,skips=p.policy(rows,True,fee)
    total+=deals
    if fee=='budget':ledger.extend([[tag,v,*r] for r in deals])
    for s in ['pair',*symbols]:
     sample=[r for r in deals if s in ('pair',r[2])]
     independent,counts=p.policy(rows,True,fee,symbol=s)
     assert sample==independent
     if s!='pair':assert all(a[0]<=b[1] for a,b in zip(sample,sample[1:]))
     missing[s]+=counts['gap']
     stats.append([tag,v,s,fee,*p.stats(sample),counts['gap']])
   for s in ['pair',*symbols]:
    selected=sorted(r for r in total if s in ('pair',r[2]))
    stats.append(['all',v,s,fee,*p.stats(selected),missing[s]])
    if fee!='budget':continue
    days=Counter()
    for r in selected:days[r[0]//86400000]+=r[3]
    daily.extend([[v,s,k,val/100] for k,val in sorted(days.items())])
    if days:
     vals=np.array(list(days.values()))/100
     q=np.quantile(np.random.default_rng(232).choice(vals,(10000,len(vals))).sum(axis=1),[.025,.975])
     uncertainty.append([v,s,*np.round(q,2)])
    if s=='pair' or v=='232':print(*stats[-1])
 p.output(dataset,'window version scope allowance trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',stats)
 p.output(dataset+'_ledger','window version exitMs startMs symbol cents setup reason side MFE MAE',ledger)
 p.output(dataset+'_counts','window symbol fibOnly priorDayOnly both outside',count)
 p.output(dataset+'_daily','version scope utcDay net',daily)
 p.output(dataset+'_bootstrap','version scope lower upper',uncertainty)
 with (prior.root/(dataset+'.csv')).open() as f:
  for r in csv.DictReader(f):
   if r['version'] not in ('230','231','momentum'):continue
   v='231momentum' if r['version']=='momentum' else r['version']
   match,=[x for x in stats if x[:4]==[r['window'],v,r['scope'],r['allowance']]]
   assert match[4]==int(r['trades']) and match[7]==float(r['net']) and match[9]==float(r['closedDD'])
 print('Baseline reconciliation passed.')
if __name__=='__main__':report(sys.argv[2:],sys.argv[1])

