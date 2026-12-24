from pathlib import Path
r=Path(__file__).resolve().parent
f=r/'view.py'
s=f.read_text()
s=s[:s.index('trades=')]+'''trades=[]
for tag in sys.argv[2:]:
 for sym in symbols:
  with np.load(r.parent/'hold230'/f'{sym}-{tag}.npz') as pack:m=pack['bars']
  for x in json.loads((r/f'{sym}-{tag}.json').read_text()):
   i=m['time'].searchsorted(x['start']//60000*60)
   assert i>=21 and m['time'][i-21]==x['start']//60000*60-1260
   x['bars']=[[float(b[k]) for k in ('open','high','low','close')] for b in m[i-21:i]]
   trades.append(x)
trades.sort(key=lambda x:x['start'])
'''+s[s.index('assert trades'):]
s=s.replace("(out/'TradeBull-2.34-replay.html')","(out/('TradeBull-2.34-'+('replay' if name=='holdout' else name)+'.html'))")
f.write_text(s)
f=r/'view.html'
s=f.read_text(encoding='utf8').replace('<svg viewBox="0 0 940 380"', '''<details open><summary style="cursor:pointer;color:#a7bbce">Before entry · 21 completed one-minute candles</summary><svg id="before" viewBox="0 0 940 170" aria-label="Entry setup"></svg><small id="why"></small></details><hr style="border:1px solid #24384b"><svg viewBox="0 0 940 380"''').replace("'chart','clock','net','info'","'chart','clock','net','info','before','why'")
s=s.replace(' draw(dur)', ''' let prices=[x.level,...x.bars.flat()],low=Math.min(...prices),high=Math.max(...prices),y=p=>150-132*(p-low)/(high-low),lev=y(x.level)
 let bars='<rect x="734" width="36" height="165" fill="#283c50"/>'
 x.bars.forEach(([o,h,l,c],i)=>{
  let xx=32+36*i,col=c>=o?'#65e0c0':'#ff9079'
  bars+='<path stroke="'+col+'" stroke-width="2" d="M'+xx+' '+y(h)+'V'+y(l)+'"/><rect fill="'+col+'" x="'+(xx-10)+'" y="'+Math.min(y(o),y(c))+'" width="20" height="'+Math.max(1,Math.abs(y(c)-y(o)))+'"/>'
 })
 $('before').innerHTML=bars+'<path stroke="#ffda80" stroke-dasharray="5 4" d="M10 '+lev+'H775"/><text x="782" y="'+(lev+5)+'" fill="#ffda80">'+x.level.toFixed(3)+'</text>'
 $('why').textContent=x.symbol[0]=='B'?'The highlighted candle crossed the prior range boundary and closed back inside.':'The highlighted candle touched the EMA and closed back in the trend direction. The gold line marks the final EMA value.'
 draw(dur)''')
f.write_text(s,encoding='utf8')
