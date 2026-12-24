"""Convert trusted Exness 2026 monthly archives to typed bid/ask feeds for the v2.36 fresh holdout.
Tags: fresh09, fresh10, fresh11. No MT5 access. Same rules as final235/convert2024.py."""
from pathlib import Path
import numpy as np,pandas as pd,calendar,datetime as dt,sys,hashlib,zipfile
d=Path(__file__).resolve().parent.parent/'hold230'

def bars(t,seconds):
 ts=t['time_msc']//(seconds*1000)*seconds
 idx=np.flatnonzero(np.r_[True,ts[1:]!=ts[:-1]])
 out=np.empty(len(idx),dtype=[('time','i8'),('open','f8'),('high','f8'),('low','f8'),('close','f8'),('tick_volume','i8')])
 px=t['bid']
 out['time']=ts[idx];out['open']=px[idx];out['close']=px[np.r_[idx[1:]-1,len(px)-1]]
 out['high']=np.maximum.reduceat(px,idx);out['low']=np.minimum.reduceat(px,idx);out['tick_volume']=np.diff(np.r_[idx,len(t)])
 assert sum(out['tick_volume'])==len(t)
 return out

def convert(s,m,tag):
 raw=d/f'Exness_{s}_2026_{m}.zip';path=d/f'{s}-{tag}.npz'
 if path.exists():return
 a=int(dt.datetime(2026,int(m),1,tzinfo=dt.timezone.utc).timestamp());b=a+calendar.monthrange(2026,int(m))[1]*86400
 parts=[]
 with zipfile.ZipFile(raw) as z:
  assert len(z.filelist)==1 and z.filelist[0].file_size<2000000000
  with z.open(z.filelist[0]) as fp:
   for frame in pd.read_csv(fp,chunksize=250000,dtype={'Symbol':'category','Exness':'category'}):
    assert (frame.Symbol==s).all() and (frame.Exness=='exness').all()
    t=np.empty(len(frame),dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])
    t['time_msc']=pd.to_datetime(frame.Timestamp,format='ISO8601',utc=True).to_numpy(dtype='datetime64[ms]').astype('i8')
    t['bid']=frame.Bid;t['ask']=frame.Ask;parts.append(t)
 ticks=np.concatenate(parts);del parts
 ms=ticks['time_msc']
 print(s,m,'records',len(ticks),'reversed time',np.count_nonzero(np.diff(ms)<0),'crossed',np.count_nonzero(ticks['bid']>ticks['ask']),'range',ms[0],ms[-1],flush=True)
 bad=np.flatnonzero(np.diff(ms)<0)
 if len(bad):
  print('Stable chronological correction',s,m,len(bad),[(int(ms[i]),int(ms[i+1])) for i in bad[:10]],flush=True)
  ticks=ticks[np.argsort(ms,kind='stable')];ms=ticks['time_msc']
 assert np.all(np.diff(ms)>=0) and ms[0]>=a*1000 and ms[-1]<b*1000
 assert np.all(ticks['bid']>0) and np.all(ticks['ask']>=ticks['bid']) and np.isfinite(ticks['ask']).all()
 m1=bars(ticks,60);h=bars(ticks,900)
 start=a+7*86400;assert len(h[h['time']<start])>=300
 np.savez(path,bars=m1,h=h,ticks=ticks,start=start,end=b,gran=60)
 print(s,m,len(m1),'minutes',len(h),'M15',hashlib.sha256(raw.read_bytes()).hexdigest(),flush=True)

if __name__=='__main__':
 for m in ['09','10','11']:
  for s in ('BTCUSDm','XAUUSDm'):convert(s,m,'fresh'+m)
