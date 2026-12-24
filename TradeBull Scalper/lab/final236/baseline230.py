"""v2.36 reproduction of frozen v2.30 on new tags. Writes under final236 only."""
from pathlib import Path
import sys,hashlib
r=Path(__file__).resolve().parent; lab=r.parent
sys.path.insert(0,str(lab/'final230'))
import generate as g, portfolio as p
symbols=['BTCUSDm','XAUUSDm']
def generate(s,tag):
 arr,a,e,_=g.prepare(g.D/f'{s}-{tag}.npz')
 rows=[]
 for event,decision,target in g.proposals(s,arr):
  now,_,name,k,side=event
  if now>=(e-900)*1000:continue
  result=g.exitpath(s,arr,k,side,target,.8 if s[0]=='B' else 1.2)
  rows.append(['230',now,s,name,k,side,decision,'normal',*result])
 p.root=r/'base230';p.root.mkdir(exist_ok=True)
 p.output(s+'-'+tag,'version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail',rows)
 print(tag,s,len(arr[2]),'ticks',len(rows),'rows',flush=True)
if __name__=='__main__':
 for tag in sys.argv[1:]:
  for s in symbols:generate(s,tag)
