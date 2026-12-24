from pathlib import Path
import sys,subprocess as sp
r=Path(__file__).resolve().parent
tags=['blind10','blind11','blind12']
def run(stage,file,*args):
 print(stage,flush=True)
 (r/'stage.txt').write_text(stage)
 sp.run([sys.executable,'-u',r/file,*args],check=True)
run('Checking the frozen model.','check.py')
run('Checking market coverage.','coverage.py',*tags)
run('Scoring v2.30 with the historical baseline harness.','../final231/run.py','blind235',*tags)
run('Replaying v2.34 on the same quotes.','../final234/sim.py',*tags)
run('Evaluating trend, liquidity and adaptive exits.','engine.py',*tags)
run('Computing model rankings and comparing trading costs.','model.py','holdout')
run('Testing positive expected net return thresholds.','extra.py','holdout')
run('Reconciling trades with archived quotes.','audit.py',*tags)
run('Checking entry quality.','quality.py',*tags)
run('Building replay.','view.py','holdout',*tags)
