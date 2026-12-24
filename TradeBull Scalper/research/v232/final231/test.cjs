const {setup,gate,target,cooldown,finish,trail}=require('./logic.cjs'),assert=require('node:assert/strict');
let count=0;const eq=(a,b)=>{assert.equal(a,b);count++};
const btc=[1,98,103,98,102,99,100,99,99,10,64,0,0,101,90];
const gold=[0,99,100.5,98.9,100.4,99,100,99,99.5,2,60,-1,0.1,105,95];
const fade=[0,99.6,100.5,99,100.4,99.5,101.4,102,101.5,2,44,0,0,105,99.5];
for(const [row,id] of [[btc,2],[gold,2],[fade,1],[[1,96,102,91,101,95,106,108,105,10,42,0,0,124,94],1]]){
 eq(setup(...row),id);
 const [b,o,h,l,c,p,f,s,old,a,r,bi,sl,t,u]=row;
 eq(setup(b,200-o,200-l,200-h,200-c,200-p,200-f,200-s,200-old,a,100-r,-bi,-sl,200-u,200-t),-id);
 for(let k of [0,-1,1000]){const x=[...row];x[9]=k;eq(setup(...x),0)}
}
eq(gate(1,1,1,100,101,100,10,101,60,.1,0),4);
eq(gate(1,1,1,100,101,100,10,99,60,.1,0),0);
eq(gate(1,1,1,100,102,100,10,99,60,.1,0),3);
eq(gate(1,0,1,100,101,100,10,115,60,.1,0),4);
eq(gate(0,0,1,100,100.2,100,2,105,90,.01,10000),1);
eq(gate(0,0,1,100,100.2,100,2,103,90,.01,0),4);
eq(cooldown(2),0);eq(cooldown(3),1800);
for(const d of [-1,1])for(const b of [0,1])for(let i=1;i<=200;i++){
 const a=b?i:i/25,sl=100-d*a,tp=100+d*a;
 eq(finish(d,sl,sl,tp,0),1);eq(finish(d,tp,sl,tp,900000),2);eq(finish(d,100,sl,tp,900000),3);
 const t=target(b,1,d,100,115,85,a);eq(t>=(b?20:2)&&t<=(b?120:9),true);
 eq(d*(trail(b,d,a,a,100,sl,.1,.01)-sl)>=0,true);
}
console.log(count,'checks passed')

