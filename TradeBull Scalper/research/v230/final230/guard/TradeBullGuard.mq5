// TradeBull 2.30 | Hypothetical observations only. No orders or position management.
#property strict
#property version "2.30"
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
      dailyKey="TB230G.Shadow."+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"."+IntegerToString(day);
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
 string decision;
};
Idea book[20];
int active=0;

int BitcoinSignal(double op,double hi,double lo,double cl,double prev,double fastNow,double slowNow,double oldFast,double atr,double rsi,double bias,double slope){
   if(atr<8 || atr>150 || hi<=lo || hi-lo>1.8*atr) return 0;
   int d=cl>op?1:-1;
   double tail=d>0?lo:hi;
   if(d*bias<=0 || d*slope<0.05*atr || d*(fastNow-slowNow)<0.1*atr || d*(fastNow-oldFast)<=0) return 0;
   if(d*(rsi-50)<5 || d*(rsi-50)>22 || d*(cl-tail)<0.65*(hi-lo)) return 0;
   if(d*(tail-fastNow)>0.12*atr || d*(cl-fastNow)<0.10*atr || d*(cl-fastNow)>0.9*atr) return 0;
   if(d*(cl-prev)<0.15*atr || d*(cl-op)<0.20*atr) return 0;
   return d;
}
// Gold continuation: prior pullback, closed reclaim, aligned M15 and M1 slopes.
int GoldSignal(double op,double hi,double lo,double cl,double prev,double f,double slowNow,double oldFast,double oldSlow,double atr,double rsi,double bias,double slope){
   if(atr<0.8 || atr>8 || hi<=lo || hi-lo>2*atr || cl==op) return 0;
   int d=cl>op?1:-1;
   double tail=d>0?lo:hi;
   if(d*bias<=0 || d*slope<0.03*atr || d*(cl-tail)<0.65*(hi-lo)) return 0;
   if(d*(rsi-50)<5 || d*(rsi-50)>28) return 0;
   if(d*(f-slowNow)<=0 || d*(oldFast-oldSlow)<=0 || d*(prev-oldFast)>0) return 0;
   if(d*(cl-f)<0.10*atr || d*(cl-f)>0.8*atr || d*(f-oldFast)<=0) return 0;
   return d;
}
int Momentum(int side,double op,double cl,double atr,double rsi,double f,double slowNow){
   if(side*(cl-op)>=0.45*atr && side*(rsi-50)>=10 && side*(f-slowNow)>=0.25*atr) return 1;
   return 0;
}
// 0 pass, 1 stale, 2 drift, 3 costs, 4 insufficient space.
int Gate(int isBTC,int strong,int side,double bid,double ask,double cl,double atr,double top,double bottom,double extra,long age){
   if(age<0 || age>=10000 || atr<=0 || bid<=0 || ask<bid || extra<0) return 1;
   if(MathAbs(bid-cl)>0.2*atr) return 2;
   double friction=ask-bid+extra;
   if(ask-bid>(isBTC?30.0:0.35)+0.000000001 || friction>0.18*atr) return 3;
   double room=side>0?top-bid:bid-bottom;
   if(isBTC && strong) return 0;
   if(room<0.55*atr || room<3*friction) return 4;
   if(!isBTC){
      double runway=room-0.1*atr-(side>0?ask-bid:0);
      if(runway<MathMax(2.0,MathMin(6.0,1.5*atr))) return 4;
   }
   return 0;
}
double TargetDistance(int isBTC,int strong,int d,double entry,double top,double bottom,double atr){
   if(isBTC) return MathMax(20.0,MathMin(120.0,(strong?2.5:1.75)*atr));
   double room=d>0?top-entry:entry-bottom;
   return MathMax(2.0,MathMin(9.0,MathMin(2.5*atr,room-0.1*atr)));
}
int Cooldown(int losses){
   return losses>=3?1800:0;
}
int Finish(int d,double price,double stop,double target,long age){
   if(d*(price-stop)<=0) return 1;
   if(d*(price-target)>=0) return 2;
   if(age>=900000) return 3;
   return 0;
}
double Trail(int isBTC,int d,double gain,double atr,double entry,double old,double buffer,double point){
   if(atr<=0 || gain<(isBTC?0.8:1.2)*atr) return old;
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
   if(!FileWrite(file,x.stamp,stamp,_Symbol,btc?"pullback":"continuation",x.side,x.decision,what,x.entry,x.sl,x.tp,price,x.spread*unit,x.extra*unit,x.atr,x.mfe,x.mae,(what=="SL" || what=="TP" || what=="timeout")?DoubleToString(pnl,6):"")){interrupted=true;Print("Shadow log unavailable ",GetLastError());}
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
      int why=Finish(x.side,price,x.sl,x.tp,q.time_msc-x.stamp);
      if(why==2) price=x.tp;
      double gain=x.side*(price-x.entry);
      x.mfe=MathMax(x.mfe,gain*unit);
      x.mae=MathMin(x.mae,gain*unit);
      if(why>0){
         Log(x,q.time_msc,why==1?"SL":(why==2?"TP":"timeout"),price);
         if(x.decision=="pass") Done(NormalizeDouble((gain-x.extra)*unit,2),q.time_msc);
         active--;book[i]=book[active];continue;
      }
      x.sl=Trail(btc?1:0,x.side,gain,atr,x.entry,x.sl,100*pt+x.extra,pt);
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
   string key="TB230G."+name;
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
   file=FileOpen("TB230G-"+_Symbol+".csv",FILE_READ|FILE_WRITE|FILE_SHARE_READ|FILE_CSV|FILE_ANSI,',');
   if(file==INVALID_HANDLE) return INIT_FAILED;
   if(FileSize(file)==0) FileWrite(file,"start_ms","time_ms","symbol","strategy","side","decision","event","entry","SL","TP","quote","spreadUSD","extraUSD","ATR","MFE_USD","MAE_USD","netUSD");
   FileSeek(file,0,SEEK_END);
   return EventSetTimer(2)?INIT_SUCCEEDED:INIT_FAILED;
}
void OnTimer(){
   if(!SameAccount() || !TerminalInfoInteger(TERMINAL_CONNECTED)){
      ClearIdeas("disconnect");news="unknown";lastQuery=0;
      if(ShowAnalysis) Comment("TradeBull 2.30 SHADOW | offline");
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
// Historical proxy only. Last known gap cannot predict a special holiday.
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
   int begin=btc?8:0;
   double top=bars[begin].high,bottom=bars[begin].low;
   for(int i=begin+1;i<20;i++){top=MathMax(top,bars[i].high);bottom=MathMin(bottom,bars[i].low);}
   Rail("Resistance",top,clrDeepSkyBlue);Rail("Support",bottom,clrDeepSkyBlue);
   MqlRates c=bars[20];
   int side=btc?BitcoinSignal(c.open,c.high,c.low,c.close,bars[19].close,f,l,old,atr,r,h-base,h-prev):
                GoldSignal(c.open,c.high,c.low,c.close,bars[19].close,f,l,old,oldSlow,atr,r,h-base,h-prev);
   double extra=SlippagePoints*pt+RoundTripFeeUSD/unit;
   int strong=Momentum(side,c.open,c.close,atr,r,f,l);
   int code=Gate(btc?1:0,strong,side,q.bid,q.ask,c.close,atr,top,bottom,extra,q.time_msc-bar*1000);
   string why=side==0?"waiting":Reason(code);
   if(side!=0 && code==0 && !btc && CheckNews && (news!="clear" || TimeCurrent()-lastQuery>90)) why=news=="news"?"news":"unverified_calendar";
   if(!btc && why=="pass" && NearPriorBreak(q.time)) why="session_buffer";
   if(active>=20){Print("Observation capacity reached");return;}
   if(why=="pass"){
      if(!DailyReady()) why="daily_cap";
      else if(interrupted) why="unresolved";
      else if(busy) why="occupied";
      else if(q.time<pauseUntil) why="recovery";
      else if(!GlobalVariableSet(riskPrefix+".open",q.time)) why="storage";
      else {busy=true;GlobalVariablesFlush();}
   }
   if(ShowAnalysis) Comment("TradeBull 2.30 GUARD   SHADOW ONLY   ",_Symbol,"   ",btc?"BTC pullback":"Gold continuation","\n",
       why,"   M15 ",h>base?"up":"down","   Cost USD ",DoubleToString((q.ask-q.bid+extra)*unit,3),"   Observations ",active);
   if(!side) return;
   Idea x;
   x.stamp=q.time_msc;x.side=side;x.entry=side>0?q.ask:q.bid;x.spread=q.ask-q.bid;x.atr=atr;x.extra=extra;
   x.sl=x.entry-side*MathMax(btc?15.0:1.5,MathMin(btc?80.0:6.0,1.5*atr));
   x.tp=x.entry+side*TargetDistance(btc?1:0,strong,side,x.entry,top,bottom,atr);
   x.decision=why;x.mfe=0;x.mae=-x.spread*unit;
   Log(x,lastTick,"observe",side>0?q.bid:q.ask);
   book[active]=x;active++;
   if(why=="pass"){
      Rail("Last hypothetical entry",x.entry,side>0?clrSpringGreen:clrTomato);
      Rail("Initial SL",x.sl,clrSalmon);Rail("Initial TP",x.tp,clrViolet);
   }
}
void OnDeinit(const int reason){
   EventKillTimer();
   if(file!=INVALID_HANDLE){ClearIdeas("incomplete");FileClose(file);}
   if(ShowAnalysis){ObjectsDeleteAll(0,"TB230G.");Comment("");}
   IndicatorRelease(fast);IndicatorRelease(slow);IndicatorRelease(rs);IndicatorRelease(at);IndicatorRelease(hf);IndicatorRelease(hs);
}

