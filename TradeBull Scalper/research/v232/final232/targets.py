"""Post-score diagnostics only. Keep the initial SL and vary distance to TP."""
from replay232 import *
def check(tags,dataset):
 p.root=root;data=[]
 for s in symbols:
  buckets={k:[] for k in (1,1.5,2)}
  for tag in tags:
   arr,*_=g.prepare(g.D/f'{s}-{tag}.npz')
   m,z,t,_,ix,f,l=arr
   _,_,z[:,2]=inputs(m,ix,t)
   rows=[r for r in p.candidates(tag)['232'] if r['symbol']==s and r['setup']!='outside']
   for k,tot in buckets.items():
    sample=[]
    for r in rows:
     risk=abs(float(r['entry'])-float(r['sl']))
     result=g.exitpath(s,arr,r['tick'],r['side'],(float(r['tp'])-float(r['entry']))*r['side'] if k==2 else k*risk,.8 if s[0]=='B' else 1.2)
     x=r.copy()
     x['exit'],x['pnl'],x['reason'],x['mfe'],x['mae']=result[:5]
     if k==2:assert x['exit']==r['exit'] and x['reason']==r['reason']
     sample.append(x)
    trades,gaps=p.policy(sample,True);tot.extend(trades)
    data.append([tag,s,k,*p.stats(trades),sum(r[5]=='TP' for r in trades),sum(r[5]=='time' for r in trades),gaps['gap']])
   del arr,m,z,t,ix,f,l
  for k,tot in buckets.items():
   row=['all',s,k,*p.stats(sorted(tot)),sum(r[5]=='TP' for r in tot),sum(r[5]=='time' for r in tot),sum(x[-1] for x in data if x[1]==s and x[2]==k)]
   print(row,flush=True);data.append(row)
 p.output(dataset+'_targets','tag symbol multiple trades wins winPct net mean closedDD PF activeDays positiveDays exBest targets timeouts unresolved',data)
if __name__=='__main__':check(sys.argv[2:],sys.argv[1])

