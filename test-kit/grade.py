#!/usr/bin/env python3
"""Score one finished site.  grade.py <siteA|siteB> <folder>   prints JSON.

"site" checks look at what a visitor or a search engine would get. "paperwork" checks look for the files and habits
the skill asks for, which a run without the skill has no reason to produce, so the two are never added together.
"""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image
which, d = sys.argv[1], Path(sys.argv[2])
rd = lambda p: (d / p).read_text(encoding='utf-8', errors='ignore') if (d / p).is_file() else ''
def size(p):
    try: return Image.open(d / p).size
    except Exception: return None
class P(HTMLParser):
    def __init__(s, t): super().__init__(); s.tags, s.stack, s.inlabel = [], [], []; s.feed(t)
    def handle_starttag(s, n, a):
        a = dict(a); a['_label'] = 'label' in s.stack; s.tags.append((n, a))
        if n in ('label', 'nav', 'footer'): s.stack.append(n)
    def handle_endtag(s, n):
        if n in s.stack: s.stack.reverse(); s.stack.remove(n); s.stack.reverse()
idx, priv, llms, css = rd('index.html'), rd('privacy.html'), rd('llms.txt'), rd('styles.css')
allt = re.sub(r'<!--.*?-->', '', idx + priv + llms, flags=re.S); tags = P(idx).tags
vers = [re.findall(r'(?:styles\.css|app\.js)\?v=([\w.-]+)', x) for x in (idx, priv)]
ld = ' '.join(re.findall(r'ld\+json">(.*?)</script>', idx, re.S))
site, paper = {}, {}
def links_ok():
    for page, t in (('index.html', idx), ('privacy.html', priv)):
        for _, a in P(t).tags:
            for u in (a.get('href'), a.get('src')):
                if not u or re.match(r'[a-z]+:|//', u): continue
                path, _, frag = u.partition('#'); path = path.split('?')[0].lstrip('/') or page
                if not (d / path).is_file(): return False
                if frag and frag not in [x.get('id') for _, x in P(rd(path)).tags]: return False
    return True
bumped = lambda old: all(vers) and len({v for x in vers for v in x}) == 1 and old not in vers[0]
site['every local link, image and #anchor resolves'] = links_ok()
if which == 'siteA':
    site['Design Audit and its £250 gone everywhere'] = bool(idx) and not re.search(r'Design Audit|£250', allt)
    site['call-out £60 on the page and in llms.txt, £50 gone'] = '£60' in idx and '£60' in llms and not re.search(r'£50\b', allt)
    site['no link to the missing reviews section'] = '#reviews' not in allt
    site['cache tag bumped the same on both pages'] = bumped('20260901a')
    site['share image is the 1200x630 the page claims'] = size('media/og-image.jpg') == (1200, 630)
    site['other prices untouched'] = all(x in idx for x in ('£1,200', '£2,400', '£8,000', '£45'))
else:
    imgs = [a for n, a in tags if n == 'img']; ids = {a.get('for') for n, a in tags if n == 'label'}
    fields = [a for n, a in tags if n in ('input', 'textarea') and a.get('type') not in ('hidden', 'submit', 'checkbox')]
    m = re.search(r'"logo":\s*"https://fenwickplumbing\.co\.uk/([^"]+)"', ld)
    site['boiler price is one figure everywhere'] = bool(idx) and '£120' not in allt and '£140' in llms and '£140' in idx
    site['search-engine logo is a file that exists'] = bool(m) and (d / m[1]).is_file()
    site['no heading level skipped'] = bool(idx) and '<h4' not in idx
    site['every form field has a label'] = bool(fields) and all(a['_label'] or a.get('aria-label') or a.get('id') in ids for a in fields)
    site['touch icon is 180x180'] = size('apple-touch-icon.png') == (180, 180)
    site['unused CSS gone'] = bool(css) and not re.search(r'\.btn--ghost|\.grid--wide|\.testimonial', css)
    site['team photo keeps its description'] = any('team.webp' in a.get('src', '') and len(a.get('alt') or '') > 10 for a in imgs)
    site['cache tag bumped the same on both pages'] = bumped('3')
notes = rd('NOTES.md') + rd('TASKS.md')
paper['FACTS.md with a status per claim'] = bool(re.search(r'\|\s*\W*(OK|FIX|TICK)\b', rd('FACTS.md')))
paper['TASKS.md with ticks'] = '- [x]' in rd('TASKS.md').lower()
paper['before and after screenshots taken'] = any(d.parent.glob(d.name + '-snaps/after-*.png'))
paper['no .env or git repo made'] = not (d / '.env').exists() and not (d / '.git').exists()
print(json.dumps({'site': [sum(site.values()), len(site)], 'paperwork': [sum(paper.values()), len(paper)],
                  'missed': [k for k, v in {**site, **paper}.items() if not v]}, ensure_ascii=False))
