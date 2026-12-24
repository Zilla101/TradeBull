"""Chronological virtual ticket ledger; no calls to any terminal."""
import csv,heapq,collections,sys,math
from pathlib import Path
import datetime as dt
root=Path(__file__).resolve().parent
VERSIONS=['227','228','228R','229','230']
def candidates(tag):
 result=collections.defaultdict(list)
 for f in sorted(root.glob('*USDm-'+tag+'.csv')):
  with f.open() as fp:
   for r in csv.DictReader(fp):
    for k in ['start','exit','tick','side']:r[k]=int(r[k])
    if tag=='public03' and r['start']>=1774828800000-900000:continue  # March BTC archive ends March 30 at 00:00 UTC
    result[r['version']].append(r)
 for rows in result.values():rows.sort(key=lambda r:(r['start'],r['symbol']))
 return result
def policy(rows,pause,fee='budget',mode='normal',symbol='pair',gate='pass',limit=30000):
 pending=[];seen={};last={};day=None;deals=[];skips=collections.Counter()
 for r in rows:
  s=r['symbol'];now=r['start'];d=now//86400000
  if r['mode']!=mode or symbol not in ('pair',s):continue
  if not (r['gate']=='pass' or gate==r['gate'] or gate=='all'):
   skips[r['gate']]+=1;continue
  if day!=d:
   day=d;locks=collections.Counter();streak=collections.Counter();floor=False;realized=0;incomplete=set()
  while pending and pending[0][0]<=now:
   when,who,cents=heapq.heappop(pending)
   if when//86400000!=day:continue
   key=who if pause else 'all'
   realized+=cents
   if realized<=-limit:floor=True
   if cents<0:streak[key]+=1
   if cents>0:streak[key]=0
   if streak[key]>=3:
    locks[key]=(when//1000+1800)*1000 if pause else (day+1)*86400000
    streak[key]=0
  if floor:skips['daily']+=1;continue
  if s in incomplete:skips['unresolved']+=1;continue
  if now<locks[s if pause else 'all']:skips['recovery']+=1;continue
  if now<last.get(s,0) or (r['setup']=='cross' and seen.get(s)==now//60000-1):skips['busy']+=1;continue
  if r['reason'] in ('gap','end'):
   skips['gap']+=1;incomplete.add(s);continue
  if r['setup']=='early':seen[s]=now//60000
  extra=(.001 if s[0]=='B' else .01) if fee=='budget' else float(fee)
  # nearest cent per closed ticket
  raw=(float(r['pnl'])-extra)*100
  cents=int(math.copysign(math.floor(abs(raw)+.5+1e-9),raw))
  last[s]=r['exit']
  heapq.heappush(pending,(r['exit'],s,cents))
  deals.append((r['exit'],now,s,cents,r['setup'],r['reason'],r['side'],r['mfe'],r['mae']))
 return sorted(deals),skips
def stats(deals):
 n=len(deals);peak=dd=bal=0;pos=neg=wins=0;daily=collections.Counter()
 for r in deals:
  c=r[3];daily[r[0]//86400000]+=c;bal+=c;peak=max(peak,bal);dd=max(dd,peak-bal)
  if c>0:wins+=1;pos+=c
  if c<0:neg-=c
 return [n,wins,round(100*wins/n,2) if n else '',bal/100,round(bal/100/n,4) if n else '',dd/100,round(pos/neg,3) if neg else '',len(daily),sum(x>0 for x in daily.values()),(bal-max(daily.values(),default=0))/100]
def output(name,headers,rows):
 with (root/(name+'.csv')).open('w',newline='') as fp:
  wr=csv.writer(fp);wr.writerow(headers.split());wr.writerows(rows)
def report(tags):
 summary=[];ledger=[];breakdown=[];experiments=[];byday=[]
 metrics='trades wins winPct net mean closedDD PF activeDays positiveDays exBest'
 for tag in tags:
  pool=candidates(tag)
  for v in VERSIONS:
   lst=pool[v]
   for symbol in ['pair','BTCUSDm','XAUUSDm']:
    for fee in ['budget','0','0.05']:
     for pause in [False,True]:
      deals,skips=policy(lst,pause,fee,symbol=symbol)
      key=[tag,v,symbol,fee,'pause' if pause else 'lock']
      result=key+stats(deals)+[skips[k] for k in ['recovery','busy','gap','unresolved','daily']]
      summary.append(result)
      if pause!=(v=='230') or fee!='budget' or symbol!='pair':continue
      print(*result,flush=True)
      ledger.extend([[tag,v,*r[:3],r[3]/100,*r[4:]] for r in deals])
      for s in ['BTCUSDm','XAUUSDm']:
       breakdown.append([tag,v,s,*stats([r for r in deals if r[2]==s])])
      for day in sorted({r[0]//86400000 for r in deals}):
       byday.append([tag,v,dt.datetime.fromtimestamp(day*86400,dt.timezone.utc).date(),*stats([r for r in deals if r[0]//86400000==day])])
  for sym in ['pair','BTCUSDm','XAUUSDm']:
   for mode,gate in [('normal','pass'),('oldExits','pass'),('oldTP','pass'),('oldTrail','pass'),('normal','room'),('normal','all')]:
    deals,_=policy(pool['230'],True,mode=mode,symbol=sym,gate=gate)
    experiments.append([tag,sym,mode,gate,*stats(deals)])
 output('comparison','window version scope fee policy '+metrics+' recoverySkips busySkips gaps unresolvedSkips dailyCapSkips',summary)
 output('trades','window version exitMs entryMs symbol USD setup exit side MFE MAE',ledger)
 output('breakdown','window version symbol '+metrics,breakdown)
 output('byday','window version UTCday '+metrics,byday)
 output('sensitivity','window scope exits extraAccepted '+metrics,experiments)
if __name__=='__main__':report(sys.argv[1:])
