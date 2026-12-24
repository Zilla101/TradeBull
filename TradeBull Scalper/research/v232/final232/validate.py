from replay232 import *
from collections import Counter
def run(name):
 def read(post):
  with (root/(name+post+'.csv')).open() as f:return list(csv.DictReader(f))
 ledger=read('_ledger');results=read('')
 for r in results:
  if r['allowance']!='budget':continue
  a=[x for x in ledger if r['version']==x['version'] and r['scope'] in (x['symbol'],'pair') and r['window'] in ('all',x['window'])]
  assert len(a)==int(r['trades'])
  assert sum(int(x['cents']) for x in a)==round(100*float(r['net']))
  assert sum(int(x['cents'])>0 for x in a)==int(r['wins'])
  assert all(0<=int(x['exitMs'])-int(x['startMs'])<960001 for x in a)
 print(name,'reconciled',len(results)//3,'rows')
 for s in symbols:
  subset=[r for r in ledger if r['symbol']==s and r['version']=='232']
  print(s,Counter(r['reason'] for r in subset),Counter(r['setup'] for r in subset))
if __name__=='__main__':
 for name in sys.argv[1:]:run(name)

