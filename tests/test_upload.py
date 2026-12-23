#!/usr/bin/env python3
"""Runs upload.sh against a real FTPS server and a real HTTPS server on this machine. Nothing leaves it.
Needs: curl, openssl, and  pip install pyftpdlib pyopenssl
"""
import functools, http.server, os, shutil, ssl, subprocess, sys, tempfile, threading, time
from pathlib import Path
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.handlers import TLS_FTPHandler
from pyftpdlib.servers import ThreadedFTPServer
import logging; logging.disable(logging.CRITICAL)

SCRIPT = Path(os.environ.get('UPLOAD_SH') or Path(__file__).resolve().parent.parent / 'skills/site-ship/scripts/upload.sh')
T = Path(tempfile.mkdtemp()); live = T / 'server/public_html'; site = T / 'site'; state = T / 'state'
live.mkdir(parents=True); (site / 'css').mkdir(parents=True)
PASS = 'p"a\\ss #1$x'
subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=localhost', '-addext',
                'subjectAltName=DNS:localhost', '-keyout', T / 'k.pem', '-out', T / 'c.pem'], check=True, capture_output=True)
(T / 'both.pem').write_text((T / 'k.pem').read_text() + (T / 'c.pem').read_text())
auth = DummyAuthorizer(); auth.add_user('me', PASS, str(T / 'server'), perm='elradfmwMT')
class H(TLS_FTPHandler):
    certfile = str(T / 'both.pem'); authorizer = auth; tls_control_required = tls_data_required = True
ftpd = ThreadedFTPServer(('127.0.0.1', 0), H); threading.Thread(target=ftpd.serve_forever, daemon=True).start()
stale = set()  # paths the web server answers with old bytes, as a stuck cache would
class W(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.split('?')[0] in stale:
            self.send_response(200); self.end_headers(); self.wfile.write(b'old bytes'); return
        super().do_GET()
web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(W, directory=str(live)))
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(T / 'both.pem')
web.socket = ctx.wrap_socket(web.socket, server_side=True); threading.Thread(target=web.serve_forever, daemon=True).start()
URL = f'https://localhost:{web.server_port}'
def env(d='public_html', pw=PASS):
    (site / '.env').write_text(f"FTP_HOST=localhost:{ftpd.address[1]}\nFTP_USER=me\nFTP_PASS='{pw}'\nFTP_DIR={d}\nBAD=$(touch {T}/ran)\n")
def run(*a):
    r = subprocess.run(['bash', str(SCRIPT), *a], cwd=site, capture_output=True, text=True, timeout=90,
                       env={**os.environ, 'CURL_CA_BUNDLE': str(T / 'c.pem'), 'SITE_SHIP_STATE': str(state)})
    return r.returncode, r.stdout + r.stderr
bad = 0
def ok(name, cond, out=''):
    global bad
    print(('ok    ' if cond else 'FAIL  ') + name)
    if not cond: bad += 1; print('      ' + out.replace('\n', '\n      '))
try:
    env()
    (live / 'index.html').write_text('live one'); (site / 'index.html').write_text('new one')
    (site / 'css/a b.css').write_text('x{}'); (site / 'empty.txt').write_text(''); (site / 'FACTS.md').write_text('private')
    rc, o = run('--dry-run', URL, 'index.html'); ok('dry run sends nothing', rc == 0 and (live / 'index.html').read_text() == 'live one', o)
    for f in ('.env', 'FACTS.md', '../x', '/etc/passwd', 'missing.html'):
        rc, o = run(URL, 'index.html', f); ok(f'refuses {f}, and sends nothing at all', rc == 2 and (live / 'index.html').read_text() == 'live one', o)
    rc, o = run(URL.replace('https', 'http'), 'index.html'); ok('refuses a plain http address', rc == 2, o)
    time.sleep(1.1)
    rc, o = run(URL, 'index.html', 'css/a b.css', 'empty.txt')
    ok('uploads, makes folders, copes with spaces and empty files', rc == 0 and (live / 'index.html').read_text() == 'new one' and (live / 'css/a b.css').exists() and (live / 'empty.txt').exists(), o)
    ok('.env is read, never run', not (T / 'ran').exists())
    rc, o = run('--undo', URL); ok('undo puts the old file back and names the new ones', rc == 0 and (live / 'index.html').read_text() == 'live one' and 'was new' in o, o)
    stale.add('/index.html'); rc, o = run(URL, 'index.html'); stale.clear()
    ok('a live file that differs makes it fail', rc == 1 and 'DIFFER' in o and 'All ' not in o, o)
    (live / 'index.html').write_text('live one')
    env(d='wrong/place'); rc, o = run(URL, 'index.html'); ok('wrong FTP_DIR is noticed before uploading', rc == 2 and not (T / 'server/wrong').exists(), o)
    env(pw='nope'); rc, o = run(URL, 'index.html'); ok('wrong password stops it', rc == 2 and (live / 'index.html').read_text() == 'live one', o)
    env(); fake = T / 'bin'; fake.mkdir(); real = shutil.which('curl')
    (fake / 'curl').write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {T}/args\nexec {real} "$@"\n'); (fake / 'curl').chmod(0o755)
    old = os.environ['PATH']; os.environ['PATH'] = f'{fake}:{old}'; rc, o = run(URL, 'index.html'); os.environ['PATH'] = old
    args = (T / 'args').read_text(); ok('the password is never on a command line', rc == 0 and 'ftp://' in args and 'me:' not in args and PASS not in args, args)
finally:
    ftpd.close_all(); web.shutdown(); shutil.rmtree(T)
print('all passed' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
