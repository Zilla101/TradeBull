from portfolio import *
def r(i,s='B',p=-1,why='SL',span=1000):
 return dict(start=i*1000,exit=i*1000+span,symbol=s,setup='normal',side=1,gate='pass',mode='normal',reason=why,pnl=p,mfe=1,mae=-1)
cases=[r(0),r(2),r(4),r(6,'X'),r(1804),r(1805)]
t,sk=policy(cases,True,'0');assert [a[1] for a in t]==[0,2000,4000,6000,1805000] and sk['recovery']==1
t,sk=policy(cases,False,'0');assert len(t)==3 and sk['recovery']==3
t,sk=policy([r(1,span=5000),r(2),r(2,'X')],True,'0');assert len(t)==2 and sk['busy']==1
t,sk=policy([r(1,p=-300),r(2,'X'),r(86400)],True,'0');assert len(t)==2 and sk['daily']==1
t,sk=policy([r(0),r(1),r(2,p=2),r(3),r(4)],True,'0');assert len(t)==5
t,sk=policy([r(0,why='gap'),r(1),r(2,'X')],True,'0');assert len(t)==1 and sk['unresolved']==1
t,sk=policy([r(0),r(1),r(2),r(86400)],False,'0');assert len(t)==4
t,sk=policy([r(0,p=0.02),r(1,p=0.02),r(2,p=0.02),r(3,p=1)],False,'0.05');assert len(t)==3
print('8 chronological risk scenarios passed')
