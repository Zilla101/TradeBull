from pathlib import Path
root=Path(__file__).resolve().parent
prev=root.parent/'final231'
s=(prev/'TradeBullShadow.mq5').read_text()
s=s.replace('TB231','TB232').replace('2.31','2.32')
s=s[:s.index('// Return signed')]+"""// Use only completed bars. Signed IDs distinguish zone, sweep, or both.
int Pattern(double high5,double low5,double cl,double prior,double ema,double oldEma,double trend,double hi,double lo,double pdh,double pdl,double atr){
   if(hi<=lo || pdh<=pdl || atr<=0 || trend==0) return 0;
   int d=trend>0?1:-1;
   if(d*(prior-oldEma)>0 || d*(cl-ema)<=0) return 0;
   double depth=d>0?(hi-cl)/(hi-lo):(cl-lo)/(hi-lo);
   int zone=(depth>=0.382 && depth<=0.618)?1:0;
   double edge=d>0?pdl:pdh;
   double wick=d>0?low5:high5;
   int reclaim=(d*(wick-edge)<=0.5*atr && d*(cl-edge)>0 && d*(cl-edge)<=atr)?2:0;
   return d*(zone+reclaim);
}
int Gate(int isBTC,int side,double bid,double ask,double cl,double atr,double pdh,double pdl,double extra,long age){
   if(age<0 || age>=10000 || atr<=0 || bid<=0 || ask<bid || extra<0) return 1;
   if(MathAbs(bid-cl)>0.2*atr) return 2;
   double cost=ask-bid+extra;
   if(ask-bid>(isBTC?30.0:0.35)+0.000000001 || cost>(isBTC?0.12:0.18)*atr) return 3;
   double room=side>0?pdh-ask:bid-pdl;
   if(room>=0 && room<MathMax(3*cost,0.55*atr)) return 4;
   return 0;
}
double Risk(int isBTC,double atr){
   return MathMax(isBTC?15.0:1.5,MathMin(isBTC?80.0:6.0,1.5*atr));
}
"""+s[s.index('int Cooldown'):]
s=s.replace('fast,slow,rs,at','fast,at').replace('fast<0 || slow<0 || rs<0 || at','fast<0 || at').replace('IndicatorRelease(slow);IndicatorRelease(rs);','')
s=s[:s.index('   fast=iMA')]+"""   fast=iMA(_Symbol,PERIOD_M5,9,0,MODE_EMA,PRICE_CLOSE);
   at=iATR(_Symbol,PERIOD_M5,14);
   hf=iMA(_Symbol,PERIOD_M15,9,0,MODE_EMA,PRICE_CLOSE);
   hs=iMA(_Symbol,PERIOD_M15,21,0,MODE_EMA,PRICE_CLOSE);
"""+s[s.index('   if(fast<0'):]
s=s[:s.index('   datetime bar=iTime')]+"""   datetime bar=iTime(_Symbol,PERIOD_M5,0);
   if(bar==lastBar || bar<=0 || q.time/300!=bar/300 || atr<=0 || BarsCalculated(hs)<250) return;
   MqlRates bars[5],sw[48],day[1];
   if(CopyRates(_Symbol,PERIOD_M5,1,5,bars)!=5 || bars[0].time!=bar-1500 || bars[4].time!=bar-300) return;
   if(CopyRates(_Symbol,PERIOD_M15,1,48,sw)!=48 || sw[47].time+900>bar) return;
   if(CopyRates(_Symbol,PERIOD_D1,1,1,day)!=1 || day[0].time>=bar/86400*86400) return;
   double f=Val(fast,1),old=Val(fast,2),h=Val(hf,1),base=Val(hs,1);
   if(f<=0 || old<=0 || h<=0 || base<=0 || iTime(_Symbol,PERIOD_M5,0)!=bar) return;
   lastBar=bar;
   double top=sw[0].high,bottom=sw[0].low,pdh=day[0].high,pdl=day[0].low;
   for(int i=1;i<48;i++){top=MathMax(top,sw[i].high);bottom=MathMin(bottom,sw[i].low);}
   Rail("Previous day high",pdh,clrTomato);Rail("Previous day low",pdl,clrSpringGreen);
   Rail("Swing high",top,clrDeepSkyBlue);Rail("Swing low",bottom,clrDeepSkyBlue);
   Rail("Fib 38.2",h>base?top-0.382*(top-bottom):bottom+0.382*(top-bottom),clrGold);
   Rail("Fib 61.8",h>base?top-0.618*(top-bottom):bottom+0.618*(top-bottom),clrGold);
   Rail("Fib 50",(top+bottom)*0.5,clrKhaki);
   MqlRates c=bars[4];
   int setup=Pattern(c.high,c.low,c.close,bars[3].close,f,old,h-base,top,bottom,pdh,pdl,atr);
   int side=setup>0?1:(setup<0?-1:0);
   string label=setup==0?"waiting":(MathAbs(setup)==1?"fib":(MathAbs(setup)==2?"reclaim":"both"));
   double extra=SlippagePoints*pt+RoundTripFeeUSD/unit;
   int code=Gate(btc?1:0,side,q.bid,q.ask,c.close,atr,pdh,pdl,extra,q.time_msc-bar*1000);
"""+s[s.index('   string why=side'):]
s=s.replace('side*MathMax(btc?15.0:1.5,MathMin(btc?80.0:6.0,1.5*atr))','side*Risk(btc?1:0,atr)').replace('side*TargetDistance(btc?1:0,strong,side,x.entry,top,bottom,atr)','side*2*Risk(btc?1:0,atr)')
(root/'TradeBullShadow.mq5').write_text(s)
js=(prev/'logic.cjs').read_text().split('const [setup')[0]+"""const [pattern,gate,risk,cooldown,finish,trail]=['Pattern','Gate','Risk','Cooldown','Finish','Trail'].map(get);
function decide(row){
 const [b,bid,ask,age,...args]=row;
 const id=pattern(...args);
 if(!id)return null;
 const [, ,cl,,,,,,,pdh,pdl,a]=args;
 return [id,gate(b,Math.sign(id),bid,ask,cl,a,pdh,pdl,b?0.1:0.01,age),2*risk(b,a)];
}
module.exports={pattern,gate,risk,cooldown,finish,trail,decide};
if(require.main===module)process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(decide)));
"""
(root/'logic.cjs').write_text(js.replace('[a-zA-Z]+','[a-zA-Z0-9_]+'))
(root/'verify.cjs').write_bytes((prev/'verify.cjs').read_bytes())


