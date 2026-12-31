"""Runs the real downloader against Valve and against a local stand-in server that misbehaves. Needs internet and gpgv.
On a computer without Steam Link's packages, the good download ends in 'needs parts'; NODEPS=1 pretends they are installed."""
import http.server, os, pathlib, shutil, subprocess, sys, tempfile, threading
home = tempfile.mkdtemp(); os.environ['HOME'] = home; sys.dont_write_bytecode = True; sys.path.insert(0, '/host/src')
import getapp as g
real = subprocess.run
if os.environ.get('NODEPS'):
    class Any(set):
        def __contains__(self, x): return True
    def run(cmd, **k):
        if cmd[0] == 'dpkg-query':
            names = [l.split()[0] for l in (g.NEW / 'steamlink/steamlinkdeps.txt').read_text().splitlines() if l and l[0] != '#' and '=' not in l]
            return subprocess.CompletedProcess(cmd, 0, ''.join(n + ' installed\n' for n in names), '')
        return real(cmd, **k)
    g.subprocess.run = run
def check(name, ok, *more): print('OK ' if ok else 'BAD', name, *more, flush=True)
left = lambda: sorted(p.name for p in g.SHARE.iterdir())
p = {}; r = g.get(p); check('from Valve', r == {'ok': True, 'new': True} and p['percent'] == 100 and g.installed() and left() == ['SteamLink'], r, left())
check('already newest', g.get() == {'ok': True, 'new': False})
good = g.APP.with_name('good'); shutil.copytree(g.APP, good, symlinks=True)
url = g.newest(); name = url.rsplit('/', 1)[1]; pack, sig = g.fetch(url), g.fetch(url + '.sig')
files = {}
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        d = files.get(self.path)
        if d is None: return self.send_error(404)
        self.send_response(200); self.send_header('Content-Length', str(len(d) + (1000 if self.path in cut else 0))); self.end_headers(); self.wfile.write(d)
    def log_message(self, *a): pass
cut = set(); s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
g.BASE = f'http://127.0.0.1:{s.server_port}/'; g.WAIT = 1
def serve(txt=None, **kw):
    files.clear(); files.update({'/public_build.txt': (txt or g.BASE + name).encode(), '/' + name: pack, '/' + name + '.sig': sig}); files.update({'/' + k: v for k, v in kw.items()})
def refuses(what, word):
    r = g.get(); check(what, not r['ok'] and word in r['error'] and left() == ['SteamLink', 'good'] and g.installed(), r)
serve(); bad = bytearray(pack); bad[len(bad) // 2] ^= 1; files['/' + name] = bytes(bad); refuses('changed file is refused, old app stays', 'signature')
serve(); files['/' + name + '.sig'] = b'nonsense'; refuses('bad signature file', 'signature')
serve(); cut.add('/' + name); refuses('download cut short', 'could not be downloaded'); cut.clear()
serve('https://example.com/x.tar.gz'); refuses('address somewhere else', 'moved')
files.clear(); refuses('server without the files', 'could not be downloaded')
serve(); check('update', g.get() == {'ok': True, 'new': True} and left() == ['SteamLink', 'good'])
g.APP.rename(g.OLD); check('power cut in the middle of the swap', g.installed() and left() == ['SteamLink', 'good'])
shutil.rmtree(home)
