"""Offline 2.30/2.31 comparison. No MT5 API."""
from pathlib import Path
import sys,types,hashlib,subprocess,json,csv
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'final230'))
import generate as g,portfolio as p
assert hashlib.sha256((root/'TradeBullShadow.mq5').read_bytes()).hexdigest()=='2cac858fef4166d29769792ca9391566bbb9cb84a842075d57c68b19e3cb635d'
candidate=types.FunctionType(g.proposals.__code__,dict(g.__dict__,root=root))
p.root=root
symbols=['BTCUSDm','XAUUSDm']
def check(batch):
 return int(subprocess.check_output(['node',str(root/'verify.cjs')],input=json.dumps(batch).encode()))
def generate(s,tag):
 arr,a,e,_=g.prepare(g.D/f'{s}-{tag}.npz')
 m,z,t,_,ix,f,l=arr;ms=t['time_msc']
 rows=[];batch=[];size=verified=0
 for v,fn in [('230',g.proposals),('231',candidate)]:
  for event,decision,target in fn(s,arr):
   now,_,name,k,side=event
   if now>=(e-900)*1000:continue
   if v=='231':name='momentum' if name=='strong' or (s[0]=='X' and side*(m[ix[k]-1]['close']-f[ix[k]-1])>0) else 'reversion'
   result=g.exitpath(s,arr,k,side,target,.8 if s[0]=='B' else 1.2)
   rows.append([v,now,s,name,k,side,decision,'normal',*result])
   end,pnl,why,mfe,mae,spread,entry,sl,tp,_=result
   if why in ('gap','end'):continue
   px=t['bid' if side>0 else 'ask']
   path=[[int(ms[i]),px[i],z[ix[i],2]] for i in range(k+1,ms.searchsorted(end,side='right'))]
   batch.append([s[0]=='B',side,entry,sl,tp,now,end,pnl,why,mfe,mae,spread,path])
   size+=len(path)
   if size>50000:verified+=check(batch);batch=[];size=0
 if batch:verified+=check(batch)
 p.output(s+'-'+tag,'version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail',rows)
 print(tag,s,len(t),'ticks',verified,'verified',flush=True)
def summarize(tags,name):
 results=[];ledger=[];counts=[]
 for v in ['230','231','momentum','reversion']:
  pooled={};inc={}
  for tag in tags:
   rows=p.candidates(tag)['230' if v=='230' else '231']
   if v in ('momentum','reversion'):rows=[r for r in rows if r['setup']==v]
   for s in symbols:
    lst=[r for r in rows if r['symbol']==s]
    counts.append([tag,v,s,len(lst),*[sum(r['gate']==x for r in lst) for x in ['pass','invalid','cost','drift','room']]])
   for fee in ['budget','0','0.05']:
    deals,skips=p.policy(rows,True,fee)
    if fee=='budget':
     for s in symbols:
      events=[q for q in deals if q[2]==s]
      assert all(u[0]<=w[1] for u,w in zip(events,events[1:]))
      assert events==p.policy(rows,True,symbol=s)[0]
     ledger.extend([[tag,v,*r] for r in deals])
    for scope in ['pair',*symbols]:
     sample=[q for q in deals if scope in ('pair',q[2])]
     pooled.setdefault((fee,scope),[]).extend(sample)
     inc[fee]=inc.get(fee,0)+(skips['gap'] if scope=='pair' else 0)
     results.append([tag,v,scope,fee,*p.stats(sample),skips['gap']])
  for (fee,scope),deals in pooled.items():
   row=['all',v,scope,fee,*p.stats(sorted(deals)),inc[fee]]
   results.append(row)
   if fee=='budget':print(*row)
 p.output(name,'window version scope allowance trades wins winPct net mean closedDD PF activeDays positiveDays exBest pairUnresolved',results)
 p.output(name+'_ledger','window version exitMs startMs symbol cents setup reason side MFE MAE',ledger)
 p.output(name+'_signals','window version symbol raw pass invalid cost drift room',counts)
if __name__=='__main__':
 tags=sys.argv[2:]
 for tag in tags:
  for s in symbols:generate(s,tag)
 summarize(tags,sys.argv[1])

