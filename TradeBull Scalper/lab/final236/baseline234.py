"""v2.36 reproduction of frozen v2.34 on new tags. Writes under final236 only."""
from pathlib import Path
import sys,json,subprocess,hashlib
import numpy as np
r=Path(__file__).resolve().parent; lab=r.parent
sys.path.insert(0,str(lab/'final230'))
import generate as g, portfolio as p
from session_check import guard
symbols=['BTCUSDm','XAUUSDm']
assert hashlib.sha256((lab/'final234'/'TradeBullShadow.mq5').read_bytes()).hexdigest()=='f2f386b3020b6a978bf159129ccad1bfc65a96a496b34657a52a42a986bf6b5b'
def node(file,x):
 return json.loads(subprocess.check_output(['node',str(lab/'final234'/file)],input=json.dumps(x,allow_nan=False).encode()))
def simulate(s,arr,k,d,dist):
 m,z,t,_,ix,f,l=arr;b=s[0]=='B';pt=.01 if b else .001;unit=.01 if b else 1.
 ms=t['time_msc'];px=t['bid' if d==1 else 'ask']
 entry=t['ask' if d==1 else 'bid'][k];spread=t['ask'][k]-t['bid'][k]
 a=z[ix[k],2];sl=entry-d*min(80 if b else 6,max(15 if b else 1.5,1.5*a));initial=sl;tp=entry+d*dist
 high=0;low=-spread;why='end';delay=.8 if b else .75
 quotes=[];points=[[0,float(px[k]),float(sl)]]
 for j in range(k+1,len(ms)):
  if ms[j]-ms[j-1]>60000:why='gap';break
  age=int(ms[j]-ms[k]);price=px[j];atr=z[ix[j],2]
  quotes.append([int(ms[j]),price,atr])
  if d*(price-sl)<=0:why='SL'
  elif d*(price-tp)>=0:price=tp;why='TP'
  elif age>=(300000 if b else 420000):why='time'
  change=d*(price-entry);high=max(high,change);low=min(low,change)
  if why=='end' and change>=delay*atr:
   new=entry+d*max(pt*110,change-atr)
   if d*(new-sl)>=pt and d*(price-new)>=pt:sl=new
  if why!='end' or age-points[-1][0]>=1000 or points[-1][2]!=sl:
   points.append([age,float(price),float(sl)])
  if why!='end':break
 pnl=round(change*unit,8) if why not in ('gap','end') else ''
 res=[int(ms[j]),pnl,why,round(high*unit,6),round(low*unit,6),spread*unit,entry,initial,tp,delay]
 return res,[b,d,entry,initial,tp,int(ms[k]),*res[:2],why,*res[3:5],spread*unit,quotes],points
def run(s,tag):
 arr,a,e,_=g.prepare(g.D/f'{s}-{tag}.npz')
 m,z,t,_,ix,f,l=arr;b=s[0]=='B';ms=t['time_msc']
 inputs=[];keys=[]
 for k in np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]]):
  if ms[k]>=(e-900)*1000:continue
  i=ix[k];bar=m[i]['time'];j=i-1;c=m[j];q=m[i-21:j]
  if bar-q[0]['time']!=1260:continue
  activity=20.*c['tick_volume']/sum(q['tick_volume'])
  inputs.append([int(b),c['open'],c['high'],c['low'],c['close'],m[j-1]['close'],f[j],l[j],l[j-1],z[i,2],z[i,1],max(q['high']),min(q['low']),activity,t[k]['bid'],t[k]['ask'],int(ms[k]-bar*1000)])
  keys.append(k)
 matches=node('logic.cjs',inputs);assert len(keys)==len(matches)
 rows=[];size=verified=0;batch=[];paths={};hz=[]
 for k,item,inp in zip(keys,matches,inputs):
  if not item:continue
  side,code,target=item;stamp=int(ms[k])
  gate=['pass','invalid','drift','cost','room'][code]
  if not b and not code and guard(m["time"],stamp//1000):gate='session'
  label='reclaim' if b else 'rejection'
  if gate!='pass':
   rows.append(['234',stamp,s,label,int(k),side,gate,'normal',stamp,'','blocked','','',(inp[15]-inp[14])*(.01 if b else 1),'','','','']);continue
  res,verify,points=simulate(s,arr,k,side,target)
  rows.append(['234',stamp,s,label,int(k),side,gate,'normal',*res])
  if res[2] in ('end','gap'):continue
  batch.append(verify);size+=len(verify[-1])
  if size>40000:verified+=node('verify.cjs',batch);batch=[];size=0
  paths[stamp]=(k,side,points,inp,res)
 if batch:verified+=node('verify.cjs',batch)
 p.root=r/'base234';p.root.mkdir(exist_ok=True);p.output(s+'-'+tag,'version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail',rows)
 # Recreate the exact per-symbol chronological policy and retain only accepted trades.
 events=[x for x in p.candidates(tag)['234'] if x['symbol']==s]
 deals,counts=p.policy(events,True)
 plays=[]
 for end,stamp,_,cents,label,reason,side,*_ in deals:
  k,d,path,inp,res=paths[stamp]
  assert d==side and stamp+path[-1][0]==end
  returns=[]
  for sec in (15,30,60,120):
   target=stamp+sec*1000;j=ms.searchsorted(target)
   ok=j<len(ms) and ms[j]-target<=5000 and max(np.diff(ms[k:j+1]),default=0)<=60000
   ret=(side*(t['bid' if side>0 else 'ask'][j]-res[6])*(.01 if b else 1)-(.001 if b else .01)) if ok else None
   returns.append(round(ret,5) if ok else None)
  hz.append([stamp,s,*returns])
  plays.append(dict(start=stamp,symbol=s,side=side,cents=cents,exit=reason,setup=label,entry=res[6],sl=res[7],tp=res[8],activity=round(inp[13],2),atr=round(inp[9],4),level=inp[12 if side>0 else 11] if b else inp[7],path=path))
 (r/'base234'/(s+'-'+tag+'.json')).write_text(json.dumps(plays,separators=(',',':')))
 p.root=r; p.output('returns-'+tag+'-'+s,'stamp symbol s15 s30 s60 s120',hz)
 print(s,tag,len(ms),len(keys),verified,len(deals),counts,flush=True)
if __name__=='__main__':
 for tag in sys.argv[1:]:
  for s in symbols:run(s,tag)
