import sim as s
from report import *
old=s.node
def relaxed(file,x):
 if file=='logic.cjs':
  x=[q[:13]+[1.5]+q[14:] for q in x]
 return old(str(r/file),x)
s.node=relaxed
s.r=r/'diagnostic'
s.r.mkdir(exist_ok=True)
rows=[]
for tag in sys.argv[1:]:
 assert tag not in ('prior04','prior05','prior06')
 s.run('BTCUSDm',tag)
 group=p.candidates(tag)['233']
 deals,counts=p.policy(group,True)
 rows.extend(deals)
 print(tag,p.stats(deals))
print('Combined',p.stats(sorted(rows)))

