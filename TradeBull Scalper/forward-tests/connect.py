import MetaTrader5 as m
import datetime as dt, time, os, sys
import numpy as np
assert m.initialize(r"C:\Program Files\MetaTrader 5\terminal64.exe",timeout=15000),m.last_error()
a=m.account_info()
assert a and a.trade_mode==m.ACCOUNT_TRADE_MODE_DEMO and a.server.startswith("Exness-MT5Trial"),"Demo required"
t=m.terminal_info()
print(a.server,t.connected,t.trade_allowed,t.tradeapi_disabled,a.trade_allowed,a.trade_expert,t.maxbars,a.currency,a.leverage,flush=True)
assert t.connected
syms=[s.name for s in m.symbols_get() if s.name.startswith(('BTCUSD','XAUUSD'))]
print(syms[:30],flush=True)
for s in syms[:12]:
 i=m.symbol_info(s)
 print(s,i.visible,i.trade_mode,i.point,i.trade_contract_size,i.volume_min,i.trade_tick_size,i.spread,i.time,flush=True)
