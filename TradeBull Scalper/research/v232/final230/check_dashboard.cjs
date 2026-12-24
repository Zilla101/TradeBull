const fs=require('fs'),vm=require('vm'),assert=require('assert');
const js=fs.readFileSync(__dirname+'/dashboard.html','utf8').split('<script>')[1].split('</script>')[0];
const nodes={'#scope':{value:'pair'},'#set':{value:'all_'}};
const ctx={document:{querySelector:k=>nodes[k]??={}}};
vm.runInNewContext(js,ctx);
for(const v of ['full_','prior_','all_','','confirm_'])for(const s of ['pair','BTCUSDm','XAUUSDm']){
 nodes['#set'].value=v; nodes['#scope'].value=s; nodes['#scope'].onchange();
 assert(!/NaN|Infinity/.test(nodes.svg.innerHTML+nodes.tbody.innerHTML));
 assert.equal(nodes.svg.innerHTML.split('<polyline').length,6);
 assert.equal(nodes.tbody.innerHTML.split('<tr').length,6);
}
console.log('All 15 dashboard views reconciled');

