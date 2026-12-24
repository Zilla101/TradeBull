"""Offline handover check. No network, terminal or broker required."""
from pathlib import Path
import sys,subprocess as sp,csv,hashlib,tempfile,shutil
root=Path(__file__).resolve().parent
v=root/'final235'
if not __debug__:raise RuntimeError('Run without -O')
def run(*args):sp.run(args,cwd=root,check=True)
run(sys.executable,'final235/check.py')
run(sys.executable,'final230/test_policy.py')
for name in ('replay','confirmation','combined','validation'):
 run('node','final235/check_view.cjs',name+'.html')
# Regenerate reports in a temporary directory using only the committed candidate files.
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for n in ['final230','final231','final234','final235']:(t/n).mkdir()
 shutil.copy(root/'final230/portfolio.py',t/'final230')
 shutil.copy(v/'report.py',t/'final235')
 for n in ['final231','final234','final235']:
  for f in (root/n).glob('*USDm-*.csv'):shutil.copy(f,t/n)
 for name,tags,expected in [('holdout',['blind10','blind11','blind12'],[-.48,-15.22,-18.68]),('confirmation',['blind07','blind08','blind09'],[-3.18,-.33,-22.83]),('validation',['public%02d'%i for i in range(1,9)],[-48.02,-148.68,-241.69])]:
  sp.run([sys.executable,t/'final235/report.py',name,*tags],check=True,stdout=sp.DEVNULL)
  for suffix in ['.csv','_ledger.csv']:
   def data(folder):
    with open(folder/(name+suffix),newline='') as fp:return list(csv.reader(fp))
   assert data(v)==data(t/'final235'),name+suffix
  with open(v/(name+'.csv')) as fp:res=[float(x['net']) for x in csv.DictReader(fp) if x['window']=='all' and x['scope']=='pair' and x['allowance']=='budget']
  assert res==expected
  print(name,res)
with open(v/'combined_ledger.csv') as fp:deals=list(csv.DictReader(fp))
assert len(deals)==33 and sum(int(x['cents']) for x in deals)==392
print('Offline handover verified. No orders.')
