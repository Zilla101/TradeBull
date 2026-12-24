"""Offline approximation, using the same first-signal generator as compare226.
No access to MT5. Stress modes bypass proof only inside this simulation."""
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
D=HERE.parent/'hold228'
assert hashlib.sha256((HERE/'TradeBullScalper.mq5').read_bytes()).hexdigest()=='3dcd95bc3cf028c3070dbded53fae8f9828aa8238c750dff53f54d3ca5aab6f9'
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
  if bar-m['time'][i-22]!=1320:continue
  _,rsi,atr,bias,slope=z[i]
  if not ((8<=atr<=150) if b else (.8<=atr<=8)) or ask[k]-bid[k]>(30 if b else .35)+1e-9:continue
  p=m[j];prev=m[i-22:i-2]
  fields.append([p['open'],p['high'],p['low'],p['close'],m[j-1]['close'],max(prev['high']),min(prev['low']),f[j],l[j],f[j-1],l[j-1],atr,rsi,bid[k],ask[k],int(ms[k]-bar*1000),max(m['high'][i-11:j]),min(m['low'][i-11:j])])
  keys.append(k)
 results=json.loads(subprocess.check_output(['node',str(HERE/'classify.cjs')],input=json.dumps(fields,allow_nan=False).encode()))
 assert len(results)==len(keys)
 for k,code in zip(keys,results):
  if not code:continue
  side=1 if code>0 else -1
  _,rsi,atr,bias,slope=z[ix[k]]
  if side*bias<=0 or side*slope<atr*(.05 if b else .03):continue
  yield int(ms[k]),s,['','breakout','sweep','continuation'][abs(code)],k,side
def outcome(event):
 now,s,kind,k,side=event
 m,z,t,trend,ix,f,l=store[s];b=s[0]=='B'
 ms,bid,ask=t['time_msc'],t['bid'],t['ask'];vol=z[ix[k],2]
 entry=ask[k] if side>0 else bid[k]
 sl=entry-side*min(80 if b else 6,max(15 if b else 1.5,vol*1.5))
 tp=entry+side*min(120 if b else 9,max(20 if b else 2,vol*2))
 why='end'
 for n in range(k+1,len(t)):
  price=bid[n] if side>0 else ask[n]
  if side*(price-sl)<=0:why='SL';break
  if side*(price-tp)>=0:price=tp;why='TP';break
  if ms[n]-now>=900000:why='time';break
  gain=side*(price-entry);atr=z[ix[n],2]
  if gain>=.8*atr:
   point=.01 if b else .001
   new=entry+side*max(110*point,gain-atr)
   if side*(new-sl)>=point and side*(price-new)>=point:sl=new
 return int(ms[n]),float(np.round(side*(price-entry)*(.01 if b else 1),2)),why
def test(events,fee,cut):
 rows=[];pending=[];last={};used={};day=-1
 for (now,s,kind,k,side),(end,net,why) in events:
  if now>=cut-900000:continue
  if day!=now//86400000:day=now//86400000;streak=0;locked=False
  while pending and pending[0][0]<=now:
   stamp,p=heapq.heappop(pending)
   if stamp//86400000==day:
    streak=streak+1 if p<0 else (0 if p>0 else streak)
    locked|=streak>=3
  if locked or now<last.get(s,0) or kind=='cross' and used.get(s)==now//60000-1:continue
  if kind=='early':used[s]=now//60000
  net=round(net-fee,2);last[s]=end;heapq.heappush(pending,(end,net))
  rows.append((end,now,s,side,kind,why,net))
 return sorted(rows)
def stats(rows):
 p=np.array([x[-1] for x in rows]);eq=np.r_[0,p.cumsum()]
 return [len(p),int(sum(p>0)),round(float(p.sum()),2),round(float(max(np.maximum.accumulate(eq)-eq)),2)]
store={};cache={}
for s in ('BTCUSDm','XAUUSDm'):
 m=np.load(data/(s+'M1.npy'));h=np.load(data/(s+'M15.npy'))
 z=indicators(m,h);f=ema(m['close'],9);l=ema(m['close'],21)
 for i in (len(m)//2,len(m)-5000):
  assert np.allclose(indicators(m[:i],h[h['time']<m['time'][i]])[500:],z[500:i])
 cache[s]=m,z,f-l,f,l
def examine(ev,version,window,path):
 for now,s,kind,k,side in ev:
  t=store[s][2];ms=t['time_msc'];b=s[0]=='B'
  entry=t['ask'][k] if side>0 else t['bid'][k]
  ref=(t['ask'][k]+t['bid'][k])/2
  for span in (1,3,5):
   target=now+span*60000
   j=ms.searchsorted(target)
   if j>=len(ms) or ms[j]-target>5000:continue
   exit=t['bid'][j] if side>0 else t['ask'][j]
   mid=(t['ask'][j]+t['bid'][j])/2
   for group in ('all',kind):
    key=('paired' if window>=32 else 'weekly',s,version,group,span)
    bucket[key].append((side*(mid-ref)*(.01 if b else 1),side*(exit-entry)*(.01 if b else 1)))
bucket=collections.defaultdict(list)

ledgers=[];summary=[]
for window in [-3,-2,-1]:
 for path in ['real']:
  begin=start+(7*window if window<4 else window)*86400
  end=begin+(604800 if window<4 else 86400)
  if window==42:end=min(end,min(v[0]['time'][-1]+60 for v in cache.values()))
  store.clear()
  for s,(m,z,trend,f,l) in cache.items():
   ref=m[(m['time']>=begin)&(m['time']<end)]
   if path=='real':
    file=D/f'{s}-{window}.npy'
    if not file.exists():
     assert window<4 and s=='XAUUSDm';continue
    t=np.load(file,mmap_mode='r')
   else:
    if s=='BTCUSDm':continue
    t=model(ref,path)
   ix=m['time'].searchsorted(t['time_msc']//60000*60)
   assert np.array_equal(m['time'][np.unique(ix)],ref['time'])
   assert np.all(np.diff(t['time_msc'])>=0) and np.all(t['ask']>=t['bid'])
   store[s]=m,z,t,trend,ix,f,l
  for v in ('227','228'):
   ev=sorted(e for s in store for e in (signals(s,s[0]=='B',False) if v=='227' else quality(s)))
   examine(ev,v,window,path)
with (HERE/'markout.csv').open('w',newline='') as fp:
 wr=csv.writer(fp);wr.writerow('sample symbol version setup minutes signals meanMidUSD meanAfterSpreadUSD'.split())
 for key,values in sorted(bucket.items()):
  row=[*key,len(values),*np.round(np.mean(values,axis=0),4)]
  wr.writerow(row)
  if key[0]=='weekly' and (key[3]=='all' or key[2]=='228' and key[4]==3):print(*row)
