const {btc,gold,momentum,gate,target,cooldown,finish,trail,decide}=require('./logic.cjs'),A=require('node:assert/strict');
let n=0;function eq(a,b){A.equal(a,b);n++}
const bull=[105,113,104,112,106,106,100,105,10,61,20,1],metal=[99.8,100.7,99.7,100.6,99.8,100.2,99,100,99,1,61,5,.2];
for(const [x,fn,m] of [[bull,btc,8],[metal,gold,9]]){
 eq(fn(...x),1);
 let y=x.map((v,i)=>i<m?300-v:i===m?v:i===m+1?100-v:-v);
 [y[1],y[2]]=[y[2],y[1]];eq(fn(...y),-1);
 for(let bad of [0,-10,999]){let z=x.slice();z[m]=bad;eq(fn(...z),0)}
 let z=x.slice();z[m+3]*=-1;eq(fn(...z),0);
}
eq(cooldown(2),0);eq(cooldown(3),1800);
for(let d of [1,-1]){
 eq(momentum(d,100,100+5*d,10,50+10*d,100+3*d,100),1);
 eq(momentum(d,100,100+2*d,10,50+11*d,100+3*d,100),0);
 eq(gate(1,1,d,100,100.1,100,10,101,99,0.1,200),0);
 eq(gate(1,0,d,100,100.1,100,10,101,99,0.1,200),4);
 eq(gate(0,1,d,100,100.1,100,1,101,99,0.01,200),4);
 eq(gate(0,0,d,100,100.1,100,1,105,95,0.01,200),0);
 eq(gate(1,1,d,100,100.1,100,10,110,90,0,10000),1);
 eq(gate(1,1,d,100,100.1,103,10,110,90,0,100),2);
 eq(gate(1,1,d,100,102,100,10,110,90,0,100),3);
 eq(target(1,1,d,100,105,95,30),75);
 eq(target(1,0,d,100,105,95,30),52.5);
 eq(target(0,0,d,100,103,97,2),2.8);
 eq(finish(d,100+2*d,100-d,100+2*d,900000),2);
 eq(finish(d,100-d,100-d,100+2*d,900000),1);
 eq(finish(d,100,100-d,100+2*d,900000),3);
 eq(finish(d,100,100-d,100+2*d,899999),0);
 eq(trail(0,d,1,1,100,100-d,.1,.001),100-d);
 eq(trail(1,d,1,1,100,100-d,.1,.001),100+d*.1);
 for(let btcFlag of [0,1]){
  let st=100-d;
  for(let i=0;i<400;i++){
   const gain=i/80;
   const next=trail(btcFlag,d,gain,1,100,st,.1,.01);
   eq((next-st)*d>=0,true);eq((100+d*gain-next)*d>0,true);st=next;
  }
 }
}
console.log(n+' checks, including order isolation, mirrored signals and exit boundaries');
