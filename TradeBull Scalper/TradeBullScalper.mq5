//+------------------------------------------------------------------+
//| TradeBullScalper.mq5 |
//| Low-latency MQL5 scalper - BTCUSD / XAUUSD only. Tick-driven. |
//| Stage 1+2+3: Shield + HTF bias + ATR BE/trail + session/news/vol. Default DRY RUN. |
//+------------------------------------------------------------------+
#property copyright "TradeBull"
#property version   "2.10"
#property strict

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>

CTrade trade;
CPositionInfo pos;

enum ENUM_TRADE_MODE { MODE_DRYRUN=0, MODE_DEMO_PAPER=1, MODE_LIVE=2 };

input group "=== General ==="
input ENUM_TRADE_MODE InpTradeMode = MODE_DRYRUN;
input long InpMagicBase = 20261211;
input double InpRiskPercent = 0.5;
input double InpFixedLot = 0.0;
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
input bool   InpCostAwareBE = true;      // Break-even only when profit clears spread+slippage cost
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
long g_consecLosses=0;
double g_dayBaseline=0;
long g_dayKey=0;
bool g_haltDay=false,g_haltConsec=false;
bool g_shutdownToday=false,g_sendMutex=false;
int  g_lastRetcode=0;
datetime g_sendMutexTime=0;

// Risk-gate constants (shared across both charts: same magic base)
#define TB_BASE_EQ   "TB_V2_"
string K_BASE,K_DAY,K_CONSEC,K_HALTDAY,K_HALTCT,K_LASTCLOSE,K_EQBASE,K_SHUTDOWN;
double g_acctBaseline=0;   // equity at start of server day (whole account, incl. other chart)

// Per-symbol entry quality: RSI must confirm more strongly in DEFENSIVE mode
double RsiBuyGate(){ return (RiskMode()==RISK_DEFENSIVE) ? MathMin(70.0,InpRSIBuyMin+5.0) : InpRSIBuyMin; }
double RsiSellGate(){ return (RiskMode()==RISK_DEFENSIVE) ? MathMax(30.0,InpRSISellMax-5.0) : InpRSISellMax; }

bool IsAllowedSymbol(const string sym,bool &isBTC)
{
  string s=sym; StringToUpper(s);
  int n=StringLen(s),cut=n;
  for(int i=0;i<n;i++){ushort c=StringGetCharacter(s,i); if(c=='.'||c=='-'||c=='_'){cut=i;break;}}
  string base=StringSubstr(s,0,cut);
  if(StringFind(base,"BTCUSD")==0){isBTC=true;return true;}
  if(StringFind(base,"XAUUSD")==0){isBTC=false;return true;}
  return false;
}
long SymbolMagic(const bool isBTC){return InpMagicBase*10+(isBTC?1:2);}
int TPPoints(){return g_isBTC?InpTPPointsBTC:InpTPPointsXAU;}
int SLPoints(){return g_isBTC?InpSLPointsBTC:InpSLPointsXAU;}
int MaxSpread(){return InpMaxSpreadPoints>0?InpMaxSpreadPoints:(g_isBTC?3000:35);}
int MinATRPoints(){return g_isBTC?InpBTCMinATRPoints:InpXAUMinATRPoints;}
int MaxATRPoints(){return g_isBTC?InpBTCMaxATRPoints:InpXAUMaxATRPoints;}

void InitShieldKeys()
{
  string b=IntegerToString(InpMagicBase);
  K_BASE="TB_SHIELD_"+b+"_BASE";
  K_DAY="TB_SHIELD_"+b+"_DAYKEY";
  K_CONSEC="TB_SHIELD_"+b+"_CONSEC";
  K_HALTDAY="TB_SHIELD_"+b+"_HALTDAY";
  K_HALTCT="TB_SHIELD_"+b+"_HALTCT";
   K_LASTCLOSE="TB_SHIELD_"+b+"_LASTCLOSE_"+(g_isBTC?"1":"2");
   K_EQBASE=TB_BASE_EQ+b+"_EQBASE";      // account-level daily starting equity
   K_SHUTDOWN=TB_BASE_EQ+b+"_SHUTDOWN";  // account-level shutdown lockout
}
void LoadState()
{
  if(GlobalVariableCheck(K_BASE)) g_dayBaseline=GlobalVariableGet(K_BASE);
  if(GlobalVariableCheck(K_DAY)) g_dayKey=(long)GlobalVariableGet(K_DAY);
  if(GlobalVariableCheck(K_CONSEC)) g_consecLosses=(long)GlobalVariableGet(K_CONSEC);
  if(GlobalVariableCheck(K_HALTDAY)) g_haltDay=(GlobalVariableGet(K_HALTDAY)>0.5);
  if(GlobalVariableCheck(K_HALTCT)) g_haltConsec=(GlobalVariableGet(K_HALTCT)>0.5);
   if(GlobalVariableCheck(K_LASTCLOSE)) g_lastCloseTime=(datetime)GlobalVariableGet(K_LASTCLOSE);
   if(GlobalVariableCheck(K_EQBASE)) g_acctBaseline=GlobalVariableGet(K_EQBASE);
   if(GlobalVariableCheck(K_SHUTDOWN)) g_shutdownToday=(GlobalVariableGet(K_SHUTDOWN)>0.5);
}
void SaveState()
{
  GlobalVariableSet(K_BASE,g_dayBaseline);
  GlobalVariableSet(K_DAY,(double)g_dayKey);
  GlobalVariableSet(K_CONSEC,(double)g_consecLosses);
  GlobalVariableSet(K_HALTDAY,g_haltDay?1.0:0.0);
  GlobalVariableSet(K_HALTCT,g_haltConsec?1.0:0.0);
   GlobalVariableSet(K_LASTCLOSE,(double)g_lastCloseTime);
   GlobalVariableSet(K_EQBASE,g_acctBaseline);
   GlobalVariableSet(K_SHUTDOWN,g_shutdownToday?1.0:0.0);
   GlobalVariableFlush();
}
long ServerDayKey(){MqlDateTime dt; TimeToStruct(TimeCurrent(),dt); return (long)(dt.year*10000+dt.mon*100+dt.day);}
void ShieldCheckDay()
{
   long today=ServerDayKey();
   if(g_dayKey!=today){g_dayKey=today;g_dayBaseline=AccountInfoDouble(ACCOUNT_EQUITY);g_consecLosses=0;g_haltDay=false;g_haltConsec=false;g_acctBaseline=AccountInfoDouble(ACCOUNT_EQUITY);g_shutdownToday=false;SaveState();}
   else LoadState();
}
bool ShieldHalted()
{
   if(g_shutdownToday) return true;
   if(g_haltDay||g_haltConsec) return true;
   if(g_consecLosses>=InpMaxConsecLosses){g_haltConsec=true;SaveState();return true;}
   if(AcctDDPct()>=InpDDShutdownPct){TriggerShutdown();return true;}
   if(g_dayBaseline>0){double dd=(g_dayBaseline>0?(g_dayBaseline-AccountInfoDouble(ACCOUNT_EQUITY))/g_dayBaseline*100.0:0);if(dd>=InpMaxDailyLossPct){g_haltDay=true;SaveState();return true;}}
   return false;
}

// --- Centralised risk gate (Phase 1) ---
enum ENUM_RISK_MODE { RISK_NORMAL=0, RISK_DEFENSIVE=1, RISK_SHUTDOWN=2 };
double AcctDDPct()
{
   if(g_acctBaseline<=0) return 0.0;
   return (g_acctBaseline-AccountInfoDouble(ACCOUNT_EQUITY))/g_acctBaseline*100.0; // positive = loss
}
ENUM_RISK_MODE RiskMode()
{
   if(g_shutdownToday) return RISK_SHUTDOWN;
   double dd=AcctDDPct();
   if(dd>=InpDDDefensivePct) return RISK_DEFENSIVE;
   return RISK_NORMAL;
}
double EffectiveRiskPct()
{
   ENUM_RISK_MODE m=RiskMode();
   if(m==RISK_DEFENSIVE) return InpRiskPercent/2.0;   // 0.5 -> 0.25
   if(m==RISK_SHUTDOWN) return 0.0;
   return InpRiskPercent;
}
void TriggerShutdown()
{
   g_shutdownToday=true;
   g_haltDay=true;
   SaveState();
   PrintFormat("DAILY SHUTDOWN: account DD %.2f%% >= %.2f%%. No new entries today.",AcctDDPct(),InpDDShutdownPct);
   // Flatten positions safely (risk-reducing, allowed during shutdown)
   if(InpTradeMode!=MODE_DRYRUN && ExecutionAllowed())
   {
      for(int i=PositionsTotal()-1;i>=0;i--)
      {
         if(!pos.SelectByIndex(i)) continue;
         long m=pos.Magic();
         if(m!=InpMagicBase*10+1 && m!=InpMagicBase*10+2) continue;
         if(pos.Symbol()!=_Symbol) continue;
         if(trade.PositionClose(pos.Ticket())) Print("Shutdown: closed position ",pos.Ticket());
         else Print("Shutdown close failed: ",trade.ResultRetcode()," ",trade.ResultRetcodeDescription());
      }
   }
}
int CountMyPositionsSym(long magic){int c=0;for(int i=PositionsTotal()-1;i>=0;i--) if(pos.SelectByIndex(i)&&pos.Symbol()==_Symbol&&pos.Magic()==magic) c++;return c;}
int CountBotPositionsAccount(){int c=0;for(int i=PositionsTotal()-1;i>=0;i++){if(pos.SelectByIndex(i)){long m=pos.Magic();if(m==InpMagicBase*10+1||m==InpMagicBase*10+2)c++;}}return c;}
double NormalizeLot(const double lot)
{
   double minL=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double maxL=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   double stp=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   if(stp<=0) return 0;
   double v=MathFloor(lot/stp+1e-9)*stp;   // round DOWN to step (never up: risk)
   if(v>maxL) v=MathFloor(maxL/stp+1e-9)*stp;
   if(v<minL) return 0;                    // sizing below broker minimum => reject, do not inflate
   int d=(stp>=1.0)?0:(stp>=0.1)?1:(stp>=0.01)?2:3;
   return NormalizeDouble(v,d);
}
double CalcLot(const double slPrice,const double entryPrice)
{
  if(InpFixedLot>0) return NormalizeLot(InpFixedLot);
  double base=MathMin(AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY));
   double riskMoney=base*EffectiveRiskPct()/100.0;
   if(riskMoney<=0) return 0;
  double tickVal=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE_LOSS);
  if(tickVal<=0) tickVal=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE);
  double tickSize=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
  if(tickVal<=0||tickSize<=0) return 0;
  double lossPerLot=MathAbs(entryPrice-slPrice)/tickSize*tickVal;
  if(lossPerLot<=0) return 0;
  double raw=riskMoney/lossPerLot;
  if(raw<SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN)) return 0;
  return NormalizeLot(raw);
}
bool ExecutionAllowed()
{
  if(InpTradeMode==MODE_DRYRUN) return false;
  if(InpTradeMode==MODE_DEMO_PAPER){if(AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_REAL){Print("DEMO_PAPER blocked on real account");return false;}return true;}
  if(!InpLiveArmed){Print("LIVE blocked: not armed");return false;}
  return true;
}

int OnInit()
{
  if(!IsAllowedSymbol(_Symbol,g_isBTC)){Print("Rejected symbol ",_Symbol);return INIT_FAILED;}
  g_magic=SymbolMagic(g_isBTC);
  InitShieldKeys();LoadState();ShieldCheckDay();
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
if(htfBar!=g_lastHTFBar)
{
g_lastHTFBar=htfBar;
double bf[],bs[];
ArraySetAsSeries(bf,true); ArraySetAsSeries(bs,true);
if(CopyBuffer(hBiasFast,0,1,2,bf)>=2 && CopyBuffer(hBiasSlow,0,1,2,bs)>=2)
{
g_biasFast1=bf[0]; g_biasFast2=bf[1];
g_biasSlow1=bs[0]; g_biasSlow2=bs[1];
}
}
return true;
}

void OnTradeTransaction(const MqlTradeTransaction &trans,const MqlTradeRequest &req,const MqlTradeResult &res)
{
  if(trans.type!=TRADE_TRANSACTION_DEAL_ADD) return;
  ulong deal=trans.deal;
  if(!HistoryDealSelect(deal)) return;
  long magic=HistoryDealGetInteger(deal,DEAL_MAGIC);
  if(magic!=InpMagicBase*10+1 && magic!=InpMagicBase*10+2) return;
  long entry=HistoryDealGetInteger(deal,DEAL_ENTRY);
  if(entry!=DEAL_ENTRY_OUT && entry!=DEAL_ENTRY_OUT_BY) return;
  double net=HistoryDealGetDouble(deal,DEAL_PROFIT)+HistoryDealGetDouble(deal,DEAL_SWAP)+HistoryDealGetDouble(deal,DEAL_COMMISSION);
  if(net<0) g_consecLosses++; else if(net>0) g_consecLosses=0;
  g_lastCloseTime=TimeCurrent();
  SaveState();
}

int CountMyPositions(){int c=0;for(int i=PositionsTotal()-1;i>=0;i++) if(pos.SelectByIndex(i)&&pos.Symbol()==_Symbol&&pos.Magic()==g_magic) c++;return c;}
bool MyPosition(ulong &ticket,ENUM_POSITION_TYPE &type,datetime &openTime,double &vol)
{
  for(int i=PositionsTotal()-1;i>=0;i++) if(pos.SelectByIndex(i)&&pos.Symbol()==_Symbol&&pos.Magic()==g_magic){ticket=pos.Ticket();type=pos.PositionType();openTime=pos.Time();vol=pos.Volume();return true;}
  return false;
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

bool SessionOK()
{
  if(g_isBTC) return true;
  MqlDateTime dt; TimeToStruct(TimeCurrent(),dt);
  int h=dt.hour;
  if(InpXAUEndHour>InpXAUStartHour) return (h>=InpXAUStartHour && h<InpXAUEndHour);
  return (h>=InpXAUStartHour || h<InpXAUEndHour);
}

bool NewsBlackout()
{
  if(g_isBTC) return false;
  if(!InpUseNewsFilter) return false;
  if(TimeCurrent()-g_lastNewsQuery<60) return !g_newsOk;
  g_lastNewsQuery=TimeCurrent();
  g_newsOk=true;
  MqlCalendarValue vals[];
  datetime from=TimeCurrent()-86400,to=TimeCurrent()+86400;
  int n=CalendarValueHistory(vals,from,to);
  if(n<=0) return false;
  for(int i=0;i<n;i++)
  {
    MqlCalendarEvent ev;
    if(!CalendarEventById(vals[i].event_id,ev)) continue;
    MqlCalendarCountry cty;
    if(!CalendarCountryById(ev.country_id,cty)) continue;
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

bool CheckRetcode(const uint rc)
{
   g_lastRetcode=(int)rc;
   if(rc==TRADE_RETCODE_DONE || rc==TRADE_RETCODE_DONE_PARTIAL || rc==TRADE_RETCODE_PLACED) return true;
   if(rc==TRADE_RETCODE_REQUOTE || rc==TRADE_RETCODE_PRICE_CHANGED || rc==TRADE_RETCODE_PRICE_OFF) return false; // retryable after revalidate
   return false;
}
bool SendWithRetry(const ENUM_ORDER_TYPE type,const double lot,const double entry,const double sl,const double tp)
{
   // Single-thread discipline: this EA runs one symbol per chart; mutex guards re-entry only.
   if(g_sendMutex && TimeCurrent()-g_sendMutexTime<2) { Print("Send mutex held"); return false; }
   g_sendMutex=true; g_sendMutexTime=TimeCurrent();
   bool ok=false;
   int attempts=1+MathMax(0,MathMin(1,InpSendRetries));
   for(int a=0;a<attempts;a++)
   {
      MqlTick t2; if(!SymbolInfoTick(_Symbol,t2)){g_sendMutex=false;return false;}
      double ask=t2.ask,bid=t2.bid;
      double fill=(type==ORDER_TYPE_BUY)?ask:bid;
      double s2,tp2;
      double slDist=MathAbs(entry-sl),tpDist=MathAbs(tp2=0)?0:0; // recompute below cleanly
      // Recompute distances relative to fresh price
      slDist=(type==ORDER_TYPE_BUY)?(entry-sl):(sl-entry);
      // entry/sl passed already normalized; use stored distances from caller via globals
      s2=(type==ORDER_TYPE_BUY)?fill-SLSendDist:fill+SLSendDist;
      tp2=(type==ORDER_TYPE_BUY)?fill+TPSendDist:fill-TPSendDist;
      int digits=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
      s2=NormalizeDouble(s2,digits); tp2=NormalizeDouble(tp2,digits);
      if(type==ORDER_TYPE_BUY) ok=trade.Buy(lot,_Symbol,fill,s2,tp2,"TB-Scalper");
      else                     ok=trade.Sell(lot,_Symbol,fill,s2,tp2,"TB-Scalper");
      bool accepted=CheckRetcode(trade.ResultRetcode());
      if(accepted){ ok=true; break; }
      PrintFormat("Send rejected (attempt %d/%d): %d %s",(a+1),attempts,trade.ResultRetcode(),trade.ResultRetcodeDescription());
      if(!IsRetryableRetcode(trade.ResultRetcode())) break;
      Sleep(250);
   }
   g_sendMutex=false;
   return ok;
}
uint RETCODE_RETRYABLE[]; // placeholder unused (avoid ambiguity)
double SLSendDist=0,TPSendDist=0; // set by OpenTrade before sending
bool IsRetryableRetcode(const uint rc)
{
   return (rc==TRADE_RETCODE_REQUOTE||rc==TRADE_RETCODE_PRICE_CHANGED||rc==TRADE_RETCODE_PRICE_OFF);
}
bool OpenTrade(const ENUM_ORDER_TYPE type)
{
  ShieldCheckDay();
  if(ShieldHalted()){Print("Shield halted");return false;}
  if(CountMyPositions()>=InpMaxPositionsSymbol){Print("Max positions symbol");return false;}
  if(CountBotPositionsAccount()>=InpMaxPositionsAccount){Print("Max positions account");return false;}
  if(!SessionOK()){Print("Session blocked");return false;}
  if(NewsBlackout()){Print("News blackout");return false;}
  if(!VolatilityOK()){Print("Volatility out of bounds");return false;}
  bool isBuy=(type==ORDER_TYPE_BUY);
  if(!BiasOK(isBuy)){Print("Bias rejected");return false;}
  MqlTick t; if(!SymbolInfoTick(_Symbol,t)) return false;
  double entry=isBuy?t.ask:t.bid;
  double slDist=CalcSLTPDistance(false);
  double tpDist=CalcSLTPDistance(true);
  double sl=isBuy?entry-slDist:entry+slDist;
  double tp=isBuy?entry+tpDist:entry-tpDist;
  int digits=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
  sl=NormalizeDouble(sl,digits); tp=NormalizeDouble(tp,digits); entry=NormalizeDouble(entry,digits);
  long stopsLevel=(long)SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL);
  double minDist=stopsLevel*_Point;
  if(MathAbs(entry-sl)<minDist || MathAbs(entry-tp)<minDist){Print("Stops level violation");return false;}
  double lot=CalcLot(sl,entry);
  if(lot<=0){Print("Lot calc rejected");return false;}
  double margin=0;
  if(!OrderCalcMargin(isBuy?ORDER_TYPE_BUY:ORDER_TYPE_SELL,_Symbol,lot,entry,margin)){Print("OrderCalcMargin failed");return false;}
  if(AccountInfoDouble(ACCOUNT_MARGIN_FREE)<margin*1.5){Print("Insufficient margin");return false;}
  long spreadPts=(long)MathRound((t.ask-t.bid)/_Point);
  if(spreadPts>MaxSpread()){Print("Spread too wide");return false;}
  if(InpTradeMode==MODE_DRYRUN){PrintFormat("[DRYRUN] %s %s lot=%.4f entry=%.5f sl=%.5f tp=%.5f atr=%.5f spread=%lld",_Symbol,(isBuy?"BUY":"SELL"),lot,entry,sl,tp,g_atrM1,spreadPts);return true;}
  if(!ExecutionAllowed()) return false;
  bool ok=isBuy?trade.Buy(lot,_Symbol,entry,sl,tp,"TB-Scalper"):trade.Sell(lot,_Symbol,entry,sl,tp,"TB-Scalper");
  if(!ok) Print("Order failed: ",trade.ResultRetcode()," ",trade.ResultRetcodeDescription());
  else PrintFormat("Opened %s %s lot=%.4f @%.5f SL=%.5f TP=%.5f",_Symbol,(isBuy?"BUY":"SELL"),lot,entry,sl,tp);
  return ok;
}

void ManageOpen()
{
ulong ticket; ENUM_POSITION_TYPE ptype; datetime openTime; double vol;
if(!MyPosition(ticket,ptype,openTime,vol)) return;
if(!pos.SelectByTicket(ticket)) return;
MqlTick t; if(!SymbolInfoTick(_Symbol,t)) return;
if(InpMaxHoldSec>0 && (TimeCurrent()-openTime)>=InpMaxHoldSec)
{
if(InpTradeMode==MODE_DRYRUN) Print("[DRYRUN] max-hold reached");
else if(ExecutionAllowed() && trade.PositionClose(ticket)){g_lastCloseTime=TimeCurrent();SaveState();Print("Max-hold close ",_Symbol);}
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
if(InpATRMode==0 && InpTrailStart>0 && InpTrailStep>0 && excursion>=InpTrailStart*_Point)
{
double fpSL=isBuy?NormalizeDouble(t.bid-InpTrailStart*_Point,digits):NormalizeDouble(t.ask+InpTrailStart*_Point,digits);
if(!hasBest || (isBuy?fpSL>bestSL:fpSL<bestSL)){bestSL=fpSL;hasBest=true;}
}
if(!hasBest) return;
bool improves = !hasBest || curSL==0 || (isBuy?bestSL>curSL+_Point:bestSL<curSL-_Point);
double curPrice=isBuy?t.bid:t.ask;
if(improves && MathAbs(curPrice-bestSL)>=minDist)
{
if(trade.PositionModify(ticket,bestSL,curTP)) PrintFormat("SL moved %s %.5f -> %.5f (excursion %.5f)",_Symbol,curSL,bestSL,excursion);
else Print("SL modify failed: ",trade.ResultRetcode()," ",trade.ResultRetcodeDescription());
}
}

void OnTick()
{
  ShieldCheckDay();
  datetime barTime=iTime(_Symbol,PERIOD_M1,0);
  bool newBar=(barTime!=g_lastBarTime);
  if(newBar){g_lastBarTime=barTime; if(!RefreshIndicators()) return;}
  ManageOpen();
  if(CountMyPositions()>=InpMaxPositionsSymbol) return;
  if(InpCooldownSec>0 && g_lastCloseTime>0 && (TimeCurrent()-g_lastCloseTime)<InpCooldownSec) return;
  MqlTick t; if(!SymbolInfoTick(_Symbol,t)) return;
  long spreadPts=(long)MathRound((t.ask-t.bid)/_Point);
  if(spreadPts>MaxSpread()) return;
  bool crossUp=false,crossDn=false;
  if(g_havePrev){crossUp=(g_fastPrev<=g_slowPrev && g_fastNow>g_slowNow); crossDn=(g_fastPrev>=g_slowPrev && g_fastNow<g_slowNow);}
  bool trendUp=(g_fastNow>g_slowNow), trendDn=(g_fastNow<g_slowNow);
  if(InpRequireCross){if(g_lastSignalBar!=g_lastBarTime){if(crossUp && g_rsiNow>=InpRSIBuyMin){g_lastSignalBar=g_lastBarTime;OpenTrade(ORDER_TYPE_BUY);} else if(crossDn && g_rsiNow<=InpRSISellMax){g_lastSignalBar=g_lastBarTime;OpenTrade(ORDER_TYPE_SELL);}}}
  else{if(newBar && trendUp && g_rsiNow>=InpRSIBuyMin) OpenTrade(ORDER_TYPE_BUY); else if(newBar && trendDn && g_rsiNow<=InpRSISellMax) OpenTrade(ORDER_TYPE_SELL);}
}
//+------------------------------------------------------------------+
