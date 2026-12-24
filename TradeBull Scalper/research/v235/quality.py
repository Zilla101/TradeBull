from report import *
ledger=list(csv.DictReader(open(r/'holdout_ledger.csv')))
rows=[];coverage=[]
for tag in sys.argv[1:]:
 for s in symbols:
  with np.load(r.parent/'hold230'/f'{s}-{tag}.npz') as z:
   t=z['ticks'];t=t[t['time_msc'].searchsorted(int(z['start'])*1000):]
  ms=t['time_msc']
  coverage.append([tag,s,len(t),int(np.sum(t[1:]==t[:-1])),int(np.max(np.diff(ms)))])
  for x in ledger:
   if x['window']!=tag or x['symbol']!=s:continue
   d=int(x['side']);stamp=int(x['entryMs']);i=ms.searchsorted(stamp)
   assert ms[i]==stamp
   entry=t['ask' if d==1 else 'bid'][i]
   res=[]
   for sec in [15,30,60,120]:
    target=stamp+sec*1000;j=ms.searchsorted(target)
    if j>=len(t) or ms[j]-target>5000 or np.max(np.diff(ms[i:j+1]))>60000:res.append(None);continue
    ret=d*(t['bid' if d==1 else 'ask'][j]-entry)
    res.append(round(ret*.01-.001 if s[0]=='B' else ret-.01,5))
   rows.append([tag,s,x['version'],stamp,*res])
  del t,ms
assert len(rows)==len(ledger)
p.root=r;p.output('quality','tag symbol version entryMs r15 r30 r60 r120',rows)
p.output('source','tag symbol ticks adjacentRepeats maxGapMs',coverage)
print('total',sum(x[2] for x in coverage))
for s in symbols:
 for v in ['230','234','235']:
  vals=[x for x in rows if x[1:3]==[s,v]]
  print(s,v,len(vals),[round(float(np.mean(y)),4) if (y:=[x[k] for x in vals if x[k] is not None]) else None for k in range(4,8)])
