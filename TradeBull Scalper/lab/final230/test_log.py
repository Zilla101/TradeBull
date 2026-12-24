from audit_log import audit
o=dict(symbol='XAUUSDm',start_ms='100',time_ms='100',side='1',entry='3450',TP='3453',SL='3448',event='observe',decision='pass',extraUSD='0.01')
c=dict(o,event='SL',time_ms='200',SL='3450.15',quote='3450.12',netUSD='0.11')
assert audit([o,c])['closedUSD']=='0.11' and audit([o,c])['profitableStops']==1
assert audit([o,dict(c,event='gap')])['unresolvedPasses']==1
assert audit([o])['unresolvedPasses']==1
assert not audit([dict(x,decision='cost') for x in (o,c)])['completedPasses']
assert audit([o,dict(c,event='TP',quote='3453',netUSD='2.99')])['closedUSD']=='2.99'
for records in ([o,o],[c],[o,c,c],[o,dict(c,netUSD='0.12')],[o,dict(c,event='timeout')],[o,dict(c,decision='cost')],[o,dict(o,start_ms='101',time_ms='101')]):
 try:audit(records)
 except ValueError:continue
 raise AssertionError(records)
print('12 log scenarios passed')
