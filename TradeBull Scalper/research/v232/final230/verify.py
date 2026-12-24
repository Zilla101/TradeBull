from generate import *
def check(batch):
 return int(subprocess.check_output(['node',str(root/'verify.cjs')],input=json.dumps(batch,allow_nan=False).encode()))
for tag in sys.argv[1:]:
 for s in ('BTCUSDm','XAUUSDm'):
  source=D/f'{s}-{tag}.npz'
  if not source.exists():continue
  arr,*_=prepare(source);m,z,t,_,ix,f,l=arr;ms=t['time_msc'];n=0
  batch=[];size=0
  for r in csv.DictReader((root/f'{s}-{tag}.csv').open()):
   if r['version']!='230' or r['mode']!='normal' or r['reason'] in ('gap','end'):continue
   k=int(r['tick']);side=int(r['side']);px=t['bid' if side==1 else 'ask']
   assert ms[k]==int(r['start'])
   j=ms.searchsorted(int(r['exit']),side='right')
   values=[[int(ms[i]),px[i],z[ix[i],2]] for i in range(k+1,j)]
   batch.append([s[0]=='B',side,float(r['entry']),float(r['sl']),float(r['tp']),int(ms[k]),int(r['exit']),float(r['pnl']),r['reason'],float(r['mfe']),float(r['mae']),float(r['spread']),values])
   size+=len(values)
   if size>50000:n+=check(batch);batch=[];size=0
  if batch:n+=check(batch)
  print(tag,s,n,'shadow exits verified',flush=True)
  del arr,m,z,t,ix,f,l,ms,batch
