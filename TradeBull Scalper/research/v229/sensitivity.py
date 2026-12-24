"""Offline approximation, using the v2.27 first-signal approximation.
No access to MT5. No position stacking."""
from replay import *
import heapq, collections
def signals(s,pulls,quick):
 b=s.startswith('BTC')
 m,z,t,trend,ix,f,l=store[s];c=m['close']
 d=np.diff(c,prepend=c[0]);g=ema(np.maximum(d,0),7,1/7);loss=ema(np.maximum(-d,0),7,1/7)
 ms=t['time_msc'];bid=t['bid'];ask=t['ask'];assert np.all(np.diff(ms)>=0)
 idx=m['time'].searchsorted(ms//60000*60)
 assert (m['time'][idx]==ms//60000*60).all()
 point=.01 if b else .001
 for i in range(ix[0],ix[-1]+1):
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
HERE=Path(__file__).resolve().parent
D=HERE.parent/'hold229'
assert hashlib.sha256((HERE/'original/TradeBullScalper.mq5').read_bytes()).hexdigest()=='2af654d3ba8125254392491034bee83faf8941775ef628e72fe47bb96d0ad364'
start=int(dt.datetime(2026,11,9,tzinfo=dt.timezone.utc).timestamp())
def model(bars,path):
 # Sensitivity only. Two invented intraminute paths, one quote per second.
 a=np.empty(len(bars)*60,dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])
 a['time_msc']=np.repeat(bars['time']*1000,60)+np.tile(np.arange(60)*1000,len(bars))
 px=np.column_stack([bars[k] for k in (['open','high','low','close'] if path=='HL' else ['open','low','high','close'])])
 a['bid']=np.concatenate([np.interp(np.arange(60),[0,20,40,59],r) for r in px])
 a['ask']=a['bid']+np.repeat(bars['spread']*.001,60)
 return a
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
def outcome(event,mode="standard"):
 now,s,kind,k,side=event
 m,z,t,trend,ix,f,l=store[s];b=s[0]=='B'
 ms,bid,ask=t['time_msc'],t['bid'],t['ask'];vol=z[ix[k],2]
 entry=ask[k] if side>0 else bid[k]
 sl=entry-side*min(80 if b else 6,max(15 if b else 1.5,vol*1.5))
 if mode=="tight":sl=entry-side*min(abs(entry-sl),vol)
 tp=entry+side*min(120 if b else 9,max(20 if b else 2,vol*2))
 point=.01 if b else .001;unit=.01 if b else 1
 spread=ask[k]-bid[k];mfe=0;mae=-spread;why='end';n=k;price=entry
 for n in range(k+1,len(t)):
  if ms[n]-ms[n-1]>60000:why='gap';break
  price=bid[n] if side>0 else ask[n]
  if side*(price-sl)<=0:why='SL'
  elif side*(price-tp)>=0:price=tp;why='TP'
  elif ms[n]-now>=900000:why='timeout'
  gain=side*(price-entry);mfe=max(mfe,gain);mae=min(mae,gain)
  if why!='end':break
  atr=z[ix[n],2]
  if mode!="fixed" and gain>=(1.2 if mode=="later" else .8)*atr:
   new=entry+side*max(110*point,gain-atr)
   if side*(new-sl)>=point and side*(price-new)>=point:sl=new
 return int(ms[n]),round(float(side*(price-entry)*unit),6),why,round(mfe*unit,5),round(mae*unit,5),round(spread*unit,5)
def simulate(candidates,cost):
 pending=[];last={};used={};day=-1;rows=[];blocks=collections.Counter()
 for (now,s,kind,k,side),(end,net,why,mfe,mae,spread) in sorted(candidates):
  if day!=now//86400000:day=now//86400000;streak=0;locked=False
  while pending and pending[0][0]<=now:
   stamp,p=heapq.heappop(pending)
   if stamp//86400000==day:
    streak=streak+1 if p<0 else (0 if p>0 else streak)
    locked|=streak>=3
  if locked:blocks['risk']+=1;continue
  if now<last.get(s,0) or kind=='cross' and used.get(s)==now//60000-1:blocks['busy']+=1;continue
  if why in ('end','gap'):
   blocks['missing']+=1;last[s]=now+900000;continue
  if kind=='early':used[s]=now//60000
  fee=(.001 if s[0]=='B' else .01) if cost=='budget' else float(cost)
  net=round(net-fee,2);last[s]=end;heapq.heappush(pending,(end,net))
  rows.append((end,now,s,side,kind,why,net,mfe,mae,spread))
 return sorted(rows),blocks
def stats(rows):
 p=np.array([x[6] for x in rows]);eq=np.r_[0,p.cumsum()]
 return [len(p),int(sum(p>0)),round(float(p.sum()),2),round(float(p.mean()),4) if len(p) else '',round(float(max(np.maximum.accumulate(eq)-eq)),2)]
store={};cache={}
for s in ('BTCUSDm','XAUUSDm'):
 m=np.load(D/(s+'M1.npy'));h=np.load(D/(s+'M15.npy'))
 z=indicators(m,h);f=ema(m['close'],9);l=ema(m['close'],21)
 for i in (len(m)//2,len(m)-5000,len(m)-30):
  assert np.allclose(indicators(m[:i],h[h['time']<m['time'][i]])[500:],z[500:i])
 cache[s]=m,z,f-l,f,l
def epoch(day):return int(dt.datetime.fromisoformat('2026-'+day+'+00:00').timestamp())
ranges=[('oct','10-17T00:00','10-19T00:00'),('dec','12-07T00:00','12-11T00:00'),('pre','12-22T00:00','12-22T07:00'),('mid','12-22T09:10','12-22T19:30'),('new','12-23T10:40','12-23T11:45'),('sep','09-21T00:00','10-19T00:00')]
pools=collections.defaultdict(lambda:collections.defaultdict(list));shadow=[];coverage=[]
for tag,first,last in ranges:
 if tag=='sep':continue
 for path in ['real']:
  store.clear();begin=epoch(first);end=epoch(last)
  for s,(m,z,trend,f,l) in cache.items():
   ref=m[(m['time']>=begin)&(m['time']<end)]
   if path=='real':
    file=D/f'{s}-{tag}.npy'
    if not file.exists():
     assert tag in ('oct','dec','new') and s=='XAUUSDm';continue
    t=np.load(file,mmap_mode='r')
   else:
    if s=='BTCUSDm':continue
    t=model(ref,path)
   ix=m['time'].searchsorted(t['time_msc']//60000*60)
   assert np.array_equal(m['time'][np.unique(ix)],ref['time'])
   assert np.all(np.diff(t['time_msc'])>=0) and np.all(t['ask']>=t['bid'])
   coverage.append([tag,path,s,first,last,len(t),len(ref)])
   assert np.array_equal(np.unique(ix,return_counts=True)[1],ref['tick_volume'])
   store[s]=m,z,t,trend,ix,f,l
  label=('paired' if tag in ('pre','mid') else 'BTC' if path=='real' else path)
  for s in store:
   for event,reason in ideas(s):
    if event[0]>=end*1000-900000:continue
    now,_,kind,k,side=event;m,z,t,trend,ix,f,l=store[s];i=ix[k]
    a=z[i,2];cl=m['close'][i-1];r=m[i-13:i-1];p=t[k]['bid'];spread=t[k]['ask']-p
    room=max(r['high'])-p if side>0 else p-min(r['low'])
    extra=.1 if s[0]=='B' else .01
    fresh=now-m['time'][i]*1000<10000 and abs(p-cl)<=.2*a
    cost=spread+extra<=.18*a and spread<=(30 if s[0]=='B' else .35)+1e-9
    space=room>=max(.55*a,3*(spread+extra))
    assert (reason=='pass')==(fresh and cost and space)
    for mode in ['standard','fixed','later','tight','noCostRatio','noRoom','noNewGates']:
     if mode=='noCostRatio':passed=fresh and space and spread<=(30 if s[0]=='B' else .35)+1e-9
     elif mode=='noRoom':passed=fresh and cost
     elif mode=='noNewGates':passed=True
     else:passed=reason=='pass'
     if not passed:continue
     result=outcome(event,mode)
     for group in [label]+([s+'-alone'] if label=='paired' else []):
      pools[group][mode].append((event,result))
with (HERE/'sensitivity.csv').open('w',newline='') as f:
 wr=csv.writer(f);wr.writerow('group mode n wins net mean drawdown matchedN matchedNet'.split())
 for group,modes in pools.items():
  base,_=simulate(modes['standard'],'0')
  chosen={r[1:3] for r in base}
  for mode,events in modes.items():
   trades,_=simulate(events,'0')
   # Fixed set of original entries to isolate exits. This can include overlaps.
   same=[round(net,2) for (ms,s,*_),(end,net,why,*_) in events if (ms,s) in chosen and why not in ('end','gap')]
   row=[group,mode,*stats(trades),len(same),round(sum(same),2)]
   wr.writerow(row);print(*row)
