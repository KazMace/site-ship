#!/usr/bin/env python3
"""summary.py <results-folder>   one line per run, then the averages. Runs that did not finish are listed and left out."""
import collections, json, re, sys
from pathlib import Path
out = Path(sys.argv[1]); secs = dict(re.findall(r'^(\S+) exit 0 secs (\d+)', (out / 'exits.txt').read_text(), re.M)); tot = collections.defaultdict(list)
print('| Run | Site checks | Paperwork | Cost | Seconds | Missed |\n| --- | --- | --- | --- | --- | --- |')
for g in sorted(out.glob('*.grade.json')):
    name = g.name[:-11]; res = None
    for line in (out / f'{name}.jsonl').read_text().splitlines():
        try: m = json.loads(line)
        except ValueError: continue
        if m.get('type') == 'result': res = m
    if name not in secs or not res or res.get('is_error'): print(f'| {name} | did not finish | | | | |'); continue
    r = json.loads(g.read_text()); task, arm, _ = name.rsplit('-', 2); cost = res['total_cost_usd']
    print(f"| {name} | {r['site'][0]}/{r['site'][1]} | {r['paperwork'][0]}/{r['paperwork'][1]} | ${cost:.2f} | {secs[name]} | {'; '.join(r['missed']) or '-'} |")
    tot[task, arm].append((r['site'][0], r['site'][1], cost, int(secs[name])))
print('\n| Task | Arm | Runs | Site checks | Cost | Seconds |\n| --- | --- | --- | --- | --- | --- |')
for (task, arm), v in sorted(tot.items()):
    n = len(v); print(f'| {task} | {arm} | {n} | {sum(x[0] for x in v)/n:.1f} of {v[0][1]} | ${sum(x[2] for x in v)/n:.2f} | {sum(x[3] for x in v)/n:.0f} |')
