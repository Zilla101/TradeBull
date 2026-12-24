from report import *
import generate as g
# Compare observed fills with midquote returns on the identical holding periods.
results=[]
ledger=list(csv.DictReader(open(r/'holdout_ledger.csv')))
for tag in sys.argv[1:]:
 for s in symbols:
  with np.load(g.D/f'{s}-{tag}.npz') as pack:t=pack['ticks'];t=t[t['time_msc'].searchsorted(int(pack['start'])*1000):]
  bytime={int(x['start']):x for x in csv.DictReader(open(r/f'{s}-{tag}.csv')) if x['gate']=='pass'}
  for x in ledger:
   if x['window']!=tag or x['symbol']!=s or x['version']!='235':continue
   q=bytime[int(x['entryMs'])];i=int(q['tick']);d=int(x['side']);scale=.01 if s[0]=='B' else 1.

   assert t[i]['time_msc']==int(x['entryMs'])
   assert t[i]['ask' if d==1 else 'bid']==float(q['entry'])
   a,b=t['time_msc'].searchsorted(int(x['exitMs'])),t['time_msc'].searchsorted(int(x['exitMs']),side='right')
   for j in range(max(i+1,a),b):
    px=t[j]['bid' if d==1 else 'ask']
    if x['reason']=='TP':
     if d*(px-float(q['tp']))<0:continue
     px=float(q['tp'])
    if abs((px-float(q['entry']))*scale*d-float(q['pnl']))<1e-7:break
   else:raise AssertionError(x)
   mid=lambda k:(t[k]['bid']+t[k]['ask'])/2
   gross=d*(mid(j)-mid(i))*scale
   results.append([tag,s,i,j,gross,gross-float(q['pnl']),int(x['cents'])/100])
assert len(results)==sum(x['version']=='235' for x in ledger)
p.root=r;p.output('attribution','tag symbol entryIndex exitIndex midpoint spreadAndTargetCap net',results)
for s in symbols:print(s,np.round(np.sum([x[4:] for x in results if x[1]==s],axis=0),3))

