"""v2.36 frozen-model scoring, fresh rows, exit variant help and replay data. No orders."""
from common import *
import engine236 as e236

KEY = {'fixed': '0', 'adapt': '1', 'trad': 'trad', 'stall60': 'stall60'}


def read_cand(tag, s):
    new = r / f'raw-{tag}-{s}.json'
    return json.loads((new if new.exists() else lab / 'final235' / f'raw-{tag}-{s}.json').read_text())[1]


def make_rows(tag, s, filt=True, variant='adapt'):
    out = []
    for q in read_cand(tag, s):
        if filt and not ranked(q, s):
            continue
        res = q[KEY[variant]]
        values = ['236', q['start'], s, q['setup'], q['tick'], q['side'], 'pass', 'normal', *res]
        row = dict(zip('version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail'.split(), values))
        row['activity'] = q['x'][7]
        out.append(row)
    return out


def extra_gold(tag):
    """gold 2.30 control rows; fresh tags from final236/base230, historical from final231."""
    folder = (r / 'base230') if tag.startswith('fresh') else (lab / 'final231')
    p.root = folder
    rows = [q for q in p.candidates(tag)['230'] if q['symbol'] == 'XAUUSDm' and q['setup'] != 'outside']
    p.root = r
    return rows


def candidate_rows_236(tag, version):
    """Return frozen historical version rows for existing tags, or v2.36 outputs for fresh tags."""
    if version in ('230', '234') and tag.startswith('fresh'):
        folder = r / ('base230' if version == '230' else 'base234')
        p.root = folder
        rows = [q for q in p.candidates(tag)[version] if q['setup'] != 'outside']
        p.root = r
        return rows
    folder = {'230': 'final231', '234': 'final234'}[version]
    p.root = lab / folder
    rows = [q for q in p.candidates(tag)[version] if q['setup'] != 'outside']
    p.root = r
    return rows


def emit_plays(tag, s, variant='adapt', pred=None, name=None):
    """Policy-select ranked or filtered BTC rows for one tag and build replay plays with paths."""
    deals = []
    picks = []
    for q in read_cand(tag, s):
        if not ranked(q, s):
            continue
        if pred and not pred(q):
            continue
        picks.append(q)
    rows = []
    for q in picks:
        res = q[KEY[variant]]
        values = ['236', q['start'], s, q['setup'], q['tick'], q['side'], 'pass', 'normal', *res]
        rows.append(dict(zip('version start symbol setup tick side gate mode exit pnl reason mfe mae spread entry sl tp trail'.split(), values)))
    deals, skips = policy(rows, 'budget')
    raw_by = {q['start']: q for q in picks}
    with np.load(lab / 'hold230' / f'{s}-{tag}.npz') as pack:
        m = pack['bars']
    t = e236.candidates(s, tag, False)
    plays = []
    for end, stamp, sym, cents, label, reason, side, *_ in deals:
        q = raw_by[stamp]
        res, path = e236.close_variant(t, q['tick'], side, q['atr'], s[0] == 'B', variant, True)
        assert res[0] == end and res[1] == q[KEY[variant]][1] and res[2] == reason, (tag, s, stamp, res, q[KEY[variant]])
        i = m['time'].searchsorted(stamp // 60000 * 60)
        bars = [[float(b[k]) for k in ('open', 'high', 'low', 'close')] for b in m[i - 21:i]]
        plays.append(dict(start=stamp, symbol=s, side=side, cents=cents, exit=reason, setup=label,
                          entry=res[6], sl=res[7], tp=res[8], activity=round(q['x'][7], 2),
                          atr=round(q['atr'], 4), level=q['level'], score=round(model_score(q, s), 4),
                          variant=variant, path=path, bars=bars))
    out = r / (name or f'{s}-{tag}')
    out.write_text(json.dumps(plays, separators=(',', ':')))
    print(tag, s, variant, len(plays), 'net', round(sum(x['cents'] for x in plays) / 100, 2), flush=True)
    return plays
