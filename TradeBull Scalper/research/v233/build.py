from pathlib import Path
r=Path(__file__).resolve().parent
old=r.parent/'final231'
s=(old/'TradeBullShadow.mq5').read_text().replace('TB231','TB233').replace('2.31','2.33')
s=s[:s.index('// Return signed')]+"""// Closed one-minute candles. Current bar is never in the reference range.
int Setup(int isBTC,double op,double hi,double lo,double cl,double prev,double fastEMA,double basis,double oldBasis,double atr,double rsi,double top,double bottom,double activity){
   if(atr<=0 || hi<=lo || hi-lo>2.5*atr || cl==op || top<=bottom) return 0;
   int d=cl>op?1:-1;
   double wick=d>0?lo:hi;
   double wall=d>0?top:bottom;
   if(d*(cl-wick)<0.70*(hi-lo) || d*(basis-oldBasis)<=0 || d*(fastEMA-basis)<=0) return 0;
   if(isBTC){
      if(activity<1.5 || d*(cl-wall)<0.10*atr || d*(cl-wall)>0.85*atr) return 0;
      if(d*(cl-op)<0.55*atr || d*(rsi-50)>30) return 0;
   }else{
      if(activity<0.8 || d*(fastEMA-basis)<0.2*atr || d*(prev-oldBasis)<0) return 0;
      if(d*(wick-basis)>0.1*atr || d*(wick-basis)<-0.75*atr) return 0;
      if(d*(cl-basis)<0.25*atr || d*(cl-basis)>1.15*atr || d*(cl-op)<0.25*atr) return 0;
   }
   return d;
}
double TargetDistance(int isBTC,double atr,double friction){
   double desired=isBTC?1.65*atr:1.15*atr;
   return MathMin(isBTC?120.0:5.0,MathMax(desired,4*friction));
}
int Gate(int isBTC,int d,double bid,double ask,double cl,double atr,double top,double bottom,double extra,long age,double target){
   if(age<0 || age>=10000 || bid<=0 || ask<bid || atr<=0 || extra<0) return 1;
   if(MathAbs(bid-cl)>0.20*atr) return 2;
   double cost=ask-bid+extra;
   if(ask-bid>(isBTC?30.0:0.35)+0.000000001 || cost>(isBTC?0.22:0.18)*atr || target<4*cost) return 3;
   if(isBTC && d*((d>0?top:bottom)-bid)>=0) return 4;
   if(!isBTC && (d>0?top-ask:bid-bottom)<target) return 4;
   return 0;
}
"""+s[s.index('int Cooldown'):]
s=s.replace('int Finish(int d','int Finish(int isBTC,int d').replace('if(age>=900000)','if(age>=(isBTC?300000:180000))').replace('Finish(x.side','Finish(btc?1:0,x.side')
s=s.replace('isBTC?0.8:1.2','isBTC?0.8:0.75')
guard=(r.parent/'final230'/'guard'/'TradeBullGuard.mq5').read_text()
s=s.replace('void OnTick()',guard[guard.index('bool NearPriorBreak'):guard.index('void OnTick')]+'void OnTick()')
s=s.replace('int begin=btc?8:0;','int begin=0;')
s=s[:s.index('   int setup=Setup')]+"""   double volumeSum=0;
   for(int i=0;i<20;i++) volumeSum+=(double)bars[i].tick_volume;
   if(volumeSum<=0) return;
   double activity=20.0*(double)c.tick_volume/volumeSum;
   int side=Setup(btc?1:0,c.open,c.high,c.low,c.close,bars[19].close,f,l,oldSlow,atr,r,top,bottom,activity);
   string label=btc?"Donchian breakout":"Keltner pullback";
   if(!btc){
      Rail("EMA basis",l,clrKhaki);
      Rail("Upper channel",l+1.5*atr,clrDeepSkyBlue);
      Rail("Lower channel",l-1.5*atr,clrDeepSkyBlue);
   }
   double extra=SlippagePoints*pt+RoundTripFeeUSD/unit;
   double target=TargetDistance(btc?1:0,atr,q.ask-q.bid+extra);
   int code=Gate(btc?1:0,side,q.bid,q.ask,c.close,atr,top,bottom,extra,q.time_msc-bar*1000,target);
"""+s[s.index('   string why=side'):]
s=s.replace('TargetDistance(btc?1:0,strong,side,x.entry,top,bottom,atr)','target').replace('   if(active>=20)','   if(why=="pass" && !btc && NearPriorBreak(q.time)) why="session_buffer";\n   if(active>=20)')
s=s.replace('         Log(x,q.time_msc','''         if(x.decision=="pass"){
            Rail("Last exit",price,clrSilver);
            if(ShowAnalysis) Comment("TradeBull 2.33 SHADOW | ",_Symbol," ",x.setup," ",why==1?"SL":(why==2?"TP":"timeout")," $",DoubleToString((gain-x.extra)*unit,2));
         }
         Log(x,q.time_msc''').replace('      book[i]=x;', '''      if(x.decision=="pass" && x.sl!=book[i].sl) Rail("Stop now",x.sl,clrSalmon);
      book[i]=x;''').replace('Rail("Initial SL",x.sl','Rail("Stop now",x.sl')
s=s.replace('Rail("Last hypothetical entry"','if(ShowAnalysis) ObjectDelete(0,"TB233.Last exit");\n      Rail("Last hypothetical entry"')
(r/'TradeBullShadow.mq5').write_text(s)
js=(old/'logic.cjs').read_text().split('function decide')[0]+"""function decide(row){
 const [b,o,h,l,c,p,f,s,os,a,r,t,u,v,bid,ask,age]=row;
 const side=setup(b,o,h,l,c,p,f,s,os,a,r,t,u,v);
 if(!side)return null;
 const extra=b?0.1:0.01;
 const dist=target(b,a,ask-bid+extra);
 return [side,gate(b,side,bid,ask,c,a,t,u,extra,age,dist),dist];
}
module.exports={setup,gate,target,cooldown,finish,trail,decide};
if(require.main===module)process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(decide)));
"""
(r/'logic.cjs').write_text(js)
(r/'verify.cjs').write_text((old/'verify.cjs').read_text().replace('finish(dir','finish(b,dir'))


