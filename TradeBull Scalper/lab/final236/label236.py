"""Add readable labels to the v2.36 trade ledgers.

Reads the ledgers rebuilt from the downloaded past data:
- comparison236_ledger.csv (7 compared strategies)
- entry_ledger.csv (31 single-factor entry experiments)

Writes labeled_trades236.csv, labeled_entry_trades236.csv and labels236.md.
No new trades, no MT5, no orders, no change to frozen rules or result tables.
"""
import csv
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

r = Path(__file__).resolve().parent

STRATEGY = {
    'v230_both': ('v2.30 both symbols', 'v2.30'),
    'v234_both': ('v2.34 both symbols', 'v2.34'),
    'v235_both': ('v2.35 both symbols', 'v2.35'),
    'pairing_235_230': ('BTC v2.35 + gold v2.30 pairing', 'v2.35/v2.30'),
    'gold230_only': ('Gold v2.30 only (control)', 'v2.30'),
    'v236_activity_pair': ('v2.36 activity BTC + gold v2.30', 'v2.36/v2.30'),
    'v236_activity_btc': ('v2.36 activity BTC only', 'v2.36'),
}

VARIANT = {
    'abstain_no_btc': 'Abstain from BTC (no BTC trades)',
    'v235_ranked_adapt': 'BTC v2.35 ranked + adaptive exits',
    'v235_ranked_fixed': 'BTC v2.35 ranked + fixed exits',
    'score_positive': 'BTC v2.35 ranked + model score above zero',
    'cost_atr_le_0.18': 'BTC v2.35 ranked + cost/ATR at most 0.18',
    'cost_atr_le_0.15': 'BTC v2.35 ranked + cost/ATR at most 0.15',
    'cost_atr_le_0.12': 'BTC v2.35 ranked + cost/ATR at most 0.12',
    'cost_atr_le_0.10': 'BTC v2.35 ranked + cost/ATR at most 0.10',
    'spread_atr_le_0.15': 'BTC v2.35 ranked + spread/ATR at most 0.15',
    'spread_atr_le_0.12': 'BTC v2.35 ranked + spread/ATR at most 0.12',
    'spread_atr_le_0.10': 'BTC v2.35 ranked + spread/ATR at most 0.10',
    'm5_ge_0.5': 'BTC v2.35 ranked + M5 momentum at least 0.5 ATR',
    'm5_ge_1.0': 'BTC v2.35 ranked + M5 momentum at least 1.0 ATR',
    'm5_ge_1.5': 'BTC v2.35 ranked + M5 momentum at least 1.5 ATR',
    'm15_ge_1.0': 'BTC v2.35 ranked + M15 momentum at least 1.0 ATR',
    'm15_ge_2.0': 'BTC v2.35 ranked + M15 momentum at least 2.0 ATR',
    'm15_ge_3.0': 'BTC v2.35 ranked + M15 momentum at least 3.0 ATR',
    'setup_sweep': 'BTC v2.35 ranked + setup sweep',
    'setup_breakout': 'BTC v2.35 ranked + setup breakout',
    'setup_continuation': 'BTC v2.35 ranked + setup continuation',
    'activity_ge_1.0': 'BTC v2.35 ranked + activity at least 1.0',
    'activity_lt_1.0': 'BTC v2.35 ranked + activity below 1.0',
    'body_ge_0.4': 'BTC v2.35 ranked + body at least 0.4 ATR',
    'body_ge_0.7': 'BTC v2.35 ranked + body at least 0.7 ATR',
    'wick_le_0.20': 'BTC v2.35 ranked + wick at most 0.20 ATR',
    'close_wall_ge_0.5': 'BTC v2.35 ranked + close beyond prior wall at least 0.5 ATR',
    'tick_ge_0.10': 'BTC v2.35 ranked + tick confirmation at least 0.10 ATR',
    'tick_ge_0.20': 'BTC v2.35 ranked + tick confirmation at least 0.20 ATR',
    'unranked_sweep': 'BTC unranked sweep setup',
    'unranked_breakout': 'BTC unranked breakout setup',
    'unranked_continuation': 'BTC unranked continuation setup',
}

STRATEGY_RULE = {
    'v2.30': 'Frozen v2.30 control rules.',
    'v2.34': 'Frozen v2.34 rules.',
    'v2.35': 'Frozen v2.35 rules: range, momentum and cost filters, rank score at frozen threshold, adaptive exits.',
    'v2.35/v2.30': 'BTC uses frozen v2.35 entries and adaptive exits. Gold uses the frozen v2.30 control entries and exits.',
    'v2.36/v2.30': 'BTC uses frozen v2.35 entries with activity at least 1.0 and adaptive exits. Gold uses the frozen v2.30 control.',
    'v2.36': 'BTC uses frozen v2.35 entries with activity at least 1.0 and adaptive exits. No gold.',
}

ENTRY_LABEL = {
    ('v2.30', 'pullback'): 'v2.30 BTC EMA9 pullback with M15 alignment',
    ('v2.30', 'strong'): 'v2.30 BTC strong-momentum pullback with M15 alignment',
    ('v2.30', 'continuation'): 'v2.30 gold continuation candle with M15 alignment and room check',
    ('v2.34', 'reclaim'): 'v2.34 BTC range reclaim',
    ('v2.34', 'rejection'): 'v2.34 gold EMA rejection',
    ('v2.35', 'continuation'): 'v2.35 continuation setup near the 10-bar mean',
    ('v2.35', 'sweep'): 'v2.35 liquidity sweep of the prior 20-bar extreme',
    ('v2.35', 'breakout'): 'v2.35 breakout through the prior 20-bar extreme',
}

EXIT_LABEL = {
    'TP': 'Take profit target hit',
    'SL': 'Stop loss hit (trailing stop may be above or below entry)',
    'time': 'Time limit reached',
    'fade': 'Adaptive fade exit: gave back 45% of the best gain after 0.4 ATR and 15 seconds',
    'stall': 'Adaptive stall exit: no 0.2 ATR gain by 45 seconds',
    'gap': 'Quote gap over 60 seconds invalidated the path',
    'end': 'Path ended unresolved',
}


def utc(ms):
    ms = int(ms)
    t = datetime.fromtimestamp(ms // 1000, tz=timezone.utc)
    return t.strftime('%Y-%m-%dT%H:%M:%S.') + f'{ms % 1000:03d}Z'


def engine_for(config, symbol):
    if config in ('v230_both', 'gold230_only'):
        return 'v2.30'
    if config == 'v234_both':
        return 'v2.34'
    if config == 'v235_both':
        return 'v2.35'
    if config == 'pairing_235_230':
        return 'v2.35' if symbol == 'BTCUSDm' else 'v2.30'
    if config in ('v236_activity_pair', 'v236_activity_btc'):
        return 'v2.35' if symbol == 'BTCUSDm' or config == 'v236_activity_btc' else 'v2.30'
    raise KeyError(config)


def entry_label(config, symbol, setup):
    eng = engine_for(config, symbol)
    label = ENTRY_LABEL.get((eng, setup))
    if not label:
        raise KeyError((eng, setup))
    if config in ('v236_activity_pair', 'v236_activity_btc') and symbol == 'BTCUSDm':
        label += ' with activity at least 1.0'
    return label


def exit_rule(config, symbol, variant):
    if variant:
        return ('v2.35 fixed exits (no fade or stall, 90-second limit)'
                if variant == 'v235_ranked_fixed'
                else 'v2.35 adaptive exits (fade, 45-second stall, 90-second limit)')
    eng = engine_for(config, symbol)
    if eng == 'v2.30':
        return 'v2.30 trailing stop, fixed target, 15-minute limit'
    if eng == 'v2.34':
        return 'v2.34 trailing stop, fixed target, ' + ('5-minute limit' if symbol == 'BTCUSDm' else '7-minute limit')
    return 'v2.35 adaptive exits (fade, 45-second stall, 90-second limit)'


def exit_label(config, symbol, variant, reason):
    label = EXIT_LABEL.get(reason)
    if not label:
        raise KeyError(reason)
    if reason == 'time':
        if variant:
            label += ' (90-second limit)'
        else:
            eng = engine_for(config, symbol)
            label += (' (15-minute limit)' if eng == 'v2.30'
                      else ' (5-minute limit)' if eng == 'v2.34' and symbol == 'BTCUSDm'
                      else ' (7-minute limit)' if eng == 'v2.34'
                      else ' (90-second limit)')
    return label


def label_row(source, row):
    config = row.get('config', '')
    variant = row.get('variant', '')
    symbol = row['symbol']
    if source == 'comparison':
        strategy, version = STRATEGY[config]
        strategy_key = config
        entry = entry_label(config, symbol, row['setup'])
    else:
        strategy = VARIANT[variant]
        version = 'v2.35 entry experiment'
        strategy_key = variant
        entry = ('BTC v2.35 ranked entries with this single-factor filter'
                 if variant not in ('unranked_sweep', 'unranked_breakout', 'unranked_continuation')
                 else 'BTC v2.35 entries without the rank score filter')
        if row['setup'] in ('continuation', 'sweep', 'breakout'):
            entry += f" (setup: {row['setup']})"
    side = int(row['side'])
    cents = int(row['cents'])
    exit_ms = int(row['exitMs'])
    entry_ms = int(row['entryMs'])
    out = {
        'source': source,
        'strategy_key': strategy_key,
        'strategy': strategy,
        'strategy_version': version,
        'strategy_rule': STRATEGY_RULE.get(version, 'Single-factor entry experiment on the frozen v2.35 BTC candidate rules.'),
        'sample': row['sample'],
        'window': row['window'],
        'symbol': symbol,
        'entryMs': entry_ms,
        'entry_utc': utc(entry_ms),
        'exitMs': exit_ms,
        'exit_utc': utc(exit_ms),
        'hold_seconds': round((exit_ms - entry_ms) / 1000, 3),
        'side': side,
        'direction': 'long' if side == 1 else 'short',
        'size_lot': 0.01,
        'setup': row['setup'],
        'entry_label': entry,
        'reason': row['reason'],
        'exit_label': exit_label(config, symbol, variant, row['reason']),
        'exit_rule': exit_rule(config, symbol, variant),
        'cents': cents,
        'net_usd': round(cents / 100, 2),
        'result': 'win' if cents > 0 else ('loss' if cents < 0 else 'flat'),
    }
    if 'spread' in row:
        out['spread'] = row['spread']
    return out


FIELDS = ['source', 'strategy_key', 'strategy', 'strategy_version', 'strategy_rule', 'sample', 'window',
          'symbol', 'entryMs', 'entry_utc', 'exitMs', 'exit_utc', 'hold_seconds', 'side', 'direction',
          'size_lot', 'setup', 'entry_label', 'reason', 'exit_label', 'exit_rule', 'cents', 'net_usd',
          'result', 'spread']


def read_ledger(name):
    path = r / name
    if not path.exists():
        raise SystemExit(f'Missing {name}. Run evaluate236.py and experiments.py first.')
    with path.open(newline='') as fp:
        return list(csv.DictReader(fp))


def write_labeled(name, rows):
    with (r / name).open('w', newline='', encoding='utf8') as fp:
        w = csv.DictWriter(fp, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, '') for k in FIELDS})


def summary_table(title, header, rows):
    out = [f'## {title}', '', '| ' + ' | '.join(header) + ' |',
           '|' + '|'.join(['---'] * len(header)) + '|']
    out += ['| ' + ' | '.join(str(x) for x in row) + ' |' for row in rows]
    return out + ['']


if __name__ == '__main__':
    comp = [label_row('comparison', x) for x in read_ledger('comparison236_ledger.csv')]
    ent = [label_row('entry', x) for x in read_ledger('entry_ledger.csv')]
    assert all(x['strategy'] and x['entry_label'] and x['exit_label'] and x['direction'] for x in comp + ent)
    assert sum(x['cents'] for x in comp) == sum(int(x['cents']) for x in read_ledger('comparison236_ledger.csv'))
    assert sum(x['cents'] for x in ent) == sum(int(x['cents']) for x in read_ledger('entry_ledger.csv'))
    write_labeled('labeled_trades236.csv', comp)
    write_labeled('labeled_entry_trades236.csv', ent)

    strat = Counter()
    net = Counter()
    for x in comp:
        strat[x['strategy']] += 1
        net[x['strategy']] += x['cents']
    variants = Counter()
    vnet = Counter()
    for x in ent:
        variants[x['strategy']] += 1
        vnet[x['strategy']] += x['cents']
    setups = Counter(x['entry_label'] for x in comp)
    exits = Counter(x['exit_label'] for x in comp)

    md = ['# v2.36 trade labels', '',
          'Labels for trades already entered in the offline v2.36 research ledgers.',
          'The source is the downloaded Exness tick history rebuilt by the v2.36 pipeline.',
          'No new trades were made. No orders were sent. No frozen rule changed.',
          '',
          f'- Comparison ledger trades: {len(comp)} in labeled_trades236.csv',
          f'- Entry-experiment trades: {len(ent)} in labeled_entry_trades236.csv',
          '',
          'Each labeled row has: strategy, entry setup and label, exit reason and label, direction, UTC entry and exit times, hold time, size 0.01 lot, net USD and win/loss.',
          '']
    md += summary_table('Strategies in comparison236_ledger.csv', ['Strategy', 'Trades', 'Net USD'],
                        [[label, strat[label], round(net[label] / 100, 2)]
                         for label, _version in STRATEGY.values() if label in strat])
    md += summary_table('Entry labels in comparison ledger', ['Entry label', 'Trades'],
                        sorted(setups.items(), key=lambda kv: (-kv[1], kv[0])))
    md += summary_table('Exit labels in comparison ledger', ['Exit label', 'Trades'],
                        sorted(exits.items(), key=lambda kv: (-kv[1], kv[0])))
    md += summary_table('Entry-experiment strategies in entry_ledger.csv', ['Variant label', 'Trades', 'Net USD'],
                        [[k, variants[k], round(vnet[k] / 100, 2)] for k in VARIANT.values() if k in variants])
    md += ['## Exit rules', '',
           '- SL = stop loss hit. The trailing stop may have moved into profit.',
           '- TP = take profit target hit.',
           '- time = time limit reached. The limit is 15 minutes for v2.30, 5 minutes for v2.34 BTC, 7 minutes for v2.34 gold, and 90 seconds for v2.35 and v2.36.',
           '- fade = adaptive exit after 0.4 ATR best gain and 15 seconds, when gain falls to 55% of the best gain.',
           '- stall = adaptive exit at 45 seconds when best gain is below 0.2 ATR.',
           '- gap and end do not occur in the accepted ledgers because the portfolio rule excludes unresolved paths.',
           '',
           '## Limits', '',
           '- All trades are hypothetical at 0.01 lot per instrument.',
           '- Entry experiments use 25 of 29 windows because cached scores exist only for 8 training months.',
           '- The entry ledger covers BTC only. The comparison ledger covers both symbols.']
    (r / 'labels236.md').write_text('\n'.join(md) + '\n', encoding='utf8')
    print('labeled comparison trades', len(comp))
    print('labeled entry trades', len(ent))
    print('wrote labeled_trades236.csv, labeled_entry_trades236.csv, labels236.md')
