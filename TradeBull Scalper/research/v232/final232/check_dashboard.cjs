const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const js=fs.readFileSync(__dirname+'/dashboard.html','utf8').split('<script>')[1].split('</script>')[0];
let nodes={set:{value:'holdout'},scope:{value:'pair'},fee:{value:'budget'},rows:{},month:{}};
vm.runInNewContext(js,{document:{getElementById:id=>nodes[id]}});
for(let set of ['holdout','regression','cut'])for(let s of ['pair','BTCUSDm','XAUUSDm'])for(let f of ['budget','0','0.05']){
 nodes.set.value=set;nodes.scope.value=s;nodes.fee.value=f;nodes.set.onchange();
 assert.equal(nodes.rows.innerHTML.split('<tr>').length,8);
 assert.equal(nodes.month.innerHTML.split('<tr>').length,set==='regression'?12:4);
 assert(!/NaN|undefined/.test(nodes.rows.innerHTML+nodes.month.innerHTML));
}
console.log('27 views passed')
