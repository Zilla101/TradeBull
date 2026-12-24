"""Fetch Exness monthly archives for v2.36. Development=2024 07-12; fresh holdout=2026 09-11.
No MT5 or account access. Verifies size and zip integrity; checks 2024 hashes from final235/archives.csv."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import zipfile,urllib.request as u,shutil,hashlib,csv
d=Path(__file__).resolve().parent.parent/'hold230'
d.mkdir(exist_ok=True)
known={r['file']:r['sha256'] for r in csv.DictReader(open(Path(__file__).resolve().parent.parent/'final235/archives.csv'))}
def get(k):
 s,y,m=k
 name=f'Exness_{s}_{y}_{m}.zip'
 out=d/name
 if not out.exists():
  tmp=out.with_suffix('.stage')
  with u.urlopen(f'https://ticks.ex2archive.com/ticks/{s}/{y}/{m}/{name}',timeout=180) as f,tmp.open('wb') as w:
   size=int(f.headers['Content-Length']);assert size<300000000
   shutil.copyfileobj(f,w,1024*1024)
  assert tmp.stat().st_size==size
  with zipfile.ZipFile(tmp) as z:
   assert len(z.filelist)==1 and z.filelist[0].file_size<2000000000 and z.testzip() is None
  tmp.rename(out)
 h=hashlib.sha256(out.read_bytes()).hexdigest()
 if name in known:assert h==known[name],(name,h)
 print(name,out.stat().st_size,h,flush=True)
 return [name,out.stat().st_size,h]
if __name__=='__main__':
 jobs=[(s,'2024',f'{m:02d}') for m in range(7,13) for s in ('BTCUSDm','XAUUSDm')]
 jobs+=[(s,'2026',m) for m in ('09','10','11') for s in ('BTCUSDm','XAUUSDm')]
 res=list(ThreadPoolExecutor(2).map(get,jobs))
 with open(Path(__file__).resolve().parent/'archives236.csv','w',newline='') as fp:
  w=csv.writer(fp);w.writerow(['file','bytes','sha256']);w.writerows(res)
 print('FETCH DONE',len(res),flush=True)
