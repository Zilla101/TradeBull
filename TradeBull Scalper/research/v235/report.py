from pathlib import Path
import sys,csv,json,collections,hashlib
import numpy as np
r=Path(__file__).resolve().parent
sys.path.insert(0,str(r.parent/'final230'))
import portfolio as p
symbols=['BTCUSDm','XAUUSDm']
def pools(tag):
 rows={}
 for folder,versions in [('final231',['230']),('final234',['234']),('final235',['235'])]:
  p.root=r.parent/folder
  assert all((p.root/f'{s}-{tag}.csv').exists() for s in symbols)
  data=p.candidates(tag)
  for v in versions:
   rows[v]=[q for q in data[v] if q['setup']!='outside']
 p.root=r
 return rows
def report(dataset,tags):
 results=[];signals=[];ledger=[];daily=[];uncertainty=[]
 groups={tag:pools(tag) for tag in tags}
 for version in ('230','234','235'):
  for fee in ('budget','0','0.05','0.10'):
   pooled=[];missing=collections.Counter()
   for tag,group in groups.items():
    candidates=group[version]
    rows,skips=p.policy(candidates,True,fee)
    pooled+=rows
    if fee=='budget':ledger.extend([[tag,version,*q] for q in rows])
    for scope in ['pair',*symbols]:
     sample=[q for q in rows if scope in ('pair',q[2])]
     separate,counts=p.policy(candidates,True,fee,symbol=scope)
     assert separate==sample
     if scope!='pair':
      assert all(x[0]<=y[1] for x,y in zip(sample,sample[1:]))
      if fee=='budget':
       signals.append([tag,version,scope,len(sample),*[counts[k] for k in ('invalid','drift','cost','room','session','busy','recovery','gap','unresolved','daily')]])
     missing[scope]+=counts['gap']
     results.append([tag,version,scope,fee,*p.stats(sample),counts['gap']])
   for scope in ['pair',*symbols]:
    selected=sorted(q for q in pooled if scope in ('pair',q[2]))
    total=['all',version,scope,fee,*p.stats(selected),missing[scope]]
    results.append(total)
    if fee!='budget':continue
    print(*total)
    days=collections.Counter()
    for q in selected:days[q[0]//86400000]+=q[3]
    daily.extend([[version,scope,k,v/100] for k,v in sorted(days.items())])
    if days:
     sample=np.random.default_rng(234).choice(np.array(list(days.values()))/100,(10000,len(days))).sum(axis=1)
     uncertainty.append([version,scope,*np.round(np.quantile(sample,[.025,.975]),2)])
 p.output(dataset,'window version scope allowance trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',results)
 p.output(dataset+'_ledger','window version exitMs entryMs symbol cents setup reason side MFE MAE',ledger)
 p.output(dataset+'_daily','version scope day dollars',daily)
 p.output(dataset+'_checks','window version symbol completed invalid drift cost room session busy recovery gap unresolved daily',signals)
 p.output(dataset+'_resampling','version scope lower upper',uncertainty)
 for v in ['230','234','235']:
  for scope in ['pair',*symbols]:
   sub=[q for q in ledger if q[1]==v and scope in ('pair',q[4])]
   summary,=[q for q in results if q[:4]==['all',v,scope,'budget']]
   assert len(sub)==summary[4] and sum(q[5] for q in sub)==round(100*summary[7])
   assert sum(q[5]>0 for q in sub)==summary[5]
if __name__=='__main__':report(sys.argv[1],sys.argv[2:])


