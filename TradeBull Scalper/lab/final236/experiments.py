"""v2.36 entry-quality, cost, momentum, setup and abstain experiments on cached candidates.
One factor at a time. No orders. Reads historical final235 caches plus fresh v2.36 caches if present."""
from common import *
import numpy as np

def has_raw(tag):
    return all((lab / 'final235' / f'raw-{tag}-{s}.json').exists() for s in symbols) or \
           all((r / f'raw-{tag}-{s}.json').exists() for s in symbols)

def get_raw(tag, s):
    new = r / f'raw-{tag}-{s}.json'
    return raw(tag, s, r if new.exists() else (lab / 'final235'))

def spread_atr(q, s):
    unit = .01 if s[0] == 'B' else 1.
    return (q['1'][5] / unit) / q['atr']

# Single-factor predicates on a ranked BTC candidate q.
def variants():
    thr = lambda q: ranked(q, 'BTCUSDm')
    X = lambda q, i: q['x'][i]
    return [
        ('abstain_no_btc', lambda q: False, 1),
        ('v235_ranked_adapt', thr, 1),
        ('v235_ranked_fixed', thr, 0),
        ('score_positive', lambda q: model_score(q, 'BTCUSDm') > 0, 1),
        ('cost_atr_le_0.18', lambda q: thr(q) and X(q, 9) <= 0.18, 1),
        ('cost_atr_le_0.15', lambda q: thr(q) and X(q, 9) <= 0.15, 1),
        ('cost_atr_le_0.12', lambda q: thr(q) and X(q, 9) <= 0.12, 1),
        ('cost_atr_le_0.10', lambda q: thr(q) and X(q, 9) <= 0.10, 1),
        ('spread_atr_le_0.15', lambda q: thr(q) and spread_atr(q, 'BTCUSDm') <= 0.15, 1),
        ('spread_atr_le_0.12', lambda q: thr(q) and spread_atr(q, 'BTCUSDm') <= 0.12, 1),
        ('spread_atr_le_0.10', lambda q: thr(q) and spread_atr(q, 'BTCUSDm') <= 0.10, 1),
        ('m5_ge_0.5', lambda q: thr(q) and X(q, 2) >= 0.5, 1),
        ('m5_ge_1.0', lambda q: thr(q) and X(q, 2) >= 1.0, 1),
        ('m5_ge_1.5', lambda q: thr(q) and X(q, 2) >= 1.5, 1),
        ('m15_ge_1.0', lambda q: thr(q) and X(q, 3) >= 1.0, 1),
        ('m15_ge_2.0', lambda q: thr(q) and X(q, 3) >= 2.0, 1),
        ('m15_ge_3.0', lambda q: thr(q) and X(q, 3) >= 3.0, 1),
        ('setup_sweep', lambda q: thr(q) and q['setup'] == 'sweep', 1),
        ('setup_breakout', lambda q: thr(q) and q['setup'] == 'breakout', 1),
        ('setup_continuation', lambda q: thr(q) and q['setup'] == 'continuation', 1),
        ('activity_ge_1.0', lambda q: thr(q) and X(q, 7) >= 1.0, 1),
        ('activity_lt_1.0', lambda q: thr(q) and X(q, 7) < 1.0, 1),
        ('body_ge_0.4', lambda q: thr(q) and X(q, 4) >= 0.4, 1),
        ('body_ge_0.7', lambda q: thr(q) and X(q, 4) >= 0.7, 1),
        ('wick_le_0.20', lambda q: thr(q) and X(q, 5) <= 0.20, 1),
        ('close_wall_ge_0.5', lambda q: thr(q) and X(q, 6) >= 0.5, 1),
        ('tick_ge_0.10', lambda q: thr(q) and X(q, 8) >= 0.10, 1),
        ('tick_ge_0.20', lambda q: thr(q) and X(q, 8) >= 0.20, 1),
        ('unranked_sweep', lambda q: q['setup'] == 'sweep', 1),
        ('unranked_breakout', lambda q: q['setup'] == 'breakout', 1),
        ('unranked_continuation', lambda q: q['setup'] == 'continuation', 1),
    ]

def run_entry():
    rows_out = []; ledger_out = []
    for name, pred, adaptive in variants():
        for sample, tags in samples:
            tags = [t for t in tags if has_raw(t)]
            if not tags:
                continue
            for fee in ('budget', '0.05', '0.10'):
                for scope in ('BTCUSDm', 'pair'):
                    all_deals = []
                    btc_net = 0.; gold_net = 0.
                    for tag in tags:
                        if name == 'abstain_no_btc':
                            btc = []
                        else:
                            btc = [base_rows(q, 'BTCUSDm', bool(adaptive)) for q in get_raw(tag, 'BTCUSDm') if pred(q)]
                        gold = gold230_rows(tag) if scope == 'pair' else []
                        ev = sorted(btc + gold, key=lambda x: (x['start'], x['symbol']))
                        deals, skips = policy(ev, fee)
                        all_deals += deals
                        if fee == 'budget' and scope == 'BTCUSDm':
                            for d in deals:
                                ledger_out.append([name, sample, tag, *d[:7]])
                    if not all_deals and name == 'abstain_no_btc' and scope == 'BTCUSDm':
                        st = stats([])
                        lo = hi = 0.0
                    else:
                        st = stats(all_deals)
                        lo, hi = bootstrap(all_deals)
                    btc_net = sum(d[3] for d in all_deals if d[2] == 'BTCUSDm') / 100
                    gold_net = sum(d[3] for d in all_deals if d[2] == 'XAUUSDm') / 100
                    rows_out.append([name, sample, fee, scope, st['trades'], st['wins'], st['winPct'], st['net'],
                                     st['mean'], st['closedDD'], st['PF'], st['activeDays'], st['positiveDays'],
                                     st['exBest'], round(lo, 2), round(hi, 2), btc_net, gold_net,
                                     sum(1 for d in all_deals if d[5] == 'gap')])
    write_csv('entry_experiments.csv',
              'variant sample fee scope trades wins winPct net mean closedDD PF activeDays positiveDays exBest bootLo bootHi btcNet goldNet gaps',
              rows_out)
    write_csv('entry_ledger.csv',
              'variant sample window exitMs entryMs symbol cents setup reason side',
              ledger_out)
    print('entry experiments rows', len(rows_out), 'ledger', len(ledger_out))

def feature_diagnostics():
    """Feature decile mean net per BTC candidate on training vs validation (diagnostic only)."""
    out = []
    tr = [q for t in train for q in raw(t, 'BTCUSDm') if q['1'][1] != '']
    va = [q for t in validation for q in raw(t, 'BTCUSDm') if q['1'][1] != '']
    for i, feat in enumerate(FEATURES):
        tv = sorted(q['x'][i] for q in tr)
        cuts = [tv[int(len(tv) * p)] for p in (.1, .25, .5, .75, .9)]
        bounds = [-1e9] + cuts + [1e9]
        for k in range(len(bounds) - 1):
            lo, hi = bounds[k], bounds[k + 1]
            for name, data in (('training', tr), ('validation', va)):
                vals = [q['1'][1] - .001 for q in data if lo <= q['x'][i] < hi]
                out.append([feat, k, round(lo, 4), round(hi, 4), name, len(vals),
                            round(sum(vals) / len(vals), 4) if vals else '', round(sum(vals), 2)])
    write_csv('feature_diagnostics.csv', 'feature decile low high sample n meanNet net', out)
    print('feature diagnostics rows', len(out))

def exit_diagnostics():
    rows = []
    for sample, tags in samples:
        tags = [t for t in tags if has_raw(t)]
        if not tags:
            continue
        for version in ('230', '234', '235'):
            for s in symbols:
                if sample == 'training' and version == '235':
                    # training plays were not emitted as CSV; use cached raw outcomes for BTC only
                    pass
                deals = []
                for tag in tags:
                    try:
                        rws = [x for x in candidate_rows(tag, version) if x['symbol'] == s]
                    except AssertionError:
                        continue
                    deals += policy(rws)[0]
                if not deals:
                    continue
                by_reason = collections.defaultdict(list)
                for d in deals:
                    by_reason[d[5]].append(d[3])
                for reason, v in sorted(by_reason.items()):
                    rows.append([sample, version, s, reason, len(v), sum(x > 0 for x in v), round(sum(v) / 100, 2)])
    if rows:
        write_csv('exit_diagnostics.csv', 'sample version symbol reason trades wins net', rows)
        print('exit diagnostics rows', len(rows))

if __name__ == '__main__':
    run_entry()
    feature_diagnostics()
    exit_diagnostics()
