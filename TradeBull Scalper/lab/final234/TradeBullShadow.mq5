// TradeBull 2.34 | Hypothetical observations only. No orders or position management.
#property strict
#property version "2.34"
input double RoundTripFeeUSD=0.0; // total for 0.01 lot, not per lot
input int SlippagePoints=10;     // total round trip
input bool ShowAnalysis=true;
input bool CheckNews=true;
bool btc;
double unit,pt;
int fast,slow,rs,at,hf,hs,file=INVALID_HANDLE;
datetime lastBar=0,lastQuery=0;
string news="unknown";
long lastTick=0;
int streak=0;
datetime pauseUntil=0,riskDay=0;
bool interrupted=false;
string dailyKey="",riskPrefix="";
double dayNet=0;
bool busy=false;
long ownerLogin=0;
string ownerServer="";
bool SameAccount(){
   return AccountInfoInteger(ACCOUNT_LOGIN)==ownerLogin && AccountInfoString(ACCOUNT_SERVER)==ownerServer;
}
bool DailyReady(){
   datetime day=TimeCurrent()/86400*86400;
   if(riskDay!=day){
      riskDay=day;streak=0;pauseUntil=0;interrupted=false;
      dailyKey="TB234.Shadow."+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"."+IntegerToString(day);
      riskPrefix=dailyKey+"."+_Symbol;
      if(GlobalVariableCheck(riskPrefix+".streak")) streak=(int)GlobalVariableGet(riskPrefix+".streak");
      if(GlobalVariableCheck(riskPrefix+".pause")) pauseUntil=(datetime)GlobalVariableGet(riskPrefix+".pause");
      if(!busy && GlobalVariableCheck(riskPrefix+".open")) interrupted=true;
      if(busy && !GlobalVariableSet(riskPrefix+".open",TimeCurrent())) interrupted=true;
   }
   dayNet=0;
   string k1=dailyKey+".BTCUSDm.pnl",k2=dailyKey+".XAUUSDm.pnl";
   if(GlobalVariableCheck(k1)) dayNet+=GlobalVariableGet(k1);
   if(GlobalVariableCheck(k2)) dayNet+=GlobalVariableGet(k2);
   if(dayNet<=-300.0) GlobalVariableSet(dailyKey+".lock",1);
   return !GlobalVariableCheck(dailyKey+".lock") && dayNet> -300.0;
}
void Done(double net,long stamp){
   busy=false;
   string name=riskPrefix+".pnl";
   double prior=GlobalVariableCheck(name)?GlobalVariableGet(name):0;
   if(!GlobalVariableSet(name,prior+net)){interrupted=true;return;}
   streak=net<0?streak+1:(net>0?0:streak);
   int wait=Cooldown(streak);
   if(wait>0){pauseUntil=(datetime)(stamp/1000+wait);streak=0;}
   if(!GlobalVariableSet(riskPrefix+".streak",streak) || !GlobalVariableSet(riskPrefix+".pause",pauseUntil)) interrupted=true;
   if(!interrupted && !GlobalVariableDel(riskPrefix+".open")) interrupted=true;
   GlobalVariablesFlush();
   DailyReady();
}
struct Idea {
 long stamp;
 int side;
 double entry,sl,tp,atr,extra,mfe,mae,spread;
 string decision,setup;
};
Idea book[20];
int active=0;

// Closed one-minute candles. Current bar is never in the reference range.
int Setup(int isBTC,double op,double hi,double lo,double cl,double prev,double fastEMA,double basis,double oldBasis,double atr,double rsi,double top,double bottom,double activity){
   if(atr<=0 || hi<=lo || hi-lo>2.5*atr || cl==op || top<=bottom) return 0;
   int d=cl>op?1:-1;
   double wick=d>0?lo:hi;
   double extreme=d>0?bottom:top;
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
   return d;
}
double TargetDistance(int isBTC,double atr,double friction){
   double desired=isBTC?1.20*atr:1.15*atr;
   return MathMin(isBTC?120.0:5.0,MathMax(desired,4*friction));
}
int Gate(int isBTC,int d,double bid,double ask,double cl,double atr,double top,double bottom,double extra,long age,double target){
   if(age<0 || age>=10000 || bid<=0 || ask<bid || atr<=0 || extra<0) return 1;
   if(MathAbs(bid-cl)>0.20*atr) return 2;
   double cost=ask-bid+extra;
   if(ask-bid>(isBTC?30.0:0.35)+0.000000001 || cost>(isBTC?0.16:0.12)*atr || target<4*cost) return 3;
   if(isBTC && d*(bid-(d>0?bottom:top))<=0) return 4;
   if((d>0?top-ask:bid-bottom)<target) return 4;
   return 0;
}
int Cooldown(int losses){
   return losses>=3?1800:0;
}
int Finish(int isBTC,int d,double price,double stop,double target,long age){
   if(d*(price-stop)<=0) return 1;
   if(d*(price-target)>=0) return 2;
   if(age>=(isBTC?300000:420000)) return 3;
   return 0;
}
double Trail(int isBTC,int d,double gain,double atr,double entry,double old,double buffer,double point){
   if(atr<=0 || gain<(isBTC?0.8:0.75)*atr) return old;
   double move=MathMax(buffer,gain-atr);
   double candidate=entry+d*move;
   if(d*(candidate-old)<point || gain-move<point) return old;
   return candidate;
}
string Reason(int code){
   if(code==1) return "stale_or_invalid";
   if(code==2) return "drift";
   if(code==3) return "cost";
   if(code==4) return "room";
   return "pass";
}
void Log(Idea &x,long stamp,string what,double price){
   double pnl=x.side*(price-x.entry)*unit-x.extra*unit;
   if(!FileWrite(file,x.stamp,stamp,_Symbol,x.setup,x.side,x.decision,what,x.entry,x.sl,x.tp,price,x.spread*unit,x.extra*unit,x.atr,x.mfe,x.mae,(what=="SL" || what=="TP" || what=="timeout")?DoubleToString(pnl,6):"")){interrupted=true;Print("Shadow log unavailable ",GetLastError());}
   FileFlush(file);
}
void ClearIdeas(string why){
   for(int i=0;i<active;i++){
      Idea x=book[i];Log(x,lastTick,why,x.entry);if(x.decision=="pass"){interrupted=true;busy=false;}
   }
   active=0;
}
void Advance(MqlTick &q,double atr){
   for(int i=active-1;i>=0;i--){
      Idea x=book[i];
      double price=x.side>0?q.bid:q.ask;
      int why=Finish(btc?1:0,x.side,price,x.sl,x.tp,q.time_msc-x.stamp);
      if(why==2) price=x.tp;
      double gain=x.side*(price-x.entry);
      x.mfe=MathMax(x.mfe,gain*unit);
      x.mae=MathMin(x.mae,gain*unit);
      if(why>0){
         if(x.decision=="pass"){
            Rail("Last exit",price,clrSilver);
            if(ShowAnalysis) Comment("TradeBull 2.34 SHADOW | ",_Symbol," ",x.setup," ",why==1?"SL":(why==2?"TP":"timeout")," $",DoubleToString((gain-x.extra)*unit,2));
         }
         Log(x,q.time_msc,why==1?"SL":(why==2?"TP":"timeout"),price);
         if(x.decision=="pass") Done(NormalizeDouble((gain-x.extra)*unit,2),q.time_msc);
         active--;book[i]=book[active];continue;
      }
      x.sl=Trail(btc?1:0,x.side,gain,atr,x.entry,x.sl,100*pt+x.extra,pt);
      if(x.decision=="pass" && x.sl!=book[i].sl) Rail("Stop now",x.sl,clrSalmon);
      book[i]=x;
   }
}
double Val(int handle,int shift){
   double v[1];
   if(CopyBuffer(handle,0,shift,1,v)!=1 || v[0]==EMPTY_VALUE || !MathIsValidNumber(v[0])) return -1;
   return v[0];
}
void Rail(string name,double price,color ink){
   if(!ShowAnalysis) return;
   string key="TB234."+name;
   if(ObjectFind(0,key)<0) ObjectCreate(0,key,OBJ_HLINE,0,0,price);
   ObjectSetDouble(0,key,OBJPROP_PRICE,price);
   ObjectSetInteger(0,key,OBJPROP_COLOR,ink);
   ObjectSetString(0,key,OBJPROP_TEXT,name);
}
int OnInit(){
   ownerLogin=AccountInfoInteger(ACCOUNT_LOGIN);ownerServer=AccountInfoString(ACCOUNT_SERVER);
   if(ownerLogin<=0 || ownerServer=="") return INIT_FAILED;
   btc=(_Symbol=="BTCUSDm");
   if((!btc && _Symbol!="XAUUSDm") || Period()!=PERIOD_M1 || RoundTripFeeUSD<0 || SlippagePoints<0) return INIT_PARAMETERS_INCORRECT;
   pt=_Point;unit=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_CONTRACT_SIZE)*0.01;
   if(MathAbs(pt-(btc?0.01:0.001))>1e-10 || MathAbs(unit-(btc?0.01:1.0))>1e-8 ||
      SymbolInfoString(_Symbol,SYMBOL_CURRENCY_PROFIT)!="USD") return INIT_FAILED;
   fast=iMA(_Symbol,PERIOD_M1,9,0,MODE_EMA,PRICE_CLOSE);slow=iMA(_Symbol,PERIOD_M1,21,0,MODE_EMA,PRICE_CLOSE);
   rs=iRSI(_Symbol,PERIOD_M1,7,PRICE_CLOSE);at=iATR(_Symbol,PERIOD_M1,14);
   hf=iMA(_Symbol,PERIOD_M15,50,0,MODE_EMA,PRICE_CLOSE);hs=iMA(_Symbol,PERIOD_M15,200,0,MODE_EMA,PRICE_CLOSE);
   if(fast<0 || slow<0 || rs<0 || at<0 || hf<0 || hs<0) return INIT_FAILED;
   file=FileOpen("TB234-"+_Symbol+".csv",FILE_READ|FILE_WRITE|FILE_SHARE_READ|FILE_CSV|FILE_ANSI,',');
   if(file==INVALID_HANDLE) return INIT_FAILED;
   if(FileSize(file)==0) FileWrite(file,"start_ms","time_ms","symbol","strategy","side","decision","event","entry","SL","TP","quote","spreadUSD","extraUSD","ATR","MFE_USD","MAE_USD","netUSD");
   FileSeek(file,0,SEEK_END);
   return EventSetTimer(2)?INIT_SUCCEEDED:INIT_FAILED;
}
void OnTimer(){
   if(!SameAccount() || !TerminalInfoInteger(TERMINAL_CONNECTED)){
      ClearIdeas("disconnect");news="unknown";lastQuery=0;
      if(ShowAnalysis) Comment("TradeBull 2.34 SHADOW | offline");
      return;
   }
   if(btc || !CheckNews || TimeCurrent()-lastQuery<60) return;
   lastQuery=TimeCurrent();
   MqlCalendarValue events[];
   int n=CalendarValueHistory(events,lastQuery-900,lastQuery+900,NULL,"USD");
   news=n<0?"unknown":"clear";
   for(int i=0;i<n;i++){
      MqlCalendarEvent ev;
      if(!CalendarEventById(events[i].event_id,ev)){news="unknown";break;}
      if(ev.importance==CALENDAR_IMPORTANCE_HIGH){news="news";break;}
   }
}
bool NearPriorBreak(datetime now){
   datetime stamps[];
   int n=CopyTime(_Symbol,PERIOD_M1,0,3000,stamps);
   if(n<2) return true;
   for(int k=n-2;k>=0;k--){
      if(stamps[k+1]-stamps[k]<=1800) continue;
      long remaining=((long)stamps[k]+60-(long)now)%86400;
      if(remaining<0) remaining+=86400;
      return remaining<=960;
   }
   return false;
}
void OnTick(){
   if(!SameAccount()){ClearIdeas("account_change");return;}
   MqlTick q;
   if(!SymbolInfoTick(_Symbol,q) || q.bid<=0 || q.ask<q.bid || !TerminalInfoInteger(TERMINAL_CONNECTED)) return;
   if(q.time_msc<lastTick) return;
   if(lastTick>0 && q.time_msc-lastTick>60000) ClearIdeas("gap");
   lastTick=q.time_msc;
   double atr=Val(at,1);
   DailyReady();
   Advance(q,atr);
   datetime bar=iTime(_Symbol,PERIOD_M1,0);
   if(bar==lastBar || bar<=0 || q.time/60!=bar/60 || atr<=0 || BarsCalculated(hs)<250) return;
   MqlRates bars[21];
   if(CopyRates(_Symbol,PERIOD_M1,1,21,bars)!=21 || bars[0].time!=bar-1260 || bars[20].time!=bar-60) return;
   double f=Val(fast,1),l=Val(slow,1),old=Val(fast,2),oldSlow=Val(slow,2),r=Val(rs,1),h=Val(hf,1),prev=Val(hf,2),base=Val(hs,1);
   if(oldSlow<=0 || f<=0 || l<=0 || old<=0 || r<0 || h<=0 || prev<=0 || base<=0 || iTime(_Symbol,PERIOD_M1,0)!=bar) return;
   lastBar=bar;
   int begin=0;
   double top=bars[begin].high,bottom=bars[begin].low;
   for(int i=begin+1;i<20;i++){top=MathMax(top,bars[i].high);bottom=MathMin(bottom,bars[i].low);}
   Rail("Resistance",top,clrDeepSkyBlue);Rail("Support",bottom,clrDeepSkyBlue);
   MqlRates c=bars[20];
   double volumeSum=0;
   for(int i=0;i<20;i++) volumeSum+=(double)bars[i].tick_volume;
   if(volumeSum<=0) return;
   double activity=20.0*(double)c.tick_volume/volumeSum;
   int side=Setup(btc?1:0,c.open,c.high,c.low,c.close,bars[19].close,f,l,oldSlow,atr,r,top,bottom,activity);
   string label=btc?"Range reclaim":"EMA rejection";
   if(!btc){
      Rail("EMA basis",l,clrKhaki);
      Rail("Upper channel",l+1.5*atr,clrDeepSkyBlue);
      Rail("Lower channel",l-1.5*atr,clrDeepSkyBlue);
   }
   double extra=SlippagePoints*pt+RoundTripFeeUSD/unit;
   double target=TargetDistance(btc?1:0,atr,q.ask-q.bid+extra);
   int code=Gate(btc?1:0,side,q.bid,q.ask,c.close,atr,top,bottom,extra,q.time_msc-bar*1000,target);
   string why=side==0?"waiting":Reason(code);
   if(side!=0 && code==0 && !btc && CheckNews && (news!="clear" || TimeCurrent()-lastQuery>90)) why=news=="news"?"news":"unverified_calendar";
   if(why=="pass" && !btc && NearPriorBreak(q.time)) why="session_buffer";
   if(active>=20){Print("Observation capacity reached");return;}
   if(why=="pass"){
      if(!DailyReady()) why="daily_cap";
      else if(interrupted) why="unresolved";
      else if(busy) why="occupied";
      else if(q.time<pauseUntil) why="recovery";
      else if(!GlobalVariableSet(riskPrefix+".open",q.time)) why="storage";
      else {busy=true;GlobalVariablesFlush();}
   }
   if(ShowAnalysis) Comment("TradeBull 2.34   SHADOW ONLY   ",_Symbol,"   ",label,"\n",
       why,"   M15 ",h>base?"up":"down","   Cost USD ",DoubleToString((q.ask-q.bid+extra)*unit,3),"   Observations ",active);
   if(!side) return;
   Idea x;
   x.setup=label;x.stamp=q.time_msc;x.side=side;x.entry=side>0?q.ask:q.bid;x.spread=q.ask-q.bid;x.atr=atr;x.extra=extra;
   x.sl=x.entry-side*MathMax(btc?15.0:1.5,MathMin(btc?80.0:6.0,1.5*atr));
   x.tp=x.entry+side*target;
   x.decision=why;x.mfe=0;x.mae=-x.spread*unit;
   Log(x,lastTick,"observe",side>0?q.bid:q.ask);
   book[active]=x;active++;
   if(why=="pass"){
      if(ShowAnalysis) ObjectDelete(0,"TB234.Last exit");
      Rail("Last hypothetical entry",x.entry,side>0?clrSpringGreen:clrTomato);
      Rail("Stop now",x.sl,clrSalmon);Rail("Initial TP",x.tp,clrViolet);
   }
}
void OnDeinit(const int reason){
   EventKillTimer();
   if(file!=INVALID_HANDLE){ClearIdeas("incomplete");FileClose(file);}
   if(ShowAnalysis){ObjectsDeleteAll(0,"TB234.");Comment("");}
   IndicatorRelease(fast);IndicatorRelease(slow);IndicatorRelease(rs);IndicatorRelease(at);IndicatorRelease(hf);IndicatorRelease(hs);
}

