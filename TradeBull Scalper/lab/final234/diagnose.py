from report import *
for dataset in sys.argv[1:]:
 def read(n):return list(csv.DictReader(open(r/(dataset+n+'.csv'))))
 ledger=read('_ledger')
 for s in symbols:
  sub=[x for x in ledger if x['version']=='234' and x['symbol']==s]
  tags=set(x['window'] for x in read(''))
  print(dataset,s,len(sub))
  for reason in ('TP','SL','time'):
   v=[int(x['cents']) for x in sub if x['reason']==reason]
   print(reason,len(v),sum(v)/100,sum(i>0 for i in v))
  rows=[x for x in read('_checks') if x['version']=='234' and x['symbol']==s]
  print({k:sum(int(x[k]) for x in rows) for k in list(rows[0])[3:]})
  hz=[x for t in tags-{'all'} for x in csv.DictReader(open(r/f'returns-{t}-{s}.csv'))]
  assert len(hz)==len(sub)
  for h in ('s15','s30','s60','s120'):
   v=[float(x[h]) for x in hz if x[h]]
   print(h,len(v),round(np.mean(v),5) if v else '-')
