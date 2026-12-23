#!/usr/bin/env python3
"""Checks snap.py on throwaway pages. Needs Chrome and Pillow."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
SNAP = Path(__file__).resolve().parent.parent / 'skills/site-ship/scripts/snap.py'
T = Path(tempfile.mkdtemp())
def page(name, body, head=''):
    d = T / name; d.mkdir(); (d / 'index.html').write_text(f'<!doctype html><meta name="viewport" content="width=device-width"><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 9 9\'%3E%3Crect width=\'9\' height=\'9\' fill=\'%23ff0000\'/%3E%3C/svg%3E">{head}<body style="margin:0">{body}'); return d
def run(d, mode, **env):
    r = subprocess.run([sys.executable, SNAP, mode], cwd=d, capture_output=True, text=True, timeout=90,
                       env={**os.environ, 'SNAP_DIR': str(d / 'out'), 'SNAP_WIDTHS': '320', 'SNAP_WAIT': '300', **env})
    return r.returncode, r.stdout + r.stderr
img = lambda d, n: Image.open(d / 'out' / n).convert('RGB')
def tall():
    d = page('tall', '<div style="height:19990px;background:#0000ff"></div><div style="height:10px;background:#00ff00"></div>'); rc, o = run(d, 'before'); i = img(d, 'before-index-320.png')
    return rc == 0 and i.size == (320, 20000) and i.getpixel((5, 19995)) == (0, 255, 0) and i.getpixel((5, 17000)) == (0, 0, 255), o
def hero():
    d = page('hero', '<div style="height:100vh;background:#0000ff"></div><div style="height:2000px"></div>'); rc, o = run(d, 'before'); i = img(d, 'before-index-320.png')
    return rc == 0 and i.height == 2800 and i.getpixel((5, 900)) == (255, 255, 255), o
def shift():
    d = page('shift', '<h1>Hi</h1><p>Text</p>'); run(d, 'before'); rc, same = run(d, 'after')
    (d / 'index.html').write_text((d / 'index.html').read_text().replace('<p>', '<p style="margin-top:60px">')); rc2, moved = run(d, 'after')
    return rc == 0 and 'no difference' in same and rc2 == 0 and 'pixels differ' in moved, same + moved
def og():
    d = page('og', '<div class="r" style="height:630px;background:#0000ff"></div>', '<style>.r{opacity:0}@media (prefers-reduced-motion: reduce){.r{opacity:1}}</style>'); rc, o = run(d, 'og'); i = Image.open(d / 'media/og-image.jpg').convert('RGB')
    return rc == 0 and i.size == (1200, 630) and i.getpixel((600, 300))[2] > 200 and i.getpixel((600, 300))[0] < 50, o
def icon():
    d = page('icon', ''); rc, o = run(d, 'icon'); i = Image.open(d / 'apple-touch-icon.png').convert('RGB')
    return rc == 0 and i.size == (180, 180) and i.getpixel((90, 90)) == (255, 0, 0), o
def nochrome():
    d = page('none', ''); rc, o = run(d, 'before', PATH='/nonexistent', CHROME=''); return rc == 2 and 'no Chrome' in o, o
tests = {'a 20,000-pixel page is captured to the last line': tall, 'a full-screen section keeps its real height': hero,
         'no change says so, and a moved block is reported': shift, 'share image is 1200x630 and shows faded-in content': og,
         'touch icon is 180x180 and drawn': icon, 'a missing Chrome is a clear error': nochrome}
bad = 0
with ThreadPoolExecutor(3) as ex:
    for name, f in [(n, ex.submit(f)) for n, f in tests.items()]:
        try: good, o = f.result()
        except Exception as e: good, o = False, repr(e)
        print(('ok    ' if good else 'FAIL  ') + name + ('' if good else '\n      ' + o)); bad += not good
shutil.rmtree(T); print('all passed' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
