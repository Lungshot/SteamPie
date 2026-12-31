#!/usr/bin/python3
"""Gets Valve's Steam Link app from Valve and checks Valve's signature. The SteamPie image does not contain the app."""
import os, pathlib, re, shutil, ssl, subprocess, sys, tarfile, time, urllib.error, urllib.request

BASE = os.environ.get('STEAMPIE_APP_URL', 'https://media.steampowered.com/steamlink/rpi/trixie/arm64/')
KEY = pathlib.Path(__file__).resolve().parent / 'valve-key.gpg'
SIGNER = 'BA23DAE64102FBE0BB140CE5387C648A24C0E740'
SHARE = pathlib.Path.home() / '.local/share'
APP, NEW, OLD = SHARE / 'SteamLink', SHARE / 'SteamLink.new', SHARE / 'SteamLink.old'
LIMIT = 300 * 1024 * 1024
WAIT = 60  # seconds to keep trying at the start: the clock and the network can need a moment after power on


class Fail(Exception):
    """A message for the screen."""


def installed():
    """True if the app is here. Also puts the old one back if the power went out in the middle of an update."""
    if not APP.exists() and OLD.exists(): OLD.rename(APP)
    return (APP / 'steamlink.sh').is_file()


def fetch(url, out=None, progress=None):
    with urllib.request.urlopen(url, timeout=20) as r:
        total, got, data = int(r.headers.get('Content-Length') or 0), 0, []
        while chunk := r.read(1 << 17):
            got += len(chunk)
            if got > LIMIT: raise Fail('The download is larger than expected.')
            out.write(chunk) if out else data.append(chunk)
            if progress and total: progress['percent'] = got * 100 // total
        if total and got != total: raise OSError('the download stopped early')
    return b''.join(data)


def newest():
    end = time.time() + WAIT
    while True:
        try:
            url = fetch(BASE + 'public_build.txt').decode().strip()
            break
        except (OSError, ValueError) as e:
            if time.time() > end:
                if isinstance(getattr(e, 'reason', None), ssl.SSLCertVerificationError):
                    raise Fail('The secure connection to Valve was refused. The clock may still be wrong, or this network changes secure connections.')
                raise
            time.sleep(3)
    if not re.fullmatch(re.escape(BASE) + r'steamlink-rpi-[a-z0-9.-]+\.tar\.gz', url): raise Fail('Valve moved the Steam Link app. SteamPie needs an update.')
    return url


def get(progress=None):
    """Install or update the app. Returns {'ok': True, 'new': bool} or {'ok': False, 'error': text}."""
    progress = {} if progress is None else progress
    try:
        have = installed()
        SHARE.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(NEW, ignore_errors=True)
        if have: shutil.rmtree(OLD, ignore_errors=True)
        url = newest()
        if have and (APP / '.version').is_file() and (APP / '.version').read_text().strip() == url: return {'ok': True, 'new': False}
        NEW.mkdir()
        pack, sig = NEW / 'app.tar.gz', NEW / 'app.sig'
        sig.write_bytes(fetch(url + '.sig'))
        with open(pack, 'wb') as f: fetch(url, f, progress)
        progress['percent'] = 100
        p = subprocess.run(['gpgv', '--status-fd', '1', '--keyring', str(KEY), str(sig), str(pack)], capture_output=True, text=True, timeout=120)
        if p.returncode or f'VALIDSIG {SIGNER}' not in p.stdout: raise Fail("The download does not have Valve's signature, so it was thrown away. Try again.")
        with tarfile.open(pack) as t: t.extractall(NEW, filter='data')
        app = NEW / 'steamlink'
        if not (app / 'steamlink.sh').is_file(): raise Fail('The download is not what SteamPie expected.')
        lines = (app / 'steamlinkdeps.txt').read_text().splitlines()
        need = {x.split()[0] for x in lines if x.strip() and not re.match(r'\s*(#|\w+\s*=)', x)}
        got = subprocess.run(['dpkg-query', '-W', '-f', '${Package}:${Architecture} ${db:Status-Status}\n'], capture_output=True, text=True, timeout=60).stdout
        have_pkgs = {x.split()[0] for x in got.splitlines() if x.endswith(' installed')}
        if lost := {n for n in need if n not in have_pkgs}:
            print('missing packages:', *sorted(lost), file=sys.stderr)
            raise Fail('This version of Steam Link needs parts that this SteamPie does not have. Get a newer SteamPie.')
        (app / '.version').write_text(url + '\n')
        os.sync()  # the plug may be pulled at any moment: everything is on the card before it is put in place
        if have: APP.rename(OLD)
        elif APP.exists(): shutil.rmtree(APP)
        app.rename(APP); os.sync()
        return {'ok': True, 'new': True}
    except Fail as e:
        return {'ok': False, 'error': str(e)}
    except Exception as e:
        print('getapp:', repr(e), file=sys.stderr)
        full = isinstance(e, OSError) and e.errno == 28
        return {'ok': False, 'error': 'The SD card is full.' if full else 'Steam Link could not be downloaded from Valve. Check the network and try again.'}
    finally:
        shutil.rmtree(NEW, ignore_errors=True)
        if (APP / 'steamlink.sh').is_file(): shutil.rmtree(OLD, ignore_errors=True)


if __name__ == '__main__':
    print(get())
