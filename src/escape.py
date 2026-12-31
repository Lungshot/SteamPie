#!/usr/bin/python3
"""While Steam Link runs: holding Start and Select (+ and -) for 5 seconds closes it and opens the menu."""
import os, pathlib, select, subprocess, time
import evdev
from evdev import ecodes as c
UID = str(os.getuid())
devs, down, since, scan = {}, {}, None, 0
while True:
    if time.time() - scan > 3:
        scan = time.time()
        for p in evdev.list_devices():
            if p not in devs:
                try:
                    d = evdev.InputDevice(p)
                    if {c.BTN_START, c.BTN_SELECT} <= set(d.capabilities().get(c.EV_KEY, [])): devs[p] = d
                    else: d.close()
                except OSError: pass
    ready = select.select(list(devs.values()), [], [], .5)[0]
    for d in ready:
        try:
            for e in d.read():
                if e.type == c.EV_KEY and e.code in (c.BTN_START, c.BTN_SELECT):
                    (down.setdefault(d.path, set()).add if e.value else down.setdefault(d.path, set()).discard)(e.code)
        except OSError:
            devs.pop(d.path, None); down.pop(d.path, None)
    if any(len(s) == 2 for s in down.values()):
        since = since or time.time()
        if time.time() - since >= 5:
            (pathlib.Path.home() / '.escaped').touch()
            subprocess.run(['pkill', '-TERM', '-u', UID, '-f', 'SteamLink|^shell'])
            time.sleep(2)
            subprocess.run(['pkill', '-KILL', '-u', UID, '-x', 'shell|streaming_clien'])
            break
    else: since = None
