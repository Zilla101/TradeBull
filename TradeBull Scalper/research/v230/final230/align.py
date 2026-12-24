"""Select longest common block of complete minutes, earliest on ties, before scoring."""
from pathlib import Path
import numpy as np,sys
D=Path(__file__).resolve().parent.parent/'hold230'
symbols=['BTCUSDm','XAUUSDm']
def intervals(mask):
 starts=np.flatnonzero(mask & ~np.r_[False,mask[:-1]])
 stops=np.flatnonzero(mask & ~np.r_[mask[1:],False])+1
 return sorted(zip(starts,stops),key=lambda x:x[0]-x[1])
def select(tag):
 packs={}
 for s in symbols:
  p=D/f'{s}-{tag}.npz'
  if not p.exists():p=p.with_suffix('.partial.npz')
  with np.load(p) as z:packs[s]=dict(z)
 a,e=map(int,(packs[s]['start'],packs[s]['end']))
 minutes=np.arange(a,e,60);ok=np.ones(len(minutes),bool)
 for s,z in packs.items():
  assert z['start']==a and z['end']==e and z['gran']==60
  m=z['bars'];t=z['ticks'];ms=t['time_msc']
  edges=ms.searchsorted(np.r_[minutes,e]*1000)
  for i,u in enumerate(minutes):
   b=m[m['time']==u];x=t['bid'][edges[i]:edges[i+1]]
   if len(b)!=1 or not len(x) or len(x)!=b['tick_volume'][0] or list((x[0],max(x),min(x),x[-1]))!=[b[k][0] for k in ('open','high','low','close')]:
    ok[i]=False
 print('excluded minute indices',np.flatnonzero(~ok).tolist())
 lo,hi=intervals(ok)[0]
 print('longest matched UTC minutes from 13:00',lo,hi,'length',hi-lo)
 assert hi-lo>15
 name=f'matched{lo}to{hi}'
 for s,z in packs.items():
  z['start']=a+60*lo;z['end']=a+60*hi
  for k in ('bars','h'):z[k]=z[k][z[k]['time']<z['end']]
  ms=z['ticks']['time_msc']
  z['ticks']=z['ticks'][(ms>=z['start']*1000)&(ms<z['end']*1000)]
  np.savez(D/f'{s}-{name}.npz',**z)
 return name
if __name__=='__main__':
 assert intervals(np.array([True,True,False,True,True,False,True]))==[(0,2),(3,5),(6,7)]
 print(select(sys.argv[1]))
