from pathlib import Path
import json
r=Path(__file__).resolve().parent
s=(r.parent/'final234/TradeBullShadow.mq5').read_text(encoding='utf-8-sig').replace('2.34','2.35').replace('TB234','TB235')
model=json.loads((r/'models.json').read_text())
def arr(name,key):
 q=model[key]
 return 'double '+name+'[13]={'+','.join(map(str,[q['bias'],*q['weights'],q['threshold']]))+'};\n'
s=s[:s.index('int Setup(')]+arr('wb','BTCUSDm')+arr('wg','XAUUSDm')+'''
int Cooldown(int losses){return losses>=3?1800:0;}
int Finish(int d,double price,double stop,double target,long age,double best,double a,double gain){
   if(d*(price-stop)<=0) return 1;
   if(d*(price-target)>=0) return 2;
   if(age>=90000) return 3;
   if(age>=15000 && best>=0.40*a && gain<=best*0.55) return 4;
   if(age>=45000 && MathMax(best,gain)<0.20*a) return 5;
   return 0;
}
string ExitLabel(int why){return why==1?"SL":why==2?"TP":why==3?"time":why==4?"fade":"stall";}
''' +s[s.index('void Log('):]
s=s.replace('what=="timeout"','what=="time" || what=="fade" || what=="stall"').replace('why==1?"SL":(why==2?"TP":"timeout")','ExitLabel(why)').replace('Finish(btc?1:0,x.side,price,x.sl,x.tp,q.time_msc-x.stamp)','Finish(x.side,price,x.sl,x.tp,q.time_msc-x.stamp,x.mfe/unit,x.atr,x.side*(price-x.entry))')
s=s.replace('x.sl=Trail(btc?1:0,x.side,gain,atr,x.entry,x.sl,100*pt+x.extra,pt);','if(gain>=0.8*x.atr) x.sl=x.entry+x.side*MathMax(x.side*(x.sl-x.entry),MathMax(x.extra+0.03*x.atr,gain-0.65*x.atr));')
s=s[:s.index('   MqlRates bars[21]')]+'''
   long age=q.time_msc-bar*1000;
   if(age<5000 || age>=10000) return;
   MqlRates bars[60];
   if(CopyRates(_Symbol,PERIOD_M1,1,60,bars)!=60 || bars[0].time!=bar-3600 || bars[59].time!=bar-60) return;
   double opening=iOpen(_Symbol,PERIOD_M1,0);
   if(opening<=0 || iTime(_Symbol,PERIOD_M1,0)!=bar) return;
   lastBar=bar;
   MqlRates c=bars[59];
   int side=c.close>c.open?1:-1;
   int u=60-(int)((bar/60)%5),v=60-(int)((bar/60)%15);
   double f=side*(bars[u-1].close-bars[u-16].close)/atr;
   double h=side*(bars[v-1].close-bars[v-46].close)/atr;
   double body=MathAbs(c.close-c.open)/atr,wick=side>0?c.low:c.high;
   double hi=bars[39].high,lo=bars[39].low,avg=0.0,volume=0.0;
   for(int i=39;i<59;i++){
      hi=MathMax(hi,bars[i].high);lo=MathMin(lo,bars[i].low);
      volume+=(double)bars[i].tick_volume;
      if(i>=49) avg+=bars[i].close/10.0;
   }
   Rail("Resistance",hi,clrDeepSkyBlue);Rail("Support",lo,clrDeepSkyBlue);Rail("Mean",avg,clrKhaki);
   if(volume<=0 || f<=0 || h<=0 || body<0.24 || c.high-c.low>2.5*atr || side*(c.close-wick)<0.65*(c.high-c.low)) return;
   double wall=side>0?hi:lo,other=side>0?lo:hi;
   bool sweep=side*(other-wick)>0 && side*(c.close-other)>0;
   bool breakout=side*(c.close-wall)>0;
   if(!sweep && !breakout && side*(wick-avg)>0) return;
   double tick=side*(q.bid-opening)/atr;
   if(tick<0 || tick>0.35 || side*(q.bid-c.close)<-0.1*atr) return;
   double extra=SlippagePoints*pt+RoundTripFeeUSD/unit;
   double cost=q.ask-q.bid+extra,limit=MathMin(btc?110.0:4.0,MathMax(btc?15.0:1.0,1.1*atr));
   double target=MathMin(btc?180.0:6.0,1.5*atr);
   if(q.ask-q.bid>(btc?30.0:0.35) || cost>0.22*atr || cost>0.25*limit) return;
   double features[11];
   features[0]=sweep?1:0;features[1]=breakout?1:0;features[2]=MathMin(f,5.0);features[3]=MathMin(h,8.0);
   features[4]=body;features[5]=side*(c.open-wick)/atr;features[6]=side*(c.close-wall)/atr;
   features[7]=MathMin(20.0*(double)c.tick_volume/volume,3.0);features[8]=tick;features[9]=cost/atr;features[10]=(c.high-c.low)/atr;
   double score=btc?wb[0]:wg[0];
   for(int i=0;i<11;i++) score+=features[i]*(btc?wb[i+1]:wg[i+1]);
   if(score<(btc?wb[12]:wg[12])) return;
   string label=sweep?"sweep":breakout?"breakout":"continuation";
   string why="pass";
''' + s[s.index('   if(side!=0 && code==0'):].replace('side!=0 && code==0 && ','')
s=s.replace('h>base?"up":"down"','side>0?"up":"down"').replace('side*MathMax(btc?15.0:1.5,MathMin(btc?80.0:6.0,1.5*atr))','side*limit')
assert 'OrderSend' not in s and 'CTrade' not in s
(r/'TradeBullShadow.mq5').write_text(s,encoding='utf8')

