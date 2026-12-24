from report import *
import generate as g
root=r
import datetime as dt
data=[]
for tag in sys.argv[1:]:
 for s in symbols:
  with np.load(g.D/f'{s}-{tag}.npz') as z:
   t=z['bars']['time'];start=int(z['start']);e=int(z['end'])
   ts=t[(t>=start)&(t<e)]
   big=[(int(x),int(y)) for x,y in zip(ts,ts[1:]) if y-x>7200]
   def utc(x):return dt.datetime.fromtimestamp(x,dt.timezone.utc).isoformat()
   print(tag,s,len(ts),utc(ts[0]),utc(ts[-1]),[(utc(x),utc(y)) for x,y in big][:6])
   data.append([tag,s,len(ts),utc(ts[0]),utc(ts[-1]),len(big)])
p.root=root;p.output('coverage','tag symbol minutes first last breaksOver2h',data)

