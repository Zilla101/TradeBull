import time,sys,subprocess as sp
from pathlib import Path
w=Path(__file__).resolve().parent.parent
def run(stage,file,*args):
 print(stage,flush=True)
 (w/'final234/stage.txt').write_text(stage)
 sp.run([sys.executable,'-u',w/file,*args],check=True)
months=['01','02','03']
tags=['prior'+i for i in months]
for s,f in [('BTCUSDm','convert2025'),('XAUUSDm','gold2025')]:
 while not all((w/f'hold230/Exness_{s}_2025_{i}.zip').exists() for i in months):time.sleep(20)
 run('Rebuilding '+s+' candles from verified tick archives.','final234/'+f+'.py',*months)
run('Checking monthly coverage.','final234/coverage.py',*tags)
run('Replaying v2.30 and v2.31.','final231/run.py','blind234',*tags)
run('Replaying v2.33.','final233/sim.py',*tags)
run('Testing frozen v2.34.','final234/sim.py',*tags)
run('Auditing results and comparing costs.','final234/report.py','holdout',*tags)

