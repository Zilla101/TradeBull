// Use the frozen EA's arithmetic directly. Only scalar type keywords need translation.
const fs=require('node:fs');
const src=fs.readFileSync(__dirname+'/TradeBullScalper.mq5','utf8');
function scalar(name){
 const i=src.search(new RegExp('^(int|bool) '+name+'\\(','m'));
 if(i<0)throw Error(name);
 let body=src.slice(i,src.indexOf('\n}',i)+2);
 body=body.replace(/^(int|bool) /,'function ').replace(/\b(double|long) (?=[a-zA-Z]+[,\)])/g,'').replace(/\b(int|double|bool) /g,'let ').replaceAll('MathAbs','Math.abs');
 return Function('return '+body)();
}
const setup=scalar('Setup228'),quote=scalar('Quote228');
const rows=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(rows.map(r=>quote(r[13],r[14],r[3],r[11],r[15])?setup(...r.slice(0,13),r[16],r[17]):0)));
