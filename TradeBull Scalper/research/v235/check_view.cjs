const fs=require('fs'),vm=require('vm'),assert=require('assert')
const html=fs.readFileSync(process.argv[2],'utf8'),dom={},test=html.split('<script>')[1].split('</script>')[0]
vm.runInNewContext(test+`
for(let s of ['BTCUSD','XAUUSD',''])for(let e of ['','SL','TP','time','stall','fade']){
 $('sym').value=s;$('reason').value=e;filter()
 if(!a.length)continue
 $('next').onclick();$('prev').onclick()
 for(let i=0;i<a.length;i++){
 choose(i);assert(x===a[i]);assert(!/NaN|undefined|Infinity/.test($('chart').innerHTML));assert($('net').textContent.endsWith(money(x.cents/100)))
 draw(0);draw(Math.floor(dur/2));assert($('chart').innerHTML.includes('circle'))
 }
}
console.log(data.length,'trades verified')
`,{document:{getElementById:id=>dom[id]??={style:{},value:''}},clearInterval,console,assert})
