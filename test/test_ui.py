"""Drives the real menu code with scripted controller actions and a fake helper; saves screenshots."""
import os, sys, json, pathlib, tempfile
os.environ.update(SDL_VIDEODRIVER='dummy', STEAMPIE_SIZE='1920x1080', STEAMPIE_CONF=tempfile.mktemp())
sys.dont_write_bytecode = True; sys.path.insert(0, '/host/src')
import pygame, menu
calls, script, shots = [], [], pathlib.Path('/host/shots')
NETS = [{'ssid': 'HomeNet-5G', 'signal': 92, 'security': 'WPA2 WPA3', 'active': False, 'saved': False},
        {'ssid': 'Dad’s Wi-Fi with a very long name 01', 'signal': 61, 'security': 'WPA2', 'active': False, 'saved': True},
        {'ssid': 'CoffeeShop', 'signal': 40, 'security': '', 'active': False, 'saved': False}] + \
       [{'ssid': f'Neighbor {i}', 'signal': 30 - i, 'security': 'WPA2', 'active': False, 'saved': False} for i in range(8)]
LINK = {'uuid': 'u1', 'type': 'wifi', 'name': 'HomeNet-5G', 'address': '192.168.1.44/24', 'gateway': '192.168.1.1', 'dns': '192.168.1.1', 'manual': False}
state = {'online': 'no'}
ZONES = sorted(z for z in __import__('zoneinfo').available_timezones() if '/' in z) + ['UTC']
def fake(action, **a):
    calls.append((action, a))
    if action == 'wifi_connect': state['online'] = 'yes'
    return {'ok': True, **{'wifi_scan': {'networks': NETS}, 'net_status': {'links': [LINK], 'online': state['online']},
            'saved': {'saved': [{'uuid': 'u2', 'name': 'Dad', 'ssid': NETS[1]['ssid']}]}, 'wifi_connect': {'online': 'yes'},
            'net_up': {'online': 'portal'}, 'ip_set': {'online': 'yes'}, 'ts_status': {'state': 'NeedsLogin', 'url': '', 'peers': []},
            'ts_on': {'state': 'NeedsLogin', 'url': 'https://login.tailscale.com/a/EXAMPLE'},
            'bt_list': {'devices': [{'mac': 'A', 'name': 'Pro Controller', 'connected': True, 'battery': '80'}]},
            'tz_info': {'zone': state.get('zone', 'America/Chicago'), 'zones': ZONES}, 'tz_set': {},
            'ssh_info': {'user': 'steampie', 'on': True, 'addresses': ['192.168.1.44', '100.90.1.2'], 'changed': False},
            'bt_pair': {'paired': {'name': 'Pro Controller', 'connected': True}}}.get(action, {})}
menu.helper = fake
menu.getapp.installed = lambda: state.get('app', True)
def events(self):
    if script:
        s = script[0]
        if isinstance(s, str) and s.startswith('shot:'):
            if getattr(self, 'armed', None) == s:
                pygame.image.save(self.screen, str(shots / (s[5:] + '.png'))); script.pop(0); self.armed = None
            else: self.armed = s
        else: script.pop(0); yield s
menu.UI.events = events
menu.UI.has_pad = lambda self: state.get('pad', True)
ui = menu.UI()
def typed(t):
    """Move around the on-screen keyboard to type t, the way a person would."""
    out, (p, r, c) = [], (0, 1, 0)
    for ch in t:
        for q in (p, 0, 1, 2):
            hit = [(q, y, x) for y, row in enumerate(menu.UI.PAGES[q]) for x, k in enumerate(row) if k == ch]
            if hit: break
        q, y, x = hit[0]
        def go(ty, tx):
            nonlocal r, c
            while r != ty: out.append('down' if ty > r else 'up'); r += 1 if ty > r else -1
            while c != tx: out.append('right' if tx > c else 'left'); c += 1 if tx > c else -1
        if q != p:
            if {p, q} == {0, 1}: out.append('shift')
            else:
                if p == 1: out.append('shift'); p = 0
                # symbols key is the 2nd of 5 on the bottom row
                go(3, 3); out.append('down'); out.append('ok'); out.append('up'); r, c = 3, min(9, int(1.5 * 10 / 5))
                if q == 1: out.append('shift')
            p = q
        go(y, x); out.append('ok')
    return out
def case(name, fn, steps, want=None):
    calls.clear(); script[:] = steps
    try: res = fn()
    except SystemExit as e: res = f'exit {e.code}'
    got = [c for c in calls if want and c[0] == want[0]]
    ok = not script and (not want or (got and all(got[-1][1].get(k) == v for k, v in want[1].items())))
    print('OK ' if ok else 'BAD', name, res if res is not None else '', '' if ok else (script[:4], calls[-3:]))
case('keyboard mixed', lambda: ui.keyboard('t'), typed('aB3$z_Q-9!') + ['done'])
r = None
script[:] = typed('aB3$z_Q-9!') + ['done']; print('typed ->', ui.keyboard('t'))
case('first start joins wifi', lambda: (sys.argv.__setitem__(slice(None), ['menu', 'x']), menu.wifi(ui))[1],
     ['shot:1-wifi', 'ok', 'shot:2-keyboard'] + typed('Secret#12') + ['shot:3-password', 'done', 'shot:4-connected', 'ok'], ('wifi_connect', {'ssid': 'HomeNet-5G', 'password': 'Secret#12'}))
case('saved, portal', lambda: menu.wifi(ui), ['down', 'ok', 'ok', 'shot:5-portal', 'ok', 'back'], ('net_up', {'uuid': 'u2'}))
case('open network', lambda: menu.wifi(ui), ['down', 'down', 'ok', 'ok'], ('wifi_connect', {'ssid': 'CoffeeShop', 'password': ''}))
case('long list scroll', lambda: menu.wifi(ui), ['up', 'up', 'shot:6-scroll', 'back'])
case('ip manual', lambda: menu.ip_settings(ui), ['ok', 'down', 'shot:7-ip', 'ok', 'shot:8-numbers', 'done', 'down', 'down', 'down', 'ok', 'ok'], ('ip_set', {'manual': True, 'address': '192.168.1.44/24'}))
case('controllers', lambda: menu.controllers(ui), ['shot:9-controllers', 'ok', 'ok', 'back'], ('bt_pair', {}))
case('remove asks first', lambda: menu.controllers(ui), ['down', 'ok', 'ok', 'back'])
print('   removed without yes:', any(c[0] == 'bt_remove' for c in calls))
# the swap rows: both are saved, and the hints name the buttons as they now work, for a Nintendo controller only
ui.nin, ui.last = {7}, 7
case('swap buttons', lambda: menu.controllers(ui), ['up', 'ok', 'up', 'ok', 'shot:19-swap', 'back']); hint = '{A} {B} {X} {Y}'
print('OK ' if menu.load() == {'flip_xy': True, 'flip_ab': True} and ui.letters(hint) == 'B A Y X' else 'BAD', 'swapped hints', menu.load(), ui.letters(hint))
case('swapped keyboard hints', lambda: ui.keyboard('Password'), ['shot:20-swapkeys', 'back'])
ui.last = 8; print('OK ' if ui.letters(hint) == 'A B X Y' else 'BAD', 'other controllers keep their hints'); ui.last = 7
case('swap back', lambda: menu.controllers(ui), ['up', 'ok', 'up', 'ok', 'back']); print('OK ' if ui.letters(hint) == 'A B X Y' else 'BAD', 'hints restored')
case('tailscale qr', lambda: menu.tailscale(ui), ['ok', 'shot:10-tailscale', 'back', 'back'])
off = fake
menu.helper = lambda a, **k: {'ok': True, 'state': 'Running', 'address': '100.90.1.2', 'peers': ['living-room-pc', 'laptop'], 'url': ''} if a == 'ts_status' else off(a, **k)
case('tailscale on', lambda: menu.tailscale(ui), ['shot:17-tson', 'back']); menu.helper = fake
case('options', lambda: menu.options(ui), ['ok', 'shot:11-options', 'back']); print('   saved:', menu.load())
menu.getapp.get = lambda p: {'ok': True, 'new': False}
case('update', lambda: menu.options(ui), ['up', 'ok', 'shot:28-update', 'ok', 'back'])
case('ssh password', lambda: menu.remote(ui), ['shot:14-ssh', 'ok', 'shot:15-sshkeys'] + typed('New#pass12') + ['done', 'shot:16-sshdone', 'ok', 'back'], ('ssh_password', {'password': 'New#pass12'}))
case('ssh cancel', lambda: menu.remote(ui), ['ok', 'back', 'back'])
print('   changed without typing:', any(c[0] == 'ssh_password' for c in calls))
case('time zone, US', lambda: menu.timezone(ui), ['shot:21-timezone', 'up', 'ok', 'shot:22-zoneset', 'ok'], ('tz_set', {'zone': 'America/New_York'}))
state['zone'] = 'Europe/Paris'
case('time zone, elsewhere', lambda: menu.timezone(ui), ['shot:23-abroad', 'ok', 'shot:24-region', 'ok', 'shot:25-cities', 'up', 'down', 'ok', 'ok'], ('tz_set', {'zone': 'Europe/Paris'}))
case('page keys, then back out', lambda: menu.timezone(ui), ['ok', 'ok', 'right', 'right', 'left', 'back', 'back', 'back']); print('   changed without choosing:', any(c[0] == 'tz_set' for c in calls))
sys.argv[:] = ['menu', 'menu']; case('main -> start', menu.main, ['shot:12-main', 'down', 'ok', 'shot:13-network', 'back', 'up', 'ok'])
state['online'] = 'yes'; sys.argv[:] = ['menu', 'boot']; case('boot online goes straight on', menu.main, [])
# Steam Link is not in the image: a first start with internet downloads it, a failure says so and leaves the menu usable
import time
def fetched(ok):
    def get(p):
        calls.append(('get', {})); p['percent'] = 42; time.sleep(0 if script else .3)
        if ok: state['app'] = True
        return {'ok': True, 'new': True} if ok else {'ok': False, 'error': 'Steam Link could not be downloaded from Valve. Check the network and try again.'}
    return get
state['app'] = False; menu.getapp.get = fetched(True); case('first start downloads Steam Link', menu.main, [], ('get', {}))
state['app'] = False; seq = iter([fetched(False), fetched(True)]); menu.getapp.get = lambda p: next(seq)(p)
case('download fails, trying again works', menu.main, ['shot:26-nodownload', 'ok', 'shot:27-aftermenu', 'ok'], ('get', {})); print('   tried', len([c for c in calls if c[0] == 'get']), 'times')
# first start without a controller while Bluetooth fails twice: it must keep looking by itself, not wait for a button nobody can press
state['pad'] = False; looks = []
def flaky(a, **k):
    if a != 'bt_pair': return fake(a, **k)
    looks.append(1)
    if len(looks) < 3: return {'ok': False, 'error': 'That took too long. Try again.'}
    state['pad'] = True; return {'ok': True, 'paired': None}
menu.helper = flaky; case('no controller, Bluetooth failing', menu.main, []); print('   looked', len(looks), 'times'); menu.helper = fake
state['online'] = 'no'
ui.splash('Connecting to the network…'); pygame.image.save(ui.screen, str(shots / '18-splash.png'))
side = ui.logo.get_size(); ring = {tuple(ui.logo.get_at((x, y)))[:3] for x in range(side[0]) for y in range(side[1]) if x in (0, side[0] - 1) or y in (0, side[1] - 1)}
print('OK ' if ring == {menu.BG} else 'BAD', 'logo background', ring, side)
w, h = ui.screen.get_size(); print('corner colours', {tuple(ui.screen.get_at(p))[:3] for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))}, 'menu', menu.BG)
