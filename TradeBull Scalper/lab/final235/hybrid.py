from model import *
p.root=r
results=[]
for name,tags in [('validation',validation),('holdout',blind),('confirmation',['blind07','blind08','blind09'])]:
 for fee in ('budget','0.05'):
  combined=[]
  for tag in tags:
   group=pools(tag)
   rows=sorted([x for v,s in [('235',symbols[0]),('230',symbols[1])] for x in group[v] if x['symbol']==s],key=lambda x:(x['start'],x['symbol']))
   d,_=p.policy(rows,True,fee);combined+=d
  results.append([name,fee,*p.stats(sorted(combined))]);print(*results[-1])
p.output('hybrid','sample fee trades wins winPct net mean closedDD PF activeDays positiveDays exBest',results)
for name in ['holdout','validation']:
 ledger=list(csv.DictReader(open(r/(name+'_ledger.csv'))))
 for s in symbols:
  trades=[x for x in ledger if x['version']=='235' and x['symbol']==s]
  print(name,s,[(why,len(v),sum(v)/100) for why in ('SL','TP','time','stall','fade') if (v:=[int(x['cents']) for x in trades if x['reason']==why])])


