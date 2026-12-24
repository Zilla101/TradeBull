from sim import *
def check(tag):
 with np.load(g.D/f'BTCUSDm-{tag}.npz') as pack:
  m=pack['bars'];a=int(pack['start']);e=int(pack['end'])
  # Get first quote without altering the trading model.
  t=pack['ticks'];k=np.flatnonzero(np.r_[True,np.diff(t['time_msc']//60000)!=0])
  first=t[k];del t
  h=pack['h']
 z=g.indicators(m,h);f=g.ema(m['close'],9);l=g.ema(m['close'],21)
 inputs=[]
 for i in np.flatnonzero((m['time']>=a)&(m['time']<e-900)):
  bar=m[i]['time'];j=i-1;c=m[j];q=m[i-21:j]
  if bar-q[0]['time']!=1260:continue
  activity=20.*c['tick_volume']/sum(q['tick_volume'])
  inputs.append([1,c['open'],c['high'],c['low'],c['close'],m[j-1]['close'],f[j],l[j],l[j-1],z[i,2],z[i,1],max(q['high']),min(q['low']),activity,first[i]['bid'],first[i]['ask'],int(first[i]['time_msc']-bar*1000)])
 counts=sum(x[13]>=1.5 for x in inputs)
 matches=node('logic.cjs',[x[:13]+[1.5]+x[14:] for x in inputs])
 return [tag,len(inputs),counts,sum(bool(x) for x in matches),sum(bool(x) and x[1]==0 for x in matches)]
p.root=r;p.output('activity','tag minutes active setupsWithoutActivity passedWithoutActivity',[check(t) for t in sys.argv[1:]])

