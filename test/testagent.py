"""Test copy only: a virtual Xbox pad and a command channel for the emulator harness."""
import subprocess, sys, time, evdev
from evdev import UInput, AbsInfo, ecodes as c
B = dict(ok=c.BTN_SOUTH, back=c.BTN_EAST, x=c.BTN_NORTH, y=c.BTN_WEST, lb=c.BTN_TL, rb=c.BTN_TR, select=c.BTN_SELECT, start=c.BTN_START)
ax = AbsInfo(0, -32768, 32767, 16, 128, 0); tr = AbsInfo(0, 0, 255, 0, 0, 0); hat = AbsInfo(0, -1, 1, 0, 0, 0)
ui = UInput({c.EV_KEY: list(B.values()) + [c.BTN_MODE, c.BTN_THUMBL, c.BTN_THUMBR],
             c.EV_ABS: [(c.ABS_X, ax), (c.ABS_Y, ax), (c.ABS_Z, tr), (c.ABS_RX, ax), (c.ABS_RY, ax), (c.ABS_RZ, tr), (c.ABS_HAT0X, hat), (c.ABS_HAT0Y, hat)]},
            name='Microsoft X-Box 360 pad', vendor=0x45e, product=0x28e, version=0x110, bustype=3)
D = dict(up=(c.ABS_HAT0Y, -1), down=(c.ABS_HAT0Y, 1), left=(c.ABS_HAT0X, -1), right=(c.ABS_HAT0X, 1))
def press(k, t=.12):
    for n in k.split('+'): ui.write(*((c.EV_KEY, B[n], 1) if n in B else (c.EV_ABS, *D[n])))
    ui.syn(); time.sleep(t)
    for n in k.split('+'): ui.write(*((c.EV_KEY, B[n], 0) if n in B else (c.EV_ABS, D[n][0], 0)))
    ui.syn(); time.sleep(.3)
P = open(sys.argv[1] if len(sys.argv) > 1 else '/dev/virtio-ports/test', 'r+b', buffering=0)  # a pipe (no replies) or the emulator's channel
buf = b''
while True:
    d = P.read(4096)
    if not d: time.sleep(.2); continue
    buf += d
    while b'\n' in buf:
        l, buf = buf.split(b'\n', 1); l = l.decode()
        try:
            if l.startswith('sh '): r = subprocess.run(l[3:], shell=True, capture_output=True, text=True, timeout=50); out = r.stdout + r.stderr
            elif l.startswith('hold '): _, k, t = l.split(); press(k, float(t)); out = 'held'
            else:
                for k in l.split(): press(k)
                out = 'pressed'
        except Exception as e: out = repr(e)
        if len(sys.argv) < 2: P.write(out.encode() + b'\n<END>\n')
