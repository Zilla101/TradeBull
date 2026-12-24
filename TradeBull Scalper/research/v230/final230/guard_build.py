"""Generate a separate research observer, leaving the scored build immutable."""
from generate import root
src=(root/'TradeBullShadow.mq5').read_text()
fn="""// Historical proxy only. Last known gap cannot predict a special holiday.
bool NearPriorBreak(datetime now){
   datetime stamps[];
   int n=CopyTime(_Symbol,PERIOD_M1,0,3000,stamps);
   if(n<2) return true;
   for(int k=n-2;k>=0;k--){
      if(stamps[k+1]-stamps[k]<=1800) continue;
      long remaining=((long)stamps[k]+60-(long)now)%86400;
      if(remaining<0) remaining+=86400;
      return remaining<=960;
   }
   return false;
}
"""
src=src.replace('TB230','TB230G').replace('2.30   SHADOW','2.30 GUARD   SHADOW')
src=src.replace('void OnTick(){',fn+'void OnTick(){')
key='   if(active>=20)'
assert src.count(key)==1
src=src.replace(key,'   if(!btc && why=="pass" && NearPriorBreak(q.time)) why="session_buffer";\n'+key)
assert 'OrderSend' not in src and 'CTrade' not in src
out=root/'guard'
out.mkdir(exist_ok=True)
(out/'TradeBullGuard.mq5').write_text(src)

