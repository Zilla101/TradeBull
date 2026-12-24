"""v2.36 candidate engine. Same entry features as v2.35 plus pre-specified exit variants.
No MT5 or order access. Writes raw-{tag}-{symbol}.json under final236 only."""
from pathlib import Path
import sys, json, collections, hashlib
import numpy as np
r = Path(__file__).resolve().parent
lab = r.parent
sys.path.insert(0, str(lab / 'final230'))
import generate as g
from session_check import guard

symbols = ['BTCUSDm', 'XAUUSDm']
features = 'sweep breakout m5 m15 body wick extension activity tick cost strength'.split()
labels = ['continuation', 'sweep', 'breakout']

def close_variant(t, k, d, a, b, variant, save=False):
    """variant: fixed, adapt, trad (no stall), stall60. Same v2.35 levels and rules otherwise."""
    adaptive = variant != 'fixed'
    stall_age = {'adapt': 45000, 'trad': None, 'stall60': 60000}.get(variant)
    unit = .01 if b else 1.; extra = .10 if b else .01
    ms = t['time_msc']; px = t['bid' if d == 1 else 'ask']; entry = t['ask' if d == 1 else 'bid'][k]
    spread = t['ask'][k] - t['bid'][k]; stop = -min(110 if b else 4, max(15 if b else 1, 1.1 * a))
    sl = entry + d * stop; target = min(180 if b else 6, 1.5 * a); tp = entry + d * target
    best = 0.; low = -spread; why = 'end'; path = [[0, px[k], sl]]
    for j in range(k + 1, len(ms)):
        age = int(ms[j] - ms[k]); price = px[j]; gain = d * (price - entry)
        if ms[j] - ms[j - 1] > 60000: why = 'gap'; break
        if gain <= stop: why = 'SL'
        elif gain >= target: gain = target; price = tp; why = 'TP'
        elif age >= 90000: why = 'time'
        elif adaptive and age >= 15000 and best >= .40 * a and gain <= best * .55: why = 'fade'
        elif adaptive and stall_age is not None and age >= stall_age and max(best, gain) < .2 * a: why = 'stall'
        best = max(best, gain); low = min(low, gain)
        if adaptive and gain >= .80 * a: stop = max(stop, extra + .03 * a, gain - .65 * a)
        if save and (why != 'end' or age - path[-1][0] >= 1000 or path[-1][2] != entry + d * stop):
            path.append([age, price, entry + d * stop])
        if why != 'end': break
    res = [int(ms[j]), round(gain * unit, 8) if why not in ('gap', 'end') else '', why, round(best * unit, 6),
           round(low * unit, 6), spread * unit, entry, sl, tp, int(adaptive)]
    return res, path

# Backwards-compatible name used by checks.
def close(t, k, d, a, b, adaptive, save=False):
    return close_variant(t, k, d, a, b, 'adapt' if adaptive else 'fixed', save)

def candidates(s, tag, build=True):
    b = s[0] == 'B'
    with np.load(g.D / f'{s}-{tag}.npz') as z:
        t = z['ticks']; start = int(z['start']); end = int(z['end']); m = z['bars']
        t = t[t['time_msc'].searchsorted(start * 1000):]
    if not build: return t
    ms = t['time_msc']; assert np.all(np.diff(ms) >= 0) and np.all(t['ask'] >= t['bid']) and np.all(t['bid'] > 0)
    rows = []; times = m['time']; cl = m['close']; extra = .1 if b else .01
    tr = np.maximum(m['high'][1:], cl[:-1]) - np.minimum(m['low'][1:], cl[:-1])
    idx = np.flatnonzero((times >= start) & (times < end - 900))
    if tag == 'public03': idx = idx[times[idx] < 1774828800 - 900]
    bar = times[idx]; ks = ms.searchsorted(bar * 1000 + 5000)
    a5 = times.searchsorted(bar // 300 * 300); a15 = times.searchsorted(bar // 900 * 900)
    counts = collections.Counter()
    for i, k, u, v in zip(idx, ks, a5, a15):
        now = times[i]
        if now - times[i - 60] != 3600 or k >= len(ms) or ms[k] - now * 1000 >= 10000: continue
        c = m[i - 1]; d = 1 if c['close'] > c['open'] else -1
        a = tr[i - 15:i - 1].mean()
        if a <= 0: continue
        body = abs(c['close'] - c['open']) / a
        if body < .24 or c['high'] - c['low'] > 2.5 * a: continue
        f = d * (cl[u - 1] - cl[u - 16]) / a; h = d * (cl[v - 1] - cl[v - 46]) / a
        if f <= 0 or h <= 0: continue
        wick = c['low'] if d == 1 else c['high']
        if d * (cl[i - 1] - wick) < .65 * (c['high'] - c['low']): continue
        q = m[i - 21:i - 1]; top = q['high'].max(); bottom = q['low'].min()
        wall = top if d == 1 else bottom; other = bottom if d == 1 else top
        sweep = d * (other - wick) > 0 and d * (cl[i - 1] - other) > 0
        breakout = d * (cl[i - 1] - wall) > 0
        cont = d * (wick - cl[i - 11:i - 1].mean()) <= 0
        if not (sweep or breakout or cont): continue
        typ = 1 if sweep else 2 if breakout else 0
        counts[labels[typ]] += 1
        tick = d * (t['bid'][k] - m[i]['open']) / a
        if tick < 0 or tick > .35 or d * (t['bid'][k] - cl[i - 1]) < -.1 * a: counts['tick'] += 1; continue
        spread = t['ask'][k] - t['bid'][k]; cost = spread + extra
        limit = min(110 if b else 4, max(15 if b else 1, 1.1 * a))
        if spread > (30 if b else .35) or cost > .22 * a or cost > .25 * limit: counts['cost'] += 1; continue
        if not b and guard(times, int(ms[k]) // 1000): counts['session'] += 1; continue
        activity = c['tick_volume'] / q['tick_volume'].mean()
        x = [int(sweep), int(breakout), min(f, 5), min(h, 8), body, d * (c['open'] - wick) / a,
             d * (cl[i - 1] - wall) / a, min(activity, 3), tick, cost / a, (c['high'] - c['low']) / a]
        rows.append(dict(start=int(ms[k]), tick=int(k), side=d, symbol=s, setup=labels[typ], atr=a,
                         level=other if sweep else wall if breakout else cl[i - 11:i - 1].mean(), x=x))
    return t, rows, counts

def cache(s, tag):
    t, rows, counts = candidates(s, tag)
    for q in rows:
        for variant in ('fixed', 'adapt', 'trad', 'stall60'):
            q[variant] = close_variant(t, q['tick'], q['side'], q['atr'], s[0] == 'B', variant)[0]
        # v2.35 compatibility keys
        q['0'] = q['fixed']; q['1'] = q['adapt']
    (r / f'raw-{tag}-{s}.json').write_text(json.dumps([counts, rows], separators=(',', ':')))
    print(s, tag, len(rows), counts, flush=True)

if __name__ == '__main__':
    for tag in sys.argv[1:]:
        for s in symbols:
            cache(s, tag)
