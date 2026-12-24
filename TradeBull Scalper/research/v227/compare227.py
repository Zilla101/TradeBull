"""Offline approximation, using the same first-signal generator as compare226.
No access to MT5. Stress modes bypass proof only inside this simulation."""
from replay import *
import heapq, collections
def signals(s,pulls,quick):
 b=s.startswith('BTC')
 m=np.load(data/(s+'M1.npy'));h=np.load(data/(s+'M15.npy'));t=np.load(data/(s+'-exact.npy'))
 z=indicators(m,h);c=m['close'];f=ema(c,9);l=ema(c,21)
 d=np.diff(c,prepend=c[0]);g=ema(np.maximum(d,0),7,1/7);loss=ema(np.maximum(-d,0),7,1/7)
 ms=t['time_msc'];bid=t['bid'];ask=t['ask'];assert np.all(np.diff(ms)>=0)
 idx=m['time'].searchsorted(ms//60000*60)
 assert (m['time'][idx]==ms//60000*60).all()
 point=.01 if b else .001
 for i in range(2,len(m)):
  bar=int(m['time'][i]);start=bar*1000
  if start<ms[0] or start+60000>ms[-1]:continue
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
symbols=('BTCUSDm','XAUUSDm')
events=sorted(e for s in symbols for e in signals(s,s==symbols[0],False))
store={}
for s in symbols:
 m=np.load(data/(s+'M1.npy'));h=np.load(data/(s+'M15.npy'));t=np.load(data/(s+'-exact.npy'))
 z=indicators(m,h);trend=ema(m['close'],9)-ema(m['close'],21)
 ix=m['time'].searchsorted(t['time_msc']//60000*60)
 store[s]=m,z,t,trend,ix
def plan(s,k,side,scale,add,friction,threshold):
 m,z,t,trend,ix=store[s];b=s==symbols[0];pt=.01 if b else .001;unit=.01 if b else 1
 ms,bid,ask=t['time_msc'],t['bid'],t['ask']
 opened=[];closed=[];last=-1
 def enter(n,lots):
  nonlocal last
  i=ix[n];atr=z[i,2];last=i;entry=ask[n] if side>0 else bid[n]
  stop=entry-side*min(80 if b else 6,max(15 if b else 1.5,atr*1.5))
  tp=entry+side*min(120 if b else 9,max(20 if b else 2,atr*2))
  opened.append([n,entry,stop,tp,lots])
 def score(n):
  i=ix[n];_,rsi,atr,bias,slope=z[i]
  if side*bias<=0 or side*slope<atr*(.05 if b else .03) or not ((8<=atr<=150) if b else (.8<=atr<=8)):return False
  if side*trend[i-1]<=0 or side*(rsi-50)<10 or ask[n]-bid[n]>(30 if b else .35)+1e-9:return False
  if m['time'][i]-m['time'][i-1]!=60:return False
  return bid[n]>=np.max(m['high'][i-20:i])+.1*atr if side>0 else bid[n]<=np.min(m['low'][i-20:i])-.1*atr
 enter(k,2 if scale and score(k) else 1)
 for n in range(k+1,len(ms)):
  price=bid[n] if side>0 else ask[n];i=ix[n];vol=z[i,2]
  def close(p,x,why):
   opened.remove(p)
   closed.append((int(ms[n]),int(ms[p[0]]),s,side,p[4]*.01,float(np.round(((x-p[1])*side*unit-friction)*p[4],2)),why,'first' if p[0]==k else 'add',p[1],x))
  for p in opened[:]:
   if side*(price-p[2])<=0:close(p,price,'SL')
   elif side*(price-p[3])>=0:close(p,p[3],'TP')
  if len(opened)>1 and sum(p[4]*side*(price-p[1]) for p in opened)>=.6*sum(p[4]*side*(p[3]-p[1]) for p in opened):
   for p in opened[:]:close(p,price,'basket')
  for p in opened[:]:
   if ms[n]-ms[p[0]]>=900000 or n==len(ms)-1:close(p,price,'time');continue
   gain=(price-p[1])*side
   if gain>=.8*vol:
    new=p[1]+side*max(110*pt,gain-vol)
    if (new-p[2])*side>=pt and (price-new)*side>=pt:p[2]=new
  if not opened:break
  if add and len(opened)<3 and i>last and all(side*(p[2]-p[1])>=0 and side*(price-p[1])>=.5*vol for p in opened) and score(n):
   enter(n,1)
 return closed
def proof(n,wins,net):
 if n<100 or not 0<=wins<=n or net<=0:return False
 p=wins/n;z=1.96
 return (p+z*z/(2*n)-z*math.sqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n)>=.75
# No independent observations were supplied. The development sample never validates itself.
evidence={}
def run(label,add=False,scale=False,friction=0,threshold=50):
 pending=[];used={};last={};day=-1;rows=[]
 for now,s,kind,k,side in events:
  if day!=now//86400000:day=now//86400000;streak=0;locked=False;realized=0
  while pending and pending[0][0]<=now:
   stamp,net=heapq.heappop(pending)
   if stamp//86400000==day:
    realized+=net
    streak=streak+1 if net<0 else (0 if net>0 else streak)
    locked|=streak>=3
  if locked or now<last.get(s,0) or (kind=='cross' and used.get(s)==now//60000-1):continue
  if kind=='early':used[s]=now//60000
  if label!='base226':
   add=label.startswith('stress') or proof(*evidence.get((s,side,'add'),(0,0,0)))
   scale=label.startswith('stress') or proof(*evidence.get((s,side,'larger'),(0,0,0)))
  deals=plan(s,k,side,scale and realized>=threshold,add,friction,threshold)
  for row in deals:
   last[s]=row[0];heapq.heappush(pending,(row[0],row[5]));rows.append(row+(kind,))
 rows.sort()
 with (out/(label+'.csv')).open('w',newline='') as fp:
  writer=csv.writer(fp);writer.writerow('exitMS entryMS symbol direction lots USD reason ticket entry exit signal'.split());writer.writerows(rows)
 net=np.array([r[5] for r in rows]);cum=np.r_[0,net.cumsum()]
 print(label,len(rows),sum(net>0),round(float(net.sum()),2),'closedDD',round(float(max(np.maximum.accumulate(cum)-cum)),2),collections.Counter(r[6] for r in rows),'doubled',sum(r[4]>.01 for r in rows))
 for s in symbols:
  a=[r for r in rows if r[2]==s];e=[r for r in a if r[7]=='add']
  print(s,len(a),sum(r[5]>0 for r in a),round(sum(r[5] for r in a),2),'adds',len(e),sum(r[5]>0 for r in e),round(sum(r[5] for r in e),2))
 return rows
base=run('base226')
with (root/'compare226-4.csv' if (root/'compare226-4.csv').exists() else out/'compare226-4.csv').open() as fp:
 old=sorted((r['symbol'],r['entryUTC'],float(r['USD'])) for r in csv.DictReader(fp))
assert old==sorted((r[2],utc(r[1]/1000),r[5]) for r in base)
assert base==run('guarded227',False,False)
run('stress227',True,True)
run('cost227',False,False,.05)
run('stressLowThreshold227',True,True,0,1)

