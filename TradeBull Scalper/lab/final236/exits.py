"""v2.36 exit-variant experiments on 2024 reserves and fresh holdout.
One factor at a time on the BTC v2.35 ranked setup; gold remains the unchanged v2.30 control."""
from common import *
from model236 import make_rows, extra_gold, read_cand, KEY
import collections

VARIANTS = ['fixed', 'adapt', 'trad', 'stall60']


def run_exits():
    out = []; reasons = []
    sets = [('primary', primary), ('confirmation', confirmation), ('fresh', fresh)]
    for sample, tags in sets:
        tags = [t for t in tags if all((r / f'raw-{t}-{s}.json').exists() for s in symbols)]
        if not tags:
            continue
        for variant in VARIANTS:
            for fee in ('budget', '0.05', '0.10'):
                for scope in ('BTCUSDm', 'pair'):
                    all_deals = []
                    for tag in tags:
                        btc = make_rows(tag, 'BTCUSDm', True, variant)
                        gold = extra_gold(tag) if scope == 'pair' else []
                        ev = sorted(btc + gold, key=lambda x: (x['start'], x['symbol']))
                        d, _ = policy(ev, fee)
                        all_deals += d
                        if fee == 'budget' and scope == 'BTCUSDm':
                            byr = collections.defaultdict(list)
                            for x in d:
                                byr[x[5]].append(x[3])
                            for why, v in sorted(byr.items()):
                                reasons.append([sample, variant, why, len(v), round(sum(v) / 100, 2)])
                    st = stats(all_deals)
                    lo, hi = bootstrap(all_deals)
                    out.append([sample, variant, fee, scope, st['trades'], st['wins'], st['winPct'], st['net'],
                                st['mean'], st['closedDD'], st['PF'], st['activeDays'], st['positiveDays'],
                                st['exBest'], round(lo, 2), round(hi, 2),
                                sum(d[3] for d in all_deals if d[2] == 'BTCUSDm') / 100,
                                sum(d[3] for d in all_deals if d[2] == 'XAUUSDm') / 100])
    write_csv('exit_experiments.csv',
              'sample variant fee scope trades wins winPct net mean closedDD PF activeDays positiveDays exBest bootLo bootHi btcNet goldNet', out)
    write_csv('exit_reasons.csv', 'sample variant reason trades net', reasons)
    print('exit experiments rows', len(out))
    for x in out:
        if x[2] == 'budget':
            print(f"{x[0]:12s} {x[1]:8s} {x[3]:8s} n={x[4]:4d} net={x[7]:8.2f} dd={x[9]:7.2f} PF={x[10]} exBest={x[13]:7.2f} btc={x[16]:7.2f} gold={x[17]:7.2f}")


if __name__ == '__main__':
    run_exits()
