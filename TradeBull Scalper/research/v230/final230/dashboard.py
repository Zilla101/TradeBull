from portfolio import *
import json
def read(name):
 with (root/(name+'.csv')).open() as f:return list(csv.DictReader(f))
data={}
for prefix in ('full_','prior_','all_','','confirm_'):
 data[prefix]=[read(prefix+'pooled'),read(prefix+'portfolioDays')]
page="""<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>TradeBull • 2.30</title>
<style>
body{background:#0b1724;color:#edf4f8;font:16px/1.5 system-ui;margin:4% auto;padding:0 4%;max-width:990px}
small,p,text{color:#a6bbcd;fill:#a6bbcd}small{letter-spacing:2px}h1{font-size:clamp(24px,4vw,46px);margin:12px 0}
select{padding:10px;background:#163046;color:white;border:1px solid #37566b;border-radius:6px;font:inherit;margin:4px}
section{background:#102235;border-radius:16px;padding:18px;margin:22px 0;overflow:auto}
svg{width:100%;min-width:590px}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{text-align:right;padding:11px;border-bottom:1px solid #243b4a;font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}
strong{color:#58e4bb}p{max-width:840px}b{margin-right:20px}a{color:#72c9ff}</style>
<small>TRADEBULL / PHASE 1 &nbsp; • &nbsp; OFFLINE REPLAY</small>
<h1>What changed in v2.30?</h1>
<p>Each line tracks cumulative closed profit in USD at 0.01 lot. Switch markets to see each symbol’s contribution under the paired risk rules.</p>
<select id="set" aria-label="Archive windows"><option value="full_">All 11 windows · Oct 2025 – Aug 2026</option><option value="prior_">Oct–Dec 2025</option><option value="all_">All eight 2026 windows</option><option value="">First five · Jan Mar Apr Jun Aug</option><option value="confirm_">Independent check · Feb May Jul</option></select>
<select id="scope" aria-label="Market"><option value="pair">Both markets</option><option>BTCUSDm</option><option>XAUUSDm</option></select>
<section><div id="legend"></div><svg viewBox="0 0 900 310" role="img" aria-label="Cumulative daily closed profit"></svg>
<table><thead><tr><th>Version</th><th>Trades</th><th>Win rate</th><th>Net</th><th>Max drawdown</th><th>Profit factor</th></tr></thead><tbody></tbody></table></section>
<p id="detail"></p>
<p>Each monthly window begins on day 8. March ends on day 29. Dates without closes for any plotted version are skipped. Drawdown uses individual closed trades. R denotes the v2.28 retest. Quotes include spread plus a modeled ten-point round trip per ticket. Gap exits are unresolved. No broker fills or news calendar simulation.</p>
<script>
const data=DATAHERE,q=s=>document.querySelector(s),money=n=>(n<0?'−':'')+'$'+Math.abs(n).toFixed(2);
function draw(){
const [metrics,days]=data[q('#set').value],scope=q('#scope').value,rows=metrics.filter(r=>r.scope===scope),d=days.filter(r=>r.scope===scope),dates=[...new Set(d.map(r=>r.UTCday))].sort(),colors=['#a1b1bf','#f29882','#be9cff','#67bdff','#58e4bb'];
const curves=rows.map(r=>{let m=new Map(d.filter(x=>x.version===r.version).map(x=>[x.UTCday,+x.net])),a=[0];for(let day of dates)a.push(a.at(-1)+(m.get(day)||0));if(Math.abs(a.at(-1)-r.net)>.001)throw Error('net mismatch');return a});
let low=Math.min(...curves.flat()),high=Math.max(...curves.flat()),x=i=>78+795*i/dates.length,y=v=>22+240*(high-v)/(high-low||1),svg='';
for(let v of [high,0,low])svg+='<text x="0" y="'+(y(v)+5)+'">'+money(v)+'</text><path stroke="#40586b" d="M78 '+y(v)+'h795"/>';
dates.forEach((day,i)=>{if(!i||dates[i-1].slice(0,7)!=day.slice(0,7))svg+='<text x="'+x(i)+'" y="297">'+['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+day.slice(5,7)-1]+'</text>'});
const name=r=>'v2.'+r.version.slice(1);
curves.forEach((a,i)=>svg+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="'+(i===4?3.5:1.7)+'" points="'+a.map((v,k)=>x(k)+','+y(v)).join(' ')+'"/>');
q('svg').innerHTML=svg;q('#legend').innerHTML=rows.map((r,i)=>'<b style="color:'+colors[i]+'">'+name(r)+'</b>').join('');
q('tbody').innerHTML=rows.map((r,i)=>'<tr style="color:'+colors[i]+'">'+[name(r),r.trades,r.winPct+'%',money(r.net),money(r.closedDD),r.PF].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');
let r=rows.at(-1);q('#detail').textContent='v2.30 had '+r.positiveDays+' profitable days out of '+r.activeDays+' active days. Removing its best day leaves '+money(r.exBest)+'.';
}
q('#scope').onchange=q('#set').onchange=draw;draw()
</script>"""
(root/'dashboard.html').write_text(page.replace('DATAHERE',json.dumps(data,separators=(',',':'))),encoding='utf8')


