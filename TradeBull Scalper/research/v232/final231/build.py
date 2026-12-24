from pathlib import Path
import shutil
r=Path(__file__).resolve().parent
old=r.parent/'final230'
src=(old/'TradeBullShadow.mq5').read_text()
src=src[:src.index('int BitcoinSignal')]+"""// Return signed setup ID. 1 = rejected extreme, 2 = momentum.
int Setup(int btcFlag,double op,double hi,double lo,double cl,double prev,double fastNow,double slowNow,double oldFast,double atr,double rsi,double bias,double slope,double top,double bottom){
   if(atr<(btcFlag?8:0.8) || atr>(btcFlag?150:8) || hi<=lo || hi-lo>2*atr || cl==op) return 0;
   int d=cl>op?1:-1;
   double tail=d>0?lo:hi;
   double edge=d>0?bottom:top;
   double wall=d>0?top:bottom;
   if(d*(cl-tail)<0.7*(hi-lo)) return 0;
   // Fade a failed sweep only after price closes back in range.
   if(d*(edge-tail)>=0.1*atr && d*(cl-edge)>=0.15*atr && d*(fastNow-cl)>=0.35*atr &&
      d*(rsi-50)<=-3 && d*slope>=-0.15*atr && d*(cl-op)>=0.15*atr) return d;
   if(d*(cl-op)<0.35*atr || d*(cl-prev)<0.2*atr || d*(rsi-50)<5 || d*(rsi-50)>27) return 0;
   if(btcFlag){
      // BTC requires an actual close outside the prior 12 bars.
      if(d*(cl-wall)<0.1*atr || d*(cl-wall)>0.7*atr || d*(fastNow-oldFast)<=0) return 0;
   }else{
      // Gold accepts either higher-timeframe direction or a rising/falling fast trend.
      if(d*bias<=0 && d*slope<=0) return 0;
      if(d*(prev-oldFast)>0 || d*(cl-fastNow)<0.1*atr || d*(cl-fastNow)>0.85*atr || d*(fastNow-slowNow)<=0) return 0;
   }
   return 2*d;
}
"""+src[src.index('// 0 pass'):]
src=src.replace('2.30','2.31').replace('TB230','TB231').replace('string decision;','string decision,setup;').replace('btc?"pullback":"continuation"','x.setup')
src=src[:src.index('   int side=btc?')]+"""   int setup=Setup(btc?1:0,c.open,c.high,c.low,c.close,bars[19].close,f,l,old,atr,r,h-base,h-prev,top,bottom);
   int side=setup>0?1:(setup<0?-1:0);
   string label=setup==0?"waiting":(MathAbs(setup)==1?"reversion":"momentum");
"""+src[src.index('   double extra=SlippagePoints'):]
src=src.replace('Momentum(side,c.open,c.close,atr,r,f,l)','MathAbs(setup)==2?1:0').replace('btc?"BTC pullback":"Gold continuation"','label').replace('x.stamp=q.time_msc','x.setup=label;x.stamp=q.time_msc')
src=src.replace('if(isBTC && strong) return 0;', '''if(isBTC && strong) return room<0?0:4;
   if(isBTC && room-(side>0?ask-bid:0)<MathMax(20.0,MathMin(120.0,1.75*atr))) return 4;''')
src=src.replace('if(ask-bid>(isBTC?', 'if(isBTC && friction>0.12*atr) return 3;\n   if(ask-bid>(isBTC?')
(r/'TradeBullShadow.mq5').write_text(src)
js=(old/'logic.cjs').read_text().replace("btc,gold,momentum","setup").replace("'BitcoinSignal','GoldSignal','Momentum'","'Setup'")
js=js[:js.index(' let side=')]+""" const id=setup(b,o,h,l,c,p,f,s,old,a,r,bi,sl,t,u);
 if(!id)return null;
 const side=Math.sign(id),strong=+(Math.abs(id)===2);
"""+js[js.index(' const gateCode='):]
(r/'logic.cjs').write_text(js)
shutil.copyfile(old/'verify.cjs',r/'verify.cjs')

