"""In the emulator: same keyboard code and controller path as on screen, with cheap drawing. Prints what was typed and the frame rate."""
import os, sys, time, threading, subprocess
os.environ.update(SDL_VIDEODRIVER='dummy', STEAMPIE_SIZE='320x180', SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS='1')
sys.dont_write_bytecode = True; sys.path[:0] = ['/opt/steampie']
import evdev, menu
from evdev import UInput, AbsInfo, ecodes as c
B = dict(ok=c.BTN_SOUTH, back=c.BTN_EAST, x=c.BTN_NORTH, y=c.BTN_WEST, lb=c.BTN_TL, rb=c.BTN_TR, select=c.BTN_SELECT, start=c.BTN_START)
D = dict(up=(c.ABS_HAT0Y, -1), down=(c.ABS_HAT0Y, 1), left=(c.ABS_HAT0X, -1), right=(c.ABS_HAT0X, 1))
ax = AbsInfo(0, -32768, 32767, 16, 128, 0); tr = AbsInfo(0, 0, 255, 0, 0, 0); hat = AbsInfo(0, -1, 1, 0, 0, 0)
pad = UInput({c.EV_KEY: list(B.values()) + [c.BTN_MODE, c.BTN_THUMBL, c.BTN_THUMBR],
              c.EV_ABS: [(c.ABS_X, ax), (c.ABS_Y, ax), (c.ABS_Z, tr), (c.ABS_RX, ax), (c.ABS_RY, ax), (c.ABS_RZ, tr), (c.ABS_HAT0X, hat), (c.ABS_HAT0Y, hat)]},
             name='Microsoft X-Box 360 pad', vendor=0x45e, product=0x28e, version=0x110, bustype=3)
time.sleep(2); ui = menu.UI(); frames = [0]; show = ui.show
def counted(): frames[0] += 1; show()
ui.show = counted
def presses(keys, down, gap):
    time.sleep(1)
    for k in keys + ['start']:
        pad.write(*((c.EV_KEY, B[k], 1) if k in B else (c.EV_ABS, *D[k]))); pad.syn(); time.sleep(down)
        pad.write(*((c.EV_KEY, B[k], 0) if k in B else (c.EV_ABS, D[k][0], 0))); pad.syn(); time.sleep(gap)
want, keys = sys.argv[1], sys.argv[2].split()
for down, gap in ((.1, .1), (.04, .04), (.015, .02)):
    frames[0], t = 0, time.time(); threading.Thread(target=presses, args=(keys, down, gap), daemon=True).start()
    got = ui.keyboard('test'); s = time.time() - t
    print('OK ' if got == want else 'BAD', f'press {down * 1000:.0f} ms, gap {gap * 1000:.0f} ms:', repr(got), f'{frames[0] / s:.0f} frames/s', flush=True)
