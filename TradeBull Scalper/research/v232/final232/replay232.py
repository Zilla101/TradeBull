from pathlib import Path
import sys,hashlib,json,subprocess,csv
import numpy as np
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'final231'))
import run as prior
from run import g,p,symbols
assert hashlib.sha256((root/'TradeBullShadow.mq5').read_bytes()).hexdigest()=='adcd8c435fb7d890e2abf159da864eb69be82e98a4a1081f7712373415d859ca'
def aggregate(m,step):
 u,i=np.unique(m['time']//step*step,return_index=True)
 x=m[i].copy();x['time']=u;x['close']=m['close'][np.r_[i[1:]-1,len(m)-1]]
 x['high']=np.maximum.reduceat(m['high'],i);x['low']=np.minimum.reduceat(m['low'],i)
 return x
def inputs(m,ix,t):
 f,h,d=[aggregate(m,k) for k in (300,900,86400)]
 c=f['close'];last=np.r_[c[0],c[:-1]]
 tr=np.maximum(f['high'],last)-np.minimum(f['low'],last)
 a=np.convolve(tr,np.ones(14)/14,'full')[:len(c)]
 fast=g.ema(c,9);trend=g.ema(h['close'],9)-g.ema(h['close'],21)
 times=m['time'];idx=f['time'].searchsorted(times//300*300)-1
 vol=a[np.maximum(0,idx)]
 events=[];keys=[]
 for k in np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]]):
  i=ix[k];now=times[i]
  if now%300:continue
  j=idx[i];b=h['time'].searchsorted(now//900*900)-1;day=d['time'].searchsorted(now//86400*86400)-1
  if j<30 or b<249 or day<0 or f[j-4]['time']!=now-1500:continue
  assert h[b]['time']+900<=now and f[j]['time']+300==now and d[day]['time']+86400<=now
  hi=max(h['high'][b-47:b+1]);lo=min(h['low'][b-47:b+1])
  keys.append(k)
  events.append([t[k]['bid'],t[k]['ask'],int(t[k]['time_msc']-now*1000),f[j]['high'],f[j]['low'],c[j],c[j-1],fast[j],fast[j-1],trend[b],hi,lo,d[day]['high'],d[day]['low'],a[j]])
 return keys,events,vol
def js(script,values):
 return json.loads(subprocess.check_output(['node',str(root/script)],input=json.dumps(values,allow_nan=False).encode()))
def generate(s,tag):
 arr,a,e,_=g.prepare(g.D/f'{s}-{tag}.npz')
 m,z,t,_,ix,f,l=arr;ms=t['time_msc'];btc=s[0]=='B'
 keys,events,vol=inputs(m,ix,t)
 cut=len(t)//2
 kk,ee,vv=inputs(m[:ix[cut]+1],ix[:cut],t[:cut])
 assert keys[:len(kk)]==kk and events[:len(ee)]==ee and np.array_equal(vv,vol[:len(vv)])
 z[:,2]=vol
 result=js('logic.cjs',[[int(btc),*row] for row in events])
 assert len(result)==len(keys)
 batch=[];size=verified=0;rows=[]
 for k,row,r in zip(keys,events,result):
  now=int(ms[k])
  if now>=(e-900)*1000:continue
  bid,ask,age,high,low,cl,last,ema,old,trend,hi,lo,pdh,pdl,atr=row
  side=1 if trend>0 else -1
  if not trend or side*(last-old)>0 or side*(cl-ema)<=0 or hi<=lo or pdh<=pdl:continue
  if r:
   code,gate,target=r
   assert side==np.sign(code)
   name=['','fib','reclaim','both'][abs(code)]
  else:
   name='outside'
   target=2*min(80 if btc else 6,max(15 if btc else 1.5,1.5*atr))
   gate=js_gate(btc,side,row)
  assert gate==js_gate(btc,side,row)
  reason=['pass','invalid','drift','cost','room'][gate]
  if reason!='pass':continue
  path=g.exitpath(s,arr,k,side,target,.8 if btc else 1.2)
  end,pnl,why,mfe,mae,spread,entry,sl,tp,_=path
  assert abs(abs(tp-entry)-2*abs(sl-entry))<1e-7
  rows.append(['232',now,s,name,k,side,reason,'normal',*path])
  if why in ('gap','end'):continue
  px=t['bid' if side>0 else 'ask']
  quotes=[[int(ms[i]),px[i],z[ix[i],2]] for i in range(k+1,ms.searchsorted(end,side='right'))]
  batch.append([btc,side,entry,sl,tp,now,end,pnl,why,mfe,mae,spread,quotes])
  size+=len(quotes)
  if size>50000:verified+=js('verify.cjs',batch);batch=[];size=0
 if batch:verified+=js('verify.cjs',batch)
 p.root=root;p.output(s+'-'+tag,'version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail',rows)
 print(tag,s,len(t),'ticks',len(keys),'decisions',verified,'verified incl control',flush=True)
def js_gate(btc,side,row):
 bid,ask,age,_,_,cl,*_,pdh,pdl,atr=row
 if age<0 or age>=10000 or atr<=0 or bid<=0 or ask<bid:return 1
 if abs(bid-cl)>.2*atr:return 2
 fee=ask-bid+(.1 if btc else .01)
 if ask-bid>(30 if btc else .35)+1e-9 or fee>(.12 if btc else .18)*atr:return 3
 room=pdh-ask if side>0 else bid-pdl
 return 4 if 0<=room<max(3*fee,.55*atr) else 0
if __name__=='__main__':
 for tag in sys.argv[1:]:
  for s in symbols:generate(s,tag)

