from report import *
from decimal import Decimal, ROUND_HALF_UP
import generate as g
out=[]
for tag in sys.argv[1:]:
 s='BTCUSDm'
 with np.load(g.D/f'{s}-{tag}.npz') as z:
  m=z['bars'];atr=g.indicators(m,z['h'])[:,2];t=z['ticks'];t=t[t['time_msc'].searchsorted(int(z['start'])*1000):]
 ms=t['time_msc']
 for x in json.loads((r/f'{s}-{tag}.json').read_text()):
  k=ms.searchsorted(x['start']);d=x['side'];e=x['entry']
  assert t['ask' if d==1 else 'bid'][k]==e
  a=atr[m['time'].searchsorted(ms[k]//60000*60)]
  def replay(wide):
   target=1.2*a if wide else abs(x['tp']-e)
   stop=-max(15,1.5*a) if wide else -abs(x['sl']-e)
   for j in range(k+1,len(ms)):
    if ms[j]-ms[j-1]>60000:return None
    gain=d*(t['bid' if d==1 else 'ask'][j]-e)
    if gain<=stop or gain>=target or ms[j]-ms[k]>=300000:
     return int(Decimal(str(round(min(gain,target)-.1,6))).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    v=atr[m['time'].searchsorted(ms[j]//60000*60)]
    move=max(1.1,gain-v)
    if gain>=.8*v and move-stop>=.01 and gain-move>=.01:stop=move
  assert replay(False)==x['cents']
  out.append([tag,x['start'],a,t['ask'][k]-t['bid'][k],x['cents'],replay(True)])
 del t,ms
p.root=r;p.output('caps','window entryMs atr spread cappedCents uncappedCents',out)
print('n, capped targets, capped stops, median ATR, median spread',len(out),sum(i[2]>=100 for i in out),sum(i[2]*1.5>=80 for i in out),np.median([x[2] for x in out]),np.median([x[3] for x in out]))
ok=[i for i in out if i[5]!=None]
print('matched',len(ok),sum(i[4] for i in ok)/100,sum(i[5] for i in ok)/100)
