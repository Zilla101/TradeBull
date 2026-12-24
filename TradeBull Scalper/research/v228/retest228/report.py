from pathlib import Path
from itertools import groupby
import csv,collections
D=Path(__file__).parent
with (D/'ledger.csv').open() as f:rows=list(csv.DictReader(f))
def group(keys,subset):
 for key,items in groupby(sorted(subset,key=keys),keys):
  a=list(items);p=[float(r['USD']) for r in a];n=len(p)
  yield [*key,n,sum(x>0 for x in p),round(100*sum(x>0 for x in p)/n,2),round(sum(p),2),round(sum(p)/n,4),round(sum(max(0,x) for x in p)/(-sum(min(0,x) for x in p)),2) if min(p)<0 else '-']
def scope(r):return 'paired' if int(r['window'])>=32 else 'BTC4w' if r['path']=='real' else 'goldModel'+r['path']
with (D/'diagnostics.csv').open('w',newline='') as fp:
 wr=csv.writer(fp);wr.writerow('sample version symbol fee pattern count wins winPct USD perTrade profitFactor'.split())
 for a in group(lambda r:(scope(r),r['version'],r['symbol'],r['fee'],'all'),rows):
  wr.writerow(a)
  if a[3]=='0' or a[0]=='BTC4w':print(*a)
 for a in group(lambda r:(scope(r),r['version'],r['symbol'],r['fee'],r['pattern']),[r for r in rows if r['fee']=='0']):
  wr.writerow(a)
  if a[1]=='228':print(*a)
