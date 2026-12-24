"""Final pooled archive comparison. Exclude overlapping demo quotes."""
from portfolio import *
import diagnose as d
import json,hashlib
from generate import D
def run():
 ts=['prior10','prior11','prior12']+['public%02d'%i for i in range(1,9)]
 d.output=lambda name,*args:output('full_'+name,*args)
 d.summarize({t:candidates(t) for t in ts})
 def read(name):
  with (root/(name+'.csv')).open() as f:return list(csv.DictReader(f))
 records=read('trades')
 count=sum(int(x['ticks']) for file in ('coverage','confirm_coverage') for x in read(file))
 count+=sum(json.loads(x.read_text())['ticks'] for x in root.glob('*-prior*.json'))
 assert count==99510666
 for prefix in ('prior_','full_'):
  for row in read(prefix+'pooled'):
   x=[r for r in records if r['window'] in (ts if prefix=='full_' else ts[:3]) and r['version']==row['version'] and row['scope'] in ('pair',r['symbol'])]
   totals=stats(sorted((int(r['exitMs']),int(r['entryMs']),r['symbol'],round(float(r['USD'])*100)) for r in x))
   assert all(float(row[k])==v for k,v in zip(list(row)[2:],totals))
 print(count,'scored ticks and 30 ledger checks')
 files=sorted(D.glob('Exness_*.zip'))
 if files:output('archives','file bytes sha256',[[f.name,f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest()] for f in files])
if __name__=='__main__':run()
