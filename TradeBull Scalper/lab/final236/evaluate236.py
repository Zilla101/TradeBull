"""v2.36 comparison of frozen historical versions, pairing, gold-only and candidate filters.
Covers existing cached samples plus the unused Sep-Nov 2026 holdout when generated.
No orders."""
from common import *
from model236 import make_rows, extra_gold, read_cand, candidate_rows_236
import collections

CONFIGS = ['v230_both', 'v234_both', 'v235_both', 'pairing_235_230', 'gold230_only',
           'v236_activity_pair', 'v236_activity_btc']


def cfg_rows(tag, cfg, variant='adapt'):
    btc_all = lambda v='adapt', pred=None: [q for q in make_rows(tag, 'BTCUSDm', True, v) if not pred or pred(q)]
    gold_all = lambda v='adapt': make_rows(tag, 'XAUUSDm', True, v)
    act = lambda r: r['activity'] >= 1.0 if 'activity' in r else (next((q['x'][7] for q in read_cand(tag, r['symbol']) if q['start'] == r['start']), 0) >= 1.0)
    if cfg == 'v230_both':
        return candidate_rows_236(tag, '230')
    if cfg == 'v234_both':
        return candidate_rows_236(tag, '234')
    if cfg == 'v235_both':
        return btc_all() + gold_all()
    if cfg == 'pairing_235_230':
        return btc_all(variant) + extra_gold(tag)
    if cfg == 'gold230_only':
        return extra_gold(tag)
    if cfg == 'v236_activity_pair':
        rows = [q for q in make_rows(tag, 'BTCUSDm', True, variant) if q['activity'] >= 1.0]
        return rows + extra_gold(tag)
    if cfg == 'v236_activity_btc':
        return [q for q in make_rows(tag, 'BTCUSDm', True, variant) if q['activity'] >= 1.0]
    raise KeyError(cfg)


def has_all(tag, cfg):
    try:
        return len(cfg_rows(tag, cfg)) >= 0
    except (FileNotFoundError, AssertionError, SystemExit):
        return False


def spread_map(tag):
    m = {}
    for s in symbols:
        try:
            for q in read_cand(tag, s):
                res = q.get('1') or q.get('adapt')
                if res:
                    m[(q['start'], s)] = res[5]
        except FileNotFoundError:
            pass
    return m


def run_eval(extra_configs=None, out_prefix='comparison236'):
    configs = CONFIGS + (extra_configs or [])
    rows_out = []; months = []; ledger_out = []
    for sample, tags in samples:
        for cfg in configs:
            avail = []
            for tag in tags:
                try:
                    rr = cfg_rows(tag, cfg)
                    avail.append(tag)
                except (FileNotFoundError, AssertionError, KeyError):
                    pass
            if not avail:
                continue
            for fee in ('budget', '0.05', '0.10'):
                pooled = []
                for tag in avail:
                    rr = cfg_rows(tag, cfg)
                    ev = sorted(rr, key=lambda x: (x['start'], x['symbol']))
                    d, skips = policy(ev, fee)
                    pooled += d
                    if fee == 'budget':
                        sm = {}
                        for row in rr:
                            try:
                                sm[(row['start'], row['symbol'])] = float(row['spread'])
                            except (KeyError, TypeError, ValueError):
                                pass
                        for x in d:
                            ledger_out.append([cfg, sample, tag, *x[:7], sm.get((x[1], x[2]), '')])
                        months.append([cfg, sample, tag, *stats(d).values()])
                for scope in ('pair', 'BTCUSDm', 'XAUUSDm'):
                    sub = [d for d in pooled if scope in ('pair', d[2])]
                    st = stats(sub)
                    lo, hi = bootstrap(sub)
                    sm = spread_map(avail[0]) if False else {}
                    rows_out.append([cfg, sample, fee, scope, st['trades'], st['wins'], st['winPct'], st['net'],
                                     st['mean'], st['closedDD'], st['PF'], st['activeDays'], st['positiveDays'],
                                     st['exBest'], round(lo, 2), round(hi, 2),
                                     sum(d[3] for d in sub if d[2] == 'BTCUSDm') / 100,
                                     sum(d[3] for d in sub if d[2] == 'XAUUSDm') / 100,
                                     sum(d[3] for d in sub if d[5] == 'gap')])
                    if fee == 'budget' and scope == 'pair':
                        print(f"{sample:12s} {cfg:22s} n={st['trades']:4d} net={st['net']:8.2f} dd={st['closedDD']:7.2f} "
                              f"PF={st['PF']} exBest={st['exBest']:7.2f} btc={rows_out[-1][16]:7.2f} gold={rows_out[-1][17]:7.2f}")
    write_csv(out_prefix + '.csv',
              'config sample fee scope trades wins winPct net mean closedDD PF activeDays positiveDays exBest bootLo bootHi btcNet goldNet gaps', rows_out)
    write_csv(out_prefix + '_months.csv',
              'config sample window trades wins winPct net mean closedDD PF activeDays positiveDays exBest', months)
    write_csv(out_prefix + '_ledger.csv',
              'config sample window exitMs entryMs symbol cents setup reason side spread', ledger_out)
    print('comparison rows', len(rows_out), 'months', len(months))


if __name__ == '__main__':
    run_eval()
