from pathlib import Path
import urllib.request,zipfile,hashlib,time,sys
w=Path(__file__).parent;d=w/'hold230'
for m in sys.argv[1:]:
 for s in ('XAUUSDm','BTCUSDm'):
  name=f'Exness_{s}_2026_{m}.zip'
  target=d/name
  url=f'https://ticks.ex2archive.com/ticks/{s}/2026/{m}/{name}'
  for attempt in range(3):
   try:
    if not target.exists():
     with urllib.request.urlopen(url,timeout=90) as resp, target.with_suffix('.partial').open('wb') as out:
      assert resp.status==200 and resp.headers.get_content_type() in ('application/zip','application/octet-stream','application/x-zip-compressed')
      size=int(resp.headers['Content-Length']);assert size<300000000
      while chunk:=resp.read(1024*1024):
       out.write(chunk)
       assert out.tell()<=size
      assert size==out.tell()
     target.with_suffix('.partial').replace(target)
    with zipfile.ZipFile(target) as z:
     assert len(z.filelist)==1 and z.filelist[0].filename.endswith('.csv') and z.filelist[0].file_size<2000000000
     with z.open(z.filelist[0]) as fp:print(name,hashlib.sha256(target.read_bytes()).hexdigest(),z.filelist[0].file_size,fp.readline(),fp.readline(),flush=True)
    break
   except Exception as e: print(name,repr(e),flush=True);time.sleep(3)
