const {pattern,gate,risk,cooldown,finish,trail,decide}=require('./logic.cjs'),assert=require('node:assert/strict');
let n=0;function eq(a,b){assert.equal(a===0?0:a,b);n++}
for(let d of [1,-1]){
 const flip=x=>d===1?x:200-x;
 for(let edge of [90,99.8])for(let price of [100,102,104]){
  const row=[flip(d===1?106:99),flip(d===1?99:106),flip(price),flip(98),flip(99.5),flip(98.2),d,105,95,flip(d===1?120:edge),flip(d===1?edge:120),2]
  const expected=(price===100?1:0)+(price===100&&edge>90?2:0)
  eq(pattern(...row),expected?d*expected:0);
  row[6]=0;eq(pattern(...row),0);
 }
 for(let b of [0,1])for(let i=1;i<201;i++){
  const a=i/5,sl=100-d*risk(b,a),tp=100+2*d*risk(b,a);
  eq(finish(d,sl,sl,tp,0),1);eq(finish(d,tp,sl,tp,900000),2);eq(finish(d,100,sl,tp,900000),3);
  eq(risk(b,a)>=(b?15:1.5)&&risk(b,a)<=(b?80:6),true);
  eq(d*(trail(b,d,a,a,100,sl,.1,.01)-sl)>=0,true);
 }
}
eq(pattern(106,95,96,94,95,95,1,105,95,120,95.8,2),2);
eq(pattern(106,95,96,95.1,95,95,1,105,95,120,95.8,2),0);
eq(gate(0,1,100,100.2,100,2,105,90,.01,10000),1);
eq(gate(0,1,100,100.2,100,2,101,90,.01,0),4);
eq(gate(0,1,100,100.36,100,4,105,90,.01,0),3);
eq(gate(1,1,100,101,100,10,130,90,.1,0),0);
eq(gate(1,1,100,101,96,10,130,90,.1,0),2);
eq(cooldown(3),1800);eq(cooldown(2),0);
console.log(n,'checks passed')

