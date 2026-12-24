from pathlib import Path
import csv,json
root=Path(__file__).resolve().parent
data={}
for tag in ('holdout','cut','regression'):
 with (root/(tag+'.csv')).open() as f:data[tag]=list(csv.DictReader(f))
page="""<!doctype html><html lang=en><meta charset=utf-8><title>TradeBull • 2.32</title><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{font:16px/1.55 system-ui;background:#101924;color:#eaf1f5;max-width:940px;margin:4% auto;padding:0 4%}small{letter-spacing:2px;color:#64e3ce}h1{margin:.25em 0}p{color:#bdcad8}select{font:inherit;background:#1a3040;color:white;padding:10px;border-radius:7px;border:1px solid #466174;margin:5px 4px 5px 0}section{overflow:auto;background:#162736;border-radius:15px;margin:20px 0;padding:16px}table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:10px;border-bottom:1px solid #334350}td:first-child,th:first-child{text-align:left}tr:nth-child(3) td{background:#233e50;font-weight:700}b{color:#6ee4d1}.loss{color:#ffad97}</style>
<small>TRADEBULL / OFFLINE REPLAY</small><h1>Fibonacci and previous-day levels</h1>
<p>Compare the same quote windows at 0.01 lot. All amounts are simulated USD. Each setup is replayed independently, so the branches do not add up to the combined result.</p>
<select id="set" aria-label="History"><option value="holdout">Unseen · Jul–Sep 2025</option><option value="cut">Unseen · August through 29th</option><option value="regression">Earlier tests · Oct 2025–Aug 2026</option></select>
<select id="scope" aria-label="Market"><option value="pair">Both markets</option><option>BTCUSDm</option><option>XAUUSDm</option></select>
<select id="fee" aria-label="Costs"><option value="budget">Spread + 10 points</option><option value="0">Spread only</option><option value="0.05">Spread + $0.05</option></select>
<section><table><thead><tr><th>Rules</th><th>Trades</th><th>Win rate</th><th>Net</th><th>Drawdown</th><th>Without best day</th><th>Unresolved</th></tr></thead><tbody id="rows"></tbody></table></section>
<h2>Monthly net</h2><section><table><thead><tr><th>Window</th><th>v2.30</th><th>v2.31</th><th>v2.32</th></tr></thead><tbody id="month"></tbody></table></section>
<p>The control allows qualifying EMA crosses without requiring a Fibonacci zone or prior-day rejection. All v2.32 variants check room to the opposite daily level. Drawdown uses closed trades. Unresolved trades are excluded. No entries during the last 15 minutes. Windows start on day 8. BTC quotes are absent on August 30, 2025. The shorter test removes August 30–31 for both symbols. March 2026 ends on day 29.</p>
<script>
const data=DATA,q=id=>document.getElementById(id),versions=['230','231','232','231momentum','fib','reclaim','control'],titles=['v2.30','v2.31','v2.32','v2.31 momentum','Fib only','Prior day only','EMA control'];
function cash(n){return '<b class="'+(+n<0?'loss':'')+'">'+(+n<0?'−':'')+'$'+Math.abs(n).toFixed(2)+'</b>'}
function tr(x){return '<tr>'+x.map(n=>'<td>'+n+'</td>').join('')+'</tr>'}
function draw(){
let a=data[q('set').value].filter(r=>r.scope===q('scope').value&&r.allowance===q('fee').value);
q('rows').innerHTML=versions.map((v,i)=>{let r=a.find(x=>x.window==='all'&&x.version===v);return tr([titles[i],r.trades,r.winPct?r.winPct+'%':'—',cash(r.net),cash(r.closedDD),cash(r.exBest),r.unresolved])}).join('');
q('month').innerHTML=a.filter(x=>x.version==='232'&&x.window!=='all').map(x=>tr([x.window.replace('prior','2025-').replace('public','2026-'),...versions.slice(0,3).map(v=>cash(a.find(r=>r.window===x.window&&r.version===v).net))])).join('');
}
for(const id of ['scope','fee','set'])q(id).onchange=draw;draw()
</script></html>"""
(root/'dashboard.html').write_text(page.replace('DATA',json.dumps(data)),encoding='utf8')

