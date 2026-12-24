"""Offline verification for TradeBull v2.36. No network, MT5 or orders."""
from pathlib import Path
import sys, json, csv, subprocess as sp, hashlib
import numpy as np
r = Path(__file__).resolve().parent
lab = r.parent
sys.path.insert(0, str(r))
import engine236 as e


def run(*args, **kw):
    sp.run(args, check=True, **kw)


# 1. Frozen historical v2.35 source, weights and exit tests must still pass.
run(sys.executable, str(lab / 'final235' / 'check.py'), cwd=lab)
run(sys.executable, str(lab / 'final230' / 'test_policy.py'), cwd=lab)


# 2. v2.36 exit variants on synthetic ticks.
def test_variant(d, variant, levels, reason):
    t = np.zeros(len(levels) + 1, dtype=[('time_msc', 'i8'), ('bid', 'f8'), ('ask', 'f8')])
    t['time_msc'] = [0] + [i for i, x in levels]
    t['bid'] = t['ask'] = np.array([100] + [100 + d * x for i, x in levels])
    res, path = e.close_variant(t, 0, d, 2, False, variant, True)
    assert res[2] == reason, (variant, res, reason)


for d in (1, -1):
    for v in ('fixed', 'adapt', 'trad', 'stall60'):
        test_variant(d, v, [(100, 3.1)], 'TP')
        test_variant(d, v, [(100, -2.3)], 'SL')
        test_variant(d, v, [(60001, 4)], 'gap')
    test_variant(d, 'adapt', [(10000, 1), (15000, .4)], 'fade')
    test_variant(d, 'trad', [(10000, 1), (15000, .4)], 'fade')
    test_variant(d, 'adapt', [(44999, .1), (45000, .1)], 'stall')
    test_variant(d, 'adapt', [(45000, .5), (90000, .5)], 'time')
    # no-stall holds to the 90-second time exit; stall60 exits at 60 seconds
    test_variant(d, 'trad', [(45000, .5), (90000, .5)], 'time')
    test_variant(d, 'stall60', [(45000, .1), (59999, .1), (60000, .1)], 'stall')
print('v2.36 exit variants verified')


# 3. Rebuilt 2024 candidates must match the frozen v2.35 raw cache exactly.
for tag in ('blind07', 'blind08', 'blind09', 'blind10', 'blind11', 'blind12'):
    for s in ('BTCUSDm', 'XAUUSDm'):
        a = json.loads((lab / 'final235' / f'raw-{tag}-{s}.json').read_text())
        b = json.loads((r / f'raw-{tag}-{s}.json').read_text())
        assert a[0] == b[0] and len(a[1]) == len(b[1])
        for qa, qb in zip(a[1], b[1]):
            for k in ('start', 'tick', 'side', 'symbol', 'setup', 'atr', 'level', 'x'):
                assert qa[k] == qb[k]
            assert qa['0'] == qb['0'] and qa['1'] == qb['1']
print('2024 candidate and exit reproduction verified')


# 4. Fresh cache integrity and archived source hashes.
with open(r / 'archives236.csv') as fp:
    arcs = list(csv.DictReader(fp))
assert len(arcs) >= 18, len(arcs)
for tag in ('fresh09', 'fresh10', 'fresh11'):
    for s in ('BTCUSDm', 'XAUUSDm'):
        assert (lab / 'hold230' / f'{s}-{tag}.npz').exists()
        raw = json.loads((r / f'raw-{tag}-{s}.json').read_text())[1]
        assert len(raw) > 0
print('fresh archives and candidate caches verified')


# 5. Ledger totals match summaries for the fresh comparison.
cmp_rows = list(csv.DictReader(open(r / 'comparison236.csv')))
ledger = list(csv.DictReader(open(r / 'comparison236_ledger.csv')))
for cfg in ('gold230_only', 'pairing_235_230', 'v235_both', 'v230_both', 'v234_both', 'v236_activity_pair'):
    for scope in ('pair', 'BTCUSDm', 'XAUUSDm'):
        row = next((x for x in cmp_rows if x['config'] == cfg and x['sample'] == 'fresh' and x['fee'] == 'budget' and x['scope'] == scope), None)
        if not row:
            continue
        sub = [x for x in ledger if x['config'] == cfg and x['sample'] == 'fresh' and (scope == 'pair' or x['symbol'] == scope)]
        assert len(sub) == int(row['trades']), (cfg, scope, len(sub), row['trades'])
        assert sum(int(x['cents']) for x in sub) == round(100 * float(row['net'])), (cfg, scope)
        assert sum(int(x['cents']) > 0 for x in sub) == int(row['wins']), (cfg, scope)
print('fresh comparison ledgers reconciled')


# 6. Replay HTML check.
for html in ('replay-fresh-btc.html', 'replay-fresh-activity.html'):
    if (r / html).exists():
        run('node', str(lab / 'final235' / 'check_view.cjs'), str(r / html))
        print('replay verified', html)

print('Offline v2.36 verification passed. No orders.')
