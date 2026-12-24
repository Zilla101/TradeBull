def readiness(now,connected,rows,end,start,reconnected=0):
    if not connected:return 'offline'
    if len(rows)!=2:return 'waiting for pair'
    for row in rows.values():
        if row[11]=='true':return 'shutdown'
        if int(row[0])<=reconnected or not -2<=now-int(row[0])<=25 or row[2]!='true':return 'waiting for fresh charts'
        if int(row[8])!=end:return 'waiting for clock' if now-start<45 else 'clock mismatch'
    return 'ready'

def flat(check,terminal,account):
    info=terminal()
    if not info or not info.connected or not check():return False
    ps,orders=account()
    return not ps and not orders and check() and terminal().connected
