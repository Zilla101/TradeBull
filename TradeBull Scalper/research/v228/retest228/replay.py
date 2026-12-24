"""Independent replay of the phase 1 demo presets. No order API. Python 3 + numpy."""
from pathlib import Path
import numpy as np, csv, datetime as dt, json, math, sys
root=Path(__file__).parent
data=root.parent/'history'
out=root/'results'
out.mkdir(exist_ok=True)
def utc(t):return dt.datetime.fromtimestamp(int(t),dt.timezone.utc).isoformat()
def ema(v,n,k=None):
    k=k or 2/(n+1)
    a=np.empty(len(v));a[0]=v[0]
    for j in range(1,len(a)):a[j]=a[j-1]+k*(v[j]-a[j-1])
    return a
def indicators(m,h):
    c=m['close'];d=np.diff(c,prepend=c[0])
    gain=ema(np.maximum(d,0),7,1/7);loss=ema(np.maximum(-d,0),7,1/7)
    rsi=100*gain/np.maximum(1e-20,gain+loss)
    prev=np.roll(c,1);prev[0]=c[0]
    tr=np.maximum(prev,m['high'])-np.minimum(prev,m['low'])
    total=np.cumsum(tr)
    atr=(total-np.roll(total,14))/14
    a=ema(c,9)-ema(c,21)
    cross=(a>0).astype(int)*(np.roll(a,1)<=0)-(a<0).astype(int)*(np.roll(a,1)>=0)
    # Evaluate the previous closed minute only. Gap-aware index of prior M15.
    idx=h['time'].searchsorted(m['time']//900*900,side='left')-1
    hf=ema(h['close'],50);hs=ema(h['close'],200)
    z=np.column_stack([np.roll(cross,1),np.roll(rsi,1),np.roll(atr,1),hf[idx]-hs[idx],hf[idx]-hf[idx-1]])
    z[(idx<250)|(np.arange(len(z))<50)]=0
    return z
def analyze(s):
    btc=s.startswith('BTC')
    point=.01 if btc else .001
    unit=1 if btc else 100
    m=np.load(data/(s+'M1.npy'));h=np.load(data/(s+'M15.npy'))
    assert all(np.all(np.diff(x['time'])>0) for x in (m,h))
    z=indicators(m,h)
    for n in [40000,80000]:
        k=h['time'].searchsorted(m['time'][n-1],side='right')
        assert np.allclose(indicators(m[:n],h[:k]),z[:n],atol=1e-9)
    alt=indicators(m[-20000:],h[-3000:])
    drift=float(np.max(np.abs(alt[-3000:]-z[-3000:])))
    assert drift<1e-6
    ticks=np.load(data/(s+'-exact.npy'))
    start,end=[int(dt.datetime.fromisoformat(k+'T00:00:00+00:00').timestamp()) for k in ['2026-12-12','2026-12-21']]
    ticks=ticks[(ticks['time_msc']>=start*1000)&(ticks['time_msc']<end*1000)]
    tm=ticks['time_msc'];bid=ticks['bid'];ask=ticks['ask']
    assert np.all(np.diff(tm)>=0) and np.all(ask>=bid) and np.all(bid>0)
    minute=tm//60000*60
    first=np.flatnonzero(np.r_[True,minute[1:]!=minute[:-1]])
    mi=m['time'].searchsorted(minute[first])
    valid=mi<len(m)
    first,mi=first[valid],mi[valid]
    valid=minute[first]==m['time'][mi]
    first,mi=first[valid],mi[valid]
    missing=int(np.sum((m['time']>=start)&(m['time']<end))-len(mi))
    assert missing==0,(s,missing)
    minute_index=np.searchsorted(m['time'],minute)
    assert np.all(m['time'][minute_index]==minute)
    side,rsi,atr,bias,slope=z[mi].T
    t=m['time'][mi]
    gate=(side!=0); counts={'minutes':len(mi),'cross':int(gate.sum())}
    def filt(label,condition):
        nonlocal gate
        gate=gate & condition;counts[label]=int(gate.sum())
    filt('rsi',side*(rsi-50)>=5)
    filt('session',btc|(((t//3600)%24>=8)&((t//3600)%24<21)))
    filt('atr',(atr>=point*(800 if btc else 80))&(atr<=point*(15000 if btc else 800)))
    filt('bias',(side*bias>0)&(side*slope>=atr*(.05 if btc else .03)))
    before=gate.copy()
    sp=(ask[first]-bid[first])/point
    filt('spread',sp<=(3000 if btc else 35)+1e-6)
    base=gate.copy()
    info=dict(symbol=s,first=utc(tm[0]/1000),last=utc(tm[-1]/1000),ticks=len(tm),missingMinutes=missing,barStart=utc(m['time'][0]),barEnd=utc(m['time'][-1]),warmupMaxDelta=drift,spreadPoints=np.percentile(sp,[0,50,95,100]).round(3).tolist(),atrPoints=np.percentile(atr/point,[5,50,95]).round(3).tolist(),gate=counts)
    print(info,flush=True)
    # Per-symbol independent accounts, USD 10000, zero commission. Diagnostic bypasses gold news only.
    real_bid,real_ask=bid,ask
    for tag,mask,slip,scale in [('baseline',base,0,1),('adverse',base,10,1)]+([('zero_spread',base,0,1),('wide_spread',base,0,1)] if btc else [('digits_only',before&(sp<=350.00001),0,10)]):
        bid,ask=real_bid,real_ask
        if tag=='zero_spread': ask=bid
        if tag=='wide_spread': ask=bid+1.5*(real_ask-bid)
        if scale==10:
            mask=(side!=0)&(side*(rsi-50)>=5)&((t//3600)%24>=8)&((t//3600)%24<21)&(atr>=.8)&(atr<=8)&(side*bias>0)&(side*slope>=atr*.03)&(sp<=350.00001)
        bal=peak=daybase=10000.;dd=0.;day=-1;last=0;streak=0;trades=[];latch=False
        for k in np.flatnonzero(mask):
            i=first[k];now=int(tm[i]);d=int(side[k])
            if now<last:continue
            if now//86400000!=day:
                day=now//86400000;daybase=bal;streak=0;latch=False
            defensive=bal<=daybase*.985
            if latch or streak>=3 or now-last<(60000 if defensive else 30000) or (defensive and d*(rsi[k]-50)<10):continue
            low,high,tl,th=(1500,8000,2000,12000) if btc else (150,600,200,900)
            def dist(mult,lo,hi):return math.ceil(min(hi*scale,max(lo*scale,atr[k]*mult/point))-1e-7)*point
            sd=dist(1.5,low,high);td=dist(2,tl,th)
            if sd<=ask[i]-bid[i]:continue
            lots=math.floor(bal*(.0025 if defensive else .005)/(unit*sd)*100+1e-8)/100
            lots=min(200,lots)
            if lots<.01:continue
            price=ask[i] if d==1 else bid[i];entry=price+d*slip*point
            sl=price-d*sd;tp=price+d*td
            reason='end';j=i
            for j in range(i+1,len(tm)):
                price=bid[j] if d==1 else ask[j]
                delta=d*(price-entry);equity=bal+delta*lots*unit
                peak=max(peak,equity);dd=max(dd,100*(1-equity/peak))
                if equity<=daybase*.97:latch=True;reason='shutdown';break
                if d*(price-sl)<=1e-8:reason='stop';break
                if d*(price-tp)>=-1e-8:reason='target';price=tp;break
                if tm[j]-now>=900000:reason='time';break
                at=z[minute_index[j],2]
                if delta>=.8*at:
                    move=max(((100 if btc else 10)*scale+10)*point,delta-at)
                    new=entry+d*math.ceil(move/point-1e-8)*point
                    if d*(new-sl)>=point-1e-8 and d*(price-new)>=point-1e-8:sl=new
            if j==i:continue
            last=int(tm[j]);pnl=d*(price-d*slip*point-entry)*unit*lots
            bal+=pnl;peak=max(peak,bal);dd=max(dd,100*(1-bal/peak))
            streak=streak+1 if pnl<0 else (0 if pnl>0 else streak)
            trades.append([utc(now/1000),utc(last/1000),d,lots,entry,price-d*slip*point,reason,round(pnl,6),round(bal,6)])
        with (out/f'{s}-{tag}.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow('entryUTC exitUTC side lots entry exit reason pnlUSD balanceUSD'.split());w.writerows(trades)
        pnl=np.array([v[-2] for v in trades])
        info[tag]=dict(n=len(trades),wins=int((pnl>0).sum()),net=round(bal-10000,2),maxDD=round(dd,3),pf=round(float(pnl[pnl>0].sum()/-pnl[pnl<0].sum()),3) if (pnl<0).any() else None,lastThirdNet=round(sum(v[-2] for v in trades if v[0]>=utc((tm[0]+2*(tm[-1]-tm[0])/3)/1000)),2))
        print(tag,info[tag],flush=True)
    return info
if __name__=='__main__':
    (out/'summary.json').write_text(json.dumps([analyze(s) for s in ('BTCUSDm','XAUUSDm')],indent=2))

