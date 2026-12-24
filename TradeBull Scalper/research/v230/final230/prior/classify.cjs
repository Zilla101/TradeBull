// Test our own scalar MQL functions in Node without loading MT5.
const fs=require("fs"),assert=require("assert/strict");
const source=fs.readFileSync(__dirname+'/TradeBullShadow.mq5','utf8');
assert(!/OrderSend|[.]Buy\(|[.]Sell\(|#include|#import|PositionClose|PositionModify|TRADE_ACTION_|CTrade/.test(source));
function extract(name){
 const i=source.search(new RegExp('^(int|double) '+name+'\\(','m')); assert(i>=0);
 let body=source.slice(i,source.indexOf('\n}',i)+2);
 body=body.replace(/^(int|double) /,'function ').replace(/\b(int|double|long) (?=[a-zA-Z]+[,\)])/g,'').replace(/\b(int|double|bool) /g,'let ').replaceAll('MathAbs','Math.abs').replaceAll('MathMax','Math.max');
 return Function('return '+body)();
}
const [btc,gold,gate,finish,trail]=['BitcoinSignal','GoldSignal','Gate','Finish','Trail'].map(extract);
if(process.argv[2]=='test'){
 let n=0;function eq(a,b){assert.equal(a,b);n++}
 let x=[105,113,104,112,106,106,100,105,10,61,20,1],y=[99,100.4,98.6,100,99.2,103,99,1,52,5,.1];
 eq(btc(...x),1);eq(gold(...y),1);
 for(let [r,fn,m] of [[x,btc,8],[y,gold,7]]){
  let v=r.map((a,i)=>i<m?300-a:i==m?a:i==m+1?100-a:-a);
  [v[1],v[2]]=[v[2],v[1]];if(m===7)[v[5],v[6]]=[v[6],v[5]];
  eq(fn(...v),-1);
  for(let a of [0,-1,999]){let z=r.slice();z[m]=a;eq(fn(...z),0)}
 }
 for(let d of [-1,1]){
  for(let k=1;k<=300;k++){
   let b=100+k/1000;
   eq(gate(d,100,b,100,1,103,97,.01,300,.35),k<170?0:k>170?3:(b-100+.01>.18?3:0));
  }
  eq(gate(d,100,100.01,100,1,100.4,99.6,.01,20,.35),4);
  eq(gate(d,100,100.01,99,1,103,97,.01,10,.35),2);
  eq(gate(d,100,100.01,100,1,103,97,.01,10000,.35),1);
  eq(finish(d,100+d*2,100-d,100+2*d,900001),2);
  eq(finish(d,100-d,100-d,100+2*d,900001),1);
  eq(finish(d,100,100-d,100+2*d,900000),3);
  eq(finish(d,100,100-d,100+2*d,899999),0);
  let stop=100-d;
  for(let i=0;i<100;i++){let next=trail(d,i/20,1,100,stop,.1,.01);eq(d*(next-stop)>=0,true);stop=next}
 }
 console.log(n+' checks passed. Static no-order check passed.');
}else{
 const rows=JSON.parse(fs.readFileSync(0,'utf8'));
 process.stdout.write(JSON.stringify(rows.map(([b,o,h,l,c,p,f,s,of,a,r,bi,sl,t,u,bid,ask,age])=>{
  const side=b?btc(o,h,l,c,p,f,s,of,a,r,bi,sl):gold(o,h,l,c,p,t,u,a,r,bi,sl);
  return [side,gate(side,bid,ask,c,a,t,u,b?.1:.01,age,b?30:.35)];
 })));
}
