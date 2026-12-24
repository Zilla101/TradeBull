const fs=require("fs");
const assert=require('assert/strict');
const code=fs.readFileSync(__dirname+'/classify.cjs','utf8');
const [finish,trail]=Function('require','__dirname',code.slice(0,code.indexOf('const [btc'))+'return [extract("Finish"),extract("Trail")]')(require,__dirname);
const rows=JSON.parse(fs.readFileSync(0,'utf8'));
for(const [entry,d,sl0,tp,point,expect,path] of rows){
 let sl=sl0, mfe=0,mae=-expect.spreadUSD,unit=point===.01?.01:1,matched=false;
 for(const [stamp,actual,atr] of path){
  let reason=finish(d,actual,sl,tp,stamp-expect.entryMs);
  let price=reason===2?tp:actual, gain=d*(price-entry);
  mfe=Math.max(mfe,gain*unit);mae=Math.min(mae,gain*unit);
  if(reason){
   assert.equal(['','SL','TP','timeout'][reason],expect.result);
   assert.equal(stamp,+expect.exitMs);
   assert(Math.abs(gain*unit-expect.grossUSD)<.000001);
   assert(Math.abs(mfe-expect.MFE)<.00001 && Math.abs(mae-expect.MAE)<.00001);
   matched=true;break;
  }
  sl=trail(d,gain,atr,entry,sl,110*point,point);
 }
 assert(matched);
}
console.log(rows.length+' shadow exits verified');
