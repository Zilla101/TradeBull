"""Attribution, costs and sensitivity on previously scored windows."""
from portfolio import *
import numpy as np,json
from generate import D
tags=['public01','public03','public04','public06','public08']
scope=['pair','BTCUSDm','XAUUSDm']
def summarize(groups):
 breakdown=[];totals=[];dayledger=[];exits=[];months=[];testj=[]
 for version in VERSIONS:
  for fee in ('budget','0','0.05'):
   for policyname in ('lock','pause'):
    policy_pause=policyname=='pause'
    deals=[];inc=0
    for tag,pool in groups.items():
     trades,reasons=policy(pool[version],policy_pause,fee)
     inc+=reasons['gap']
     deals.extend(trades)
     if fee=='budget' and policy_pause==(version=='230'):months.append([tag,version,*stats(trades)])
    deals.sort()
    totals.append([version,fee,policyname,*stats(deals),inc])
    if fee!='budget' or policy_pause!=(version=='230'):continue
    for s in scope:
     t=[r for r in deals if s=='pair' or r[2]==s]
     daily=collections.Counter()
     for r in t:daily[r[0]//86400000]+=r[3]
     breakdown.append([version,s,*stats(t)])
     for key in ('SL','TP','time'):
      a=[r for r in t if r[5]==key]
      exits.append([version,s,key,len(a),sum(r[3]>0 for r in a),sum(r[3] for r in a)/100])
     for k,v in sorted(daily.items()):dayledger.append([version,s,str(dt.datetime.fromtimestamp(k*86400,dt.timezone.utc).date()),v/100])
     # Keep simultaneous symbols together and resample complete active days.
     values=np.array(list(daily.values()))/100
     if len(values):
      rng=np.random.default_rng(230)
      sims=rng.choice(values,(10000,len(values)),replace=True).sum(axis=1)
      testj.append([version,s,len(values),np.round(np.quantile(sims,.025),2),np.round(np.quantile(sims,.975),2),round(float(np.mean(sims>0)),4)])
 cols='trades wins winPct net mean closedDD PF activeDays positiveDays exBest'
 output('pooled','version scope '+cols,breakdown)
 output('risks','version fee policy '+cols+' unresolved',totals)
 output('exits','version scope reason n wins net',exits)
 output('portfolioDays','version scope UTCday net',dayledger)
 output('months','window version '+cols,months)
 output('resampling','version scope activeDays lower upper positiveFraction',testj)
def horizon(groups):
 out=collections.defaultdict(list)
 for tag,pool in groups.items():
  for sym in scope[1:]:
   with np.load(D/f'{sym}-{tag}.npz') as z:
    ticks=z['ticks'];first=ticks['time_msc'].searchsorted(z['start'].item()*1000)
    t=ticks[first:];ms=t['time_msc'];unit=.01 if sym[0]=='B' else 1
    for r in pool['230']:
     if r['mode']!='normal' or r['symbol']!=sym or r['gate']!='pass':continue
     k=r['tick'];side=r['side'];assert ms[k]==r['start']
     ref=(t['ask'][k]+t['bid'][k])*.5
     for minutes in (1,3,5,10,15):
      stamp=r['start']+minutes*60000;j=ms.searchsorted(stamp)
      if j>=len(ms) or ms[j]-stamp>5000 or np.max(np.diff(ms[k:j+1]))>60000:continue
      mid=(t['ask'][j]+t['bid'][j])*.5
      px=t['bid'][j] if side==1 else t['ask'][j]
      signed=side*(mid-ref)*unit;executable=side*(px-float(r['entry']))*unit
      for kind in (r['setup'],'all'):
       out[sym,kind,minutes].append([signed,executable])
 summary=[]
 for key,vals in sorted(out.items()):
  net=np.array(vals)
  summary.append([*key,len(net),*np.round(net.mean(axis=0),4),round(float(np.mean(net[:,1]>0)),4)])
 output('horizons','symbol setup minutes count midUSD bidAskUSD fractionPositive',summary)
if __name__=='__main__':
 groups={tag:candidates(tag) for tag in tags}
 summarize(groups);horizon(groups)
