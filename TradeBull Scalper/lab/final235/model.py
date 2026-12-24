from engine import *
training=['prior%02d'%i for i in range(1,13)]
validation=['public%02d'%i for i in range(1,9)]
blind=['blind10','blind11','blind12']
def read(tag,s):return json.loads((r/f'raw-{tag}-{s}.json').read_text())[1]
def fit(s):
 X=[];y=[]
 for tag in training:
  for q in read(tag,s):
   if q['1'][1]=='' or (tag=='prior12' and q['start']>=1767225600000):continue
   X.append(q['x']);y.append(q['1'][1]-(.001 if s[0]=='B' else .01))
 x=np.array(X);n=len(x);assert n>100
 mu=x.mean(0);std=np.maximum(x.std(0),.01);z=(x-mu)/std
 # Regularized least squares on realized net dollars. No future labels used as features.
 y=np.array(y);coef=np.linalg.solve(z.T@z+.05*n*np.eye(len(mu)),z.T@(y-y.mean()))/std
 intercept=float(y.mean()-mu@coef);scores=x@coef+intercept
 return dict(weights=list(coef),bias=intercept,threshold=float(np.quantile(scores,.90)),n=n,mean=y.mean())
def score(q,model):
 return model['bias']+sum(x*y for x,y in zip(q['x'],model['weights']))
def rows(tag,s,model,filtered=True,adaptive=True,kind=None):
 out=[]
 for q in read(tag,s):
  if filtered and score(q,model)<model['threshold']:continue
  if kind and q['setup']!=kind:continue
  res=q[str(int(adaptive))]
  out.append(dict(zip('version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail'.split(),['235',q['start'],s,q['setup'],q['tick'],q['side'],'pass','normal',*res])))
 return out
def evaluate(models,tags,name):
 out=[]
 for s in symbols:
  model=models[s]
  for filt,adapt,kind in [(0,0,None),(0,1,None),(1,0,None),(1,1,None)]+[(0,1,i) for i in labels]:
   sample=[rows(tag,s,model,filt,adapt,kind) for tag in tags]
   for fee in ['budget','0.05']:
    alltr=[];nets=[]
    for group in sample:
     d,_=p.policy(group,True,fee);alltr+=d;nets.append(sum(x[3] for x in d)/100)
    row=[s,filt,adapt,kind or 'all',fee,*p.stats(sorted(alltr)),sum(x>0 for x in nets)]
    out.append(row)
    if fee=='budget' and not kind:print(*row)
 p.root=r;p.output(name+'_experiments','symbol model adaptive kind cost trades wins winPct net mean closedDD PF activeDays positiveDays exBest positiveMonths',out)
def emit(tag,s,model):
 records=rows(tag,s,model)
 p.root=r;p.output(s+'-'+tag,'version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail',[list(q.values()) for q in records])
 deals,counts=p.policy(records,True);raw={q['start']:q for q in read(tag,s)}
 plays=[];t=candidates(s,tag,False)
 for end,stamp,_,cents,label,reason,side,*_ in deals:
  q=raw[stamp];res,path=close(t,q['tick'],side,q['atr'],s[0]=='B',1,True)
  assert res==q['1'] and stamp+path[-1][0]==end and reason==res[2]
  plays.append(dict(start=stamp,symbol=s,side=side,cents=cents,exit=reason,setup=label,entry=res[6],sl=res[7],tp=res[8],activity=round(q['x'][7],2),atr=round(q['atr'],4),level=q['level'],score=round(score(q,model),4),path=path))
 (r/(s+'-'+tag+'.json')).write_text(json.dumps(plays,separators=(',',':')))
 print(s,tag,len(plays),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='fit':
  models={s:fit(s) for s in symbols}
  (r/'models.json').write_text(json.dumps(models,indent=2))
  evaluate(models,training,'training');evaluate(models,validation,'validation')
 else:
  models=json.loads((r/'models.json').read_text())
  tags=blind if sys.argv[1]=='holdout' else validation
  if tags==blind:evaluate(models,tags,'holdout')
  for tag in tags:
   for s in symbols:emit(tag,s,models[s])
  report(sys.argv[1],tags)
