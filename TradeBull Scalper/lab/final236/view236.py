"""Build standalone interactive replay HTML for v2.36 fresh sample from generated plays."""
from common import *
from model236 import emit_plays, read_cand, ranked
import subprocess


def build_replay(tag_name, tags, variant='adapt', pred=None, title='FRESH', out_name='replay-fresh.html',
                 include_gold230=False):
    plays = []
    for tag in tags:
        for s in symbols:
            if not (r / f'raw-{tag}-{s}.json').exists():
                continue
            if s == 'BTCUSDm':
                plays += emit_plays(tag, s, variant=variant, pred=pred)
            elif include_gold230:
                # reuse v2.30 gold candidates for display is not emitted here; replay focuses on BTC v2.36
                pass
    plays.sort(key=lambda x: x['start'])
    template = (lab / 'final235' / 'view.html').read_text(encoding='utf-8-sig')
    html = template.replace('DATAHERE', json.dumps(plays, separators=(',', ':'))) \
                   .replace('SAMPLEHERE', title) \
                   .replace('TRADEBULL\u3000/\u30002.35', 'TRADEBULL\u3000/\u30002.36')
    (r / out_name).write_text(html, encoding='utf8')
    print('wrote', out_name, len(plays))
    return len(plays)


if __name__ == '__main__':
    build_replay('fresh', fresh, variant='adapt', title='FRESH SEP-NOV 2026')
