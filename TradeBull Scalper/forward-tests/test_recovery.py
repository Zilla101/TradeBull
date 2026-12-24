from recovery import readiness,flat
from types import SimpleNamespace
def row(t,ok='true',end=1000):
 return [str(t),'symbol',ok]+[0]*5+[end,0,0,'false']
rows={'btc':row(100),'gold':row(100)}
def test(now,connected=True,after=0):return readiness(now,connected,rows,1000,0,after)
assert test(100)=='ready'
assert test(101,False)=='offline'
assert test(110,True,109)=='waiting for fresh charts'
rows['btc']=row(111)
assert test(111,True,109)=='waiting for fresh charts'
rows['gold']=row(112,'false')
assert test(112,True,109)=='waiting for fresh charts'
rows['gold']=row(113)
assert test(113,True,109)=='ready'
assert test(150)=='waiting for fresh charts'
rows['gold']=row(113,end=999)
assert test(114)=='clock mismatch'
rows['gold'][11]='true'
assert test(115)=='shutdown'
for connection,identity,positions,orders,expected in [(0,1,[],[],False),(1,0,[],[],False),(1,1,[1],[],False),(1,1,[],[1],False),(1,1,[],[],True)]:
 assert flat(lambda:identity,lambda:SimpleNamespace(connected=connection),lambda:(positions,orders))==expected
print('14 recovery checks passed')
