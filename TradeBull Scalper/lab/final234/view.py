from report import *
out=r.parent.parent/'outputs'
out.mkdir(exist_ok=True)
name=sys.argv[1]
trades=[]
for tag in sys.argv[2:]:
 for sym in symbols:
  with np.load(r.parent/'hold230'/f'{sym}-{tag}.npz') as pack:m=pack['bars']
  for x in json.loads((r/f'{sym}-{tag}.json').read_text()):
   i=m['time'].searchsorted(x['start']//60000*60)
   assert i>=21 and m['time'][i-21]==x['start']//60000*60-1260
   x['bars']=[[float(b[k]) for k in ('open','high','low','close')] for b in m[i-21:i]]
   trades.append(x)
trades.sort(key=lambda x:x['start'])
assert trades
if (r/(name+'_ledger.csv')).exists():
 rows=list(csv.DictReader(open(r/(name+'_ledger.csv'))))
 assert sorted((int(x['entryMs']),x['symbol'],int(x['cents'])) for x in rows if x['version']=='234')==sorted((x['start'],x['symbol'],x['cents']) for x in trades)
html=(r/'view.html').read_text(encoding='utf-8-sig').replace('DATAHERE',json.dumps(trades,separators=(',',':'))).replace('SAMPLEHERE',name.upper())
(out/('TradeBull-2.34-'+('replay' if name=='holdout' else name)+'.html')).write_text(html,encoding='utf8')
print(name,len(trades))
