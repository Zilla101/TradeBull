const {finish,trail}=require('./logic.cjs'),assert=require('node:assert/strict');
const fs=require('fs');
const batch=JSON.parse(fs.readFileSync(0,'utf8'));
let n=0;
for(const [b,dir,entry,initial,tp,start,exit,pnl,reason,mfe,mae,spread,path] of batch){
 let stop=initial,best=0,worst=-spread,found=false;
 const point=b?.01:.001,unit=b?.01:1;
 let previous=start;
 for(const [stamp,px,atr] of path){
  if(stamp-previous>60000)break;
  previous=stamp;
  const why=finish(b,dir,px,stop,tp,stamp-start);
  const delta=dir*((why===2?tp:px)-entry);
  best=Math.max(best,unit*delta);worst=Math.min(worst,unit*delta);
  if(why){
   assert.equal(exit,stamp);assert.equal(reason,['','SL','TP','time'][why]);
   assert(Math.abs(delta*unit-pnl)<.000001);
   assert(Math.abs(best-mfe)<.00001 && Math.abs(worst-mae)<.00001);
   found=true;break;
  }
  stop=trail(b,dir,delta,atr,entry,stop,110*point,point);
 }
 assert(found);n++;
}
console.log(n);
