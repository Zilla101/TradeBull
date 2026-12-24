// Forward-only controls. Inputs disabled in the generated demo build.
long peer=0;
datetime lastLog=0,started=0,lastReport=0,expires=0;
int ticksSeen=0,blocked=0,signals=0,submits=0,activity=0;
string pairKey="TB24PAIR";
bool demoIdentity(){
  return AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_DEMO &&
    AccountInfoString(ACCOUNT_SERVER)=="Exness-MT5Trial9" &&
    AccountInfoInteger(ACCOUNT_LOGIN)==FORWARD_LOGIN &&
    AccountInfoInteger(ACCOUNT_MARGIN_MODE)==ACCOUNT_MARGIN_MODE_RETAIL_HEDGING &&
    (_Symbol=="BTCUSDm" || _Symbol=="XAUUSDm") && Period()==PERIOD_M1;
}
bool permission(){
  return demoIdentity() && TerminalInfoInteger(TERMINAL_CONNECTED) &&
      TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED) &&
      AccountInfoInteger(ACCOUNT_TRADE_ALLOWED) && AccountInfoInteger(ACCOUNT_TRADE_EXPERT);
}
datetime readLimit(){
  int f=FileOpen(pairKey+".arm",FILE_READ|FILE_TXT|FILE_ANSI|FILE_SHARE_READ);
  if(f==INVALID_HANDLE) return 0;
  datetime v=(datetime)StringToInteger(FileReadString(f));
  FileClose(f);return v;
}
void heartbeat(){
  datetime now=TimeGMT();
  if(now==lastReport)return;
  lastReport=now;
  GlobalVariableSet(pairKey+"."+_Symbol,permission()?(double)now:0);
  if(now-lastLog<10) return;
  int f=FileOpen(pairKey+"-"+_Symbol+".csv",FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
  if(f==INVALID_HANDLE)return;
  FileSeek(f,0,SEEK_END);
  FileWrite(f,(long)now,_Symbol,permission(),ticksSeen,activity,signals,submits,blocked,(long)expires,halted,defensive,shutdown,
    g_rsiNow,g_atrM1/_Point,SymbolInfoInteger(_Symbol,SYMBOL_SPREAD),SessionOK(),g_newsOk,CountMyPositions(),(long)g_lastBarTime);
  FileClose(f);lastLog=now;
}
bool armed(){
  datetime now=TimeGMT();
  if(!permission() || expires<=now+30 || now>=FORWARD_STOP || now<started+5) return false;
  double other=GlobalVariableGet(pairKey+"."+(_Symbol=="BTCUSDm"?"XAUUSDm":"BTCUSDm"));
  long age=TimeLocal()-FileGetInteger(pairKey+".watch",FILE_MODIFY_DATE);
  return age>=-2 && age<=15 && other>=now-8 && other<=now+2 && readLimit()==expires;
}
void startPeer(){
  if(!g_isBTC || peer!=0 || TimeGMT()-started<3 || !permission())return;
  if(!ChartSaveTemplate(0,pairKey+".tpl")){Print("template save failed ",GetLastError());return;}
  peer=ChartOpen("XAUUSDm",PERIOD_M1);
  if(peer==0){Print("open failed ",GetLastError());return;}
  Print("apply peer ",ChartApplyTemplate(peer,pairKey+".tpl")," status ",GetLastError());
}
void forward(bool tick){
  if(!demoIdentity())return;
  if(tick){
    ticksSeen++;
    static datetime seen=0;
    MqlTick quote;
    if(g_havePrev && SymbolInfoTick(_Symbol,quote) && quote.time/60==g_lastBarTime/60 && seen!=g_lastBarTime){
      double diff=g_fastNow+(quote.bid-g_fastNow)/5.0-g_slowNow-(quote.bid-g_slowNow)/11.0;
      if((diff>0 && g_fastNow<=g_slowNow)||(diff<0 && g_fastNow>=g_slowNow)){
        int f=FileOpen(pairKey+"_"+_Symbol+".early",FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
        if(f!=INVALID_HANDLE){
          FileSeek(f,0,SEEK_END);FileWrite(f,(long)g_lastBarTime,quote.time_msc,diff>0,quote.bid,quote.ask);FileClose(f);seen=g_lastBarTime;
        }
      }
    }
  }
  datetime now=TimeGMT();
  if(now!=lastReport){
    datetime disk=readLimit();
    if(expires==0 && disk>now && disk<=FORWARD_STOP)expires=disk;
    if(expires>0 && disk!=expires && disk>0)expires=now;
    heartbeat();
    if(!tick)startPeer();
  }
  if(now>=FORWARD_STOP || (expires>0 && now>=expires) || (expires==0 && now-started>420)){
    int lock=FileOpen(guard,FILE_BIN|FILE_WRITE|FILE_READ);
    if(lock==INVALID_HANDLE)return;
    Flatten();
    bool empty=true;
    for(int i=PositionsTotal()-1;i>=0;i--){
      if(!PositionGetTicket(i)||Owned(PositionGetInteger(POSITION_MAGIC),PositionGetString(POSITION_SYMBOL)))empty=false;
    }
    FileClose(lock);
    if(empty){GlobalVariableSet(pairKey+"."+_Symbol,0);Print("Forward test complete ",_Symbol);ExpertRemove();}
    return;
  }
  Dispatch(tick);
}

