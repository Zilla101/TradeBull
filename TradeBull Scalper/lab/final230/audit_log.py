"""Read-only checker for TB230 observer CSVs. Never send blocked ideas to P&L."""
from decimal import Decimal as D,ROUND_HALF_UP
import csv,sys,json,collections
def audit(records):
 symbols={'BTCUSDm':D('.01'),'XAUUSDm':D('1')}
 seen=set();pending={};live=set();decisions=collections.Counter();exits=collections.Counter()
 net=D(0);profitable_stops=0;incomplete=0
 def check(ok,label):
  if not ok:raise ValueError(str(key)+' '+label)
 for r in records:
  s=r['symbol'];key=s,int(r['start_ms']);ev=r['event'];side=int(r['side']);passed=r['decision']=='pass'
  check(s in symbols and side in (1,-1),'bad contract')
  check(int(r['time_ms'])>=key[1],'backwards time')
  if ev=='observe':
   check(key not in seen,'duplicate observation')
   if passed:
    check(s not in live,'overlap')
    check(side*(D(r['TP'])-D(r['entry']))>0 and side*(D(r['entry'])-D(r['SL']))>0,'bad brackets')
    live.add(s)
   seen.add(key);pending[key]=r;decisions[r['decision']]+=1
   continue
  check(key in pending,'orphan or duplicate close')
  first=pending.pop(key)
  check(all(first[k]==r[k] for k in ('entry','TP','side','decision','extraUSD')),'changed terms')
  if passed:live.remove(s)
  if ev in ('incomplete','gap','disconnect','account_change'):
   incomplete+=int(passed);continue
  check(ev in ('TP','SL','timeout'),'unexpected event')
  price=D(r['quote'])
  if ev=='TP':check(price==D(r['TP']),'TP price')
  if ev=='SL':check(side*(price-D(r['SL']))<=0,'SL price')
  if ev=='timeout':check(int(r['time_ms'])-key[1]>=900000,'early timeout')
  value=side*(price-D(r['entry']))*symbols[s]-D(r['extraUSD'])
  check(abs(value-D(r['netUSD']))<=D('.000001'),'P&L mismatch')
  if passed:
   cents=value.quantize(D('.01'),rounding=ROUND_HALF_UP)
   net+=cents;exits[ev]+=1;profitable_stops+=int(ev=='SL' and cents>0)
 return dict(decisions=dict(decisions),completedPasses=sum(exits.values()),exits=dict(exits),profitableStops=profitable_stops,closedUSD=str(net),unresolvedPasses=incomplete+len(live),observationsWithoutExit=len(pending))
if __name__=='__main__':
 for name in sys.argv[1:]:
  with open(name,encoding='utf-8-sig',newline='') as f:print(name,json.dumps(audit(csv.DictReader(f)),indent=2))

