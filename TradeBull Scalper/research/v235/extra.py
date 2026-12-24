from model import *
models=json.loads((r/'models.json').read_text())
tags=blind if sys.argv[1]=='holdout' else validation
out=[];groups=[]
for s in symbols:
 model=models[s]
 for tag in tags:
  group=read(tag,s)
  for kind in labels:
   v=[q for q in group if q['setup']==kind and q['1'][1]!='']
   if not v:continue
   net=np.array([q['1'][1]-(.001 if s[0]=='B' else .01) for q in v])
   sp=np.array([q['1'][5] for q in v])
   groups.append([s,tag,kind,len(v),net.mean(),sp.mean(),(net+sp).mean(),sum(score(q,model)>0 for q in v)])
 for cut in [0,.05]:
  deals=[]
  for tag in tags:
   qs=read(tag,s)
   sel={q['start'] for q in qs if score(q,model)>cut}
   picks=[q for q in rows(tag,s,model) if q['start'] in sel]
   deals+=p.policy(picks,True)[0]
  res=[s,cut,*p.stats(sorted(deals))]
  out.append(res);print(*res)
p.root=r
p.output(sys.argv[1]+'_positive','symbol cutoff trades wins winPct net mean closedDD PF activeDays positiveDays exBest',out)
p.output(sys.argv[1]+'_patterns','symbol tag setup candidates meanNet meanOpeningSpread netPlusOpeningSpread positiveScores',groups)
