//+------------------------------------------------------------------+
//| TradeBullScalper.mq5 |
//| Low-latency MQL5 scalper - BTCUSD / XAUUSD only. Tick-driven. |
//| Stage 1+2+3: Shield + HTF bias + ATR BE/trail + session/news/vol. Default DRY RUN. |
//+------------------------------------------------------------------+
#property copyright "TradeBull"
#property version   "2.28"
#property strict

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>

CTrade trade;
CPositionInfo pos;

enum ENUM_TRADE_MODE { MODE_DRYRUN=0, MODE_DEMO_PAPER=1, MODE_LIVE=2 };

input group "=== General ==="
input ENUM_TRADE_MODE InpTradeMode = MODE_DRYRUN;
input bool InpQualityEntries = true;
input bool InpScaleLab = true;
input bool InpChartLevels = true;
input long InpMagicBase = 20261211;
input double InpRiskPercent = 0.5;
input double InpFixedLot = 0.01;
input int InpMaxSpreadPoints = 0;
input int InpMaxHoldSec = 900;
input int InpCooldownSec = 30;
input ulong InpDeviationPoints = 20;
input bool InpLiveArmed = false;

input group "=== Shield ==="
input double InpMaxDailyLossPct = 3.0;
input int InpMaxConsecLosses = 3;
input int InpMaxPositionsSymbol = 1;
input int InpMaxPositionsAccount = 2;

input group "=== Signal M1 ==="
input int InpFastEMA = 9;
input int InpSlowEMA = 21;
input int InpRSIPeriod = 7;
input double InpRSIBuyMin = 55.0;
input double InpRSISellMax = 45.0;
// Optional demo/dry-run preview. Live execution stays on closed candles.
input bool InpBTCPullback = false; // demo and dry-run only
input bool InpGoldBrokerHours = true; // demo and dry-run only
input bool InpEarlyCross = false;
input bool InpRequireCross = true;

input group "=== Exits points ==="
input int InpTPPointsBTC = 3000;
input int InpSLPointsBTC = 2500;
input int InpTPPointsXAU = 300;
input int InpSLPointsXAU = 250;
input int InpTrailStart = 0;
input int InpTrailStep = 0;

input group "=== Stage2 HTF Bias ==="
input bool InpUseBiasFilter = true;
input ENUM_TIMEFRAMES InpBiasTF = PERIOD_M15;
input int InpBiasFastEMA = 50;
input int InpBiasSlowEMA = 200;
input double InpBiasMinSlopeATR = 0.05;

input group "=== Stage2 ATR Exits ==="
input int InpATRMode = 1;
input int InpATRPeriod = 14;
input double InpSL_ATR_Mult = 1.5;
input double InpTP_ATR_Mult = 2.0;
input int InpSLMinPoints = 1500;
input int InpSLMaxPoints = 8000;
input int InpTPMinPoints = 2000;
input int InpTPMaxPoints = 12000;
input int InpSLMinPointsXAU = 150;
input int InpSLMaxPointsXAU = 600;
input int InpTPMinPointsXAU = 200;
input int InpTPMaxPointsXAU = 900;
input bool InpUseBE = true;
input double InpBE_ATR_Mult = 0.8;
input int InpBEBufferPoints = 100;
input int InpBEBufferPointsXAU = 10;
input bool InpUseTrail = true;
input double InpTrail_ATR_Mult = 1.0;

input group "=== Stage2 Session News XAU ==="
input int InpXAUStartHour = 8;
input int InpXAUEndHour = 21;
input bool InpUseNewsFilter = true;
input int InpNewsBlackoutMins = 15;
input string InpNewsCurrencies = "USD";

input group "=== Stage2 Volatility ==="
input int InpBTCMinATRPoints = 800;
input int InpBTCMaxATRPoints = 15000;
input int InpXAUMinATRPoints = 80;
input int InpXAUMaxATRPoints = 800;

input group "=== Phase1 Risk & Execution Hardening ==="
input double InpDDDefensivePct = 1.5;    // Daily DD % entering DEFENSIVE mode (risk cut, stricter entries)
input double InpDDShutdownPct = 3.0;     // Daily DD % triggering DAILY SHUTDOWN (flatten + lockout)
input int    InpSendRetries = 1;         // Re-send attempts after revalidation (0 or 1 only)
input bool   InpCostAwareBE = true;      // Executable bid/ask already accounts for spread
input int    InpSlippageBudget = 10;     // Assumed slippage budget in points (cost math)

int hFastEMA=INVALID_HANDLE,hSlowEMA=INVALID_HANDLE,hRSI=INVALID_HANDLE;
int hBiasFast=INVALID_HANDLE,hBiasSlow=INVALID_HANDLE,hATR=INVALID_HANDLE;
long g_magic=0;
bool g_isBTC=false;
datetime g_lastBarTime=0,g_lastCloseTime=0,g_lastSignalBar=0;
double g_fastPrev=0,g_slowPrev=0,g_fastNow=0,g_slowNow=0,g_rsiNow=50;
bool g_havePrev=false;
double g_atrM1=0;
double g_biasFast1=0,g_biasFast2=0,g_biasSlow1=0,g_biasSlow2=0;
datetime g_lastHTFBar=0,g_lastNewsQuery=0;
bool g_newsOk=true;

// Exact plain and Exness Standard names only. A shared prefix is insufficient.
int Instrument(string symbol){
   if(symbol=="BTCUSD" || symbol=="BTCUSDm") return 1;
   if(symbol=="XAUUSD" || symbol=="XAUUSDm") return 2;
   return 0;
}
bool IsAllowedSymbol(const string sym,bool &isBTC){
   int kind=Instrument(sym);
   isBTC=(kind==1);
   return kind!=0;
}
long SymbolMagic(const bool isBTC){return InpMagicBase*10+(isBTC?1:2);}
int TPPoints(){return g_isBTC?InpTPPointsBTC:InpTPPointsXAU;}
int SLPoints(){return g_isBTC?InpSLPointsBTC:InpSLPointsXAU;}
int MaxSpread(){return InpMaxSpreadPoints>0?InpMaxSpreadPoints:(g_isBTC?3000:35);}
int MinATRPoints(){return g_isBTC?InpBTCMinATRPoints:InpXAUMinATRPoints;}
int MaxATRPoints(){return g_isBTC?InpBTCMaxATRPoints:InpXAUMaxATRPoints;}

// Terminal-local coordination. Exclusive file handle is released even on EA unload.
string scope,day,guard;
bool halted=true,defensive=false,shutdown=false,historyDirty=true;
datetime lastScan=0;
input double InpExitCostPerLot=0; // account currency, zero estimates from entry
input int InpDefensiveCooldownSec=60;

bool Owned(long magic,string symbol){
   int kind=Instrument(symbol);
   return kind!=0 && magic==SymbolMagic(kind==1);
}
string Namespace(){
   string server=AccountInfoString(ACCOUNT_SERVER);
   uint h=2166136261;
   for(int i=0;i<StringLen(server);i++) h=(h^StringGetCharacter(server,i))*16777619;
   return StringFormat("TB3.%08X.%I64d.%I64d.",h,AccountInfoInteger(ACCOUNT_LOGIN),InpMagicBase);
}
bool Persist(string key,double value){
   if(GlobalVariableSet(key,value)==0){Print("Risk state write failed ",key);return false;}
   GlobalVariablesFlush();
   return true;
}
double Drawdown(double base,double equity){
   return base>0 ? 100.0*(base-equity)/base : 100.0;
}
bool IsOpenId(long id){
   for(int i=PositionsTotal()-1;i>=0;i--)
      if(PositionGetTicket(i)>0 && PositionGetInteger(POSITION_IDENTIFIER)==id) return true;
   return false;
}
// Rebuild in chronological final-exit order. Include opening fees and partial exits.
double todayNet=0;
bool Rebuild(datetime midnight,datetime now){
   if(!HistorySelect(midnight-86400,now)) return false;
   long ids[];
   int n=0;
   datetime closed=0;
   for(int i=HistoryDealsTotal()-1;i>=0;i--){
      ulong t=HistoryDealGetTicket(i);
      if(!t) return false;
      long e=HistoryDealGetInteger(t,DEAL_ENTRY);
      if(e!=DEAL_ENTRY_OUT && e!=DEAL_ENTRY_OUT_BY && e!=DEAL_ENTRY_INOUT) continue;
      long id=HistoryDealGetInteger(t,DEAL_POSITION_ID);
      if(id<=0) continue;
      bool seen=false;
      for(int j=0;j<n;j++) if(ids[j]==id){seen=true;break;}
      if(!seen){ArrayResize(ids,n+1);ids[n++]=id;}
   }
   int streak=0;double realized=0;
   for(int i=n-1;i>=0;i--){
      if(IsOpenId(ids[i])) continue;
      if(!HistorySelectByPosition(ids[i]) || HistoryDealsTotal()==0) return false;
      ulong first=HistoryDealGetTicket(0);
      if(!first) return false;
      long magic=HistoryDealGetInteger(first,DEAL_MAGIC);
      if(!Owned(magic,HistoryDealGetString(first,DEAL_SYMBOL))) continue;
      double net=0;
      datetime stamp=0;
      for(int j=0;j<HistoryDealsTotal();j++){
         ulong d=HistoryDealGetTicket(j);
         if(!d) return false;
         net+=HistoryDealGetDouble(d,DEAL_PROFIT)+HistoryDealGetDouble(d,DEAL_SWAP)
             +HistoryDealGetDouble(d,DEAL_COMMISSION)+HistoryDealGetDouble(d,DEAL_FEE);
         stamp=(datetime)HistoryDealGetInteger(d,DEAL_TIME);
      }
      if(magic==g_magic && HistoryDealGetString(first,DEAL_SYMBOL)==_Symbol && stamp>closed) closed=stamp;
      if(stamp<midnight) continue;
      realized+=net;
      streak=NextStreak(streak,net);
      if(streak>=InpMaxConsecLosses && !GlobalVariableCheck(day+"L") && !Persist(day+"L",1)) return false;
   }
   todayNet=realized;g_lastCloseTime=closed;
   historyDirty=false;
   lastScan=now;
   return true;
}
int NextStreak(int old,double pnl){return pnl<0 ? old+1 : (pnl>0 ? 0 : old);}
bool Confirmed(bool sent,uint rc){return sent && rc==TRADE_RETCODE_DONE;}
void CloseOwned(ulong ticket){
   if(!ExecutionAllowed() || !PositionSelectByTicket(ticket)) return;
   string s=PositionGetString(POSITION_SYMBOL);
   if(!Owned(PositionGetInteger(POSITION_MAGIC),s)) return;
   if(!trade.SetTypeFillingBySymbol(s)) return;
   trade.SetExpertMagicNumber(PositionGetInteger(POSITION_MAGIC));
   bool sent=trade.PositionClose(ticket);
   trade.SetExpertMagicNumber(g_magic);
   if(!Confirmed(sent,trade.ResultRetcode()) || PositionSelectByTicket(ticket))
      Print("Close unresolved ",ticket," ",trade.ResultRetcodeDescription());
   historyDirty=true;
}
void Flatten(){
   if(!ExecutionAllowed()) return;
   for(int i=OrdersTotal()-1;i>=0;i--){
      ulong t=OrderGetTicket(i);
      if(!t || !Owned(OrderGetInteger(ORDER_MAGIC),OrderGetString(ORDER_SYMBOL)) || OrderGetInteger(ORDER_TYPE)<ORDER_TYPE_BUY_LIMIT) continue;
      bool sent=trade.OrderDelete(t);
      if(!Confirmed(sent,trade.ResultRetcode())) Print("Cancel unresolved ",t);
   }
   for(int i=PositionsTotal()-1;i>=0;i--){
      ulong t=PositionGetTicket(i);
      if(t && Owned(PositionGetInteger(POSITION_MAGIC),PositionGetString(POSITION_SYMBOL))) CloseOwned(t);
   }
}
bool Shield(bool beforeEntry){
   halted=true;
   datetime now=TimeCurrent();
   if(now<=0 || scope!=Namespace() || !TerminalInfoInteger(TERMINAL_CONNECTED) ||
      AccountInfoInteger(ACCOUNT_LOGIN)<=0 || AccountInfoString(ACCOUNT_SERVER)=="") return false;
   datetime midnight=now-now%86400;
   string key=scope+IntegerToString(midnight/86400)+".";
   if(key!=day){day=key;historyDirty=true;shutdown=false;}
   double equity=AccountInfoDouble(ACCOUNT_EQUITY),base=0;
   if(GlobalVariableCheck(day+"B")){
      if(!GlobalVariableGet(day+"B",base) || base<=0) return false;
   }else{
      if(equity<=0 || !Persist(day+"B",equity)) return false;
      base=equity;
   }
   double dd=Drawdown(base,equity);
   defensive=dd>=InpDDDefensivePct;
   shutdown=shutdown || GlobalVariableCheck(day+"S") || dd>=MathMin(InpDDShutdownPct,InpMaxDailyLossPct);
   if(shutdown){
      if(!GlobalVariableCheck(day+"S")) Persist(day+"S",1);
      Flatten();
      return false;
   }
   // A history outage must block entries without disabling protective exits.
   if((beforeEntry || historyDirty || now-lastScan>=30) && !Rebuild(midnight,now)) return true;
   halted=GlobalVariableCheck(day+"L") || GlobalVariableCheck(scope+"Pending");
   return true;
}
void OnTradeTransaction(const MqlTradeTransaction &tx,const MqlTradeRequest &request,const MqlTradeResult &result){
   historyDirty=true;
}
double LotFloor(double raw,double step,double minimum,double maximum){
   if(step<=0 || minimum<=0 || maximum<minimum || raw<minimum) return 0;
   double limit=MathMin(raw,maximum);
   double v=NormalizeDouble(MathFloor(limit/step+1e-10)*step,8);
   if(v<minimum || v>limit+1e-10 || MathAbs(v/step-MathRound(v/step))>1e-7) return 0;
   return v;
}
double CalcLot(ENUM_ORDER_TYPE type,double sl,double entry){
   double loss=0;
   if(!OrderCalcProfit(type,_Symbol,1.0,entry,sl,loss) || loss>=0) return 0;
   double funds=MathMin(AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY));
   double raw=funds*InpRiskPercent/100.0/(-loss);
   if(InpFixedLot>0) raw=MathMin(raw,InpFixedLot);
   if(defensive) raw*=0.5;
   return LotFloor(raw,SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP),SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN),SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX));
}
bool ExecutionAllowed()
{
  if(InpTradeMode==MODE_DRYRUN) return false;
   if(InpTradeMode==MODE_DEMO_PAPER) return AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_DEMO;
  if(!InpLiveArmed){Print("LIVE blocked: not armed");return false;}
  return true;
}

int OnInit()
{
  if(InpQualityEntries && (!InpScaleLab || !InpUseBiasFilter || InpBiasTF!=PERIOD_M15)) return INIT_PARAMETERS_INCORRECT;
  if(InpScaleLab && (InpTradeMode==MODE_LIVE || Period()!=PERIOD_M1 || InpFixedLot!=0.01 ||
     InpMaxPositionsSymbol>3 || InpMaxPositionsAccount>6 ||
     (_Symbol!="BTCUSDm" && _Symbol!="XAUUSDm"))) return INIT_PARAMETERS_INCORRECT;
  if(!InpScaleLab && (InpMaxPositionsSymbol>1 || InpMaxPositionsAccount>2)) return INIT_PARAMETERS_INCORRECT;
  if(!IsAllowedSymbol(_Symbol,g_isBTC)){Print("Rejected symbol ",_Symbol);return INIT_FAILED;}
  g_magic=SymbolMagic(g_isBTC);
  if(InpMagicBase<=0 || InpMagicBase>900000000000000000 || InpDDDefensivePct<=0 ||
     InpDDDefensivePct>=MathMin(InpDDShutdownPct,InpMaxDailyLossPct) ||
     InpRiskPercent<=0 || InpRiskPercent>100 || InpFixedLot<0 || InpMaxConsecLosses<1 ||
     InpSendRetries<0 || InpSendRetries>1 || InpSlippageBudget<0 || InpExitCostPerLot<0 ||
     InpCooldownSec<0 || InpDefensiveCooldownSec<1 || InpMaxPositionsSymbol<1 ||
     InpMaxPositionsAccount<1 || InpMaxHoldSec<0) return INIT_PARAMETERS_INCORRECT;
  scope=Namespace();
  guard=scope+"lock";
  if(!EventSetTimer(1)) return INIT_FAILED;
  hFastEMA=iMA(_Symbol,PERIOD_M1,InpFastEMA,0,MODE_EMA,PRICE_CLOSE);
  hSlowEMA=iMA(_Symbol,PERIOD_M1,InpSlowEMA,0,MODE_EMA,PRICE_CLOSE);
  hRSI=iRSI(_Symbol,PERIOD_M1,InpRSIPeriod,PRICE_CLOSE);
  hBiasFast=iMA(_Symbol,InpBiasTF,InpBiasFastEMA,0,MODE_EMA,PRICE_CLOSE);
  hBiasSlow=iMA(_Symbol,InpBiasTF,InpBiasSlowEMA,0,MODE_EMA,PRICE_CLOSE);
  hATR=iATR(_Symbol,PERIOD_M1,InpATRPeriod);
  if(hFastEMA==INVALID_HANDLE||hSlowEMA==INVALID_HANDLE||hRSI==INVALID_HANDLE||hBiasFast==INVALID_HANDLE||hBiasSlow==INVALID_HANDLE||hATR==INVALID_HANDLE){Print("Indicator handle fail: ",GetLastError());return INIT_FAILED;}
  trade.SetExpertMagicNumber(g_magic);
  trade.SetDeviationInPoints(InpDeviationPoints);
  trade.SetTypeFillingBySymbol(_Symbol);
  if(MQLInfoInteger(MQL_TRADE_ALLOWED)==0) Print("WARNING: Algo Trading disabled.");
  PrintFormat("TradeBullScalper ready: %s BTC=%s magic=%lld mode=%s armed=%s",_Symbol,(g_isBTC?"yes":"no"),g_magic,(InpTradeMode==MODE_DRYRUN?"DRYRUN":InpTradeMode==MODE_DEMO_PAPER?"DEMO_PAPER":"LIVE"),(InpLiveArmed?"yes":"no"));
  return INIT_SUCCEEDED;
}
void OnDeinit(const int reason)
{
  EventKillTimer();
  ObjectsDeleteAll(0,"TB228.");
  if(hFastEMA!=INVALID_HANDLE) IndicatorRelease(hFastEMA);
  if(hSlowEMA!=INVALID_HANDLE) IndicatorRelease(hSlowEMA);
  if(hRSI!=INVALID_HANDLE) IndicatorRelease(hRSI);
  if(hBiasFast!=INVALID_HANDLE) IndicatorRelease(hBiasFast);
  if(hBiasSlow!=INVALID_HANDLE) IndicatorRelease(hBiasSlow);
  if(hATR!=INVALID_HANDLE) IndicatorRelease(hATR);
}

bool RefreshIndicators()
{
double fastArr[],slowArr[],rsiArr[],atrArr[];
ArraySetAsSeries(fastArr,true); ArraySetAsSeries(slowArr,true); ArraySetAsSeries(rsiArr,true); ArraySetAsSeries(atrArr,true);
if(CopyBuffer(hFastEMA,0,1,2,fastArr)<2) return false;
if(CopyBuffer(hSlowEMA,0,1,2,slowArr)<2) return false;
if(CopyBuffer(hRSI,0,1,1,rsiArr)<1) return false;
if(CopyBuffer(hATR,0,1,1,atrArr)<1) return false;
g_fastNow=fastArr[0]; g_slowNow=slowArr[0]; g_rsiNow=rsiArr[0]; g_atrM1=atrArr[0];
g_fastPrev=fastArr[1]; g_slowPrev=slowArr[1]; g_havePrev=true;
datetime htfBar=iTime(_Symbol,InpBiasTF,0);
if(InpUseBiasFilter && !htfBar) return false;
if(InpUseBiasFilter && htfBar!=g_lastHTFBar)
{

double bf[],bs[];
ArraySetAsSeries(bf,true); ArraySetAsSeries(bs,true);
if(CopyBuffer(hBiasFast,0,1,2,bf)>=2 && CopyBuffer(hBiasSlow,0,1,2,bs)>=2)
{
if(!Valid(bf[0])||!Valid(bf[1])||!Valid(bs[0])||!Valid(bs[1])) return false;
g_lastHTFBar=htfBar;
g_biasFast1=bf[0]; g_biasFast2=bf[1];
g_biasSlow1=bs[0]; g_biasSlow2=bs[1];
}else return false;
}
return Valid(g_fastNow)&&Valid(g_fastPrev)&&Valid(g_slowNow)&&Valid(g_slowPrev)&&Valid(g_atrM1)&&g_rsiNow>=0&&g_rsiNow<=100;
}
bool Valid(double v){return MathIsValidNumber(v)&&v>0&&v!=EMPTY_VALUE;}
int CountMyPositions()
{
   int count=0;
   for(int i=PositionsTotal()-1;i>=0;i--){
      if(!pos.SelectByIndex(i)) return InpMaxPositionsSymbol;
      if(pos.Symbol()==_Symbol && pos.Magic()==g_magic) count++;
   }
   return count;
}
double CalcSLTPDistance(bool isTP)
{
  double atr=g_atrM1;
  double mult=isTP?InpTP_ATR_Mult:InpSL_ATR_Mult;
  double minPts,maxPts;
 if(g_isBTC){minPts=isTP?InpTPMinPoints:InpSLMinPoints; maxPts=isTP?InpTPMaxPoints:InpSLMaxPoints;}
 else{minPts=isTP?InpTPMinPointsXAU:InpSLMinPointsXAU; maxPts=isTP?InpTPMaxPointsXAU:InpSLMaxPointsXAU;}
  if(InpATRMode==1 && atr>0)
  {
    double dist=atr*mult;
    double minD=minPts*_Point,maxD=maxPts*_Point;
    dist=MathMax(minD,MathMin(maxD,dist));
    return dist;
  }
  int pts=isTP?TPPoints():SLPoints();
  return pts*_Point;
}

bool BiasOK(bool isBuy)
{
  if(!InpUseBiasFilter) return true;
  if(g_biasFast1==0||g_biasSlow1==0) return false;
  bool longBias=(g_biasFast1>g_biasSlow1);
  bool shortBias=(g_biasFast1<g_biasSlow1);
  if(isBuy && !longBias) return false;
  if(!isBuy && !shortBias) return false;
  double slope=g_biasFast1-g_biasFast2;
  double atrNorm=(g_atrM1>0?g_atrM1:1.0);
  double slopeATR=MathAbs(slope)/atrNorm;
  if(slopeATR<InpBiasMinSlopeATR) return false;
  if(isBuy && slope<=0) return false;
  if(!isBuy && slope>=0) return false;
  return true;
}

// Session intervals are half-open in broker server time. Check overnight tails too.
bool InsideSession(long second,long begin,long finish,bool yesterday){
   if(finish<begin) finish+=86400;
   if(yesterday) second+=86400;
   return second>=begin && second<finish;
}
bool BrokerGoldOpen(){
   if(SymbolInfoInteger(_Symbol,SYMBOL_TRADE_MODE)!=SYMBOL_TRADE_MODE_FULL) return false;
   datetime now=TimeCurrent();
   MqlDateTime parts;
   if(!TimeToStruct(now,parts)) return false;
   for(int offset=0;offset<=1;offset++){
      ENUM_DAY_OF_WEEK dow=(ENUM_DAY_OF_WEEK)((parts.day_of_week+7-offset)%7);
      datetime begin,finish;
      for(uint i=0;SymbolInfoSessionTrade(_Symbol,dow,i,begin,finish);i++){
         if(InsideSession(now%86400,begin,finish,offset==1)) return true;
      }
   }
   return false;
}
bool SessionOK()
{
  if(g_isBTC) return true;
  if(InpGoldBrokerHours && InpTradeMode!=MODE_LIVE) return BrokerGoldOpen();
  MqlDateTime dt; TimeToStruct(TimeCurrent(),dt);
  int h=dt.hour;
  if(InpXAUEndHour>InpXAUStartHour) return (h>=InpXAUStartHour && h<InpXAUEndHour);
  return (h>=InpXAUStartHour || h<InpXAUEndHour);
}

bool fetchNews=false;
// Only inspect cached state while holding the account lock.
bool CalendarReady(){
   if(g_isBTC || !InpUseNewsFilter) return true;
   if(g_lastNewsQuery<=0 || TimeCurrent()<g_lastNewsQuery || TimeCurrent()-g_lastNewsQuery>=60){
      fetchNews=true;
      return false;
   }
   return g_newsOk;
}
bool NewsBlackout()
{
  if(g_isBTC) return false;
  if(!InpUseNewsFilter) return false;
  g_lastNewsQuery=TimeCurrent();
  g_newsOk=true;
  MqlCalendarValue vals[];
  datetime from=TimeCurrent()-86400,to=TimeCurrent()+86400;
  int n=CalendarValueHistory(vals,from,to);
  if(n<0){g_newsOk=false;Print("Calendar unavailable. XAU entries paused.");return true;}
  if(n==0) return false;
  for(int i=0;i<n;i++)
  {
    MqlCalendarEvent ev;
    if(!CalendarEventById(vals[i].event_id,ev)){g_newsOk=false;return true;}
    MqlCalendarCountry cty;
    if(!CalendarCountryById(ev.country_id,cty)){g_newsOk=false;return true;}
    if(StringFind(InpNewsCurrencies,cty.currency)<0) continue;
    if(ev.importance<CALENDAR_IMPORTANCE_HIGH) continue;
    datetime et=vals[i].time;
    if(MathAbs((double)(TimeCurrent()-et))<=InpNewsBlackoutMins*60){g_newsOk=false;break;}
  }
  return !g_newsOk;
}

bool VolatilityOK()
{
  if(g_atrM1<=0) return true;
  double atrPts=g_atrM1/_Point;
  if(atrPts<MinATRPoints()||atrPts>MaxATRPoints()) return false;
  return true;
}
bool Signal(bool buy,bool strict,double rsi,double buyMin,double sellMax){
   double extra=strict?5:0;
   return buy ? rsi>=buyMin+extra : rsi<=sellMax-extra;
}
bool Retryable(uint rc){
   return rc==TRADE_RETCODE_REQUOTE || rc==TRADE_RETCODE_PRICE_CHANGED || rc==TRADE_RETCODE_PRICE_OFF;
}
double Grid(double p,bool up){
   double tick=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(tick<=0) return 0;
   return NormalizeDouble((up?MathCeil(p/tick-1e-8):MathFloor(p/tick+1e-8))*tick,_Digits);
}
bool earlyAttempt=false,offline=false;
datetime previewBar=0,usedBar=0;
long previewStart=0,lastPreview=0;
int previewSide=0;
void ResetPreview(){
   previewStart=0;lastPreview=0;previewSide=0;
}
bool StablePreview(datetime bar,long ms,int side){
   if(side==0 || ms<bar*1000+30000 || ms>=bar*1000+60000){
      ResetPreview();return false;
   }
   if(previewBar!=bar || side!=previewSide || ms<lastPreview || ms-lastPreview>5000){
      previewStart=ms;previewSide=side;previewBar=bar;
   }
   lastPreview=ms;
   return ms-previewStart>=3000;
}
int EarlySide(){
   MqlTick t;
   double r[1];
   if(!SymbolInfoTick(_Symbol,t) || t.bid<=0 || t.time/60!=g_lastBarTime/60 ||
      CopyBuffer(hRSI,0,0,1,r)!=1 || !(r[0]>=0 && r[0]<=100)){
      ResetPreview();return 0;
   }
   double fast=g_fastNow+2.0*(t.bid-g_fastNow)/(InpFastEMA+1.0);
   double slow=g_slowNow+2.0*(t.bid-g_slowNow)/(InpSlowEMA+1.0);
   int side=(fast>slow && g_fastNow<=g_slowNow)?1:((fast<slow && g_fastNow>=g_slowNow)?-1:0);
   if(!Signal(side>0,defensive,r[0],InpRSIBuyMin,InpRSISellMax)) side=0;
   return StablePreview(g_lastBarTime,t.time_msc,side)?side:0;
}
// v2.28 demo experiment. A technical score is not an estimated probability.
double rangeHigh=0,rangeLow=0;
datetime rangeBar=0;
string waitReason="Scanning";
bool groupClosing=false;
bool Evidence(int n,int wins,double net){
   if(n<100 || wins<0 || wins>n || net<=0) return false;
   double p=1.0*wins/n,z=1.96;
   double lower=(p+z*z/(2*n)-z*MathSqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n);
   return lower>=0.75;
}
bool Proof(bool buy,bool add){
   // Populated only from separately validated, version-specific data.
   // Rows: BTC buy/sell, XAU buy/sell. Columns: larger initial, add-on.
   const int samples[4][2]={{0,0},{0,0},{0,0},{0,0}};
   const int wins[4][2]={{0,0},{0,0},{0,0},{0,0}};
   const double net[4][2]={{0,0},{0,0},{0,0},{0,0}};
   int i=(g_isBTC?0:2)+(buy?0:1),j=add?1:0;
   return Evidence(samples[i][j],wins[i][j],net[i][j]);
}
bool Levels(){
   if(g_lastBarTime==0 || !g_havePrev || g_atrM1<=0) return false;
   if(rangeBar==g_lastBarTime) return true;
   MqlRates bars[20];
   if(CopyRates(_Symbol,PERIOD_M1,1,20,bars)!=20 || bars[19].time!=g_lastBarTime-60) return false;
   rangeHigh=bars[0].high;rangeLow=bars[0].low;
   for(int k=1;k<20;k++){
      rangeHigh=MathMax(rangeHigh,bars[k].high);
      rangeLow=MathMin(rangeLow,bars[k].low);
   }
   if(rangeLow<=0 || rangeHigh<=rangeLow) return false;
   rangeBar=g_lastBarTime;return true;
}
int Points(bool buy,double bid,double ask){
   if(!Levels()) return 0;
   int score=0;
   if(BiasOK(buy)) score+=25;
   if(buy?g_fastNow>g_slowNow:g_fastNow<g_slowNow) score+=15;
   if(buy?g_rsiNow>=60:g_rsiNow<=40) score+=15;
   if(VolatilityOK()) score+=10;
   if(ask>=bid && ask-bid<=MaxSpread()*_Point) score+=10;
   if(buy?bid>=rangeHigh+0.1*g_atrM1:bid<=rangeLow-0.1*g_atrM1) score+=25;
   return score;
}
bool AddOK(int count,int score,bool protectedAll,bool proven,bool reduced){
   return count>0 && count<3 && score==100 && protectedAll && proven && !reduced;
}
double SizeLimit(double original,double realized,double base,bool proven,bool reduced){
   if(!proven || reduced || base<=0 || realized<base*0.005) return original;
   return MathMin(0.02,2*original);
}
bool BudgetOK(double existing,double extra,double funds){
   return existing>=0 && extra>0 && funds>0 && existing+extra<=funds*0.01;
}
bool Target(int count,double floating,double remaining){
   return count>=2 && remaining>0 && floating>=0.60*remaining;
}
bool SamePosition(){
   return PositionGetInteger(POSITION_MAGIC)==g_magic && PositionGetString(POSITION_SYMBOL)==_Symbol;
}
double PlanLots(bool buy,double sl,double entry,double bid,double ask){
   ENUM_ORDER_TYPE side=buy?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   double funds=MathMin(AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY));
   double risk=0,one=0;
   int own=0,total=0;
   bool secured=true;
   if(!OrderCalcProfit(side,_Symbol,1,entry,sl,one) || one>=0) return 0;
   for(int i=PositionsTotal()-1;i>=0;i--){
      if(!PositionGetTicket(i)) return 0;
      string s=PositionGetString(POSITION_SYMBOL);
      if(!Owned(PositionGetInteger(POSITION_MAGIC),s)) continue;
      total++;
      double stop=PositionGetDouble(POSITION_SL),open=PositionGetDouble(POSITION_PRICE_OPEN),pnl=0;
      bool isBuy=PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY;
      if(stop<=0 || PositionGetDouble(POSITION_TP)<=0 ||
         !OrderCalcProfit(isBuy?ORDER_TYPE_BUY:ORDER_TYPE_SELL,s,PositionGetDouble(POSITION_VOLUME),open,stop,pnl)) return 0;
      risk+=MathMax(0,-pnl);
      if(!SamePosition()) continue;
      own++;
      if(buy!=isBuy || pnl<0 || PositionGetDouble(POSITION_PROFIT)+PositionGetDouble(POSITION_SWAP)<=0 ||
         PositionGetInteger(POSITION_TIME)>=g_lastBarTime ||
         (buy?bid-open:open-ask)<0.5*g_atrM1) secured=false;
   }
   if(total>=6 || own>=3) return 0;
   int score=Points(buy,bid,ask);
   if(own>0 && (AccountInfoInteger(ACCOUNT_MARGIN_MODE)!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING ||
      !AddOK(own,score,secured,Proof(buy,true),defensive))){
      waitReason="Add blocked: protection, setup or evidence";return 0;
   }
   double base=0;
   if(!GlobalVariableGet(day+"B",base) || base<=0) return 0;
   double cap=SizeLimit(0.01,todayNet,base,own==0 && score==100 && Proof(buy,false) &&
      funds>=base+todayNet,defensive);
   double raw=MathMin(cap,funds*MathMin(0.5,InpRiskPercent)/100/(-one));
   raw=MathMin(raw,(funds*0.01-risk)/(-one));
   if(defensive) raw*=0.5;
   double lots=LotFloor(raw,SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP),SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN),SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX));
   return BudgetOK(risk,-one*lots,funds)?lots:0;
}
bool Basket(){
   if(!InpScaleLab || InpTradeMode!=MODE_DEMO_PAPER || !ExecutionAllowed()) return false;
   string key=scope+"basket."+_Symbol;
   groupClosing=groupClosing || GlobalVariableCheck(key);
   double floating=0,targets=0;
   int count=0;
   for(int i=PositionsTotal()-1;i>=0;i--){
      if(!PositionGetTicket(i)) return true;
      if(!SamePosition()) continue;
      count++;
      double goal=0;
      if(!groupClosing && (!OrderCalcProfit(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY?ORDER_TYPE_BUY:ORDER_TYPE_SELL,
         _Symbol,PositionGetDouble(POSITION_VOLUME),PositionGetDouble(POSITION_PRICE_OPEN),PositionGetDouble(POSITION_TP),goal) || goal<=0)) return false;
      targets+=goal;
      floating+=PositionGetDouble(POSITION_PROFIT)+PositionGetDouble(POSITION_SWAP);
   }
   if(!groupClosing && Target(count,floating,targets)){groupClosing=true;Persist(key,1);}
   if(!groupClosing) return false;
   if(count==0){
      if(GlobalVariableCheck(key) && !GlobalVariableDel(key)) return true;
      groupClosing=false;return true;
   }
   for(int j=PositionsTotal()-1;j>=0;j--){
      ulong ticket=PositionGetTicket(j);
      if(ticket && SamePosition()) CloseOwned(ticket);
   }
   return true;
}

bool adding=false;
bool CanEnter(bool buy){
   if(!Shield(true) || halted || (!adding && (earlyAttempt ? EarlySide()!=(buy?1:-1) : !Signal(buy,defensive,g_rsiNow,InpRSIBuyMin,InpRSISellMax)))) return false;
   if(adding && (defensive || CountMyPositions()<1)) return false;
   int delay=defensive?MathMax(InpCooldownSec*2,InpDefensiveCooldownSec):InpCooldownSec;
   if(g_lastCloseTime>0 && TimeCurrent()-g_lastCloseTime<delay) return false;
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE)!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING && PositionSelect(_Symbol)) return false;
   int total=0;
   for(int i=PositionsTotal()-1;i>=0;i--){
      if(!PositionGetTicket(i)) return false;
      if(Owned(PositionGetInteger(POSITION_MAGIC),PositionGetString(POSITION_SYMBOL))) total++;
   }
   for(int i=OrdersTotal()-1;i>=0;i--)
      if(!OrderGetTicket(i) || Owned(OrderGetInteger(ORDER_MAGIC),OrderGetString(ORDER_SYMBOL))) return false;
   return total<InpMaxPositionsAccount && CountMyPositions()<InpMaxPositionsSymbol &&
          SessionOK() && VolatilityOK() && BiasOK(buy) && CalendarReady();
}
// Signed setup ID. Evaluate only after the signal candle closes.
// Its high/low never contribute to the preceding 20-bar range.
int Setup228(double op,double hi,double lo,double cl,double prev,double ceiling,double floorPx,double fast,double slow,double oldFast,double oldSlow,double atr,double rsi){
   if(atr<=0 || hi<=lo || ceiling<=floorPx || hi-lo>2*atr || cl==op) return 0;
   int dir=cl>op?1:-1;
   double edge=dir>0?ceiling:floorPx;
   double opposite=dir>0?floorPx:ceiling;
   double tail=dir>0?lo:hi;
   double closeLocation=dir*(cl-tail)/(hi-lo);
   if(closeLocation<0.65 || dir*(rsi-50)<5 || dir*(rsi-50)>28) return 0;
   bool aligned=dir*(fast-slow)>0;
   if(aligned && dir*(cl-edge)>=0.10*atr && dir*(cl-edge)<=0.75*atr && MathAbs(cl-op)>=0.4*atr) return dir;
   // A wick beyond the range followed by a reclaim is a proxy, not observed order flow.
   if(dir*(opposite-tail)>=0.1*atr && dir*(cl-opposite)>=0.1*atr &&
      dir*(op-tail)>=0.3*atr && dir*(cl-fast)>0) return 2*dir;
   if(aligned && dir*(oldFast-oldSlow)>0 && dir*(prev-oldFast)<=0 &&
      dir*(cl-fast)>=0.1*atr && dir*(cl-fast)<=0.8*atr && dir*(fast-oldFast)>0) return 3*dir;
   return 0;
}
bool Quote228(double bid,double ask,double last,double atr,long age){
   return atr>0 && age>=0 && age<10000 && bid>0 && ask>=bid &&
          ask-bid<=0.20*atr && MathAbs(bid-last)<=0.25*atr;
}
datetime evaluated228=0;
int pattern228=0;
double signalClose228=0;
int CurrentSetup228(datetime bar){
   if(evaluated228==bar) return pattern228;
   MqlRates bars[21];
   if(CopyRates(_Symbol,PERIOD_M1,1,21,bars)!=21 || bars[0].time!=bar-1260 || bars[20].time!=bar-60) return 0;
   double top=bars[0].high,bottom=bars[0].low;
   for(int i=1;i<20;i++){
      top=MathMax(top,bars[i].high);bottom=MathMin(bottom,bars[i].low);
   }
   evaluated228=bar;
   signalClose228=bars[20].close;
   pattern228=Setup228(bars[20].open,bars[20].high,bars[20].low,signalClose228,bars[19].close,
                   top,bottom,g_fastNow,g_slowNow,g_fastPrev,g_slowPrev,g_atrM1,g_rsiNow);
   return pattern228;
}
string SetupName228(int code){
   if(MathAbs(code)==1) return "Breakout";
   if(MathAbs(code)==2) return "Sweep reclaim";
   if(MathAbs(code)==3) return "Continuation";
   return "No confirmed pattern";
}

void SendWithRetry(bool buy){
   ENUM_ORDER_TYPE side=buy?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   for(int attempt=0;attempt<=InpSendRetries;attempt++){
      if(!CanEnter(buy) || iTime(_Symbol,PERIOD_M1,0)!=g_lastBarTime) return;
      MqlTick t;
      if(!SymbolInfoTick(_Symbol,t) || t.bid<=0 || t.ask<t.bid || TimeCurrent()-t.time>5 ||
         t.ask-t.bid>MaxSpread()*_Point+1e-10) return;
      if(InpQualityEntries && !adding && !Quote228(t.bid,t.ask,signalClose228,g_atrM1,t.time_msc-g_lastBarTime*1000)){
         waitReason="Skipped: spread, drift or late quote";return;
      }
      double price=buy?t.ask:t.bid;
      double sl=Grid(price+(buy?-1:1)*CalcSLTPDistance(false),!buy);
      double tp=Grid(price+(buy?1:-1)*CalcSLTPDistance(true),buy);
      double stop=SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL)*_Point;
      if(sl<=0 || tp<=0 || (buy?MathMin(t.bid-sl,tp-t.bid):MathMin(sl-t.ask,t.ask-tp))<MathMax(_Point,stop)) return;
      double lots=InpScaleLab?PlanLots(buy,sl,price,t.bid,t.ask):CalcLot(side,sl,price),margin=0;
      if(lots<=0 || !OrderCalcMargin(side,_Symbol,lots,price,margin) || AccountInfoDouble(ACCOUNT_MARGIN_FREE)<1.5*margin) return;
      if(InpTradeMode==MODE_DRYRUN){if(earlyAttempt) usedBar=g_lastBarTime;Print("DRYRUN ",_Symbol," ",EnumToString(side)," ",lots," ",sl," ",tp);return;}
      if(!ExecutionAllowed() || !trade.SetTypeFillingBySymbol(_Symbol)) return;
      int prior=CountMyPositions();
      string pending=scope+"Pending";
      if(!Persist(pending,TimeCurrent())) return;
      if(earlyAttempt) usedBar=g_lastBarTime;
      bool sent=buy?trade.Buy(lots,_Symbol,price,sl,tp,"TB"):trade.Sell(lots,_Symbol,price,sl,tp,"TB");
      uint rc=trade.ResultRetcode();
      bool done=Confirmed(sent,rc) && trade.ResultDeal()!=0 && HistoryDealSelect(trade.ResultDeal())
                && HistoryDealGetInteger(trade.ResultDeal(),DEAL_MAGIC)==g_magic
                && HistoryDealGetString(trade.ResultDeal(),DEAL_SYMBOL)==_Symbol
                && CountMyPositions()>prior;
      if(done && !VerifyProtection(HistoryDealGetInteger(trade.ResultDeal(),DEAL_POSITION_ID))){
         Print("ENTRY LOCKED: could not confirm SL and TP for deal ",trade.ResultDeal());
         return;
      }
      bool retry=Retryable(rc) && trade.ResultDeal()==0 && trade.ResultOrder()==0;
      if(!done && !retry){
         Print("ENTRY LOCKED: reconcile orders, deals and positions before clearing ",pending," rc=",rc);
         return;
      }
      if(!GlobalVariableDel(pending)) return;
      GlobalVariablesFlush();
      if(done){Print("Confirmed deal ",trade.ResultDeal());return;}
   }
}
// The order request is not evidence that both protective levels are present.
bool VerifyProtection(long id){
   if(id<=0) return false;
   for(int i=PositionsTotal()-1;i>=0;i--){
      ulong ticket=PositionGetTicket(i);
      if(!ticket || PositionGetInteger(POSITION_IDENTIFIER)!=id) continue;
      if(PositionGetInteger(POSITION_MAGIC)!=g_magic || PositionGetString(POSITION_SYMBOL)!=_Symbol) return false;
      double stop=PositionGetDouble(POSITION_SL),target=PositionGetDouble(POSITION_TP);
      if(stop>0 && target>0) return true;
      CloseOwned(ticket);
      return false;
   }
   return false;
}
double CostDistance(double volume){
   double tick=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   double value=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE_PROFIT);
   if(volume<=0 || value<=0 || tick<=0 || !HistorySelectByPosition(PositionGetInteger(POSITION_IDENTIFIER))) return -1;
   double fees=0,opened=0;
   for(int i=0;i<HistoryDealsTotal();i++){
      ulong d=HistoryDealGetTicket(i);
      if(!d) return -1;
      if(HistoryDealGetInteger(d,DEAL_ENTRY)!=DEAL_ENTRY_IN) continue;
      opened+=HistoryDealGetDouble(d,DEAL_VOLUME);
      fees+=MathMax(0,-HistoryDealGetDouble(d,DEAL_COMMISSION)-HistoryDealGetDouble(d,DEAL_FEE));
   }
   if(opened<=0) return -1;
   double entry=fees/opened;
   double exitFee=InpExitCostPerLot>0?InpExitCostPerLot:entry;
   double cost=entry+exitFee+MathMax(0,-PositionGetDouble(POSITION_SWAP))/volume;
   return cost*tick/value+InpSlippageBudget*_Point;
}
void ManageOne(ulong ticket){
if(!pos.SelectByTicket(ticket)) return;
if(pos.Symbol()!=_Symbol || pos.Magic()!=g_magic) return;
if(pos.StopLoss()<=0 || pos.TakeProfit()<=0){
   if(ExecutionAllowed()){
      if(!GlobalVariableCheck(scope+"Pending")) Persist(scope+"Pending",TimeCurrent());
      Print("Missing protective level on ",ticket,". Blocking entries and closing.");
      CloseOwned(ticket);
   }
   return;
}
ENUM_POSITION_TYPE ptype=pos.PositionType();
datetime openTime=pos.Time();
double vol=pos.Volume();
MqlTick t; if(!SymbolInfoTick(_Symbol,t)) return;
if(InpMaxHoldSec>0 && (TimeCurrent()-openTime)>=InpMaxHoldSec)
{
if(InpTradeMode==MODE_DRYRUN) Print("[DRYRUN] max-hold reached");
else CloseOwned(ticket);
return;
}
double curSL=pos.StopLoss(),curTP=pos.TakeProfit(),openP=pos.PriceOpen();
int digits=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
long stopsLevel=(long)SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL);
long freezeLevel=(long)SymbolInfoInteger(_Symbol,SYMBOL_TRADE_FREEZE_LEVEL);
double minDist=(stopsLevel+freezeLevel)*_Point;
bool isBuy=(ptype==POSITION_TYPE_BUY);
bool canModify=(InpTradeMode==MODE_DEMO_PAPER||InpTradeMode==MODE_LIVE)&&ExecutionAllowed();
if(!canModify) return;
double excursion=isBuy?(t.bid-openP):(openP-t.ask);
double bestSL=curSL;
bool hasBest=(curSL>0);
// Break-even candidate
if(InpUseBE && InpATRMode==1 && g_atrM1>0 && excursion>=InpBE_ATR_Mult*g_atrM1)
{
double beBuf=(g_isBTC?InpBEBufferPoints:InpBEBufferPointsXAU)*_Point;
double beSL=isBuy?NormalizeDouble(openP+beBuf,digits):NormalizeDouble(openP-beBuf,digits);
if(!hasBest || (isBuy?beSL>bestSL:beSL<bestSL)){bestSL=beSL;hasBest=true;}
}
// ATR trailing candidate (activates once profit covers trail distance; works even if curSL==0)
if(InpUseTrail && InpATRMode==1 && g_atrM1>0)
{
double trailDist=InpTrail_ATR_Mult*g_atrM1;
if(excursion>=trailDist)
{
double trailSL=isBuy?NormalizeDouble(t.bid-trailDist,digits):NormalizeDouble(t.ask+trailDist,digits);
if(!hasBest || (isBuy?trailSL>bestSL:trailSL<bestSL)){bestSL=trailSL;hasBest=true;}
}
}
// Fixed-point trailing fallback (ATR mode off)
if(InpUseTrail && InpATRMode==0 && InpTrailStart>0 && InpTrailStep>0 && excursion>=InpTrailStart*_Point)
{
double fpSL=isBuy?NormalizeDouble(t.bid-InpTrailStart*_Point,digits):NormalizeDouble(t.ask+InpTrailStart*_Point,digits);
if(!hasBest || (isBuy?fpSL>bestSL:fpSL<bestSL)){bestSL=fpSL;hasBest=true;}
}
if(!hasBest) return;
if(InpCostAwareBE && (isBuy?bestSL>=openP:bestSL<=openP)){
   double cost=CostDistance(vol);
   if(cost<0) return;
   double buffer=(g_isBTC?InpBEBufferPoints:InpBEBufferPointsXAU)*_Point;
   bestSL=isBuy?MathMax(bestSL,openP+cost+buffer):MathMin(bestSL,openP-cost-buffer);
}
bestSL=Grid(bestSL,isBuy);
double improvement=isBuy?bestSL-curSL:curSL-bestSL;
if(bestSL<=0 || (curSL>0 && improvement<MathMax(1,InpATRMode==0?InpTrailStep:1)*_Point)) return;
if((isBuy?t.bid-bestSL:bestSL-t.ask)<MathMax(_Point,minDist)) return;
bool sent=trade.PositionModify(ticket,bestSL,curTP);
if(!Confirmed(sent,trade.ResultRetcode()) && PositionSelectByTicket(ticket)) Print("Modify unresolved ",ticket," ",trade.ResultRetcodeDescription());
}
// Require a fresh reclaim, not just an ongoing trend. Closed M1 bars only.
int ReclaimSide(double oldFast,double oldSlow,double fast,double slow,double previous,double latest){
   if(oldFast>oldSlow && fast>slow && previous<=oldFast && latest>fast) return 1;
   if(oldFast<oldSlow && fast<slow && previous>=oldFast && latest<fast) return -1;
   return 0;
}
int BTCPullback(datetime bar){
   if(!g_isBTC || !InpBTCPullback || InpTradeMode==MODE_LIVE || defensive || !InpRequireCross) return 0;
   MqlRates bars[2];
   if(CopyRates(_Symbol,PERIOD_M1,1,2,bars)!=2 || bars[0].time!=bar-120 || bars[1].time!=bar-60) return 0;
   return ReclaimSide(g_fastPrev,g_slowPrev,g_fastNow,g_slowNow,bars[0].close,bars[1].close);
}
void Cycle(bool tick){
   if(!Shield(false)) return;
   datetime bar=iTime(_Symbol,PERIOD_M1,0);
   bool fresh=bar>0 && bar!=g_lastBarTime;
   if(!bar || (fresh && !RefreshIndicators())){
      g_havePrev=false;
      g_atrM1=0;
      g_lastBarTime=0;
   }else if(fresh){g_lastBarTime=bar;waitReason="Waiting for signal";}
   if(InpScaleLab && Basket()) return;
   for(int i=PositionsTotal()-1;i>=0;i--){
      ulong ticket=PositionGetTicket(i);
      if(ticket && PositionGetString(POSITION_SYMBOL)==_Symbol && PositionGetInteger(POSITION_MAGIC)==g_magic)
         ManageOne(ticket);
   }
   if(!tick || halted || !g_havePrev || !g_lastBarTime || g_lastSignalBar==bar) return;
   if(InpScaleLab && CountMyPositions()>0){
      waitReason="Waiting for protected breakout";
      if(defensive || CountMyPositions()>=InpMaxPositionsSymbol || !Levels()) return;
      MqlTick quote;
      if(!SymbolInfoTick(_Symbol,quote)) return;
      bool longSide=quote.bid>rangeHigh;
      if(Points(longSide,quote.bid,quote.ask)<100) return;
      if(!Proof(longSide,true)){waitReason="Breakout: insufficient validation";return;}
      adding=true;g_lastSignalBar=bar;SendWithRetry(longSide);adding=false;
      return;
   }
   bool up=false,preview=false;
   if(InpQualityEntries){
      int code=CurrentSetup228(bar);
      waitReason=SetupName228(code);
      if(code==0) return;
      up=code>0;
      if(!Signal(up,defensive,g_rsiNow,InpRSIBuyMin,InpRSISellMax)){waitReason="RSI threshold";return;}
   }else{
   up=g_fastNow>g_slowNow && (!InpRequireCross || g_fastPrev<=g_slowPrev);
   bool down=g_fastNow<g_slowNow && (!InpRequireCross || g_fastPrev>=g_slowPrev);
   if(!up && !down){
      int reclaim=BTCPullback(bar);
      up=reclaim>0;down=reclaim<0;
   }

   if((!up && !down) || !Signal(up,defensive,g_rsiNow,InpRSIBuyMin,InpRSISellMax) || usedBar==bar-60){
      if(!InpEarlyCross || InpTradeMode==MODE_LIVE || !InpRequireCross || defensive) return;
      int side=EarlySide();
      if(side==0) return;
      up=side>0;preview=true;
   }
   }
   if(CountMyPositions()>=InpMaxPositionsSymbol) return;
   if(g_lastCloseTime>0 && TimeCurrent()-g_lastCloseTime<InpCooldownSec) return;
   g_lastSignalBar=bar;
   if(!SessionOK() || !VolatilityOK() || !BiasOK(up)){
      waitReason="Signal rejected: session, ATR or M15";
      Print("Entry skipped ",_Symbol," session=",SessionOK()," volatility=",VolatilityOK()," trend=",BiasOK(up));
      return;
   }
   waitReason=InpQualityEntries?SetupName228(pattern228)+" checked":"Signal checked";
   earlyAttempt=preview;
   SendWithRetry(up);
   earlyAttempt=false;
}
void Dispatch(bool tick){
   if(scope=="" || scope!=Namespace()) return;
   if(!TerminalInfoInteger(TERMINAL_CONNECTED)){
      offline=true;ResetPreview();return;
   }
   if(offline){
      evaluated228=0;historyDirty=true;g_lastBarTime=0;g_lastHTFBar=0;g_lastNewsQuery=0;
      g_havePrev=false;offline=false;
      Print("Reconnected. Refreshing history, indicators and news.");
   }
   int lock=FileOpen(guard,FILE_BIN|FILE_WRITE|FILE_READ);
   if(lock==INVALID_HANDLE) return;
   Cycle(tick);
   FileClose(lock);
   // Never hold up the other chart while waiting for the calendar server.
   // No sends in this callback after unlocking. Retry on a fresh tick only.
   if(fetchNews){
      fetchNews=false;
      if(!NewsBlackout()) g_lastSignalBar=0;
   }
}
void OnTick(){Dispatch(true);}
void Rail(string name,double value,color ink,ENUM_LINE_STYLE style){
   string id="TB228."+name;
   if(value<=0){ObjectDelete(0,id);return;}
   if(ObjectFind(0,id)<0) ObjectCreate(0,id,OBJ_HLINE,0,0,value);
   ObjectSetDouble(0,id,OBJPROP_PRICE,value);
   ObjectSetInteger(0,id,OBJPROP_COLOR,ink);
   ObjectSetInteger(0,id,OBJPROP_STYLE,style);
   ObjectSetString(0,id,OBJPROP_TEXT,name+" "+DoubleToString(value,_Digits));
}
void Panel(int row,string label,color ink){
   string id="TB228.info"+IntegerToString(row);
   if(ObjectFind(0,id)<0) ObjectCreate(0,id,OBJ_LABEL,0,0,0);
   ObjectSetInteger(0,id,OBJPROP_XDISTANCE,16);
   ObjectSetInteger(0,id,OBJPROP_YDISTANCE,29+row*18);
   ObjectSetInteger(0,id,OBJPROP_COLOR,ink);
   ObjectSetInteger(0,id,OBJPROP_FONTSIZE,10);
   ObjectSetString(0,id,OBJPROP_FONT,"Consolas");
   ObjectSetString(0,id,OBJPROP_TEXT,label);
}
void Draw(){
   if(!InpChartLevels || scope=="" || scope!=Namespace()) return;
   MqlTick t;
   if(offline || !Levels() || !SymbolInfoTick(_Symbol,t) || TimeCurrent()-t.time>5){
      ObjectsDeleteAll(0,"TB228.");Panel(0,"TradeBull  |  Waiting for fresh data",clrOrange);return;
   }
   Rail("Support",rangeLow,clrDeepSkyBlue,STYLE_SOLID);
   Rail("Resistance",rangeHigh,clrDeepSkyBlue,STYLE_SOLID);
   Rail("Upper breakout",rangeHigh+0.1*g_atrM1,clrGold,STYLE_DOT);
   Rail("Lower breakout",rangeLow-0.1*g_atrM1,clrGold,STYLE_DOT);
   double pnl=0;
   int n=0;
   for(int i=PositionsTotal()-1;i>=0;i--){
      if(!PositionGetTicket(i) || !SamePosition()) continue;
      n++;
      string k=IntegerToString(n);
      bool buy=PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY;
      double open=PositionGetDouble(POSITION_PRICE_OPEN),sl=PositionGetDouble(POSITION_SL),tp=PositionGetDouble(POSITION_TP);
      Rail("Entry "+k,open,buy?clrMediumSpringGreen:clrTomato,STYLE_SOLID);
      Rail("SL "+k,sl,clrSalmon,STYLE_DASH);
      Rail("TP "+k,tp,clrViolet,STYLE_DASH);
      pnl+=PositionGetDouble(POSITION_PROFIT)+PositionGetDouble(POSITION_SWAP);
      Panel(4+n,(buy?"BUY ":"SELL ")+DoubleToString(open,_Digits)+"  SL "+DoubleToString(sl,_Digits)+"  TP "+DoubleToString(tp,_Digits),buy?clrMediumSpringGreen:clrTomato);
   }
   for(int i=n+1;i<=3;i++){
      string k=IntegerToString(i);
      Rail("Entry "+k,0,clrNONE,STYLE_SOLID);Rail("SL "+k,0,clrNONE,STYLE_SOLID);Rail("TP "+k,0,clrNONE,STYLE_SOLID);
      ObjectDelete(0,"TB228.info"+IntegerToString(4+i));
   }
   string trend=BiasOK(true)?"UP":(BiasOK(false)?"DOWN":"MIXED");
   Panel(0,"TradeBull 2.28  |  "+_Symbol+" M1  |  M15 "+trend,clrDeepSkyBlue);
   Panel(1,StringFormat("Setup /100   Buy %d   Sell %d   |   win rate unverified",Points(true,t.bid,t.ask),Points(false,t.bid,t.ask)),clrGold);
   Panel(2,StringFormat("%d positions   Floating %.2f ",n,pnl)+AccountInfoString(ACCOUNT_CURRENCY),pnl<0?clrSalmon:clrMediumSpringGreen);
   string reason=halted?"Risk or history lock":(!SessionOK()?"Outside session":(!VolatilityOK()?"Volatility":(t.ask-t.bid>MaxSpread()*_Point?"Spread":(!g_newsOk?"News pause":waitReason))));
   Panel(3,reason,clrLightSteelBlue);
   Panel(4,InpQualityEntries && n==0?"M1  |  "+SetupName228(evaluated228==g_lastBarTime?pattern228:0):n>0?"Additional risk locked until validated":"Monitoring first entry",clrLightSteelBlue);
}

void OnTimer(){Dispatch(false);Draw();}
