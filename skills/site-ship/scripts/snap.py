#!/usr/bin/env python3
"""Screenshots that show whether a layout held, plus the share image and touch icon.

  snap.py before [page]   full-page shots at 375, 320, 1366, 1920 and 2560 wide
  snap.py after  [page]   the same again, compared: writes diff-<page>-<width>.png, red where pixels changed
  snap.py og     [page]   media/og-image.jpg, 1200x630, with reduced motion so faded-in text is visible
  snap.py icon   [page]   apple-touch-icon.png, 180x180, from the page's inline SVG favicon

Run from the site folder. Needs Python 3.8+, Pillow, and Chrome or Chromium (set CHROME to its path if not found).
Shots go to $SNAP_DIR, or a folder for this site under the system temp folder. SNAP_WIDTHS="375 1366" changes the widths.
Exit: 0 done, 1 something went wrong, 2 a tool is missing. A pixel difference is a result, not an error.
"""
import base64, fcntl, hashlib, html, io, json, os, re, select, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    from PIL import Image, ImageChops
except ImportError:
    print('STOP: Pillow is missing. Install it with: pip install pillow', file=sys.stderr); sys.exit(2)

WIDTHS = [int(w) for w in os.environ.get('SNAP_WIDTHS', '375 320 1366 1920 2560').split()]
SLICE = 4000  # Chrome cannot capture past about 16,000 pixels in one go, so tall pages are taken in slices
TIMEOUT = 60


def find_chrome():
    names = [os.environ.get('CHROME'), 'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome',
             '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    for n in names:
        path = n and shutil.which(n)
        if path:
            return path
    print('STOP: no Chrome or Chromium found. Install one, or set CHROME to its full path.', file=sys.stderr)
    sys.exit(2)


LAUNCH = 'import os, sys; os.dup2(int(sys.argv[1]), 3); os.dup2(int(sys.argv[2]), 4); os.execv(sys.argv[3], sys.argv[3:])'


class NoChrome(Exception):
    pass


class Chrome:
    """Talks to Chrome over its debugging pipe, so nothing but Python is needed."""

    def __init__(self, path, sandbox=True):
        self.profile = tempfile.mkdtemp(prefix='snap-chrome-')
        to_r, self.w = os.pipe(); self.r, from_w = os.pipe()
        # Chrome wants its pipe on descriptors 3 and 4. Ours are moved above that first, and LAUNCH puts them there.
        hi_r, hi_w = fdup(to_r), fdup(from_w)
        os.close(to_r); os.close(from_w)
        args = [path, '--headless=new', '--remote-debugging-pipe', '--hide-scrollbars', '--no-first-run',
                '--disable-gpu', '--user-data-dir=' + self.profile, 'about:blank']
        if not sandbox:
            args.insert(1, '--no-sandbox')
        self.p = subprocess.Popen([sys.executable, '-c', LAUNCH, str(hi_r), str(hi_w)] + args, pass_fds=(hi_r, hi_w), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(hi_r); os.close(hi_w)
        self.buf, self.n, self.events, self.session = b'', 0, [], None

    def read(self, deadline):
        while b'\0' not in self.buf:
            left = deadline - time.time()
            if left <= 0 or not select.select([self.r], [], [], left)[0]:
                raise RuntimeError('Chrome did not answer in time')
            chunk = os.read(self.r, 1 << 20)
            if not chunk:
                raise RuntimeError('Chrome closed')
            self.buf += chunk
        msg, self.buf = self.buf.split(b'\0', 1)
        return json.loads(msg)

    def call(self, method, **params):
        self.n += 1
        msg = {'id': self.n, 'method': method, 'params': params}
        if self.session:
            msg['sessionId'] = self.session
        data = json.dumps(msg).encode() + b'\0'
        while data:
            data = data[os.write(self.w, data):]
        deadline = time.time() + TIMEOUT
        while True:
            m = self.read(deadline)
            if m.get('id') == self.n:
                if 'error' in m:
                    raise RuntimeError(f"{method}: {m['error'].get('message')}")
                return m['result']
            self.events.append(m.get('method'))

    def wait_event(self, name):
        deadline = time.time() + TIMEOUT
        while name not in self.events:
            self.events.append(self.read(deadline).get('method'))

    def js(self, code):
        r = self.call('Runtime.evaluate', expression=code, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in r:
            raise RuntimeError('page script failed: ' + str(r['exceptionDetails'].get('text')))
        return r['result'].get('value')

    def open(self, url, width, height, reduced=False):
        self.session = None
        target = self.call('Target.createTarget', url='about:blank')['targetId']
        self.session = self.call('Target.attachToTarget', targetId=target, flatten=True)['sessionId']
        self.call('Page.enable')
        self.call('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=width < 768)
        if reduced:
            self.call('Emulation.setEmulatedMedia', features=[{'name': 'prefers-reduced-motion', 'value': 'reduce'}])
        self.events.clear()
        r = self.call('Page.navigate', url=url)
        if r.get('errorText'):
            raise RuntimeError(f"could not open {url}: {r['errorText']}")
        self.wait_event('Page.loadEventFired')

    def shot(self, x, y, w, h):
        r = self.call('Page.captureScreenshot', format='png', captureBeyondViewport=True,
                      clip={'x': x, 'y': y, 'width': w, 'height': h, 'scale': 1})
        return Image.open(io.BytesIO(base64.b64decode(r['data']))).convert('RGB')

    def close(self):
        try:
            self.session = None; self.call('Browser.close')
        except (RuntimeError, OSError):
            pass
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.kill(); self.p.wait()
        os.close(self.r); os.close(self.w)
        shutil.rmtree(self.profile, ignore_errors=True)


def fdup(fd):
    return fcntl.fcntl(fd, fcntl.F_DUPFD, 10)


def start_chrome():
    path = find_chrome(); err = None
    for sandbox in (True, False):  # some servers and containers cannot use Chrome's sandbox
        c = Chrome(path, sandbox)
        try:
            c.call('Browser.getVersion'); return c
        except (RuntimeError, OSError) as e:
            err = e; c.close()
    raise NoChrome(f'Chrome would not start ({err})')


# Scroll through the page so lazy images and scroll reveals fire, go back to the top, then let timed animation finish.
SETTLE = '''(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 200; y += innerHeight * 0.8, n++) { scrollTo(0, y); await wait(60); }
  scrollTo(0, 0);
  if (document.fonts) await Promise.race([document.fonts.ready, wait(5000)]);
  await wait(%d);
  return Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0);
})()'''


def full_page(c, url, width):
    c.open(url, width, 800 if width < 768 else 900)
    height = c.js(SETTLE % int(os.environ.get('SNAP_WAIT', '3000')))
    img = Image.new('RGB', (width, height), 'white')
    for y in range(0, height, SLICE):
        img.paste(c.shot(0, y, width, min(SLICE, height - y)), (0, y))
    return img


def compare(before, after, out):
    w, h = max(before.width, after.width), max(before.height, after.height)
    a, b = Image.new('RGB', (w, h), 'magenta'), Image.new('RGB', (w, h), 'cyan')
    a.paste(before); b.paste(after)  # where one page is longer the fillers differ, so the extra shows as changed
    r, g, bl = ImageChops.difference(a, b).split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v > 5 else 0)
    base = b.convert('L').point(lambda v: 170 + v // 3).convert('RGB')
    base.paste((220, 0, 0), mask=mask)
    base.save(out)
    return mask.histogram()[255], mask.getbbox()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    page = Path(sys.argv[2] if len(sys.argv) > 2 else 'index.html')
    if mode not in ('before', 'after', 'og', 'icon'):
        print(__doc__); return 1
    if not page.is_file():
        print(f'STOP: {page} is not here. Run this from the site folder.', file=sys.stderr); return 1
    site = Path.cwd()
    tag = hashlib.sha256(str(site).encode()).hexdigest()[:8]
    out = Path(os.environ.get('SNAP_DIR') or Path(tempfile.gettempdir()) / f'site-ship-{site.name}-{tag}')
    out.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[^A-Za-z0-9]+', '-', str(page.with_suffix(''))).strip('-')
    url = page.resolve().as_uri()
    svg = None
    if mode == 'icon':
        for tag_text in re.findall(r'<link\b[^>]*>', page.read_text(encoding='utf-8')):
            m = re.search(r'''href=(["'])(data:image/svg\+xml.*?)\1''', tag_text, re.S)
            if m and 'icon' in tag_text:
                svg = html.unescape(m.group(2)); break
        if not svg:
            print(f'STOP: no inline SVG favicon in {page}', file=sys.stderr); return 1
    if mode in ('before', 'after'):
        def one(w):
            c = start_chrome()
            try:
                img = full_page(c, url, w)
            finally:
                c.close()
            shot = out / f'{mode}-{name}-{w}.png'; img.save(shot)
            old = out / f'before-{name}-{w}.png'
            if mode == 'before' or not old.exists():
                return f'{w} wide, {img.height} tall: {shot}' + ('' if mode == 'before' else '  (no before shot to compare with)')
            diff = out / f'diff-{name}-{w}.png'
            n, box = compare(Image.open(old).convert('RGB'), img, diff)
            return f'{w} wide: ' + (f'{n} pixels differ, between {box[1]} and {box[3]} down the page: {diff}' if n else 'no difference')
        try:  # one Chrome per width, a few at a time, fewer on a small machine
            with ThreadPoolExecutor(max(1, min(5, (os.cpu_count() or 2) // 2))) as pool:
                for line in pool.map(one, WIDTHS):
                    print(line)
        except (RuntimeError, OSError) as e:
            print(f'STOP: {e}', file=sys.stderr); return 1
        return 0
    c = start_chrome()
    try:
        if mode == 'og':
            c.open(url, 1200, 630, reduced=True); c.js(SETTLE % 1000)
            Path('media').mkdir(exist_ok=True)
            c.shot(0, 0, 1200, 630).save('media/og-image.jpg', quality=88)
            print('media/og-image.jpg 1200x630. Open it and look before you use it.')
        else:
            holder = out / 'icon.html'  # white behind it, because phones show a see-through icon on black
            holder.write_text('<body style="margin:0;background:#fff"><img id="i" width="180" height="180" style="display:block">'
                              f'<script>document.getElementById("i").src={json.dumps(svg)}</script>', encoding='utf-8')
            c.open(holder.as_uri(), 180, 180)
            if not c.js('document.getElementById("i").decode().then(() => true, () => false)'):
                print('STOP: the favicon SVG does not draw', file=sys.stderr); return 1
            c.shot(0, 0, 180, 180).save('apple-touch-icon.png')
            print('apple-touch-icon.png 180x180. Open it and look before you use it.')
    except RuntimeError as e:
        print(f'STOP: {e}', file=sys.stderr); return 1
    finally:
        c.close()
    return 0


try:
    sys.exit(main())
except NoChrome as e:
    print(f'STOP: {e}', file=sys.stderr); sys.exit(2)
