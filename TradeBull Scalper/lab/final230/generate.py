"""Immutable market inputs -> candidate/outcome records. No MT5 access."""
from pathlib import Path
import json,hashlib,csv,sys,subprocess,datetime as dt
import numpy as np
from replay import ema, indicators
import baseline as old
root=Path(__file__).resolve().parent
D=root.parent/'hold230'
assert hashlib.sha256((root/'TradeBullShadow.mq5').read_bytes()).hexdigest()=='b5b58480ae8313e3d55f952af326585e226c48142645d291a65bbd6dd5e25a88'
def prepare(path):
 with np.load(path) as pack:
  m,h,t=pack['bars'],pack['h'],pack['ticks']
  a,e,gran=(int(pack[k]) for k in ('start','end','gran'))
 assert np.all(np.diff(m['time'])>0) and np.all(np.diff(h['time'])>0)
 ref=h if gran==900 else m
 ref=ref[(ref['time']>=a)&(ref['time']<e)]
 t=t[t['time_msc'].searchsorted(a*1000):t['time_msc'].searchsorted(e*1000)]
 ms=t['time_msc']
 assert np.all(np.diff(ms)>=0) and np.all(t['bid']>0) and np.all(t['ask']>=t['bid'])
 u,idx,counts=np.unique(ms//(gran*1000)*gran,return_index=True,return_counts=True)
 assert np.array_equal(u,ref['time']) and np.array_equal(counts,ref['tick_volume'])
 for field,px in [('open',t['bid'][idx]),('high',np.maximum.reduceat(t['bid'],idx)),('low',np.minimum.reduceat(t['bid'],idx)),('close',t['bid'][idx+counts-1])]:
  assert np.allclose(ref[field],px,rtol=0,atol=1e-6),field
 ix=m['time'].searchsorted(ms//60000*60).astype('i4');assert np.all(m['time'][ix]==ms//60000*60)
 assert ix[0]>=150 and h['time'].searchsorted(a)>=300
 z=indicators(m,h);f=ema(m['close'],9);l=ema(m['close'],21)
 for n in [ix[0]+1,(ix[0]+len(m))//2,len(m)-3]:
  zz=indicators(m[:n],h[h['time']<m['time'][n]])
  assert np.allclose(z[100:n],zz[100:],atol=1e-10,rtol=0)
 return (m,z,t,f-l,ix,f,l),a,e,gran
def proposals(s,arr):
 m,z,t,_,ix,f,l=arr;b=s=='BTCUSDm'
 rows=[];keys=[]
 for k in np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]]):
  i=ix[k];j=i-1;a=m[j];bar=m['time'][i]
  if bar-m['time'][i-21]!=1260:continue
  q=m[i-(13 if b else 21):j];_,r,vol,bias,slope=z[i]
  rows.append([b,a['open'],a['high'],a['low'],a['close'],m[j-1]['close'],f[j],l[j],f[j-1],l[j-1],vol,r,bias,slope,max(q['high']),min(q['low']),t['bid'][k],t['ask'][k],int(t['time_msc'][k]-bar*1000)])
  keys.append(k)
 matches=json.loads(subprocess.check_output(['node',str(root/'logic.cjs')],input=json.dumps(rows,allow_nan=False).encode()))
 assert len(matches)==len(keys)
 for n,r in enumerate(matches):
  if not r:continue
  side,strong,reason,tp=r;k=keys[n]
  event=int(t[k]['time_msc']),s,('strong' if strong else 'pullback') if b else 'continuation',int(k),side
  yield event,['pass','invalid','drift','cost','room'][reason],tp
def exitpath(s,arr,k,side,dist,delay,limit=None):
 m,z,t,_,ix,f,l=arr;b=s[0]=='B';point=.01 if b else .001;unit=.01 if b else 1.
 ms,bid,ask=t['time_msc'],t['bid'],t['ask'];now=ms[k]
 vol=z[ix[k],2];entry=ask[k] if side>0 else bid[k]
 if limit is not None:entry=limit
 sl=entry-side*min(80 if b else 6,max(15 if b else 1.5,vol*1.5))
 tp=entry+side*dist;initial=sl
 spread=ask[k]-bid[k];mfe=0;mae=-spread;why='end';n=k;price=entry
 for n in range(k+1,len(t)):
  if ms[n]-ms[n-1]>60000:why='gap';break
  price=bid[n] if side>0 else ask[n]
  if side*(price-sl)<=0:why='SL'
  elif side*(price-tp)>=0:price=tp;why='TP'
  elif ms[n]-now>=900000:why='time'
  gain=side*(price-entry);mfe=max(mfe,gain);mae=min(mae,gain)
  if why!='end':break
  atr=z[ix[n],2]
  if gain>=delay*atr:
   new=entry+side*max(110*point,gain-atr)
   if side*(new-sl)>=point and side*(price-new)>=point:sl=new
 return [int(ms[n]),round(float(side*(price-entry)*unit),8) if why not in ('gap','end') else '',why,round(mfe*unit,6),round(mae*unit,6),round(spread*unit,6),float(entry),float(initial),float(tp),float(delay)]
def generate(tag,s,path,dest):
 arr,a,end,gran=prepare(path)
 old.store.clear();old.store[s]=arr
 m,z,t,_,ix,f,l=arr;b=s[0]=='B'
 fields='version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail'.split()
 n=0
 with dest.with_suffix('.partial').open('w',newline='') as fp:
  wr=csv.writer(fp);wr.writerow(fields)
  for version,fn in [('227',old.signals(s,b,False)),('228',old.quality(s)),('228R',old.revision(s)),('229',old.ideas(s)),('230',proposals(s,arr))]:
   for item in fn:
    if version=='230':event,decision,target=item
    elif version=='229':event,decision=item
    else:event,decision=item,'pass'
    now,_,name,k,side=event
    if now>=(end-900)*1000:continue
    vol=z[ix[k],2]
    base=min(120. if b else 9.,max(20. if b else 2.,2*vol))
    experiments=[('normal',base,.8)] if version!='230' else [('normal',target,.8 if b else 1.2),('oldExits',base,.8),('oldTP',base,.8 if b else 1.2),('oldTrail',target,.8)]
    for mode,dist,delay in experiments:
     result=exitpath(s,arr,k,side,dist,delay)
     wr.writerow([version,*event,decision,mode,*result]);n+=1
 dest.with_suffix('.partial').replace(dest)
 meta=dict(tag=tag,symbol=s,first=a,stop=end,granularity=gran,ticks=len(t),minutes=len(np.unique(ix)),records=n)
 dest.with_suffix('.json').write_text(json.dumps(meta,indent=2))
 old.store.clear()
 print(meta,flush=True)
if __name__=='__main__':
 for tag in sys.argv[1:]:
  for s in ('BTCUSDm','XAUUSDm'):
   path=D/f'{s}-{tag}.npz'
   if path.exists():generate(tag,s,path,root/(s+'-'+tag+'.csv'))

