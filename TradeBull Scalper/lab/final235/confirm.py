from model import *
import subprocess as sp
tags=['blind07','blind08','blind09']
def run(stage,script,*args):
 (r/'stage.txt').write_text(stage);print(stage,flush=True)
 sp.run([sys.executable,'-u',r/script,*args],check=True)
if __name__=='__main__':
 run('Verifying frozen source and weights.','check.py')
 run('Scoring v2.30 on independent confirmation months.','../final231/run.py','confirm235',*tags)
 run('Scoring v2.34 on confirmation months.','../final234/sim.py',*tags)
 run('Scoring v2.35 on confirmation months.','engine.py',*tags)
 models=json.loads((r/'models.json').read_text())
 for tag in tags:
  for s in symbols:emit(tag,s,models[s])
 report('confirmation',tags)
 run('Testing fixed BTC 2.35 and gold 2.30 pairing.','hybrid.py')
 run('Creating confirmation replay.','view.py','confirmation',*tags)
 run('Checking combined replay.','combined.py')

