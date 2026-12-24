from pathlib import Path
import hashlib
r=Path(__file__).resolve().parent
old=r.parent/'final233'
def get(f):return (old/f).read_text(encoding='utf-8-sig').replace('2.33','2.34').replace('233','234')
def put(f,s):(r/f).write_text(s,encoding='utf8')
for f in ['logic.cjs','verify.cjs','view.py','check_view.cjs','audit.py','diagnose.py','coverage.py','convert2025.py','gold2025.py']:put(f,get(f))
for f in ['pipeline233.py','progress.py']:
 s=get(f).replace("'04'","'01'").replace("'05'","'02'").replace("'06'","'03'").replace("run('Replaying v2.32.','final232/replay232.py',*tags)","run('Replaying v2.33.','final233/sim.py',*tags)")
 put(f.replace('233','234'),s)
f='TradeBullShadow.mq5'
s=get(f)
a=s.index('   double wall=');b=s.index('   return d;',a)
s=s[:a]+'''   double extreme=d>0?bottom:top;
   double tail=d*(op-wick);
   if(d*(cl-wick)<0.7*(hi-lo) || d*(cl-op)<0.20*atr) return 0;
   if(isBTC){
      if(activity<0.80 || tail<0.35*atr || hi-lo<atr) return 0;
      if(d*(extreme-wick)<0.05*atr || d*(cl-extreme)<0.10*atr) return 0;
      if(d*(basis-cl)<0.35*atr || d*(rsi-50)>0) return 0;
   }else{
      if(activity<0.90 || d*(basis-oldBasis)<=0 || d*(fastEMA-basis)<0.25*atr) return 0;
      if(d*(prev-oldBasis)<0 || tail<0.25*atr || d*(wick-basis)>0) return 0;
      if(d*(wick-basis)<-0.75*atr || d*(cl-basis)<0.25*atr || d*(cl-basis)>atr) return 0;
   }
'''+s[b:]
s=s.replace('isBTC?300000:180000','isBTC?300000:420000').replace('isBTC?0.22:0.18','isBTC?0.16:0.12').replace('isBTC?1.65*atr:1.15*atr','isBTC?1.20*atr:1.15*atr').replace('isBTC && d*((d>0?top:bottom)-bid)>=0','isBTC && d*(bid-(d>0?bottom:top))<=0').replace('!isBTC && (d>0?top-ask:bid-bottom)','(d>0?top-ask:bid-bottom)').replace('Donchian breakout','Range reclaim').replace('Keltner pullback','EMA rejection')
put(f,s);sha=hashlib.sha256((r/f).read_bytes()).hexdigest()
s=get('sim.py').replace('de003ab0101eb29de6a5d2aff8ce158730664633d76e5a2d4592d9fb2caa5002',sha).replace('else 180000','else 420000').replace("'breakout' if b else 'pullback'","'reclaim' if b else 'rejection'").replace('inp[11 if side>0 else 12]','inp[12 if side>0 else 11]')
put('sim.py',s)
put('view.html',get('view.html').replace('Breakout level','Reclaimed level'))
put('report.py',get('report.py').replace("('final231',['230','231']),('final232',['232'])","('final231',['230']),('final233',['233'])").replace("'230','231','232','234'","'230','233','234'"))
put('protocol.md',f"""# TradeBull 2.34
Frozen source SHA256 {sha}. January through March 2025 Exness BTCUSDm and XAUUSDm, UTC day eight through month end after warmup, last 15 minutes closed to entries. No score-based changes. Compare v2.30 and v2.33 on the same quotes. Reuse previous 17 windows separately. No promotion unless both symbols positive after dropping best day and with $0.05 cost stress, at least 50 trades each and positive development evidence. No live orders.
BTC requires 80% of previous twenty-minute mean quote count, a full ATR range and rejection back through a prior extreme. Gold requires EMA trend, pullback wick and recovery with 90% activity. Cost caps 16/12 percent ATR. Holding limits five/seven minutes. Shadow size 0.01 lot. Prior versions keep original exits. Compare gold on identical new entries at three minutes in a separate diagnostic. Gaps greater than 60 seconds invalidate open paths.
""")
