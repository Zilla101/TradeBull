from report import *
from decimal import Decimal,ROUND_HALF_UP
dataset=sys.argv[1]
ledger=list(csv.DictReader(open(r/(dataset+'_ledger.csv'))))
paired=[]
for tag in sys.argv[2:]:
 s='XAUUSDm'
 with np.load(r.parent/'hold230'/f'{s}-{tag}.npz') as pack:
  t=pack['ticks']
  ms=t['time_msc']
 for x in json.loads((r/f'{s}-{tag}.json').read_text()):
  old=x['cents'];reason=x['exit']
  if x['path'][-1][0]>=180000:
   j=ms.searchsorted(x['start']+180000)
   if ms[j]<x['start']+x['path'][-1][0]:
    px=t['bid' if x['side']==1 else 'ask'][j]
    old=int(Decimal(str(round((px-x['entry'])*x['side']-.01,8)*100)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    reason='time'
  paired.append([tag,x['start'],old,x['cents'],reason,x['exit']])
 del t,ms
assert len(paired)==sum(x['symbol']==s and x['version']=='234' for x in ledger)
p.root=r;p.output(dataset+'_paired','tag start cents3m cents7m reason3m reason7m',paired)
for i in [2,3]:
 a=[x[i] for x in paired if x[i+2]=='time']
 print(dataset,i,len(paired),sum(x[i] for x in paired)/100,len(a),sum(a)/100)

