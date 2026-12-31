#!/usr/bin/python3
"""Steam box menu: full screen, driven by a controller (a keyboard also works).

Exit code 0 tells session.sh to start Steam Link.
"""
import datetime, json, os, pathlib, re, subprocess, sys, threading, time, zoneinfo
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
os.environ.setdefault('SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', '1')
import pygame
from pygame._sdl2 import controller as gc
import getapp

CONF = pathlib.Path(os.environ.get('STEAMPIE_CONF', pathlib.Path.home() / '.config/steampie.json'))
HELPER = os.environ.get('STEAMPIE_HELPER', 'sudo -n /opt/steampie/helper.py').split()
BG, PANEL, SEL, TEXT, DIM, GOOD, BAD = ((13, 18, 40), (30, 38, 66), (45, 125, 210), (240, 244, 248),
                                        (150, 165, 180), (95, 200, 120), (240, 120, 100))


# Swaps for Nintendo controllers, in this menu only: setting -> (what the buttons do, what they are called)
FLIPS = {'flip_ab': ({'ok': 'back', 'back': 'ok'}, {'A': 'B', 'B': 'A'}),
         'flip_xy': ({'del': 'space', 'space': 'del'}, {'X': 'Y', 'Y': 'X'})}


def nintendo(joy):
    return joy.get_guid()[8:12] == '7e05' or bool(re.search(r'nintendo|joy-?con|^pro controller', joy.get_name(), re.I))


def helper(action, **args):
    try:
        p = subprocess.run([*HELPER, action], input=json.dumps(args), capture_output=True, text=True, timeout=150)
        return json.loads(p.stdout)
    except Exception:
        return {'ok': False, 'error': 'Something went wrong. Try again.'}


def load():
    try:
        return json.loads(CONF.read_text())
    except Exception:
        return {}


def store(**kw):
    c = {**load(), **kw}
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix('.tmp')
    tmp.write_text(json.dumps(c))
    tmp.replace(CONF)


class UI:
    def __init__(self, boot=False):
        art = pathlib.Path(__file__).resolve().parent
        def read(name):
            try: return pygame.image.load(str(art / name))
            except (pygame.error, OSError): return None  # the menu must work without its pictures
        logo, cover = read('menu-logo.png'), read('splash.png')  # read first, so the screen is black only for a moment
        pygame.display.init()
        size = tuple(int(x) for x in os.environ['STEAMPIE_SIZE'].split('x')) if 'STEAMPIE_SIZE' in os.environ else (0, 0)
        self.screen = pygame.display.set_mode(size, pygame.FULLSCREEN if size == (0, 0) else 0)
        pygame.mouse.set_visible(False); self.clock = pygame.time.Clock()
        self.w, self.h = self.screen.get_size()
        self.u = self.h / 1080
        def fit(p, height):
            if not p: return None
            p, height = p.convert(), round(height)
            if p.get_height() == height: return p
            p = pygame.transform.smoothscale(p, (round(p.get_width() * height / p.get_height()), height))
            # resizing shifts colours by a step or two; put the background back to exactly the menu's colour
            pygame.transform.threshold(p, p.copy(), BG, (4, 4, 4), BG, 1, None, True)
            return p
        self.cover = fit(cover, min(self.w, self.h))
        if boot: self.splash()
        self.logo = fit(logo, 128 * self.u)
        pygame.font.init(); pygame.joystick.init(); gc.init()
        path = '/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'
        f = lambda px, bold='': pygame.font.Font(path % bold, max(10, int(px * self.u)))
        self.big, self.mid, self.small = f(58, '-Bold'), f(38), f(28)
        self.pads, self.raw = {}, {}
        self.nin, self.last, self.conf = set(), None, load()  # Nintendo controllers, the controller used last, settings
        self.queue = []; self.held, self.next = None, 0
        for i in range(pygame.joystick.get_count()):
            self.plug(i)

    # ----- input -----
    def plug(self, i):
        try:
            if gc.is_controller(i):
                c = gc.Controller(i); j = c.as_joystick(); self.pads[j.get_instance_id()] = c
            else:
                j = pygame.joystick.Joystick(i); self.raw[j.get_instance_id()] = j
            self.last = j.get_instance_id()
            if nintendo(j): self.nin.add(self.last)
        except pygame.error:
            pass

    def has_pad(self):
        return bool(self.pads or self.raw)

    def flips(self, pad):
        return [f for k, f in FLIPS.items() if pad in self.nin and self.conf.get(k)]

    def press(self, pad, act):
        self.last = pad
        for acts, _ in self.flips(pad): act = acts.get(act, act)
        self.queue.append(act)

    def letters(self, hint):
        """Name the buttons ({A}, {B}, {X}, {Y}) as they work on the controller used last."""
        names = dict(zip('ABXY', 'ABXY'))
        for _, swap in self.flips(self.last): names.update(swap)
        return re.sub(r'\{([ABXY])\}', lambda m: names[m[1]], hint)

    def direction(self):
        x = y = 0
        for c in list(self.pads.values()):
            try:
                x += c.get_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT) - c.get_button(pygame.CONTROLLER_BUTTON_DPAD_LEFT)
                y += c.get_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN) - c.get_button(pygame.CONTROLLER_BUTTON_DPAD_UP)
                ax, ay = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX), c.get_axis(pygame.CONTROLLER_AXIS_LEFTY)
                if max(abs(ax), abs(ay)) > 18000:
                    if abs(ax) > abs(ay): x += 1 if ax > 0 else -1
                    else: y += 1 if ay > 0 else -1
            except pygame.error:
                pass
        for j in list(self.raw.values()):
            try:
                if j.get_numhats():
                    hx, hy = j.get_hat(0); x += hx; y -= hy
                if j.get_numaxes() >= 2:
                    ax, ay = j.get_axis(0), j.get_axis(1)
                    if max(abs(ax), abs(ay)) > .6:
                        if abs(ax) > abs(ay): x += 1 if ax > 0 else -1
                        else: y += 1 if ay > 0 else -1
            except pygame.error:
                pass
        if y: return 'down' if y > 0 else 'up'
        if x: return 'right' if x > 0 else 'left'

    def events(self):
        """Yield up/down/left/right/ok/back/del/space/shift, plus ('char', c) from a keyboard."""
        keys = {pygame.K_UP: 'up', pygame.K_DOWN: 'down', pygame.K_LEFT: 'left', pygame.K_RIGHT: 'right',
                pygame.K_RETURN: 'ok', pygame.K_KP_ENTER: 'ok', pygame.K_ESCAPE: 'back', pygame.K_BACKSPACE: 'del'}
        btn = {pygame.CONTROLLER_BUTTON_A: 'ok', pygame.CONTROLLER_BUTTON_B: 'back', pygame.CONTROLLER_BUTTON_X: 'del',
               pygame.CONTROLLER_BUTTON_Y: 'space', pygame.CONTROLLER_BUTTON_LEFTSHOULDER: 'shift',
               pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: 'shift', pygame.CONTROLLER_BUTTON_START: 'done'}
        dpad = {pygame.CONTROLLER_BUTTON_DPAD_UP: 'up', pygame.CONTROLLER_BUTTON_DPAD_DOWN: 'down',
                pygame.CONTROLLER_BUTTON_DPAD_LEFT: 'left', pygame.CONTROLLER_BUTTON_DPAD_RIGHT: 'right'}
        q, now = self.queue, time.time()

        def tap(d):  # a press counts even if it is over before the next frame
            q.append(d); self.held, self.next = d, now + .4
        for e in pygame.event.get():
            if e.type == pygame.JOYDEVICEADDED:
                self.plug(e.device_index)
            elif e.type == pygame.JOYDEVICEREMOVED:
                self.pads.pop(e.instance_id, None); self.raw.pop(e.instance_id, None); self.nin.discard(e.instance_id)
            elif e.type == pygame.CONTROLLERBUTTONDOWN and e.button in btn:
                self.press(e.instance_id, btn[e.button])
            elif e.type == pygame.CONTROLLERBUTTONDOWN and e.button in dpad:
                tap(dpad[e.button])
            elif e.type == pygame.JOYHATMOTION and e.instance_id in self.raw and any(e.value):
                hx, hy = e.value
                tap(('up' if hy > 0 else 'down') if hy else ('right' if hx > 0 else 'left'))
            elif e.type == pygame.JOYBUTTONDOWN and e.instance_id in self.raw:
                if e.button < 4: self.press(e.instance_id, ('ok', 'back', 'del', 'space')[e.button])
            elif e.type == pygame.KEYDOWN:
                if e.key in keys: q.append(keys[e.key])
                elif e.unicode and e.unicode.isprintable(): q.append(('char', e.unicode))
            elif e.type == pygame.QUIT:
                sys.exit(0)
        d = self.direction()
        if d != self.held:
            self.held, self.next = d, now + .4
            if d: q.append(d)
        elif d and now >= self.next:
            self.next = now + .11
            q.append(d)
        while q:
            yield q.pop(0)

    # ----- drawing -----
    def text(self, s, font, color, x, y, width=None, center=False):
        s = str(s)
        if width:
            while s and font.size(s)[0] > width:
                s = s[:-2] + '…' if len(s) > 2 else ''
        img = font.render(s, True, color)
        self.screen.blit(img, (x - img.get_width() // 2 if center else x, y))
        return img.get_height()

    def wrap(self, s, font, width):
        lines = []
        for para in str(s).split('\n'):
            cur = ''
            for word in para.split(' '):
                t = (cur + ' ' + word).strip()
                if font.size(t)[0] > width and cur:
                    lines.append(cur); cur = word
                else:
                    cur = t
            lines.append(cur)
        return lines

    def frame(self, title, hint):
        u = self.u
        self.screen.fill(BG)
        side = 0
        if self.logo:
            side = self.logo.get_width() + 30 * u
            self.screen.blit(self.logo, (self.w - 120 * u - self.logo.get_width(), 32 * u))
        self.text(title, self.big, TEXT, 120 * u, 80 * u, self.w - 240 * u - side)
        self.text(self.letters(hint), self.small, DIM, 120 * u, self.h - 95 * u, self.w - 240 * u)

    def show(self):
        pygame.display.flip(); self.clock.tick(30)

    def splash(self, status=''):
        """The start-up picture, same as the one shown while the Pi boots, with a line of text under it."""
        self.screen.fill(BG)
        if self.cover: self.screen.blit(self.cover, ((self.w - self.cover.get_width()) // 2, (self.h - self.cover.get_height()) // 2))
        if status: self.text(status, self.small, DIM, self.w // 2, 985 * self.u, center=True)
        self.show()

    # ----- screens -----
    def menu(self, title, rows, note='', poll=None, start=0, back='Back'):
        """rows: (label, detail, value). Returns the value, or None for back."""
        i, top, fit = min(start, max(0, len(rows) - 1)), 0, len(rows)
        while True:
            for e in self.events():
                if e == 'up' and rows: i = (i - 1) % len(rows)
                elif e == 'down' and rows: i = (i + 1) % len(rows)
                elif e in ('left', 'right') and len(rows) > fit: i = max(0, min(len(rows) - 1, i + (fit if e == 'right' else -fit)))
                elif e in ('ok', 'done') and rows: return rows[i][2]
                elif e == 'back' and back: return None
            if poll:
                r = poll()
                if r is not None: return r
            u = self.u
            self.frame(title, 'Up/Down  Move      ' + ('Left/Right  Page      ' if len(rows) > fit else '') + '{A}  Select' + (f'      {{B}}  {back}' if back else ''))
            y = 175 * u
            for line in self.wrap(note, self.small, self.w - 240 * u) if note else []:
                self.text(line, self.small, DIM, 120 * u, y); y += 40 * u
            y += 25 * u
            rh = 92 * u
            fit = max(1, int((self.h - 130 * u - y) // rh))
            top = max(min(top, i), i - fit + 1)
            for n, (label, detail, _) in enumerate(rows[top:top + fit], top):
                box = pygame.Rect(int(120 * u), int(y), int(self.w - 240 * u), int(rh - 12 * u))
                pygame.draw.rect(self.screen, SEL if n == i else PANEL, box, border_radius=int(14 * u))
                dw = self.small.size(str(detail))[0] if detail else 0
                dw = min(dw, box.w * .5)
                self.text(label, self.mid, TEXT, box.x + 30 * u, box.y + 17 * u, box.w - dw - 90 * u)
                if detail:
                    self.text(detail, self.small, TEXT if n == i else DIM, box.right - dw - 30 * u, box.y + 24 * u, box.w * .5)
                y += rh
            if len(rows) > fit:
                self.text(f'{i + 1} of {len(rows)}', self.small, DIM, self.w - 460 * u, 105 * u)
            self.show()

    def message(self, title, body, color=TEXT, seconds=None):
        end = time.time() + seconds if seconds else None
        while not end or time.time() < end:
            if any(e in ('ok', 'back', 'done') for e in self.events()):
                return
            self.frame(title, '{A}  OK')
            y = 330 * self.u
            for line in self.wrap(body, self.mid, self.w - 240 * self.u):
                self.text(line, self.mid, color, 120 * self.u, y); y += 56 * self.u
            self.show()

    def confirm(self, title, note, yes):
        return self.menu(title, [('No, go back', '', False), (yes, '', True)], note) is True

    def busy(self, title, body, fn, *a, until=None, cover=False, **k):
        """Run fn in the background and keep the screen alive. body: text, or a function that returns it."""
        box = {}
        t = threading.Thread(target=lambda: box.update(r=fn(*a, **k)), daemon=True)
        t.start()
        while t.is_alive():
            pressed = list(self.events())
            if until and (until() or pressed): return {'ok': True, 'stopped': True}
            if cover:
                self.splash(body); continue
            self.frame(title, '')
            y = 330 * self.u
            for line in self.wrap(body() if callable(body) else body, self.mid, self.w - 240 * self.u):
                self.text(line, self.mid, TEXT, 120 * self.u, y); y += 56 * self.u
            for n in range(5):
                on = int(time.time() * 4) % 5 == n
                pygame.draw.circle(self.screen, SEL if on else PANEL, (int((140 + n * 50) * self.u), int(y + 60 * self.u)), int(14 * self.u))
            self.show()
        return box.get('r', {'ok': False, 'error': 'Something went wrong. Try again.'})

    PAGES = (('1234567890', 'qwertyuiop', 'asdfghjkl-', 'zxcvbnm_.@'),
             ('1234567890', 'QWERTYUIOP', 'ASDFGHJKL-', 'ZXCVBNM_.@'),
             ('!@#$%^&*()', '+=/\\|<>[]{}'[:10], '}:;"\'`~?,.', '-_€£¥§°¡¿•'))
    NUMS = (('123', '456', '789', '.0/'),)

    def keyboard(self, title, value='', numeric=False, minimum=0):
        """On-screen keyboard. Returns the text, or None if cancelled."""
        pages, page, r, c = (self.NUMS if numeric else self.PAGES), 0, 1, 0
        funcs = (['Delete', 'Done'] if numeric else ['Shift', 'Symbols', 'Space', 'Delete', 'Done'])
        while True:
            grid = pages[page]
            for e in self.events():
                if isinstance(e, tuple): value += e[1]
                elif e == 'back': return None
                elif e == 'del': value = value[:-1]
                elif e == 'space' and not numeric: value += ' '
                elif e == 'shift' and not numeric: page = 1 if page == 0 else 0
                elif e in ('up', 'down'):
                    old = len(funcs) if r == len(grid) else len(grid[r])
                    r = (r + (1 if e == 'down' else -1)) % (len(grid) + 1)
                    new = len(funcs) if r == len(grid) else len(grid[r])
                    c = min(new - 1, int((c + .5) * new / old))
                elif e in ('left', 'right'):
                    n = len(funcs) if r == len(grid) else len(grid[r])
                    c = (c + (1 if e == 'right' else -1)) % n
                elif e in ('ok', 'done'):
                    key = 'Done' if e == 'done' else (funcs[c] if r == len(grid) else grid[r][c])
                    if key == 'Done':
                        if len(value) >= minimum: return value
                    elif key == 'Delete': value = value[:-1]
                    elif key == 'Space': value += ' '
                    elif key == 'Shift': page = 1 if page == 0 else 0
                    elif key == 'Symbols': page = 2 if page != 2 else 0
                    else: value += key
                value = value[:128]
                grid = pages[page]
            u = self.u
            self.frame(title, '{A}  Type    {B}  Cancel    {X}  Delete    ' + ('' if numeric else '{Y}  Space    L/R  Shift    ') + 'Start  Done')
            field = pygame.Rect(int(120 * u), int(190 * u), int(self.w - 240 * u), int(90 * u))
            pygame.draw.rect(self.screen, PANEL, field, border_radius=int(12 * u))
            s = value + ('|' if int(time.time() * 2) % 2 else '')
            while self.mid.size(s)[0] > field.w - 50 * u: s = s[1:]
            self.text(s, self.mid, TEXT, field.x + 25 * u, field.y + 20 * u)
            if minimum and len(value) < minimum:
                self.text(f'{minimum} characters or more', self.small, DIM, 120 * u, 292 * u)
            y = 345 * u
            for n in range(len(grid) + 1):
                keys = funcs if n == len(grid) else grid[n]
                span = min(self.w - 240 * u, (700 if numeric else 1680) * u)
                kw = span / len(keys)
                x0 = (self.w - span) / 2
                for m, key in enumerate(keys):
                    box = pygame.Rect(int(x0 + m * kw + 5 * u), int(y), int(kw - 10 * u), int(98 * u))
                    here = n == r and m == c
                    lit = (key == 'Shift' and page == 1) or (key == 'Symbols' and page == 2)
                    pygame.draw.rect(self.screen, SEL if here else (70, 90, 115) if lit else PANEL, box, border_radius=int(12 * u))
                    self.text(key, self.mid, TEXT, box.centerx, box.y + 24 * u, center=True)
                y += 112 * u
            self.show()


# ---------- pages ----------

def failed(ui, r):
    if r.get('ok'): return False
    ui.message('That did not work', r.get('error', 'Try again.'), BAD)
    return True


def report_online(ui, r, name):
    if r.get('online') == 'yes':
        ui.message('Connected', f'{name} is working and online.', GOOD, 4)
    elif r.get('online') == 'portal':
        ui.message('Sign-in page needed', f'{name} connected, but it wants you to sign in on a web page. This menu cannot open web pages. '
                   'Use a different network or a phone hotspot.', BAD)
    else:
        ui.message('No internet', f'{name} connected, but there is no internet access yet.', BAD)


def wifi(ui):
    while True:
        r = ui.busy('Wi-Fi', 'Looking for networks…', helper, 'wifi_scan')
        if failed(ui, r): return
        rows = []
        for n in r['networks']:
            tag = 'Connected' if n['active'] else 'Saved' if n['saved'] else '' if n['security'] else 'Open'
            rows.append((n['ssid'], f"{tag + '   ' if tag else ''}{n['signal']}%", n))
        rows += [('Search again', '', 'again'), ('Hidden network', 'Type its name', 'hidden')]
        n = ui.menu('Wi-Fi', rows, 'Choose your network.')
        if n is None: return
        if n == 'again': continue
        if n == 'hidden':
            ssid = ui.keyboard('Network name', minimum=1)
            if not ssid: continue
            pw = ui.keyboard('Password (leave empty if there is none)')
            if pw is None: continue
            n = {'ssid': ssid, 'security': 'WPA2' if pw else '', 'hidden': True, 'saved': False}
        else:
            pw = ''
            if n['saved']:
                ids = [s for s in helper('saved').get('saved', []) if s['ssid'] == n['ssid']]
                pick = ui.menu(n['ssid'], [('Connect', '', 'up'), ('Enter a new password', '', 'new'), ('Forget this network', '', 'forget')])
                if pick is None: continue
                if pick == 'forget':
                    for s in ids: helper('net_forget', uuid=s['uuid'])
                    continue
                if pick == 'up' and ids:
                    r = ui.busy('Connecting', f"Connecting to {n['ssid']}…", helper, 'net_up', uuid=ids[0]['uuid'])
                    if not failed(ui, r):
                        report_online(ui, r, n['ssid'])
                        if r['online'] == 'yes': return
                    continue
            if n['security']:
                pw = ui.keyboard(f"Password for {n['ssid']}", minimum=8)
                if pw is None: continue
        r = ui.busy('Connecting', f"Connecting to {n['ssid']}…", helper, 'wifi_connect', ssid=n['ssid'], password=pw,
                    security=n['security'], hidden=n.get('hidden', False))
        if not failed(ui, r):
            report_online(ui, r, n['ssid'])
            if r['online'] == 'yes': return


def saved_networks(ui):
    while True:
        rows = [(s['ssid'], 'Forget', s) for s in helper('saved').get('saved', [])]
        if not rows: return ui.message('Saved networks', 'No Wi-Fi networks are saved.')
        s = ui.menu('Saved networks', rows, 'Choose one to forget it.')
        if s is None: return
        if ui.confirm(f"Forget {s['ssid']}?", 'You will need its password to use it again.', 'Yes, forget it'):
            failed(ui, helper('net_forget', uuid=s['uuid']))


def ip_settings(ui):
    r = ui.busy('IP settings', 'Reading the network…', helper, 'net_status', check=False)
    if failed(ui, r): return
    if not r['links']: return ui.message('IP settings', 'Connect to a network first.')
    link = r['links'][0]
    if len(r['links']) > 1:
        link = ui.menu('IP settings', [(('Wired: ' if x['type'] == 'wired' else 'Wi-Fi: ') + x['name'], x['address'], x) for x in r['links']])
        if link is None: return
    v = {k: link[k] for k in ('address', 'gateway', 'dns')}
    manual, at = link['manual'], 0
    while True:
        rows = [('Mode', 'Manual' if manual else 'Automatic', 'mode')]
        if manual: rows += [('Address', v['address'], 'address'), ('Gateway', v['gateway'], 'gateway'), ('DNS', v['dns'], 'dns')]
        rows.append(('Save and reconnect', '', 'save'))
        note = f"{'Wired' if link['type'] == 'wired' else 'Wi-Fi'}: {link['name']}\nNow: {link['address'] or 'no address'}   Gateway: {link['gateway'] or 'none'}"
        pick = ui.menu('IP settings', rows, note, start=at)
        if pick is None: return
        at = [x[2] for x in rows].index(pick)
        if pick == 'mode': manual = not manual
        elif pick == 'save':
            r = ui.busy('IP settings', 'Saving and reconnecting…', helper, 'ip_set', uuid=link['uuid'], manual=manual, **v)
            if not failed(ui, r):
                report_online(ui, r, link['name']); return
        else:
            t = ui.keyboard({'address': 'Address, like 192.168.1.50/24', 'gateway': 'Gateway', 'dns': 'DNS server'}[pick],
                            v[pick].split(',')[0], numeric=True)
            if t is not None: v[pick] = t


def network(ui):
    while True:
        r = ui.busy('Network', 'Checking the connection…', helper, 'net_status')
        links = r.get('links') or []
        state = {'yes': 'Online', 'portal': 'Needs a sign-in web page', 'no': 'No internet'}.get(r.get('online'), '')
        note = '\n'.join(f"{'Wired' if x['type'] == 'wired' else 'Wi-Fi'}: {x['name']}   {x['address']}" for x in links) or 'Not connected.'
        pick = ui.menu('Network', [('Wi-Fi', 'Choose a network', wifi), ('IP settings', 'Automatic or manual', ip_settings),
                                   ('Saved networks', '', saved_networks)], f'{note}\n{state}' if links else note)
        if pick is None: return
        pick(ui)


def pair(ui, auto=False):
    r = ui.busy('Pair a controller', 'Hold the pairing button on the controller until its lights flash.\n \n'
                'Switch Pro: small round button on top.   Xbox: button near the USB port.\nPlayStation: hold Share and PS together.\n \n'
                'You can also plug a controller or its USB receiver in now.', helper, 'bt_pair',
                until=ui.has_pad if auto else None, seconds=45)
    if r.get('stopped'): return True
    if auto and not r.get('ok'):  # nobody can press a button yet, so say what is wrong and look again
        ui.message('Looking for a controller', r.get('error', '') + '\nA cable or USB receiver works too.', BAD, 4); return False
    if failed(ui, r): return False
    if not r['paired']:
        if not auto: ui.message('No controller found', 'Make sure its lights are flashing, then try again.', BAD)
        return False
    d = r['paired']
    ui.message('Controller paired', f"{d['name']} is ready." if d['connected'] else f"{d['name']} is paired. Press a button on it to connect.", GOOD, 4)
    return True


def controllers(ui):
    at = 0
    while True:
        r = ui.busy('Controllers', 'Checking…', helper, 'bt_list')
        devs = r.get('devices', [])
        rows = [('Pair a controller', 'Bluetooth', 'pair')]
        for d in devs:
            state = 'Connected' if d['connected'] else 'Not connected'
            rows.append((d['name'], state + (f"   {d['battery']}%" if d['battery'] else ''), d))
        pads = [c.as_joystick().get_name() for c in ui.pads.values()] + [j.get_name() for j in ui.raw.values()]
        rows += [('Swap A and B', 'On' if ui.conf.get('flip_ab') else 'Off', 'flip_ab'), ('Swap X and Y', 'On' if ui.conf.get('flip_xy') else 'Off', 'flip_xy')]
        d = ui.menu('Controllers', rows, 'In use now: ' + (', '.join(pads) or 'none') + '\nControllers with a cable or USB receiver need no pairing.\n'
                    'The swaps are for Nintendo controllers and work in this menu only, not in games.', start=at)
        if d is None: return
        at = [x[2] for x in rows].index(d)
        if d == 'pair': pair(ui)
        elif isinstance(d, str):
            store(**{d: not ui.conf.get(d)}); ui.conf = load()
        elif ui.confirm(f"Remove {d['name']}?", 'You can pair it again later.', 'Yes, remove it'):
            failed(ui, helper('bt_remove', mac=d['mac']))


def tailscale(ui):
    while True:
        s = ui.busy('Tailscale', 'Checking…', helper, 'ts_status')
        if s.get('state') == 'Running':
            peers = sorted(p for p in s['peers'] if p)
            pc = 'Online now: ' + ', '.join(peers[:5]) if peers else 'None of your other devices is online.'
            pick = ui.menu('Tailscale', [('Turn off', '', 'off')], f"Connected as {s['address']}.\n{pc}")
            if pick is None: return
            failed(ui, helper('ts_off')); continue
        pick = ui.menu('Tailscale', [('Turn on', '', 'on')], 'Off. Tailscale is a private link to your home network.')
        if pick is None: return
        r = ui.busy('Tailscale', 'Connecting…', helper, 'ts_on')
        if failed(ui, r): continue
        if r['state'] != 'Running' and r['url']: qr(ui, r['url'])


def qr(ui, url):
    import qrcode
    q = qrcode.QRCode(border=3); q.add_data(url); q.make()
    m = q.get_matrix()
    last, state = 0, {}
    while True:
        if any(e in ('ok', 'back', 'done') for e in ui.events()): return
        if time.time() - last > 4:
            last = time.time()
            threading.Thread(target=lambda: state.update(helper('ts_status')), daemon=True).start()
        if state.get('state') == 'Running':
            return ui.message('Tailscale', 'Connected.', GOOD, 4)
        u = ui.u
        ui.frame('Sign in to Tailscale', '{B}  Cancel')
        ui.text('Scan this with your phone and sign in. This happens once.', ui.mid, TEXT, 120 * u, 180 * u)
        cell = int(620 * u / len(m)); x0, y0 = int((ui.w - cell * len(m)) / 2), int(260 * u)
        pygame.draw.rect(ui.screen, (255, 255, 255), (x0, y0, cell * len(m), cell * len(m)))
        for y, row in enumerate(m):
            for x, on in enumerate(row):
                if on: pygame.draw.rect(ui.screen, (0, 0, 0), (x0 + x * cell, y0 + y * cell, cell, cell))
        ui.text(url, ui.small, DIM, ui.w // 2, y0 + cell * len(m) + 15 * u, center=True)
        ui.show()


def get_app(ui):
    """Download or update Steam Link. Returns the result, or None if it failed."""
    p = {}
    def body():
        n = p.get('percent')
        return ('Asking Valve for the newest version…' if n is None else f'Downloading… {n}%' if n < 100 else 'Checking and installing…') + \
            "\n \nSteam Link is made by Valve and comes straight from Valve (about 30 MB).\nValve's Steam Subscriber Agreement applies to it.\nYou can leave this running."
    r = ui.busy('Getting Steam Link', body, getapp.get, p)
    return None if failed(ui, r) else r


def start(ui):
    """Leave the menu and start Steam Link; the first time, download it. Comes back only if that failed."""
    if getapp.installed() or get_app(ui): sys.exit(0)


def options(ui):
    at = 0
    while True:
        c = load()
        rows = [('Connect to the PC by itself', 'On' if c.get('autoconnect') else 'Off', 'autoconnect'),
                ('Display mode', 'Compatible' if c.get('compat') else 'Standard', 'compat'),
                ('Update Steam Link', 'Needs internet', 'update')]
        pick = ui.menu('Steam Link options', rows, 'Turn on "Connect to the PC by itself" after you have paired your PC in Steam Link once.\n'
                       'Try the other display mode if Steam Link shows a black screen.', start=at)
        if pick is None: return
        if pick == 'update':
            r = get_app(ui)
            if r: ui.message('Steam Link', 'Updated.' if r['new'] else 'You already have the newest version.', GOOD, 4)
            at = 2; continue
        store(**{pick: not c.get(pick)})
        at = [x[2] for x in rows].index(pick)


def remote(ui):
    while True:
        s = ui.busy('Remote access (SSH)', 'Checking…', helper, 'ssh_info')
        if failed(ui, s): return
        where = ' or '.join(s['addresses'][:3])
        if not s['on']: note = 'Not running. Restart the Pi.'
        elif where: note = f"On. Sign in as {s['user']} at {where}."
        else: note = 'On. Connect to a network first.'
        if not s['changed']: note += '\nIt still has the starting password. Change it before you use shared or public Wi-Fi.'
        if ui.menu('Remote access (SSH)', [('Change password', '', 'pw')], note) is None: return
        pw = ui.keyboard('New SSH password', minimum=8)
        if pw is None: continue
        if not failed(ui, ui.busy('Remote access (SSH)', 'Saving…', helper, 'ssh_password', password=pw)):
            ui.message('Password changed', f"Sign in as {s['user']} with the new password from now on.", GOOD)


US_ZONES = (('Eastern', 'America/New_York'), ('Central', 'America/Chicago'), ('Mountain', 'America/Denver'), ('Arizona', 'America/Phoenix'),
            ('Pacific', 'America/Los_Angeles'), ('Alaska', 'America/Anchorage'), ('Hawaii', 'Pacific/Honolulu'))


def clock(zone):
    try: return datetime.datetime.now(zoneinfo.ZoneInfo(zone)).strftime('%a %I:%M %p').replace(' 0', ' ')
    except Exception: return ''


def place(zone):
    return zone.replace('_', ' ').replace('/', ', ')


def timezone(ui):
    while True:
        r = ui.busy('Time zone', 'Checking…', helper, 'tz_info')
        if failed(ui, r): return
        now = r['zone']; names = {z: n for n, z in US_ZONES}
        rows = [(n, clock(z), z) for n, z in US_ZONES] + [('Somewhere else', 'Choose a region and city', '')]
        at = [z for _, _, z in rows].index(now) if now in names else len(rows) - 1
        zone = ui.menu('Time zone', rows, f"Now: {names.get(now) or place(now)}   {clock(now)}", start=at)
        if zone is None: return
        if not zone:
            zone = elsewhere(ui, r['zones'], now)
            if not zone: continue
        if failed(ui, ui.busy('Time zone', 'Saving…', helper, 'tz_set', zone=zone)): continue
        return ui.message('Time zone', f"Set to {names.get(zone) or place(zone)}. It is {clock(zone)}.", GOOD, 4)


def elsewhere(ui, zones, now):
    regions = {}
    for z in zones:
        area, _, city = z.partition('/')
        if city and area != 'Etc': regions.setdefault(area, []).append((place(city), clock(z), z))
    names, area = sorted(regions), now.partition('/')[0]
    while True:
        area = ui.menu('Region', [(n, f"{len(regions[n])} place{'s' * (len(regions[n]) > 1)}", n) for n in names] + [('UTC', clock('UTC'), 'UTC')],
                       start=names.index(area) if area in regions else 0)
        if area in (None, 'UTC'): return area
        cities = sorted(regions[area])
        zone = ui.menu(area, cities, 'Choose the nearest city in your time zone.', start=next((i for i, c in enumerate(cities) if c[2] == now), 0))
        if zone: return zone


def power(ui):
    pick = ui.menu('Power', [('Shut down', '', 'poweroff'), ('Restart', '', 'reboot')])
    if pick:
        helper('power', what=pick)
        ui.message('Power', 'Shutting down…' if pick == 'poweroff' else 'Restarting…', seconds=60)


def main():
    why = sys.argv[1] if len(sys.argv) > 1 else ''
    ui = UI(boot=why == 'boot')
    if why == 'boot' or not ui.has_pad():
        # A paired controller needs a moment to reconnect. After that, look for a new one.
        end = time.time() + 6
        while not ui.has_pad() and time.time() < end:
            for _ in ui.events(): pass
            ui.splash() if why == 'boot' else (ui.frame('Starting', ''), ui.show())
        while not ui.has_pad() and not pair(ui, auto=True): pass
    if why == 'boot':
        deadline = time.time() + 25
        r = {}
        def settle():
            while True:
                s = helper('net_status')
                if s.get('online') in ('yes', 'portal') or time.time() > deadline: return s
                time.sleep(2)
        r = ui.busy('Starting', 'Connecting to the network…', settle, cover=True)
        if r.get('online') == 'yes': return go(ui)
        if r.get('online') == 'portal': report_online(ui, r, (r.get('links') or [{'name': 'This network'}])[0]['name'])
        wifi(ui)
        if helper('net_status').get('online') == 'yes': return go(ui)
    go(ui, why or 'menu')


def go(ui, why=''):
    """Straight to Steam Link after a start with internet; otherwise, or if that failed, the main menu."""
    if not why: start(ui)
    note = 'Steam Link closed unexpectedly. Try again, or try the other display mode in Steam Link options.' if why == 'crash' else ''
    at = 0
    while True:
        rows = [('Start Steam Link', '', 'start'), ('Network', 'Wi-Fi and IP settings', network), ('Controllers', 'Pair, remove, swap buttons', controllers),
                ('Tailscale', '', tailscale), ('Steam Link options', '', options), ('Remote access', 'SSH', remote),
                ('Time zone', '', timezone), ('Power', 'Shut down or restart', power)]
        pick = ui.menu('SteamPie', rows, note, start=at, back='')
        note = ''
        if pick == 'start': start(ui); continue
        at = [x[2] for x in rows].index(pick)
        pick(ui)


if __name__ == '__main__':
    main()
