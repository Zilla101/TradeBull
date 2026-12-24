from replay import *
import subprocess,collections
D=root.parent/'hold229'
with (root/'shadow.csv').open() as fp:rows=[r for r in csv.DictReader(fp) if r['path']=='real']
for s in ['BTCUSDm','XAUUSDm']:
 m=np.load(D/(s+'M1.npy'));h=np.load(D/(s+'M15.npy'));z=indicators(m,h)
 b=s=='BTCUSDm'
 for tag in sorted(set(r['tag'] for r in rows if r['symbol']==s)):
  t=np.load(D/(s+'-'+tag+'.npy'));tm=t['time_msc'];idx=m['time'].searchsorted(tm//60000*60)
  vals=[]
  for r in rows:
   if r['tag']!=tag or r['symbol']!=s:continue
   k=tm.searchsorted(int(r['entryMs']));d=int(r['side'])
   assert tm[k]==int(r['entryMs'])
   entry=t['ask' if d==1 else 'bid'][k];a=z[idx[k],2]
   sl=entry-d*np.clip(1.5*a,15 if b else 1.5,80 if b else 6)
   tp=entry+d*np.clip(2*a,20 if b else 2,120 if b else 9)
   price=t['bid' if d==1 else 'ask']
   end=tm.searchsorted(int(r['exitMs']),side='right')
   if r['result'] in ('gap','end'):
    assert r['result']=='end' or np.max(np.diff(tm[k:end]))>60000
    continue
   path=[[int(tm[j]),price[j],z[idx[j],2]] for j in range(k+1,end)]
   vals.append([entry,d,sl,tp,.01 if b else .001,r,path])
  print(s,tag,subprocess.check_output(['node',str(root/'verify.cjs')],input=json.dumps(vals).encode()).decode().strip())
print(collections.Counter(r['result'] for r in rows))
