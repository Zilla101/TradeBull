import time,sys,subprocess as sp
from pathlib import Path
w=Path(__file__).resolve().parent.parent
def run(stage,file,*args):
 print(stage,flush=True)
 (w/'final233/stage.txt').write_text(stage)
 sp.run([sys.executable,'-u',w/file,*args],check=True)
months=['04','05','06']
tags=['prior'+i for i in months]
for s,f in [('BTCUSDm','convert2025'),('XAUUSDm','gold2025')]:
 while not all((w/f'hold230/Exness_{s}_2025_{i}.zip').exists() for i in months):time.sleep(20)
 run('Rebuilding '+s+' candles from verified tick archives.','final233/'+f+'.py',*months)
run('Checking monthly coverage.','final233/coverage.py',*tags)
run('Replaying v2.30 and v2.31.','final231/run.py','blind233',*tags)
run('Replaying v2.32.','final232/replay232.py',*tags)
run('Testing frozen v2.33.','final233/sim.py',*tags)
run('Auditing results and comparing costs.','final233/report.py','holdout',*tags)

