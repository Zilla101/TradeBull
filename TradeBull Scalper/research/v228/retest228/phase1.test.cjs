// node phase1.test.cjs -- translate a restricted MQL subset, using mock MT5 services.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync(__dirname+'/TradeBullScalper.mq5','utf8');
let checks=0;
function eq(x,y){assert.deepEqual(x,y);checks++}
function fn(name){
 const start=src.search(new RegExp('^(?:void|bool|double|int|string) '+name+'\\(','m'));
 assert.ok(start>=0,name);
 let j=src.indexOf('{',start),depth=1;
 while(depth && ++j<src.length)depth+=(src[j]==='{')-(src[j]==='}');
 return src.slice(start,j+1);
}
function translate(n){
 const raw=fn(n), i=raw.indexOf('{');
 const args=raw.slice(raw.indexOf('(')+1,raw.indexOf(')')).replace(/\b(?:bool|long|double|int|uint|ulong|datetime|string|ENUM_ORDER_TYPE) /g,'');
 return 'function '+n+'('+args+')'+raw.slice(i)
 .replace(/\(datetime\)/g,'').replace(/long ids\[\];/,'let ids=[];')
 .replace(/\b(?:bool|long|double|int|uint|ulong|datetime|string|ENUM_ORDER_TYPE|MqlTick) /g,'let ')
 .replace('GlobalVariableGet(day+"B",base)','(base=read(day+"B"))')
 .replace('SymbolInfoTick(_Symbol,t)','(t=quote())')
 .replace('OrderCalcMargin(side,_Symbol,lots,price,margin)','(margin=10)')
 .replace('OrderCalcProfit(type,_Symbol,1.0,entry,sl,loss)','(loss=-100)')
}
const names='Drawdown NextStreak Signal LotFloor Confirmed Retryable Shield Rebuild IsOpenId Owned CanEnter CalcLot SendWithRetry Dispatch Cycle Flatten CostDistance ExecutionAllowed'.split(' ');
names.push('Setup228','Quote228','Evidence','AddOK','SizeLimit','BudgetOK','Target','InsideSession','ReclaimSide','StablePreview','ResetPreview','CountMyPositions','Instrument','VerifyProtection','CalendarReady');
const code=names.map(translate).join('\n');
function session(db=new Map()){
 let env={InpQualityEntries:false,MathSqrt:Math.sqrt,adding:false,InpScaleLab:false,offline:false,earlyAttempt:false,InpEarlyCross:false,usedBar:0,scope:'s.',guard:'file',day:'',halted:true,shutdown:false,defensive:false,historyDirty:true,lastScan:0,g_lastCloseTime:0,
 now:864000,equity:10000,deals:[],selected:[],positions:[],orders:[],closed:[],deleted:[],sent:[],ticks:[],rcs:[],locked:false,
 g_magic:11,_Symbol:'BTCUSD',_Point:.01,g_lastBarTime:864000,InpMaxSpreadPoints:20,InpMaxConsecLosses:3,InpDDDefensivePct:1.5,InpDDShutdownPct:3,InpMaxDailyLossPct:3,InpCooldownSec:30,InpDefensiveCooldownSec:60,InpMaxPositionsAccount:2,InpMaxPositionsSymbol:1,InpSendRetries:1,InpRiskPercent:.5,InpFixedLot:0,g_rsiNow:60,InpRSIBuyMin:55,InpRSISellMax:45,InpTradeMode:1,MODE_DEMO_PAPER:1,MODE_LIVE:2,MODE_DRYRUN:0,InpLiveArmed:false,InpExitCostPerLot:0,InpSlippageBudget:10,
 MathMin:Math.min,MathMax:Math.max,MathFloor:Math.floor,MathRound:Math.round,MathAbs:Math.abs,NormalizeDouble:(v,n)=>Number(v.toFixed(n)),IntegerToString:String,
 Namespace:()=>env.scope,TimeCurrent:()=>env.now,TerminalInfoInteger:()=>true,AccountInfoString:()=>'server',AccountInfoDouble:k=>k==='ACCOUNT_MARGIN_FREE'?10000:env.equity,AccountInfoInteger:k=>k==='ACCOUNT_TRADE_MODE'?env.mode:k==='ACCOUNT_MARGIN_MODE'?'ACCOUNT_MARGIN_MODE_RETAIL_HEDGING':1,mode:'ACCOUNT_TRADE_MODE_DEMO',
 GlobalVariableCheck:k=>db.has(k),read:k=>db.get(k),Persist:(k,v)=>!!db.set(k,v),GlobalVariableDel:k=>db.delete(k),GlobalVariablesFlush:()=>{},
 HistorySelect:(from,to)=>!!(env.selected=env.deals.filter(d=>d.time>=from&&d.time<=to)),HistoryDealsTotal:()=>env.selected.length,HistoryDealGetTicket:i=>env.selected[i],
 HistoryDealGetInteger:(d,k)=>({DEAL_ENTRY:d.entry,DEAL_POSITION_ID:d.id,DEAL_TIME:d.time,DEAL_MAGIC:d.magic})[k],
 HistoryDealGetDouble:(d,k)=>d[k]||0,HistoryDealGetString:d=>d.symbol,HistorySelectByPosition:id=>!!(env.selected=env.deals.filter(d=>d.id===id)),ArrayResize:()=>{},
 PositionGetInteger:k=>k==='POSITION_IDENTIFIER'?env.selectedPosition.id:env.selectedPosition.magic,PositionGetDouble:()=>-2,PositionGetTicket:i=>(env.selectedPosition=env.positions[i])?.id,PositionsTotal:()=>env.positions.length,
 OrderGetTicket:i=>(env.order=env.orders[i])?.id,OrderGetInteger:k=>k==='ORDER_MAGIC'?env.order.magic:2,OrdersTotal:()=>env.orders.length,ORDER_TYPE_BUY_LIMIT:2,
 CloseOwned:id=>env.closed.push(id),SymbolMagic:b=>b?11:12,
 SessionOK:()=>true,NewsBlackout:()=>false,VolatilityOK:()=>true,BiasOK:()=>true,MaxSpread:()=>20,Grid:p=>p,CalcSLTPDistance:tp=>tp?3:2,
 SymbolInfoDouble:(s,k)=>({SYMBOL_VOLUME_STEP:.01,SYMBOL_VOLUME_MIN:.01,SYMBOL_VOLUME_MAX:100,SYMBOL_TRADE_TICK_SIZE:.01,SYMBOL_TRADE_TICK_VALUE_PROFIT:1})[k],
 SymbolInfoInteger:()=>0,quote:()=>env.ticks.shift()||{ask:100,bid:99.95,time:env.now},iTime:()=>env.now,Print:()=>{},EnumToString:String,
 FileOpen:()=>env.locked?-1:1,INVALID_HANDLE:-1,FILE_BIN:1,FILE_WRITE:2,FILE_READ:4,FileClose:()=>{},g_havePrev:false,RefreshIndicators:()=>false,g_atrM1:4,
 trade:{OrderDelete:id=>!!env.deleted.push(id),SetTypeFillingBySymbol:()=>true,ResultDeal:()=>env.rc==='TRADE_RETCODE_DONE'?1:0,ResultOrder:()=>0,ResultRetcode:()=>env.rc,ResultRetcodeDescription:()=>''}};
 for(const k of code.match(/\b[A-Z][A-Z_0-9]{2,}\b/g))env[k]??=k;
 env.trade.Buy=env.trade.Sell=(...a)=>{env.sent.push(a);env.rc='TRADE_RETCODE_'+env.rcs.shift();if(env.rc.endsWith('_DONE'))env.positions.push({magic:11,id:42});return true};
 Object.assign(env,{g_isBTC:true,InpUseNewsFilter:true,fetchNews:false,g_lastNewsQuery:0,g_newsOk:true});
 const symbolOf=p=>p.symbol||(p.magic===12?'XAUUSD':'BTCUSD');
 env.PositionGetString=()=>symbolOf(env.selectedPosition);
 env.OrderGetString=()=>symbolOf(env.order);
 env.pos={SelectByIndex:i=>{
   if(i<0||i>=env.positions.length)throw Error('position index out of range: '+i);
   env.current=env.positions[i];return true
 },Symbol:()=>env.current.symbol||env._Symbol,Magic:()=>env.current.magic};
 env.HistoryDealSelect=d=>d===1;
 const get=env.HistoryDealGetInteger;
 env.HistoryDealGetInteger=(d,k)=>d===1?(k==='DEAL_POSITION_ID'?42:env.g_magic):get(d,k);
 env.PositionGetDouble=k=>k==='POSITION_SWAP'?-2:k==='POSITION_SL'?(env.selectedPosition.sl??98):(env.selectedPosition.tp??103);
 const str=env.HistoryDealGetString;
 env.HistoryDealGetString=d=>d===1?env._Symbol:str(d);
 vm.createContext(env);vm.runInContext(code,env);return env;
}
let list=session();
let cal=session();cal.g_isBTC=false;cal.BiasOK=()=>false;
eq(cal.CanEnter(true),false);eq(cal.fetchNews,false);
cal.BiasOK=()=>true;eq(cal.CanEnter(true),false);eq(cal.fetchNews,true);
cal.fetchNews=false;cal.g_lastNewsQuery=cal.now-59;
eq(cal.CanEnter(true),true);cal.g_newsOk=false;eq(cal.CanEnter(true),false);
cal.now++;eq(cal.CanEnter(true),false);eq(cal.fetchNews,true);
let sequence=[];cal.FileOpen=()=>{sequence.push('lock');return 1};
cal.FileClose=()=>sequence.push('unlock');cal.Cycle=()=>sequence.push('cycle');
cal.NewsBlackout=()=>{sequence.push('news');return false};
cal.g_lastSignalBar=cal.now;cal.Dispatch(true);
eq(sequence,['lock','cycle','unlock','news']);eq(cal.g_lastSignalBar,0);
eq(cal.sent.length,0);eq(cal.fetchNews,false);
let protection=session();
protection.positions=[{id:42,magic:11,sl:97,tp:103}];
eq(protection.VerifyProtection(42),true);
eq(protection.VerifyProtection(0),false);
eq(protection.VerifyProtection(43),false);
protection.positions[0].magic=12;
eq(protection.VerifyProtection(42),false);
eq(protection.closed,[]);
protection.positions[0].magic=11;
protection.positions[0].sl=0;
eq(protection.VerifyProtection(42),false);
protection.positions[0].sl=98;
protection.positions[0].tp=0;
eq(protection.VerifyProtection(42),false);
eq(protection.closed,[42,42]);
let naked=session();
naked.trade.Buy=()=>{naked.positions.push({id:42,magic:11,tp:0});naked.rc='TRADE_RETCODE_DONE';return true};
naked.SendWithRetry(true);eq(naked.closed,[42]);eq(naked.CanEnter(true),false);
for(const s of ['BTCUSD','BTCUSDm','XAUUSD','XAUUSDm']){
 const id=s.startsWith('BTC')?11:12;
 eq(list.Owned(id,s),true);eq(list.Owned(23-id,s),false);
}
for(const s of ['','BTCUSDTm','XAUUSD247m','BTCUSD.other','XAUUSD-extra','XAUUSD_m']){
 eq(list.Instrument(s),0);eq(list.Owned(11,s),false);eq(list.Owned(12,s),false);
}
let guardTest=session();
guardTest.positions=[{id:1,magic:11,symbol:'BTCUSDTm'},{id:2,magic:12,symbol:'XAUUSDm'},{id:3,magic:12,symbol:'BTCUSDm'}];
guardTest.orders=[{id:4,magic:12,symbol:'XAUUSD247m'},{id:5,magic:11,symbol:'BTCUSDm'}];
guardTest.Flatten();eq(guardTest.closed,[2]);eq(guardTest.deleted,[5]);
eq(list.CountMyPositions(),0);
list.positions=[{magic:11}];eq(list.CountMyPositions(),1);
list.positions.push({magic:11,symbol:'XAUUSD'},{magic:12},{magic:11});
eq(list.CountMyPositions(),2);
list.g_magic=12;eq(list.CountMyPositions(),1);
list.g_magic=70;eq(list.CountMyPositions(),0);
list.pos.SelectByIndex=()=>false;eq(list.CountMyPositions(),list.InpMaxPositionsSymbol);
let db=new Map(),a=session(db),b=session(db);
eq(a.Shield(false),true);
for(let [v,mode] of [[9851,false],[9850,true],[9701,true]]){a.equity=v;a.Shield(false);eq(a.defensive,mode);eq(a.halted,false)}
b.equity=9700;b.positions=[{id:1,magic:11},{id:2,magic:12},{id:3,magic:999}];b.orders=[{id:9,magic:11},{id:10,magic:999}];
b.Dispatch(true);eq(b.closed,[2,1]);eq(b.deleted,[9]);b.Dispatch(false);eq(b.closed,[2,1,2,1]);eq(b.sent.length,0);
eq(session(db).Shield(false),false);eq(a.Shield(false),false);
a.now+=86400;a.Shield(false);eq(a.shutdown,false);b.now=a.now;b.Shield(false);eq(db.get('s.11.B'),9701);
let c=session(db);c.scope='other.';eq(c.Shield(false),true);
c.mode='real';eq(c.ExecutionAllowed(),false);c.InpTradeMode=2;eq(c.ExecutionAllowed(),false);c.InpLiveArmed=true;eq(c.ExecutionAllowed(),true);c.InpTradeMode=0;eq(c.ExecutionAllowed(),false);
for(const [v,s,m,max,want] of [[.29,.25,.25,1,.25],[.74,.25,.25,1,.5],[.03,.1,.1,1,0],[5,.01,.01,.56,.56],[.00017,.0001,.0001,1,.0001],[1,0,.1,1,0]])eq(c.LotFloor(v,s,m,max),want);
for(const step of [.01,.1,.25,.001,1])for(let i=1;i<=200;i++){let v=i/37,lot=c.LotFloor(v,step,step,3);eq(lot<=v+1e-10&&lot<=3&&Math.abs(lot/step-Math.round(lot/step))<1e-8,true)}
for(const [buy,rsi,expected] of [[true,59,false],[true,60,true],[false,41,false],[false,40,true]])eq(c.Signal(buy,true,rsi,55,45),expected);
c.InpFixedLot=.2;c.defensive=true;eq(c.CalcLot(0,98,100),.1);c.InpFixedLot=10;eq(c.CalcLot(0,98,100),.25);
function deal(id,entry,pnl,magic=11){return {id,entry:'DEAL_ENTRY_'+entry,time:864000,magic,symbol:magic===11?'BTCUSD':'XAUUSD',DEAL_PROFIT:pnl,DEAL_COMMISSION:-1,DEAL_VOLUME:1}}
let h=session();h.deals=[deal(1,'IN',0),deal(1,'OUT',-2),deal(1,'OUT',-2),deal(2,'IN',0,12),deal(2,'OUT',1,12),deal(3,'IN',0),deal(3,'OUT',-2)];
h.positions=[{id:3,magic:11}];h.Shield(true);eq(h.halted,false);eq(h.CostDistance(1),.14);h.positions=[];h.Shield(true);eq(h.halted,true);
h.equity=9700;h.Shield(true);eq(h.shutdown,true);
let z=session();z.now+=45;z.deals=[deal(2,'IN',0,12),deal(2,'OUT',1,12)];z.Shield(true);eq(z.g_lastCloseTime,0);
z.deals.push(deal(4,'IN',0),deal(4,'OUT',10));eq(z.CanEnter(true),true);z.equity=9800;eq(z.CanEnter(true),false);
for(const [r,count] of [['REQUOTE',2],['PRICE_CHANGED',2],['PRICE_OFF',2],['TIMEOUT',1],['DONE_PARTIAL',1],['PLACED',1],['DONE',1]]){
 let q=session();q.rcs=[r,'DONE'];q.ticks=[{ask:100,bid:99.95,time:q.now},{ask:101,bid:100.95,time:q.now}];q.SendWithRetry(true);eq(q.sent.length,count);if(count===2)eq(q.sent[1].slice(2,5),[101,99,104]);q.SendWithRetry(true);eq(q.sent.length,count)
}
let f=session();f.g_lastBarTime=0;f.Dispatch(true);eq(f.g_atrM1,0);eq(f.sent.length,0);f.locked=true;f.Shield=()=>{throw Error('lock failed')};f.Dispatch(true);
let w=session();w.positions=[{id:1,magic:12}];w.InpMaxPositionsAccount=1;eq(w.CanEnter(true),false);
let p=session();p.g_rsiNow=40;p.rcs=['REQUOTE','DONE'];p.ticks=[{ask:100,bid:99.9,time:p.now},{ask:101,bid:99,time:p.now}];p.SendWithRetry(false);eq(p.sent.length,1);
console.log(checks+' checks passed in translated MQL functions with mocked MT5 services');

let v=session();
Object.assign(v,{previewBar:0,lastPreview:0,previewSide:0,previewStart:0});
for(const [ms,side,want] of [[29999,1,false],[30000,1,false],[32999,1,false],[33000,1,true],[33500,-1,false],[36500,-1,true],[42500,-1,false],[43000,0,false],[46500,-1,false],[60000,-1,false]]) eq(v.StablePreview(0,ms,side),want);
v.TerminalInfoInteger=()=>false;v.Dispatch(true);eq(v.offline,true);eq(v.sent.length,0);
v.TerminalInfoInteger=()=>true;v.locked=true;v.g_lastNewsQuery=88;v.historyDirty=false;v.Dispatch(false);
eq(v.offline,false);eq(v.g_lastBarTime,0);eq(v.g_lastNewsQuery,0);eq(v.historyDirty,true);
console.log(checks+' checks including early entries and reconnect');

for(const [sec,a,b,prev,ok] of [[0,0,86400,false,true],[86399,0,86400,false,true],[1799,1800,81000,false,false],[1800,1800,81000,false,true],[81000,1800,81000,false,false],[86000,82000,3600,false,true],[3599,82000,3600,true,true],[3600,82000,3600,true,false],[0,0,0,false,false]])eq(v.InsideSession(sec,a,b,prev),ok);
eq(v.ReclaimSide(10,9,11,10,9,12),1);
eq(v.ReclaimSide(10,11,9,10,11,8),-1);
eq(v.ReclaimSide(10,9,11,10,11,12),0);
eq(v.ReclaimSide(10,11,11,10,9,12),0);
let cd=session();cd.deals=[deal(5,'IN',0),deal(5,'OUT',10)];eq(cd.CanEnter(true),false);
cd.InpCooldownSec=0;eq(cd.CanEnter(true),true);
cd.equity=9800;cd.g_rsiNow=65;eq(cd.CanEnter(true),false);
console.log(checks+' total checks');

for(let n=0;n<=4;n++)for(let score of [75,99,100])for(let safe of [true,false])for(let proof of [true,false])for(let red of [true,false])
 eq(v.AddOK(n,score,safe,proof,red),[1,2].includes(n)&&score===100&&safe&&proof&&!red);
eq(v.Evidence(99,99,100),false);eq(v.Evidence(100,75,20),false);eq(v.Evidence(100,90,10),true);
eq(v.Evidence(100,100,-1),false);eq(v.Evidence(200,201,100),false);
eq(v.SizeLimit(.01,50,10000,true,false),.02);eq(v.SizeLimit(.01,49,10000,true,false),.01);
eq(v.SizeLimit(.01,100,10000,false,false),.01);eq(v.SizeLimit(.01,100,10000,true,true),.01);
eq(v.BudgetOK(90,10,10000),true);eq(v.BudgetOK(90,10.01,10000),false);
eq(v.Target(2,6,10),true);eq(v.Target(1,6,10),false);eq(v.Target(2,5.99,10),false);
console.log(checks+' checks including scale rules');
// Exercise the actual MQL planning and basket functions, replacing only platform calls and the evidence source.
let lab=session();
let extra=['SamePosition','PlanLots','Basket'].map(translate).join('\n')
 .replace('OrderCalcProfit(side,_Symbol,1,entry,sl,one)','(one=-100)')
 .replace(/OrderCalcProfit\(isBuy\?[\s\S]*?,pnl\)/,'((pnl=selectedPosition.stopPnl),true)')
 .replace(/OrderCalcProfit\(PositionGetInteger[\s\S]*?,goal\)/,'((goal=10),true)');
for(const k of extra.match(/\b[A-Z][A-Z_0-9]{2,}\b/g))lab[k]??=k;
Object.assign(lab,{InpScaleLab:true,groupClosing:false,proof:false,score:100,todayNet:100,
 Points:()=>lab.score,Proof:()=>lab.proof,read:()=>10000,
 PositionGetInteger:k=>({POSITION_MAGIC:lab.selectedPosition.magic,POSITION_TYPE:lab.selectedPosition.side,POSITION_TIME:lab.selectedPosition.time})[k],
 PositionGetDouble:k=>({POSITION_PROFIT:lab.selectedPosition.pnl,POSITION_SWAP:0,POSITION_SL:lab.selectedPosition.sl,POSITION_TP:110,POSITION_VOLUME:.01,POSITION_PRICE_OPEN:95})[k]});
vm.runInContext(extra,lab);
const plan=()=>lab.PlanLots(true,98,100,99.9,100);
const ticket={id:1,side:'POSITION_TYPE_BUY',sl:96,stopPnl:1,pnl:7,time:863000,magic:11};
lab.equity=10100;eq(plan(),.01);lab.proof=true;eq(plan(),.02);lab.equity=10050;eq(plan(),.01);
lab.positions=[{...ticket}];eq(plan(),.01);lab.proof=false;eq(plan(),0);lab.proof=true;
for(let variant of [{stopPnl:-1},{side:'POSITION_TYPE_SELL'},{sl:0},{time:864000},{pnl:-2}]){
 lab.positions=[{...ticket,...variant}];eq(plan(),0)
}
lab.positions=[ticket,{...ticket,id:2}];eq(plan(),.01);lab.score=99;eq(plan(),0);lab.score=100;
lab.positions.push({...ticket,id:3});eq(plan(),0);
lab.positions.push({...ticket,id:4,magic:12});eq(lab.Basket(),true);eq(lab.closed,[3,2,1]);
lab.positions=[ticket];eq(lab.Basket(),true);eq(lab.closed,[3,2,1,1]);
lab.positions=[];eq(lab.Basket(),true);eq(lab.Basket(),false);
lab.positions=[{...ticket,magic:12,stopPnl:-100.5}];eq(plan(),0);
lab.positions=Array.from({length:6},(_,i)=>({...ticket,id:i+1,magic:12}));eq(plan(),0);
lab.positions=[ticket,{...ticket,id:2}];lab.mode='real';eq(lab.Basket(),false);
console.log(checks+' total checks including synthetic position transitions');

const cases=[
 [101.1,101.5,100.95,101.4,101.3,101,97,100,99,99,98,1,65],
 [98,99.2,97.5,99,98,102,98,98.5,99,99,100,1,57],
 [99.8,100.7,99.7,100.6,99.8,103,97,100.2,99,100,99,1,61]
];
for(const [j,r] of cases.entries()){
 eq(v.Setup228(...r,r[5],r[6]),j+1);
 const neg=r.map((x,k)=>k<11?200-x:k===12?100-x:x);
 [neg[1],neg[2]]=[neg[2],neg[1]];[neg[5],neg[6]]=[neg[6],neg[5]];
 eq(v.Setup228(...neg,neg[5],neg[6]),-j-1);
 for(let [k,value] of [[11,0],[12,50],[12,79],[1,110],[5,90]]){
  const bad=r.slice();bad[k]=value;eq(v.Setup228(...bad,bad[5],bad[6]),0)
 }
}
eq(v.Quote228(100,100.1,100,1,9999),true);
for(let r of [[100,100.3,100,1,0],[100,99,100,1,0],[100,100,99,1,0],[100,100,100,1,10000],[100,100,100,1,-1]])eq(v.Quote228(...r),false);
console.log(checks+' checks including mirrored patterns and late quotes');

for(const direction of [1,-1,2,-2,3,-3,0]){
 for(const age of [250,11000]){
  const e=session();
  Object.assign(e,{g_havePrev:true,InpScaleLab:true,InpQualityEntries:true,signalClose228:100,
   g_rsiNow:direction>0?62:38,CurrentSetup228:()=>direction,SetupName228:()=>String(direction),
   Basket:()=>false,PlanLots:()=>.01,g_lastSignalBar:0,pattern228:direction,
   quote:()=>({time:e.now,bid:100,ask:100.1,time_msc:e.now*1000+age}),rcs:['DONE']});
  e.Dispatch(false);eq(e.sent.length,0);e.Dispatch(true);
  eq(e.sent.length,age<10000&&direction!==0?1:0);
  if(e.sent.length){eq(e.sent[0][0],.01);eq(e.sent[0][2],direction>0?100.1:100);}
 }
}
console.log(checks+' total checks including signal routing and stale quote rejection');
