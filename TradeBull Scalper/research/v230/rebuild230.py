from pathlib import Path
import shutil,subprocess,sys,hashlib
w=Path(__file__).resolve().parent
src=w/'final230';d=w/'hold230'
temp=w/'reproduced230';r=temp/'final230';raw=temp/'hold230'
r.mkdir(exist_ok=True,parents=True);raw.mkdir(exist_ok=True)
for p in src.rglob('*'):
 if p.suffix in ('.py','.cjs','.mq5'):
  a=r/p.relative_to(src);a.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p,a)
for p in list(d.glob('*.zip'))+list(d.glob('*-aug[23].npz'))+list(d.glob('*-sep1.npz'))+list(d.glob('*-fresh255.npz')):
 dst=raw/p.name
 if not dst.exists():dst.hardlink_to(p)
def run(args):
 print(args,flush=True);subprocess.run([sys.executable,*args.split()],cwd=r,check=True)
months='01 02 03 04 05 06 07 08'
tags='public01 public03 public04 public06 public08 aug2 aug3 sep1 public02 public05 public07'
run('convert.py '+months)
run('convert2025.py 10 11 12')
run('gold2025.py 10 11 12')
tags='prior10 prior11 prior12 '+tags+' fresh255'
run('generate.py '+tags)
run('portfolio.py '+tags)
for command in ['diagnose.py','attribution.py','confirm.py','isolate.py','touch.py public01 public03 public06','validate.py '+tags,'review.py','prior_test.py','full.py','breakout.py','session_check.py','continuous.py','dashboard.py','verify.py '+tags]:
 run(command)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files=sorted([p for p in r.iterdir() if p.suffix in ('.json','.csv','.html')])
bad=[p.name for p in files if digest(p)!=digest(src/p.name)]
print(len(files),'comparisons, differences',bad,flush=True)
assert not bad



