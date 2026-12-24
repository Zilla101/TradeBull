from model import *
import re
source=(r/'TradeBullShadow.mq5').read_bytes()
assert hashlib.sha256(source).hexdigest()=='0f598adefe4dbcd1e7487a5057fdfb5e663844dec4f93110b381f24a65c7496b'
assert not re.search(rb'CTrade|OrderSend|TRADE_ACTION|#include|#import',source)
models=json.loads((r/'models.json').read_text())
for sym,key in zip(symbols,['wb','wg']):
 q=models[sym]
 values=re.search(key+r'\[13\]=\{([^}]+)',source.decode())[1]
 assert list(map(float,values.split(',')))==[q['bias'],*q['weights'],q['threshold']]
def test(d,levels,reason,adaptive=True):
 t=np.zeros(len(levels)+1,dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])
 t['time_msc']=[0]+[i for i,x in levels]
 t['bid']=t['ask']=np.array([100]+[100+d*x for i,x in levels])
 res,path=close(t,0,d,2,False,adaptive,True)
 assert res[2]==reason,(res,reason)
for d in [1,-1]:
 test(d,[(100,3.1)],'TP')
 test(d,[(100,-2.3)],'SL')
 test(d,[(10000,1),(15000,.4)],'fade')
 test(d,[(44999,.1),(45000,.1)],'stall')
 test(d,[(45000,.5),(90000,.5)],'time')
 test(d,[(5000,2),(5100,.5)],'SL')
 test(d,[(60001,4)],'gap')
 test(d,[(45000,.1),(90000,3.1)],'TP',False)
print('Source, model weights and 16 exit scenarios verified')


