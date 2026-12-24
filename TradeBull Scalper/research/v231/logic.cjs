// Offline translation of scalar functions from this build. No platform or order services.
const fs=require('fs'),assert=require('assert/strict');
const src=fs.readFileSync(__dirname+'/TradeBullShadow.mq5','utf8');
assert(!/CTrade|OrderSend|PositionClose|PositionModify|#include|#import|TRADE_ACTION_|[.]Buy\(|[.]Sell\(/.test(src));
function get(name){
 const start=src.search(new RegExp('^(int|double) '+name+'\\(','m'));
 assert(start>=0);
 const cut=src.slice(start,src.indexOf('\n}',start)+2)
   .replace(/^(int|double) /,'function ').replace(/\b(int|double|long) (?=[a-zA-Z]+[,\)])/g,'')
   .replace(/\b(int|double|long) /g,'let ').replaceAll('MathAbs','Math.abs').replaceAll('MathMin','Math.min').replaceAll('MathMax','Math.max');
 return Function('return '+cut)();
}
const [setup,gate,target,cooldown,finish,trail]=['Setup','Gate','TargetDistance','Cooldown','Finish','Trail'].map(get);
function decide(row){
 let [b,o,h,l,c,p,f,s,old,os,a,r,bi,sl,t,u,bid,ask,age]=row;
 const id=setup(b,o,h,l,c,p,f,s,old,a,r,bi,sl,t,u);
 if(!id)return null;
 const side=Math.sign(id),strong=+(Math.abs(id)===2);
 const gateCode=gate(b,strong,side,bid,ask,c,a,t,u,b?0.1:0.01,age);
 const price=side>0?ask:bid;
 return [side,strong,gateCode,target(b,strong,side,price,t,u,a)];
}
module.exports={setup,gate,target,cooldown,finish,trail,decide};
if(require.main===module)process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(decide)));
