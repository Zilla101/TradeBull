from replay232 import *
from session_check import guard
def make():
 src=(root/'TradeBullShadow.mq5').read_text()
 ref=(g.root/'guard'/'TradeBullGuard.mq5').read_text()
 f=ref[ref.index('bool NearPriorBreak'):ref.index('void OnTick')]
 src=src.replace('void OnTick',f+'void OnTick').replace('TB232','TB232G').replace('   if(active>=20)','   if(!btc && why=="pass" && NearPriorBreak(q.time)) why="session_buffer";\n   if(active>=20)')
 (root/'TradeBullGuard.mq5').write_text(src)
def assess(tags,name):
 p.root=root;data=[]
 for tag in tags:
  rows=[r for r in p.candidates(tag)['232'] if r['setup']!='outside']
  with np.load(g.D/f'XAUUSDm-{tag}.npz') as z:m=z['bars']['time']
  safe=[r for r in rows if r['symbol'][0]=='B' or not guard(m,r['start']//1000)]
  for mode,events in [('original',rows),('guard',safe)]:
   deals,skips=p.policy(events,True)
   data.append([tag,mode,*p.stats(deals),skips['gap']])
 p.output(name+'_guard','tag mode trades wins winPct net mean closedDD PF activeDays positiveDays exBest unresolved',data)
 for mode in ['original','guard']:
  a=[row for row in data if row[1]==mode]
  print(mode,sum(x[2] for x in a),round(sum(x[5] for x in a),2),sum(x[-1] for x in a))
if __name__=='__main__':
 make()
 if len(sys.argv)>1:assess(sys.argv[2:],sys.argv[1])

