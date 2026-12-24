"""Independent replay of the phase 1 demo presets. No order API. Python 3 + numpy."""
from pathlib import Path
import numpy as np, csv, datetime as dt, json, math, sys
root=Path(__file__).parent
data=root/'history'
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
