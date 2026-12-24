"""Offline approximation, using the v2.27 first-signal approximation.
No access to MT5. No position stacking."""
from replay import *
import heapq, collections
def signals(s,pulls,quick):
 b=s.startswith('BTC')
 m,z,t,trend,ix,f,l=store[s];c=m['close']
 d=np.diff(c,prepend=c[0]);g=ema(np.maximum(d,0),7,1/7);loss=ema(np.maximum(-d,0),7,1/7)
 ms=t['time_msc'];bid=t['bid'];ask=t['ask'];assert np.all(np.diff(ms)>=0)
 idx=ix
 assert (m['time'][idx]==ms//60000*60).all()
 point=.01 if b else .001
 for i in np.unique(ix):
  bar=int(m['time'][i]);start=bar*1000

  cross,rsi,atr,bias,slope=z[i]
  if not ((8<=atr<=150) if b else (.8<=atr<=8)):continue
  j=i-1;direction=1 if f[j]>l[j] else -1
  pull=(direction*(f[j-1]-l[j-1])>0 and direction*(c[j-1]-f[j-1])<=0 and direction*(c[j]-f[j])>0 and direction*(rsi-50)>=5 and bar-m['time'][i-2]==120)
  if cross*(rsi-50)>=5:side=int(cross);kind='cross';k=ms.searchsorted(start)
  elif pulls and pull:side=direction;kind='pull';k=ms.searchsorted(start)
  else:side=-direction;kind='early'
  if side*bias<=0 or side*slope<atr*(.05 if b else .03):continue
  if kind=='early':
   left,right=ms.searchsorted([start+30000,start+60000])
   p=bid[left:right];diff=f[j]+(p-f[j])/5-l[j]-(p-l[j])/11
   gain=6*g[j]+np.maximum(p-c[j],0);down=6*loss[j]+np.maximum(c[j]-p,0)
   rr=100*gain/np.maximum(1e-20,gain+down)
   valid=(side*diff>0)&(side*(rr-50)>=5)
   first=last=0
   for k,ok in enumerate(valid,left):
    if not ok:first=0;continue
    if not first or ms[k]-last>5000:first=ms[k]
    last=ms[k]
    if last-first>=3000:break
   else:continue
  if ms[k]>=start+60000 or ask[k]-bid[k]>(30 if b else .35)+1e-9:continue
  yield int(ms[k]),s,kind,k,side
import subprocess,hashlib
HERE=Path(__file__).resolve().parent/'prior'
store={}
assert hashlib.sha256((HERE/'original/TradeBullScalper.mq5').read_bytes()).hexdigest()=='2af654d3ba8125254392491034bee83faf8941775ef628e72fe47bb96d0ad364'
start=int(dt.datetime(2026,11,9,tzinfo=dt.timezone.utc).timestamp())
def quality(s):
 m,z,t,trend,ix,f,l=store[s];b=s[0]=='B'
 ms=t['time_msc'];bid=t['bid'];ask=t['ask']
 ks=np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]])
 fields=[];keys=[]
 for k in ks:
  i=ix[k];j=i-1;bar=m['time'][i]
  if bar-m['time'][i-21]!=1260:continue
  _,rsi,atr,bias,slope=z[i]
  if not ((8<=atr<=150) if b else (.8<=atr<=8)) or ask[k]-bid[k]>(30 if b else .35)+1e-9:continue
  p=m[j];prev=m[i-21:j]
  fields.append([p['open'],p['high'],p['low'],p['close'],m[j-1]['close'],max(prev['high']),min(prev['low']),f[j],l[j],f[j-1],l[j-1],atr,rsi,bid[k],ask[k],int(ms[k]-bar*1000)])
  keys.append(k)
 results=json.loads(subprocess.check_output(['node',str(HERE/'original/classify.cjs')],input=json.dumps(fields,allow_nan=False).encode()))
 assert len(results)==len(keys)
 for k,code in zip(keys,results):
  if not code:continue
  side=1 if code>0 else -1
  _,rsi,atr,bias,slope=z[ix[k]]
  if side*bias<=0 or side*slope<atr*(.05 if b else .03):continue
  yield int(ms[k]),s,['','breakout','sweep','continuation'][abs(code)],k,side
def revision(s):
 m,z,t,trend,ix,f,l=store[s];b=s[0]=='B'
 ms=t['time_msc'];bid=t['bid'];ask=t['ask']
 ks=np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]])
 fields=[];keys=[]
 for k in ks:
  i=ix[k];j=i-1;bar=m['time'][i]
  if bar-m['time'][i-22]!=1320:continue
  _,rsi,atr,bias,slope=z[i]
  if not ((8<=atr<=150) if b else (.8<=atr<=8)) or ask[k]-bid[k]>(30 if b else .35)+1e-9:continue
  p=m[j];prev=m[i-22:i-2]
  fields.append([p['open'],p['high'],p['low'],p['close'],m[j-1]['close'],max(prev['high']),min(prev['low']),f[j],l[j],f[j-1],l[j-1],atr,rsi,bid[k],ask[k],int(ms[k]-bar*1000),max(m['high'][i-11:j]),min(m['low'][i-11:j])])
  keys.append(k)
 results=json.loads(subprocess.check_output(['node',str(HERE/'revision/classify.cjs')],input=json.dumps(fields,allow_nan=False).encode()))
 assert len(results)==len(keys)
 for k,code in zip(keys,results):
  if not code:continue
  side=1 if code>0 else -1
  _,rsi,atr,bias,slope=z[ix[k]]
  if side*bias<=0 or side*slope<atr*(.05 if b else .03):continue
  yield int(ms[k]),s,['','breakout','sweep','continuation'][abs(code)],k,side
assert hashlib.sha256((HERE/'TradeBullShadow.mq5').read_bytes()).hexdigest()=='9664a0b2a27f35512a2c5dcae1ea7b7109c32ac0ab522caa8ab6a2d9006d1db4'
assert hashlib.sha256((HERE/'revision/TradeBullScalper.mq5').read_bytes()).hexdigest()=='3dcd95bc3cf028c3070dbded53fae8f9828aa8238c750dff53f54d3ca5aab6f9'
assert hashlib.sha256((HERE/'original/classify.cjs').read_bytes()).hexdigest()=='0f842476bf0ffa84cb34db4b1244d9056dc53c20a2e28f4d1fab80324e72ab61'
assert hashlib.sha256((HERE/'revision/classify.cjs').read_bytes()).hexdigest()=='bbd216eb94780b4e8bb86c0bea6bfebf4eed1b475417d523a4e6cab78ac0f3fa'
assert hashlib.sha256((HERE/'classify.cjs').read_bytes()).hexdigest()=='ca3d4849303aa1bba915b58bac7b53a53eae56fac8d660f6ba7d772bb581b1fa'
def ideas(s):
 m,z,t,trend,ix,f,l=store[s];b=s.startswith('BTC')
 rows=[];indices=[]
 for k in np.flatnonzero(np.r_[True,ix[1:]!=ix[:-1]]):
  i=ix[k];j=i-1;a=m[j];bar=m['time'][i]
  if bar-m['time'][i-13]!=780:continue
  q=m[i-13:i-1];_,r,vol,bias,slope=z[i]
  rows.append([b,a['open'],a['high'],a['low'],a['close'],m[j-1]['close'],f[j],l[j],f[j-1],vol,r,bias,slope,max(q['high']),min(q['low']),t['bid'][k],t['ask'][k],int(t['time_msc'][k]-bar*1000)])
  indices.append(k)
 classified=json.loads(subprocess.check_output(['node',str(HERE/'classify.cjs')],input=json.dumps(rows,allow_nan=False).encode()))
 assert len(classified)==len(indices)
 for k,(side,reason) in zip(indices,classified):
  if side:yield (int(t[k]['time_msc']),s,'pullback' if b else 'rejection',k,side),['pass','invalid','drift','cost','room'][reason]
