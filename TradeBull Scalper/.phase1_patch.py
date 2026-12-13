#!/usr/bin/env python3
# Phase 1 patch for TradeBullScalper.mq5 — CRLF-safe
p = 'TradeBullScalper.mq5'
s = open(p, 'rb').read().decode('utf-8')
s = s.replace('\r\n', '\n')

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n == count:
        s = s.replace(old, new)
        return
    import re as _re
    pat_lines = [ln.strip() for ln in old.split('\n')]
    lo, hi = 0, len(pat_lines)
    while lo < hi and pat_lines[lo] == '': lo += 1
    while hi > lo and pat_lines[hi-1] == '': hi -= 1
    core = pat_lines[lo:hi]
    if len(core) == 1:
        rx = _re.compile(r'[ \t]*' + _re.escape(core[0]) + r'[ \t]*')
    else:
        rx = _re.compile(r'[ \t]*' + r'[ \t]*\n[ \t]*'.join(_re.escape(cl) for cl in core) + r'[ \t]*')
    matches = list(rx.finditer(s))
    assert len(matches) == count, f"ws-fallback expected {count}, found {len(matches)}: {old[:70]!r}"
    s = rx.sub(lambda m: new, s, count=count)

# ---- 1. Header version bump ----
rep('#property version   "2.00"', '#property version   "2.10"')

# ---- 2. Phase 1 inputs after Volatility group ----
rep('''input int InpXAUMaxATRPoints = 800;

int hFastEMA''',
'''input int InpXAUMaxATRPoints = 800;

input group "=== Phase1 Risk & Execution Hardening ==="
input double InpDDDefensivePct = 1.5;    // Daily DD % entering DEFENSIVE mode (risk cut, stricter entries)
input double InpDDShutdownPct = 3.0;     // Daily DD % triggering DAILY SHUTDOWN (flatten + lockout)
input int    InpSendRetries = 1;         // Re-send attempts after revalidation (0 or 1 only)
input bool   InpCostAwareBE = true;      // Break-even only when profit clears spread+slippage cost
input int    InpSlippageBudget = 10;     // Assumed slippage budget in points (cost math)

int hFastEMA''')

# ---- 3. Global vars ----
rep('''bool g_haltDay=false,g_haltConsec=false;

string K_BASE,K_DAY,K_CONSEC,K_HALTDAY,K_HALTCT,K_LASTCLOSE;''',
'''bool g_haltDay=false,g_haltConsec=false;
bool g_shutdownToday=false,g_sendMutex=false;
int  g_lastRetcode=0;
datetime g_sendMutexTime=0;

// Risk-gate constants (shared across both charts: same magic base)
#define TB_BASE_EQ   "TB_V2_"
string K_BASE,K_DAY,K_CONSEC,K_HALTDAY,K_HALTCT,K_LASTCLOSE,K_EQBASE,K_SHUTDOWN;
double g_acctBaseline=0;   // equity at start of server day (whole account, incl. other chart)

// Per-symbol entry quality: RSI must confirm more strongly in DEFENSIVE mode
double RsiBuyGate(){ return (RiskMode()==RISK_DEFENSIVE) ? MathMin(70.0,InpRSIBuyMin+5.0) : InpRSIBuyMin; }
double RsiSellGate(){ return (RiskMode()==RISK_DEFENSIVE) ? MathMax(30.0,InpRSISellMax-5.0) : InpRSISellMax; }''')

# ---- 4. Shield keys: add account-level keys ----
rep('''   K_LASTCLOSE="TB_SHIELD_"+b+"_LASTCLOSE_"+(g_isBTC?"1":"2");
}''',
'''   K_LASTCLOSE="TB_SHIELD_"+b+"_LASTCLOSE_"+(g_isBTC?"1":"2");
   K_EQBASE=TB_BASE_EQ+b+"_EQBASE";      // account-level daily starting equity
   K_SHUTDOWN=TB_BASE_EQ+b+"_SHUTDOWN";  // account-level shutdown lockout
}''')

# ---- 5. LoadState: load account baseline + shutdown ----
rep('''   if(GlobalVariableCheck(K_LASTCLOSE)) g_lastCloseTime=(datetime)GlobalVariableGet(K_LASTCLOSE);
}''',
'''   if(GlobalVariableCheck(K_LASTCLOSE)) g_lastCloseTime=(datetime)GlobalVariableGet(K_LASTCLOSE);
   if(GlobalVariableCheck(K_EQBASE)) g_acctBaseline=GlobalVariableGet(K_EQBASE);
   if(GlobalVariableCheck(K_SHUTDOWN)) g_shutdownToday=(GlobalVariableGet(K_SHUTDOWN)>0.5);
}''')

# ---- 6. SaveState: persist them ----
rep('''   GlobalVariableSet(K_LASTCLOSE,(double)g_lastCloseTime);
   GlobalVariableFlush();
}''',
'''   GlobalVariableSet(K_LASTCLOSE,(double)g_lastCloseTime);
   GlobalVariableSet(K_EQBASE,g_acctBaseline);
   GlobalVariableSet(K_SHUTDOWN,g_shutdownToday?1.0:0.0);
   GlobalVariableFlush();
}''')

# ---- 7. Day roll: also reset account-level state; add RiskMode + risk gate ----
rep('''long ServerDayKey(){MqlDateTime dt; TimeToStruct(TimeCurrent(),dt); return (long)(dt.year*10000+dt.mon*100+dt.day);}
void ShieldCheckDay()
{
   long today=ServerDayKey();
   if(g_dayKey!=today){g_dayKey=today;g_dayBaseline=AccountInfoDouble(ACCOUNT_EQUITY);g_consecLosses=0;g_haltDay=false;g_haltConsec=false;SaveState();}
   else LoadState();
}
bool ShieldHalted()
{
   if(g_haltDay||g_haltConsec) return true;
   if(g_consecLosses>=InpMaxConsecLosses){g_haltConsec=true;SaveState();return true;}
   if(g_dayBaseline>0){double eq=AccountInfoDouble(ACCOUNT_EQUITY);double dd=(eq-g_dayBaseline)/g_dayBaseline*100.0;if(dd<=-InpMaxDailyLossPct){g_haltDay=true;SaveState();return true;}}
   return false;
}''',
'''long ServerDayKey(){MqlDateTime dt; TimeToStruct(TimeCurrent(),dt); return (long)(dt.year*10000+dt.mon*100+dt.day);}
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
}''')

# ---- 8. NormalizeLot: validate sizing, return 0 if below min ----
rep('''double NormalizeLot(const double lot)
{
   double minL=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double maxL=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   double stp=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double v=MathFloor(lot/stp)*stp;
   v=MathMax(minL,MathMin(maxL,v));
   int d=(stp>=1.0)?0:(stp>=0.1)?1:(stp>=0.01)?2:3;
   return NormalizeDouble(v,d);
}''',
'''double NormalizeLot(const double lot)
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
}''')

# ---- 9. CalcLot: use effective risk ----
rep('   double riskMoney=base*InpRiskPercent/100.0;',
    '   double riskMoney=base*EffectiveRiskPct()/100.0;\n   if(riskMoney<=0) return 0;')

# ---- 10. Retcode check helper + send wrapper with mutex + bounded retry ----
rep('''bool OpenTrade(const ENUM_ORDER_TYPE type)
{''',
'''bool CheckRetcode(const uint rc)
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
{''')

open(p,'wb').write(s.encode('utf-8'))
print("patch part A OK")