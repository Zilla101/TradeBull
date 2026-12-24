"""Offline opportunity and paired trade approximation. No MT5 or order access."""
from replay import *
import heapq
def signals(s,pulls,quick):
 b=s.startswith('BTC')
 m=np.load(data/(s+'M1.npy'));h=np.load(data/(s+'M15.npy'));t=np.load(data/(s+'-exact.npy'))
 z=indicators(m,h);c=m['close'];f=ema(c,9);l=ema(c,21)
 d=np.diff(c,prepend=c[0]);g=ema(np.maximum(d,0),7,1/7);loss=ema(np.maximum(-d,0),7,1/7)
 ms=t['time_msc'];bid=t['bid'];ask=t['ask'];assert np.all(np.diff(ms)>=0)
 idx=m['time'].searchsorted(ms//60000*60)
 assert (m['time'][idx]==ms//60000*60).all()
 point=.01 if b else .001
 def exitprice(k,side,atr):
  entry=ask[k] if side>0 else bid[k]
  sl=entry-side*min(80 if b else 6,max(15 if b else 1.5,atr*1.5))
  tp=entry+side*min(120 if b else 9,max(20 if b else 2,atr*(1.0 if quick else 2)))
  for n in range(k+1,len(ms)):
   price=bid[n] if side>0 else ask[n]
   if (price-sl)*side<=0:break
   if (price-tp)*side>=0:price=tp;break
   if ms[n]-ms[k]>=(180000 if quick else 900000):break
   gain=(price-entry)*side;vol=z[idx[n],2]
   if gain>=.8*vol:
    move=max(110*point,gain-vol)
    new=entry+side*move
    if (new-sl)*side>=point and (price-new)*side>=point:sl=new
  return int(ms[n]),round((price-entry)*side*(.01 if b else 1),2)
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
  end,pnl=exitprice(k,side,atr)
  yield int(ms[k]),s,kind,end,pnl
from functools import lru_cache
@lru_cache(None)
def get(s,pulls,quick):return list(signals(s,pulls,quick))
for level in range(6):
 events=sorted(get('BTCUSDm',level in (3,4),level==5)+get('XAUUSDm',level==3,level==5))
 pending=[];last={};used={};day=-1;rows=[];counts=[0,0]
 for now,s,kind,end,pnl in events:
  if level==0 and s=='XAUUSDm' and not 8<=now//3600000%24<21:continue
  if level<3 and kind=='pull':continue
  if day!=now//86400000:day=now//86400000;streak=0;locked=False
  while pending and pending[0][0]<=now:
   stamp,net=heapq.heappop(pending)
   if stamp//86400000==day:
    streak=streak+1 if net<0 else (0 if net>0 else streak)
    locked|=streak>=3
  if kind=='cross' and used.get(s)==now//60000-1:continue
  counts[int(s.startswith('X'))]+=1
  if locked or now<last.get(s,0)+(30000 if level<2 else 0):continue
  if kind=='early':used[s]=now//60000
  heapq.heappush(pending,(end,pnl));last[s]=end
  rows.append([utc(now/1000),s,kind,utc(end/1000),pnl])
 with (out/f'compare226-{level}.csv').open('w',newline='') as fp:
  writer=csv.writer(fp);writer.writerow(['entryUTC','symbol','signal','exitUTC','USD']);writer.writerows(rows)
 print(level,counts,[(s,len(a),round(sum(a),2)) for s in ('BTCUSDm','XAUUSDm') for a in [[r[-1] for r in rows if r[1]==s]]],round(sum(r[-1] for r in rows),2))
