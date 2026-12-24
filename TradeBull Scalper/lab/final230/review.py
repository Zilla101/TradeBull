"""A negative screen only. A clean result never enables orders."""
from portfolio import *
import json
def read(name):
 with (root/(name+'.csv')).open() as f:return list(csv.DictReader(f))
def assess(scope):
 def metric(name):
  r,=[x for x in read(name) if x['version']=='230' and x['scope']==scope]
  return r
 reasons=[]
 for batch in ('','confirm_','all_'):
  r=metric(batch+'pooled')
  if float(r['net'])<=0:reasons.append((batch or 'first_').strip('_')+' sample did not make money')
  if float(r['exBest'])<=0:reasons.append((batch or 'first_').strip('_')+' sample failed without best day')
 if float(metric('all_resampling')['lower'])<=0:reasons.append('day resampling includes losses')
 for lag in ('250','1000'):
  sample=[r for r in read('latency') if r['symbol']==scope and r['delayMs']==lag]
  assert len({r['tag'] for r in sample})==len(sample)==8
  if sum(float(r['net']) for r in sample)<=0:reasons.append('loss at '+lag+' ms')
  if sum(int(r['unresolved']) for r in sample):reasons.append('unresolved outcomes at '+lag+' ms')
 return dict(scope=scope,decision='HOLD' if reasons else 'NEEDS NEW VALIDATION',reasons=reasons)
def check():
 data=read('trades')
 for batch,months in [('',{1,3,4,6,8}),('confirm_',{2,5,7}),('all_',set(range(1,9)))]:
  for row in read(batch+'pooled'):
   x=[r for r in data if r['window'].startswith('public') and int(r['window'][-2:]) in months and r['version']==row['version'] and row['scope'] in ('pair',r['symbol'])]
   net=peak=dd=wins=0
   for r in sorted(x,key=lambda r:(int(r['exitMs']),int(r['entryMs']),r['symbol'])):
    c=round(float(r['USD'])*100);net+=c;peak=max(peak,net);dd=max(dd,peak-net);wins+=c>0
   assert (len(x),wins,net/100,dd/100)==(int(row['trades']),int(row['wins']),float(row['net']),float(row['closedDD']))
 print('45 ledger comparisons passed')
if __name__=='__main__':
 check()
 a=[assess(s) for s in ('BTCUSDm','XAUUSDm')]
 print(a)
 (root/'review.json').write_text(json.dumps(a,indent=2))

