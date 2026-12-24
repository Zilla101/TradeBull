from recovery import readiness,flat
from connect import *
from pathlib import Path
import json,csv
w=Path(__file__).parent;r=w/'forward';r.mkdir(exist_ok=True)
src=Path(t.data_path)/'MQL5'/'Files'
symbols={'BTCUSDm':221226041,'XAUUSDm':221226042}
arm=src/'TB24PAIR.arm'
def check():
 ac=m.account_info()
 return ac and ac.trade_mode==m.ACCOUNT_TRADE_MODE_DEMO and ac.login==int((w/'demo-confirm.txt').read_text()) and ac.server=='Exness-MT5Trial9'
def poll(s):
 f=src/('TB24PAIR-'+s+'.csv')
 with f.open('rb') as h:
  h.seek(max(h.seek(0,2)-1024,0));row=h.read().decode('ascii').strip().splitlines()[-1].split(',')
 assert len(row)==19 and row[1]==s
 return row
def owned(p):
 return symbols.get(p.symbol)==p.magic
def mark(path,d):
 path.write_text(json.dumps(d,indent=2))
def account():
 assert check()
 ps=m.positions_get();orders=m.orders_get()
 if ps is None or orders is None:raise RuntimeError('position list unavailable')
 return ps,orders
def expire(now):
 tmp=arm.with_suffix('.end');tmp.write_text(str(int(now)-1),encoding='ascii');tmp.replace(arm)
ps,orders=account()
assert not ps and not orders and t.trade_allowed and t.connected and not arm.exists()
for s in symbols:
 q=poll(s);assert int(q[0])>time.time()-25 and q[2]=='true' and int(q[3])>0 and float(q[13])>0 and q[9]=='false',q
start=int(time.time());end=start+86400
assert end<int((w/'deadline.txt').read_text())-60
mark(r/'window.json',dict(start=start,end=end))
with arm.open('x',encoding='ascii') as f:f.write(str(end))
print('START',start,end,flush=True)
watch=arm.with_suffix('.watch')
def pause(reason):
 watch.unlink(missing_ok=True)
 mark(r/'status.json',dict(now=int(time.time()),remaining=end-int(time.time()),issue=reason))
seen=set();errors=0;waiting=0;reconnected=0;lost=False
while time.time()<end:
 try:
  now=int(time.time())
  info=m.terminal_info()
  if not info or not info.connected:
   lost=True;pause('offline');waiting=0;time.sleep(2);continue
  if not check():
   pause('account changed');expire(now);break
  ps,orders=account()
  snaps={s:poll(s) for s in symbols}
  if lost:reconnected=now;lost=False
  state=readiness(now,info.connected,snaps,end,start,reconnected)
  issue=state if state in ('clock mismatch','shutdown') else ''
  if state!='ready':
   pause(state)
   waiting=waiting or now
   if now-waiting>=120:issue='persistent chart failure'
  else:waiting=0
  if any(not owned(o) or o.type>1 for o in orders) or len(ps)>2 or len(set(p.symbol for p in ps))<len(ps):issue='unexpected orders or count'
  for p in ps:
   if not owned(p):issue='unrelated position';continue
   signature=(p.identifier,p.sl,p.tp)
   if signature not in seen:
    with (r/'positions.csv').open('a',newline='') as f:csv.writer(f).writerow([now,p.symbol,p.type,p.volume,p.price_open,p.sl,p.tp])
    seen.add(signature)
   if p.sl<=0 or p.tp<=0 or p.volume>.0100001:issue='protection or size error'
  mark(r/'status.json',dict(now=now,remaining=end-now,positions=len(ps),charts=snaps,issue=issue,state=state))
  if issue:
   print('ABORT',issue,flush=True);expire(now);break
  if state=="ready":watch.touch()
  errors=0
 except Exception as ex:
  lost=True;pause("read failure")
  errors+=1;print('warning',str(ex),flush=True)
  if errors>=30:expire(time.time());break
 time.sleep(2)
expire(time.time())
watch.unlink(missing_ok=True)
time.sleep(8)
# Never restart a terminal until the account has reconnected and verified flat.
deadline=time.monotonic()+900
while True:
 try:
  if flat(check,m.terminal_info,account):
   ps,orders=account()
   if not ps and not orders:break
 except Exception as exc:print('cleanup pending',exc,flush=True)
 if time.monotonic()>=deadline:raise RuntimeError('Cannot verify flat. Manual review required.')
 time.sleep(3)
arm.rename(r/'expired.txt')
(w/'flat.txt').write_text(str(time.time()))
for s in symbols:
 (r/(s+'.csv')).write_bytes((src/('TB24PAIR-'+s+'.csv')).read_bytes())
deals=m.history_deals_get(start-1,int(time.time())+3)
orders_by_id={o.ticket:o for o in m.history_orders_get(start-1,int(time.time())+3) if owned(o)}
if deals is None:raise RuntimeError("history unavailable")
with (r/'deals.csv').open('w',newline='') as f:
 writer=csv.writer(f);writer.writerow(['position_id','time_msc','symbol','entry','type','volume','price','profit','commission','swap','fee','reason','sl','tp'])
 for d in deals:
  if owned(d):
   o=orders_by_id.get(d.order)
   writer.writerow([d.position_id,d.time_msc,d.symbol,d.entry,d.type,d.volume,d.price,d.profit,d.commission,d.swap,d.fee,d.reason,o.sl if o else '',o.tp if o else ''])
print('END',int(time.time()),len(ps),len(orders),flush=True)
assert not ps and not orders and check()
m.shutdown()
