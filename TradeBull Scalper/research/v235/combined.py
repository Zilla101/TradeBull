from model import *
tags=['blind07','blind08','blind09']
out=r.parent.parent/'outputs'
plays=[];ledger=[]
for tag in tags:
 group=pools(tag)
 events=sorted([x for v,s in [('235',symbols[0]),('230',symbols[1])] for x in group[v] if x['symbol']==s],key=lambda x:(x['start'],x['symbol']))
 deals,_=p.policy(events,True)
 for s in symbols:
  bytime={x['start']:x for x in events if x['symbol']==s}
  with np.load(g.D/f'{s}-{tag}.npz') as z:
   m=z['bars'];atr=g.indicators(m,z['h'])[:,2]
   if s[0]=='X':
    t=z['ticks'];t=t[t['time_msc'].searchsorted(int(z['start'])*1000):]
  btc={x['start']:x for x in json.loads((r/f'BTCUSDm-{tag}.json').read_text())}
  for end,start,sym,cents,label,reason,d,*_ in deals:
   if s!=sym:continue
   ledger.append([tag,start,end,s,cents,reason])
   i=m['time'].searchsorted(start//60000*60)
   if s[0]=='B':x=btc[start]
   else:
    q=bytime[start];k=q['tick'];entry=float(q['entry']);stop=float(q['sl']);tp=float(q['tp']);ms=t['time_msc']
    px=t['bid' if d==1 else 'ask'];assert ms[k]==start
    path=[[0,px[k],stop]]
    for j in range(k+1,len(ms)):
     price=px[j];age=int(ms[j]-start)
     if d*(price-stop)<=0:why='SL'
     elif d*(price-tp)>=0:why='TP';price=tp
     elif age>=900000:why='time'
     else:why=''
     gain=d*(price-entry);a=atr[m['time'].searchsorted(ms[j]//60000*60)]
     if not why and gain>=1.2*a:
      new=entry+d*max(.11,gain-a)
      if d*(new-stop)>=.001 and d*(price-new)>=.001:stop=new
     if why or age-path[-1][0]>=1000 or stop!=path[-1][2]:path.append([age,price,stop])
     if why:break
    assert why==reason and ms[j]==end and abs(gain-float(q['pnl']))<1e-6
    x=dict(start=start,symbol=s,side=d,setup=label,exit=why,cents=cents,entry=entry,sl=float(q['sl']),tp=tp,atr=round(atr[i],4),activity=round(m[i-1]['tick_volume']/m[i-21:i-1]['tick_volume'].mean(),2),level=entry,score=0,path=path)
   x['bars']=[[float(b[k]) for k in ('open','high','low','close')] for b in m[i-21:i]]
   assert x['cents']==cents and x['start']+x['path'][-1][0]==end
   plays.append(x)
  if s[0]=='X':del px,ms,t
p.root=r;p.output('combined_ledger','tag start end symbol cents exit',sorted(ledger))
ref=next(x for x in csv.DictReader(open(r/'hybrid.csv')) if x['sample']=='confirmation' and x['fee']=='budget')
assert len(plays)==int(ref['trades']) and sum(x['cents'] for x in plays)==round(float(ref['net'])*100)
html=(r/'view.html').read_text(encoding='utf8').replace('SAMPLEHERE','CONFIRMATION').replace('TRADEBULL　/　2.35','BTC 2.35　/　GOLD 2.30').replace("x.setup=='continuation'?'10-bar mean '","x.symbol[0]=='X'?'Entry ':x.setup=='continuation'?'10-bar mean '").replace("$('why').textContent=({","$('why').textContent=x.symbol[0]=='X'?'Gold uses the original 2.30 rules. The yellow line is the entry price.':({").replace('Time marks the 90-second limit.','Time marks the 90-second BTC or 15-minute gold limit.').replace('Activity is capped at 3×','BTC activity is capped at 3×')
(out/'TradeBull-2.35-combined.html').write_text(html.replace('DATAHERE',json.dumps(sorted(plays,key=lambda x:x['start']),separators=(',',':'))),encoding='utf8')
print('Combined',len(plays),ref['net'])
