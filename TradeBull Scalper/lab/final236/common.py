"""Shared v2.36 offline research helpers. No MT5, no orders, no network."""
from pathlib import Path
import sys, json, csv, math, collections, hashlib
r = Path(__file__).resolve().parent
lab = r.parent
sys.path.insert(0, str(lab / 'final230'))
import portfolio as p
import numpy as np

symbols = ['BTCUSDm', 'XAUUSDm']
train = ['prior%02d' % i for i in range(1, 13)]
validation = ['public%02d' % i for i in range(1, 9)]
primary = ['blind10', 'blind11', 'blind12']
confirmation = ['blind07', 'blind08', 'blind09']
fresh = ['fresh09', 'fresh10', 'fresh11']
samples = [('training', train), ('validation', validation), ('primary', primary),
           ('confirmation', confirmation), ('fresh', fresh)]

models = json.loads((lab / 'final235' / 'models.json').read_text())
FEATURES = 'sweep breakout m5 m15 body wick close_wall activity tick cost_atr range_atr'.split()


def raw(tag, s, folder=None):
    path = (Path(folder) if folder else (lab / 'final235')) / f'raw-{tag}-{s}.json'
    return json.loads(path.read_text())[1]


def model_score(q, s):
    m = models[s]
    return m['bias'] + sum(a * b for a, b in zip(q['x'], m['weights']))


def ranked(q, s):
    return model_score(q, s) >= models[s]['threshold']


def base_rows(q, s, adaptive=True):
    """Convert a raw candidate record into a portfolio.py candidate row."""
    res = q[str(int(adaptive))]
    values = ['235', q['start'], s, q['setup'], q['tick'], q['side'], 'pass', 'normal', *res]
    return dict(zip('version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail'.split(), values))


def gold230_rows(tag):
    """Frozen v2.30 gold candidate rows from final231 (unchanged historical files)."""
    p.root = lab / 'final231'
    rows = [q for q in p.candidates(tag)['230'] if q['symbol'] == 'XAUUSDm' and q['setup'] != 'outside']
    p.root = r
    return rows


def candidate_rows(tag, version):
    """Historical cached rows for v2.30/v2.34/v2.35 comparisons."""
    folder = {'230': 'final231', '234': 'final234', '235': 'final235'}[version]
    p.root = lab / folder
    rows = [q for q in p.candidates(tag)[version] if q['setup'] != 'outside']
    p.root = r
    return rows


def policy(rows, fee='budget', symbol='pair'):
    return p.policy(rows, True, fee, symbol=symbol)


def stats(deals):
    st = p.stats(sorted(deals))
    keys = 'trades wins winPct net mean closedDD PF activeDays positiveDays exBest'.split()
    return dict(zip(keys, st))


def by_month(deals):
    days = collections.Counter()
    for d in deals:
        days[d[0] // 86400000] += d[3]
    return days


def bootstrap(deals, seed=236, draws=10000):
    days = by_month(deals)
    if not days:
        return (0.0, 0.0)
    arr = np.array(list(days.values())) / 100
    gen = np.random.default_rng(seed)
    samp = gen.choice(arr, (draws, len(arr))).sum(axis=1)
    return tuple(float(x) for x in np.quantile(samp, [.025, .975]))


def write_csv(name, header, rows):
    with (r / name).open('w', newline='') as fp:
        w = csv.writer(fp)
        w.writerow(header.split())
        w.writerows(rows)


def fee_extra(s, fee):
    if fee == 'budget':
        return .001 if s[0] == 'B' else .01
    return float(fee)
