"""In the emulator, as root: a Switch and an Xbox controller at once. Checks what each button does in the menu with the swaps off and on."""
import os, sys, tempfile, time
os.environ.update(SDL_VIDEODRIVER='dummy', STEAMPIE_SIZE='320x180', SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS='1', STEAMPIE_CONF=tempfile.mktemp())
sys.dont_write_bytecode = True; sys.path[:0] = [os.environ.get('MENU', '/opt/steampie')]
import menu
from evdev import UInput, AbsInfo, ecodes as c
stick, trig, hat = AbsInfo(0, -32767, 32767, 250, 500, 0), AbsInfo(0, 0, 255, 0, 0, 0), AbsInfo(0, -1, 1, 0, 0, 0)
sticks = [(a, stick) for a in (c.ABS_X, c.ABS_Y, c.ABS_RX, c.ABS_RY)] + [(c.ABS_HAT0X, hat), (c.ABS_HAT0Y, hat)]
face = [c.BTN_SOUTH, c.BTN_EAST, c.BTN_NORTH, c.BTN_WEST]
rest = [c.BTN_TL, c.BTN_TR, c.BTN_SELECT, c.BTN_START, c.BTN_MODE, c.BTN_THUMBL, c.BTN_THUMBR]
switch = UInput({c.EV_KEY: face + [c.BTN_Z, c.BTN_TL2, c.BTN_TR2] + rest, c.EV_ABS: sticks}, name='Pro Controller', vendor=0x57e, product=0x2009, version=0x8001, bustype=5)
xbox = UInput({c.EV_KEY: face + rest, c.EV_ABS: sticks + [(c.ABS_Z, trig), (c.ABS_RZ, trig)]}, name='Microsoft X-Box 360 pad', vendor=0x45e, product=0x28e, version=0x110, bustype=3)
# printed letter -> button code. The Switch has B at the bottom and X on top.
pads = {'switch': (switch, dict(A=c.BTN_EAST, B=c.BTN_SOUTH, X=c.BTN_NORTH, Y=c.BTN_WEST)), 'xbox': (xbox, dict(A=c.BTN_SOUTH, B=c.BTN_EAST, X=c.BTN_NORTH, Y=c.BTN_WEST))}
time.sleep(2); ui = menu.UI(); list(ui.events())
def press(dev, code):
    for v in (1, 0): dev.write(c.EV_KEY, code, v); dev.syn(); time.sleep(.05)
    return list(ui.events())
plain = dict(A='ok', B='back', X='del', Y='space')
for ab, xy in ((0, 0), (1, 0), (0, 1), (1, 1)):
    menu.store(flip_ab=bool(ab), flip_xy=bool(xy)); ui.conf = menu.load()
    for name, (dev, codes) in pads.items():
        want = dict(plain)
        if name == 'switch' and ab: want.update(A='back', B='ok')
        if name == 'switch' and xy: want.update(X='space', Y='del')
        got = {k: press(dev, code) for k, code in codes.items()}
        hint = dict(zip('ABXY', ui.letters('{A}{B}{X}{Y}')))  # the hint must name the button that does the job
        good = got == {k: [v] for k, v in want.items()} and all(want[hint[k]] == plain[k] for k in 'ABXY') and press(dev, c.BTN_START) == ['done']
        print('OK ' if good else 'BAD', f'{name}: swap A/B {"on" if ab else "off"}, swap X/Y {"on" if xy else "off"}', got if not good else '', ''.join(hint.values()), flush=True)
