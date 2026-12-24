"""Fetch remaining archive files in staging. Publish only verified archives."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import zipfile,urllib.request as u,shutil
d=Path(__file__).resolve().parent.parent/'hold230'
def get(k):
 s,m=k
 name=f'Exness_{s}_2024_{m}.zip'
 out=d/name
 if out.exists() or out.with_suffix('.partial').exists():return
 tmp=out.with_suffix('.stage')
 with u.urlopen(f'https://ticks.ex2archive.com/ticks/{s}/2024/{m}/{name}',timeout=120) as f,tmp.open('wb') as w:
  size=int(f.headers['Content-Length']);assert size<300000000
  shutil.copyfileobj(f,w,1024*1024)
 assert tmp.stat().st_size==size
 with zipfile.ZipFile(tmp) as z:
  assert len(z.filelist)==1 and z.filelist[0].file_size<2000000000 and z.testzip() is None
 if not out.exists() and not out.with_suffix('.partial').exists():tmp.rename(out)
 print(name,size,flush=True)
if __name__=='__main__':
 list(ThreadPoolExecutor(3).map(get,[('BTCUSDm','07'),('BTCUSDm','08'),('BTCUSDm','09'),('XAUUSDm','07'),('XAUUSDm','08'),('XAUUSDm','09')]))




