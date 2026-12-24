from pathlib import Path
import json,time,datetime
w=Path(__file__).resolve().parent.parent
out=w.parent/'outputs'
(out/'TradeBull-2.35-progress.html').write_text("""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>TradeBull | Test progress</title><style>body{background:#091622;color:#edf4f9;font:17px/1.6 system-ui;max-width:720px;margin:7vh auto;padding:20px}small{color:#67dfc3;letter-spacing:2px}section{padding:22px;background:#122637;border-radius:16px;margin-bottom:15px}p{color:#adc0d0}b{float:right}a{color:#67dfc3}</style><small>TRADEBULL / 2.35 · OFFLINE</small><h1 id=h>Historical tests</h1><p id=updated>Waiting for local status file</p><section id=files></section><section id=stage></section><p>This page reads a local status file every five seconds while the research job runs. No connection to MT5. All prices and trades are historical.</p><script>
function show(x){updated.textContent='Last check '+x.time+' UTC';files.innerHTML=x.files.map(y=>y[0]+'<b>'+y[1]+'</b><br>').join('');stage.textContent=x.stage;if(x.done){clearInterval(id);stage.innerHTML+='<p><a href="TradeBull-2.35-replay.html">Open trade replay</a></p>'}}
function update(){let el=document.createElement('script');el.src='tb235.js?t='+Date.now();el.onload=()=>el.remove();document.body.append(el)}let id=setInterval(update,5000);update()</script>""",encoding='utf8')
for _ in range(6000):
 rows=[]
 for s in ('BTCUSDm','XAUUSDm'):
  for m in ('10','11','12'):
   path=w/'hold230'/f'Exness_{s}_2024_{m}.zip'
   status='Waiting'
   if path.exists():status='Downloaded'
   elif path.with_suffix('.stage').exists():status=f"{path.with_suffix('.stage').stat().st_size/1e6:.1f} MB received"
   if (w/'hold230'/f'{s}-blind{m}.npz').exists():status='Converted'
   if (w/'final235'/f'{s}-blind{m}.csv').exists():status='Replayed'
   rows.append([s[:-1]+' · 2024-'+m,status])
 status=w/'final235'/'stage.txt'
 stage=status.read_text(encoding='utf-8-sig').strip() if status.exists() else 'Reviewing the strategy library and checking data.'
 done=stage.startswith('Complete.')
 tmp=out/'tb235.tmp'
 tmp.write_text('show('+json.dumps(dict(files=rows,time=datetime.datetime.now(datetime.timezone.utc).strftime('%H:%M:%S'),stage=stage,done=done))+')')
 tmp.replace(out/'tb235.js')
 if done:break
 time.sleep(5)

