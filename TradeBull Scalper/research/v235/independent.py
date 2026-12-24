from model import *
# Recalculate features from completed minutes only, independent of the vectorized index logic.
models=json.loads((r/'models.json').read_text())
for s in symbols:
 model=models[s];n=0
 for tag in blind:
  with np.load(g.D/f'{s}-{tag}.npz') as z:
   m=z['bars'];t=z['ticks'];t=t[t['time_msc'].searchsorted(int(z['start'])*1000):]
  for q in read(tag,s):
   tick=q['tick'];stamp=q['start'];bar=stamp//60000*60
   assert 5000<=stamp%60000<10000 and t['time_msc'][tick-1]<bar*1000+5000<=t['time_msc'][tick]
   i=m['time'].searchsorted(bar);b=m[i-60:i];assert np.array_equal(b['time'],np.arange(bar-3600,bar,60))
   c=b[-1];cl=c['close'];d=q['side']
   atr=sum(max(b[j]['high'],b[j-1]['close'])-min(b[j]['low'],b[j-1]['close']) for j in range(46,60))/14
   assert abs(atr-q['atr'])<1e-7
   def move(period):
    u=60-(bar//60)%period
    return d*(b[u-1]['close']-b[u-3*period-1]['close'])/atr
   f,h=move(5),move(15);assert f>0 and h>0
   prev=b[39:59];top=max(prev['high']);bottom=min(prev['low'])
   near,far=(bottom,top) if d>0 else (top,bottom)
   wick=c['low'] if d>0 else c['high']
   sweep=d*(near-wick)>0 and d*(cl-near)>0;bo=d*(cl-far)>0
   bid=t[tick]['bid'];ask=t[tick]['ask']
   step=d*(bid-t['bid'][t['time_msc'].searchsorted(bar*1000)])/atr
   costs=(ask-bid+(.10 if s[0]=='B' else .01))/atr
   assert step>=0 and step<=.35 and costs<=.22
   actual=[int(sweep),int(bo),min(f,5),min(h,8),abs(cl-c['open'])/atr,d*(c['open']-wick)/atr,d*(cl-far)/atr,min(3,20*c['tick_volume']/sum(prev['tick_volume'])),step,costs,(c['high']-c['low'])/atr]
   assert np.allclose(actual,q['x'],atol=1e-7,rtol=0)
   assert (np.dot(actual,model['weights'])+model['bias']>=model['threshold'])==(score(q,model)>=model['threshold'])
   n+=1
  del t
 print(s,n,'candidates verified')

