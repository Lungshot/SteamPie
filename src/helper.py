#!/usr/bin/python3 -I
"""Steam box system helper. Runs as root through sudo, one fixed action per call.

Input is one JSON object on stdin, output is one JSON object on stdout, so Wi-Fi
passwords never appear in a command line.
"""
import ipaddress, json, os, re, select, subprocess, sys, time, urllib.error, urllib.request, uuid

CONN_DIR = '/etc/NetworkManager/system-connections'
MAC = re.compile(r'^(?:[0-9A-F]{2}:){5}[0-9A-F]{2}$')
UUID = re.compile(r'^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$')
PAD_NAME = re.compile(r'controller|gamepad|joy-?con|xbox|dualsense|dualshock|8bitdo|gamesir|joystick', re.I)


class Fail(Exception):
    """A message that is safe and useful to show on the TV."""


def run(*cmd, timeout=30, check=False):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, 'LC_ALL': 'C.UTF-8'})
    except subprocess.TimeoutExpired:
        raise Fail('That took too long. Try again.')
    if check and p.returncode:
        raise Fail((p.stderr or p.stdout).strip().splitlines()[-1][:200] if (p.stderr or p.stdout).strip() else 'It did not work.')
    return p.stdout


def terse(line):
    """Split one line of `nmcli -t`, which escapes ':' and '\\' with a backslash."""
    out, cur, i = [], '', 0
    while i < len(line):
        if line[i] == '\\' and i + 1 < len(line):
            cur += line[i + 1]; i += 2; continue
        if line[i] == ':':
            out.append(cur); cur = ''
        else:
            cur += line[i]
        i += 1
    return out + [cur]


def nm(fields, *args, **kw):
    return [terse(x) for x in run('nmcli', '-t', '-f', fields, *args, **kw).splitlines() if x]


# ---------- network ----------

def device(kind):
    found = [r for r in nm('DEVICE,TYPE,STATE', 'device') if r[1] == kind and not r[0].startswith('p2p')]
    return sorted(found, key=lambda r: r[2] != 'connected')[0] if found else None


def online():
    """'yes', 'portal' (a sign-in web page is in the way) or 'no'."""
    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    opener = urllib.request.build_opener(Stay)
    answered = False
    for url in ('http://connectivitycheck.gstatic.com/generate_204', 'http://cp.cloudflare.com/generate_204'):
        try:
            with opener.open(url, timeout=5) as r:
                if r.status == 204:
                    return 'yes'
                answered = True
        except urllib.error.HTTPError:
            answered = True
        except Exception:
            pass
    return 'portal' if answered else 'no'


def active():
    rows = nm('UUID,TYPE,DEVICE,NAME', 'connection', 'show', '--active')
    rows = [r for r in rows if r[1] in ('802-11-wireless', '802-3-ethernet')]
    rows.sort(key=lambda r: r[1] != '802-3-ethernet')
    return rows


def net_status(a):
    out = {'links': [], 'online': online() if a.get('check', True) else None}
    for id_, kind, dev, name in active():
        info = {}
        for line in run('nmcli', '-t', '-f', 'IP4.ADDRESS,IP4.GATEWAY,IP4.DNS', 'device', 'show', dev).splitlines():
            k, _, v = line.partition(':')
            info.setdefault(k.split('[')[0], []).append(v)
        method = run('nmcli', '-g', 'ipv4.method', 'connection', 'show', id_).strip()
        out['links'].append({
            'uuid': id_, 'type': 'wifi' if 'wireless' in kind else 'wired', 'name': name,
            'address': (info.get('IP4.ADDRESS') or [''])[0], 'gateway': (info.get('IP4.GATEWAY') or [''])[0],
            'dns': ', '.join(info.get('IP4.DNS') or []), 'manual': method == 'manual'})
    return out


def wifi_scan(a):
    if not device('wifi'):
        raise Fail('The Wi-Fi hardware was not found.')
    run('rfkill', 'unblock', 'wifi')
    run('nmcli', 'radio', 'wifi', 'on')
    rows = nm('IN-USE,SSID,SIGNAL,SECURITY', 'device', 'wifi', 'list', '--rescan', 'yes', timeout=40)
    known = {s['ssid'] for s in saved({})['saved']}
    best = {}
    for use, ssid, sig, sec in rows:
        if not ssid:
            continue
        n = {'ssid': ssid, 'signal': int(sig or 0), 'security': sec, 'active': use == '*', 'saved': ssid in known}
        old = best.get(ssid)
        if not old or n['active'] or (not old['active'] and n['signal'] > old['signal']):
            best[ssid] = n
    return {'networks': sorted(best.values(), key=lambda n: (not n['active'], -n['signal']))}


def saved(a):
    out = []
    for id_, kind, name in nm('UUID,TYPE,NAME', 'connection', 'show'):
        if kind == '802-11-wireless':
            ssid = run('nmcli', '-g', '802-11-wireless.ssid', '--escape', 'no', 'connection', 'show', id_).rstrip('\n')
            out.append({'uuid': id_, 'name': name, 'ssid': ssid})
    return {'saved': out}


def keyfile_text(s):
    """Escape a value for a NetworkManager keyfile."""
    s = s.replace('\\', '\\\\')
    lead = len(s) - len(s.lstrip(' '))
    return '\\s' * lead + s[lead:]


def wifi_profile(ssid, password, security, hidden, id_):
    raw = ssid.encode()
    if not 1 <= len(raw) <= 32:
        raise Fail('That network name is not valid.')
    if any(ord(c) < 32 for c in ssid + password):
        raise Fail('The name or password has a character that cannot be used.')
    label = re.sub(r'[^\w .-]', '_', ssid).strip() or 'Wi-Fi'
    text = (f'[connection]\nid={label}\nuuid={id_}\ntype=wifi\nautoconnect=true\n\n'
            f'[wifi]\nmode=infrastructure\nssid={"".join(f"{b};" for b in raw)}\n'
            f'{"hidden=true" + chr(10) if hidden else ""}powersave=2\n\n')
    if password:
        if not (8 <= len(password.encode()) <= 63):
            raise Fail('Wi-Fi passwords have 8 to 63 characters.')
        sae = 'WPA3' in security and 'WPA2' not in security and 'WPA1' not in security
        text += f'[wifi-security]\nkey-mgmt={"sae" if sae else "wpa-psk"}\npsk={keyfile_text(password)}\n\n'
    return text + '[ipv4]\nmethod=auto\n\n[ipv6]\nmethod=auto\n'


def up(id_):
    p = subprocess.run(['nmcli', '--wait', '40', 'connection', 'up', id_], capture_output=True, text=True, timeout=60)
    return p.returncode == 0, (p.stderr + p.stdout).lower()


def wifi_connect(a):
    ssid, password = a['ssid'], a.get('password', '')
    security = a.get('security', '')
    if '802.1X' in security:
        raise Fail('This network needs a user name and certificate. The menu cannot join those.')
    if security.strip() == 'WEP':
        raise Fail('This network uses old WEP security, which is not supported.')
    old = [s['uuid'] for s in saved({})['saved'] if s['ssid'] == ssid]
    id_ = str(uuid.uuid4())
    text = wifi_profile(ssid, password, security, bool(a.get('hidden')), id_)
    path = f'{CONN_DIR}/steampie-{id_}.nmconnection'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(text)
        f.flush(); os.fsync(f.fileno())
    run('nmcli', 'connection', 'load', path, check=True)
    ok, why = up(id_)
    if not ok:
        run('nmcli', 'connection', 'delete', id_)
        if 'secrets' in why or 'password' in why or '802.1x' in why:
            raise Fail('The password looks wrong. Check it and try again.')
        if 'not found' in why or 'no network' in why:
            raise Fail('That network was not found. Move closer and try again.')
        raise Fail('It could not connect. The password may be wrong, or the signal too weak.')
    for u in old:
        run('nmcli', 'connection', 'delete', u)
    return {'online': online()}


def known(a):
    if not UUID.match(a.get('uuid', '')):
        raise Fail('Unknown network.')
    return a['uuid']


def net_up(a):
    ok, _ = up(known(a))
    if not ok:
        raise Fail('It could not connect. The network may be out of range.')
    return {'online': online()}


def net_forget(a):
    run('nmcli', 'connection', 'delete', known(a), check=True)
    return {}


def ip_set(a):
    id_ = known(a)
    if a.get('manual'):
        try:
            iface = ipaddress.IPv4Interface(a['address'].strip())
            if '/' not in a['address']:
                raise ValueError
            gw = ipaddress.IPv4Address(a['gateway'].strip()) if a.get('gateway', '').strip() else None
            dns = [str(ipaddress.IPv4Address(x)) for x in re.split(r'[ ,]+', a.get('dns', '').strip()) if x]
        except ValueError:
            raise Fail('Check the numbers. The address looks like 192.168.1.50/24.')
        if gw and gw not in iface.network:
            raise Fail('The gateway is not on the same network as the address.')
        run('nmcli', 'connection', 'modify', id_, 'ipv4.method', 'manual', 'ipv4.addresses', str(iface),
            'ipv4.gateway', str(gw or ''), 'ipv4.dns', ' '.join(dns), check=True)
    else:
        run('nmcli', 'connection', 'modify', id_, 'ipv4.method', 'auto', 'ipv4.gateway', '',
            'ipv4.addresses', '', 'ipv4.dns', '', check=True)
    ok, _ = up(id_)
    if not ok:
        raise Fail('The settings were saved, but the network did not come back. Set it to automatic.')
    return {'online': online()}


# ---------- Bluetooth controllers ----------

def bt_info(mac):
    t = run('bluetoothctl', 'info', mac, timeout=10)
    get = lambda k: (re.search(rf'^\s*{k}: (.*)$', t, re.M) or [None, ''])[1].strip()
    name = get('Alias') or get('Name') or mac
    pad = get('Icon') == 'input-gaming' or bool(PAD_NAME.search(name))
    return {'mac': mac, 'name': name, 'pad': pad, 'paired': get('Paired') == 'yes',
            'connected': get('Connected') == 'yes', 'near': bool(get('RSSI')),
            'battery': (re.search(r'Battery Percentage: .*\((\d+)\)', t) or [None, ''])[1]}


def bt_macs(*args):
    return re.findall(r'^Device ((?:[0-9A-F]{2}:){5}[0-9A-F]{2})', run('bluetoothctl', 'devices', *args, timeout=10), re.M)


def bt_list(a):
    return {'devices': [bt_info(m) for m in bt_macs('Paired')]}


def bt_pair(a):
    """Look for a controller in pairing mode and pair the first one that appears."""
    run('rfkill', 'unblock', 'bluetooth')
    seconds = max(5, min(int(a.get('seconds', 45)), 90))
    p = subprocess.Popen(['bluetoothctl', '--agent', 'NoInputNoOutput'], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    os.set_blocking(p.stdout.fileno(), False)

    def say(s):
        p.stdin.write((s + '\n').encode()); p.stdin.flush()

    def wait(pattern, secs):
        buf, end = '', time.time() + secs
        while time.time() < end:
            if select.select([p.stdout], [], [], .3)[0]:
                chunk = p.stdout.read()
                if chunk == b'':
                    break
                buf += re.sub(r'\x1b\[[0-9;?]*[A-Za-z]|[\x01\x02\r]', '', (chunk or b'').decode(errors='ignore'))
                m = re.search(pattern, buf)
                if m:
                    return m[0]
        return ''
    try:
        say('power on'); wait('succeeded|Failed', 5)
        say('scan on')
        end, tried, stale = time.time() + seconds, {}, {}
        while time.time() < end:
            time.sleep(1.5)
            for mac in bt_macs():
                if tried.get(mac, 0) >= 3:
                    continue
                d = bt_info(mac)
                if not d['pad'] or d['connected']:
                    continue
                if d['paired']:
                    # In range but not reconnecting: it was paired with something else since.
                    if d['near'] and time.time() - stale.setdefault(mac, time.time()) > 7:
                        say(f'remove {mac}'); wait('removed|Failed', 5)
                    continue
                tried[mac] = tried.get(mac, 0) + 1
                say(f'pair {mac}')
                got = wait(r'Pairing successful|Failed to pair[^\n]*|not available', 25)
                if 'successful' not in got:
                    continue
                say(f'trust {mac}'); wait('trust succeeded|Failed', 5)
                say(f'connect {mac}'); wait('Connection successful|Failed to connect', 15)
                time.sleep(1)
                return {'paired': bt_info(mac)}
        return {'paired': None}
    finally:
        try:
            say('scan off'); say('quit'); p.wait(5)
        except Exception:
            p.kill()


def bt_remove(a):
    if not MAC.match(a.get('mac', '')):
        raise Fail('Unknown controller.')
    run('bluetoothctl', 'remove', a['mac'], timeout=15)
    return {}


# ---------- Tailscale ----------

def ts_status(a):
    try:
        j = json.loads(run('tailscale', 'status', '--json', timeout=10))
    except ValueError:
        return {'state': 'off', 'url': '', 'address': '', 'peers': []}
    return {'state': j.get('BackendState', ''), 'url': j.get('AuthURL', ''),
            'address': ((j.get('Self') or {}).get('TailscaleIPs') or [''])[0],
            'peers': [p.get('HostName') for p in (j.get('Peer') or {}).values() if p.get('Online')]}


TS_UP = ['tailscale', 'up', '--hostname=steampie', '--accept-routes=false', '--accept-dns=false', '--timeout=20s']


def ts_on(a):
    p = subprocess.Popen(TS_UP, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(20):
        s = ts_status({})
        if s['state'] == 'Running' or s['url']:
            return s
        time.sleep(1)
    p.poll()
    raise Fail('Tailscale did not answer. Check the network first.')


def ts_off(a):
    run('tailscale', 'down', timeout=15, check=True)
    return {}


# ---------- remote access ----------

SSH_USER, SSH_MARK = 'steampie', '/var/lib/steampie-ssh-password-changed'


def ssh_info(a):
    return {'user': SSH_USER, 'on': run('systemctl', 'is-active', 'ssh.service', timeout=10).strip() == 'active',
            'addresses': re.findall(r'inet ([0-9.]+)/', run('ip', '-4', '-o', 'addr', 'show', 'scope', 'global', timeout=10)),
            'changed': os.path.exists(SSH_MARK)}


def ssh_password(a):
    pw = a.get('password', '')
    if not 8 <= len(pw) <= 128:
        raise Fail('Use 8 characters or more.')
    if not all(' ' <= c <= '~' for c in pw) or pw != pw.strip():
        raise Fail('Use only normal letters, numbers and symbols, with no space at the start or end.')
    p = subprocess.run(['chpasswd'], input=f'{SSH_USER}:{pw}\n', capture_output=True, text=True, timeout=20)
    if p.returncode:
        raise Fail('The password was not changed. Try again.')
    open(SSH_MARK, 'w').close()
    return {}


# ---------- time zone ----------

def tz_list():
    return run('timedatectl', 'list-timezones', timeout=10, check=True).split()


def tz_info(a):
    return {'zone': os.path.realpath('/etc/localtime').partition('/zoneinfo/')[2] or 'UTC', 'zones': tz_list()}


def tz_set(a):
    zone = a.get('zone')
    if zone not in tz_list():
        raise Fail('Unknown time zone.')
    run('timedatectl', 'set-timezone', zone, timeout=20, check=True)
    with open('/etc/timezone', 'w') as f:
        f.write(zone + '\n')
    os.sync()  # the plug may be pulled right after this
    if os.path.realpath('/etc/localtime') != os.path.realpath('/usr/share/zoneinfo/' + zone):
        raise Fail('The time zone was not changed. Try again.')
    return {}


# ---------- power ----------

def power(a):
    if a.get('what') not in ('reboot', 'poweroff'):
        raise Fail('Unknown action.')
    run('systemctl', '--no-wall', a['what'])  # no message over the picture
    return {}


ACTIONS = {f.__name__: f for f in (net_status, wifi_scan, saved, wifi_connect, net_up, net_forget, ip_set,
                                   bt_list, bt_pair, bt_remove, ts_status, ts_on, ts_off, ssh_info, ssh_password, tz_info, tz_set, power)}


def main():
    try:
        action = ACTIONS[sys.argv[1]]
        args = json.loads(sys.stdin.read() or '{}')
        out = {'ok': True, **action(args)}
    except Fail as e:
        out = {'ok': False, 'error': str(e)}
    except Exception as e:
        print(repr(e), file=sys.stderr)
        out = {'ok': False, 'error': 'Something went wrong. Try again.'}
    print(json.dumps(out))


if __name__ == '__main__':
    main()
