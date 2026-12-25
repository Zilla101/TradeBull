"""v2.37 BTC exit time and target test on old 2024 reserves.
Offline only. No orders, no fresh holdout, no refits. Writes only under final237.
"""
from pathlib import Path
import sys, json, csv, collections, datetime as dt
import numpy as np

r = Path(__file__).resolve().parent
lab = r.parent
sys.path.insert(0, str(lab / 'final236'))
import common as c
from common import ranked, models
from model236 import read_cand, extra_gold
import engine236 as e236

BTC = 'BTCUSDm'
TARGETS = [('T15', 1.5, 180), ('T20', 2.0, 240), ('T25', 2.5, 300), ('T30', 3.0, 360)]
TIMES = [90, 180, 300, 600]
VARIANTS = [(name, mult, cap, t) for name, mult, cap in TARGETS for t in TIMES]

DOWNSAMPLE = {'primary': ['blind10', 'blind11', 'blind12'],
              'confirmation': ['blind07', 'blind08', 'blind09']}


def variant_id(name, t):
    return f'{name}_{t}'


def close_variant(t, k, d, a, b, mult, cap, limit_ms, save=False):
    """Same v2.35/v2.36 exit walker except target multiplier/cap and hard time limit."""
    unit = .01 if b else 1.
    extra = .10 if b else .01
    ms = t['time_msc']
    px = t['bid' if d == 1 else 'ask']
    entry = t['ask' if d == 1 else 'bid'][k]
    spread = t['ask'][k] - t['bid'][k]
    stop = -min(110 if b else 4, max(15 if b else 1, 1.1 * a))
    sl = entry + d * stop
    target = min(cap if b else 6, mult * a)
    tp = entry + d * target
    best = 0.
    low = -spread
    why = 'end'
    path = [[0, px[k], sl]]
    for j in range(k + 1, len(ms)):
        age = int(ms[j] - ms[k])
        price = px[j]
        gain = d * (price - entry)
        if ms[j] - ms[j - 1] > 60000:
            why = 'gap'
            break
        if gain <= stop:
            why = 'SL'
        elif gain >= target:
            gain = target
            price = tp
            why = 'TP'
        elif age >= limit_ms:
            why = 'time'
        elif age >= 15000 and best >= .40 * a and gain <= best * .55:
            why = 'fade'
        elif age >= 45000 and max(best, gain) < .2 * a:
            why = 'stall'
        best = max(best, gain)
        low = min(low, gain)
        if gain >= .80 * a:
            stop = max(stop, extra + .03 * a, gain - .65 * a)
        if save and (why != 'end' or age - path[-1][0] >= 1000 or path[-1][2] != entry + d * stop):
            path.append([age, price, entry + d * stop])
        if why != 'end':
            break
    res = [int(ms[j]), round(gain * unit, 8) if why not in ('gap', 'end') else '', why,
           round(best * unit, 6), round(low * unit, 6), spread * unit, entry, sl, tp, 1]
    return res, path


def make_rows(tag, name, mult, cap, limit_ms, t=None):
    if t is None:
        t = e236.candidates(BTC, tag, False)
    out = []
    for q in read_cand(tag, BTC):
        if not ranked(q, BTC):
            continue
        res, _ = close_variant(t, q['tick'], q['side'], q['atr'], True, mult, cap, limit_ms * 1000)
        values = ['237', q['start'], BTC, q['setup'], q['tick'], q['side'], 'pass', 'normal', *res]
        row = dict(zip('version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail'.split(), values))
        out.append(row)
    return out


def write_csv(name, header, rows):
    with (r / name).open('w', newline='') as fp:
        w = csv.writer(fp)
        w.writerow(header.split())
        w.writerows(rows)


def fee_extra(symbol, fee):
    if fee == 'budget':
        return .001 if symbol[0] == 'B' else .01
    return float(fee)


def summarize(deals, rows, fee):
    st = c.stats(deals)
    spread_by = {(x['start'], x['symbol']): float(x['spread']) for x in rows}
    cost = sum(spread_by[(d[1], d[2])] + fee_extra(d[2], fee) for d in deals)
    net = sum(d[3] for d in deals) / 100
    return st, round(net, 2), round(cost, 2), round(net + cost, 2)


def reasons(deals):
    by = collections.defaultdict(list)
    for d in deals:
        by[d[5]].append(d[3])
    return [[why, len(v), round(sum(v) / 100, 2)] for why, v in sorted(by.items())]


def months(deals):
    by = collections.defaultdict(list)
    for d in deals:
        m = dt.datetime.fromtimestamp(d[1] / 1000, tz=dt.timezone.utc).strftime('%Y-%m')
        by[m].append(d[3])
    return [[m, len(v), round(sum(v) / 100, 2)] for m, v in sorted(by.items())]


def run():
    out = []
    sample_out = []
    reason_rows = []
    month_rows = []
    ledger = []

    # Verify the frozen base T15_90 reproduces the cached v2.35 adaptive outcomes on 2024 quotes.
    for tag in DOWNSAMPLE['primary'] + DOWNSAMPLE['confirmation']:
        t = e236.candidates(BTC, tag, False)
        for q in read_cand(tag, BTC):
            if not ranked(q, BTC):
                continue
            res, _ = close_variant(t, q['tick'], q['side'], q['atr'], True, 1.5, 180, 90000)
            assert res == q['1'], (tag, q['start'], res, q['1'])
    print('Base T15_90 reproduces frozen v2.35 adaptive outcomes on 2024 reserves', flush=True)

    gold_cache = {}
    for sample, tags in DOWNSAMPLE.items():
        s_deals = collections.defaultdict(list)
        s_rows = collections.defaultdict(list)
        for tag in tags:
            t = e236.candidates(BTC, tag, False)
            arrows = []
            for name, mult, cap, tlim in VARIANTS:
                rows = make_rows(tag, name, mult, cap, tlim, t)
                arrows.append((name, mult, cap, tlim, rows))
                for row in rows:
                    ledger.append([sample, variant_id(name, tlim), tag, row['start'], row['symbol'], row['setup'],
                                   row['side'], row['pnl'], row['reason'], row['spread'], row['exit']])
            gold_cache[tag] = extra_gold(tag)

            # Gold control and pair per variant.
            for name, mult, cap, tlim, btc in arrows:
                vid = variant_id(name, tlim)
                for fee in ('budget', '0.05', '0.10'):
                    for scope in ('BTCUSDm', 'pair'):
                        gold = gold_cache[tag] if scope == 'pair' else []
                        ev = sorted(btc + gold, key=lambda x: (x['start'], x['symbol']))
                        deals, skips = c.policy(ev, fee, symbol='BTCUSDm' if scope == 'BTCUSDm' else 'pair')
                        if not deals:
                            continue
                        s_deals[(vid, fee, scope)] += deals
                        s_rows[(vid, scope)] += ev
                        st, net, cost, gross = summarize(deals, ev, fee)
                        out.append([sample, vid, tag, fee, scope, st['trades'], st['wins'], st['winPct'], net,
                                    st['mean'], st['closedDD'], st['PF'], st['activeDays'], st['positiveDays'],
                                    st['exBest'], gross, cost,
                                    sum(d[3] for d in deals if d[2] == 'BTCUSDm') / 100,
                                    sum(d[3] for d in deals if d[2] == 'XAUUSDm') / 100])
                        if fee == 'budget' and scope == 'BTCUSDm':
                            reason_rows += [[sample, vid, tag, *x] for x in reasons(deals)]
                            month_rows += [[sample, vid, tag, *x] for x in months(deals)]

            # Gold control alone for this tag/sample.
            for fee in ('budget', '0.05', '0.10'):
                ev = sorted(gold_cache[tag], key=lambda x: (x['start'], x['symbol']))
                deals, skips = c.policy(ev, fee, symbol='XAUUSDm')
                s_deals[('gold230', fee, 'XAUUSDm')] += deals
                s_rows[('gold230', 'XAUUSDm')] += ev
                st, net, cost, gross = summarize(deals, ev, fee)
                out.append([sample, 'gold230', tag, fee, 'XAUUSDm', st['trades'], st['wins'], st['winPct'], net,
                            st['mean'], st['closedDD'], st['PF'], st['activeDays'], st['positiveDays'],
                            st['exBest'], gross, cost, 0.0, sum(d[3] for d in deals) / 100])
                if fee == 'budget':
                    reason_rows += [[sample, 'gold230', tag, *x] for x in reasons(deals)]
                    month_rows += [[sample, 'gold230', tag, *x] for x in months(deals)]
        for (vid, fee, scope), deals in s_deals.items():
            st, net, cost, gross = summarize(deals, s_rows[(vid, scope)], fee)
            sample_out.append([sample, vid, fee, scope, st['trades'], st['wins'], st['winPct'], net,
                               st['mean'], st['closedDD'], st['PF'], st['activeDays'], st['positiveDays'],
                               st['exBest'], gross, cost,
                               sum(d[3] for d in deals if d[2] == 'BTCUSDm') / 100,
                               sum(d[3] for d in deals if d[2] == 'XAUUSDm') / 100])
        print('sample done', sample, flush=True)

    headers = ('sample variant tag fee scope trades wins winPct net mean closedDD PF activeDays positiveDays '
               'exBest gross cost btcNet goldNet')
    write_csv('exit_experiments237.csv', headers, out)
    write_csv('sample_summary237.csv',
              'sample variant fee scope trades wins winPct net mean closedDD PF activeDays positiveDays '
              'exBest gross cost btcNet goldNet', sample_out)
    write_csv('exit_reasons237.csv', 'sample variant tag reason trades net', reason_rows)
    write_csv('monthly237.csv', 'sample variant tag month trades net', month_rows)
    write_csv('ledger237.csv', 'sample variant tag start symbol setup side pnl reason spread exit', ledger)

    # Aggregate per sample x variant for budget BTC-only and pair, and gold control.
    print('\nAggregate (budget, BTC only / gold control):', flush=True)
    for sample in DOWNSAMPLE:
        print('---', sample, flush=True)
        for name, mult, cap, tlim in VARIANTS:
            vid = variant_id(name, tlim)
            row = next(x for x in sample_out if x[0] == sample and x[1] == vid and x[2] == 'budget' and x[3] == 'BTCUSDm')
            stress = next(x for x in sample_out if x[0] == sample and x[1] == vid and x[2] == '0.05' and x[3] == 'BTCUSDm')
            pair = next(x for x in sample_out if x[0] == sample and x[1] == vid and x[2] == 'budget' and x[3] == 'pair')
            print(f'{vid:9s} n={row[4]:3d} net={row[7]:8.2f} exBest={row[13]:8.2f} stress05={stress[7]:8.2f} pair={pair[7]:8.2f}', flush=True)
        g = next(x for x in sample_out if x[0] == sample and x[1] == 'gold230' and x[2] == 'budget' and x[3] == 'XAUUSDm')
        print('gold230   n=%3d net=%8.2f exBest=%8.2f' % (g[4], g[7], g[13]), flush=True)


if __name__ == '__main__':
    run()
