"""Carry indicator history across monthly files within each complete stretch.
Keep a 15-minute entry cutoff at month boundaries. Compare identical dates first."""
import generate as g,portfolio as p,numpy as np,csv
from pathlib import Path
import tempfile
def run():
 cutoff=1774828800
 report=[]
 with tempfile.TemporaryDirectory(dir=g.D) as temp:
  original=p.root;p.root=Path(temp)
  for s in ('BTCUSDm','XAUUSDm'):
   for month in range(1,9):
    print(s,month,flush=True)
    tag=f'public{month:02d}';dest=p.root/f'{s}-{tag}.csv'
    with np.load(g.D/f'{s}-{tag}.npz') as z:
     m,h,t,a,e=z['bars'],z['h'],z['ticks'],int(z['start']),int(z['end'])
    if month in (1,4):
     hist=m;hh=h
     if month==4:
      dest.write_bytes((original/dest.name).read_bytes());continue
    else:
     hist=np.concatenate([hist,m]);hh=np.concatenate([hh,h])
     a-=7*86400
    if month==3:e=cutoff
    path=p.root/'tmp.npz'
    np.savez(path,ticks=t,bars=hist,h=hh,start=a,end=e,gran=60)
    del t
    g.generate(tag,s,path,dest)
  for same in (True,False):
   buckets={v:[] for v in p.VERSIONS}
   for month in range(1,9):
    tag=f'public{month:02d}'
    pool=p.candidates(tag)
    with np.load(g.D/f'BTCUSDm-{tag}.npz') as z:start=int(z['start'])*1000
    for v in p.VERSIONS:
     buckets[v].extend(r for r in pool[v] if not same or r['start']>=start)
   for v in p.VERSIONS:
    trades,skips=p.policy(buckets[v],v=='230')
    for scope in ('pair','BTCUSDm','XAUUSDm'):
     values=p.stats([x for x in trades if scope in ('pair',x[2])])
     report.append(['sameDates' if same else 'extended',v,scope,*values,skips['gap']])
     if scope=='pair':print(report[-1],flush=True)
  p.root=original
  p.output('continuous','case version scope trades wins winPct net mean closedDD PF activeDays positiveDays exBest pairUnresolved',report)
if __name__=='__main__':run()
