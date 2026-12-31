"""The boot picture at different screen sizes and colour depths: right length, background and position."""
import os, pathlib, sys
src = os.environ.get('SRC', '/host/src'); g = {}
exec(open(src + '/paint.py').read().split('if sys.argv[1:]')[0], g); g['HERE'] = pathlib.Path(src)


def rgb(raw, bits, stride, x, y):
    o = y * stride + x * bits // 8; v = int.from_bytes(raw[o:o + bits // 8], 'little')
    return ((v >> 16) & 255, (v >> 8) & 255, v & 255) if bits == 32 else ((v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3)


bad = 0
for w, h in ((1920, 1080), (1280, 720), (2560, 1440), (3840, 2160), (1024, 600), (1366, 768), (1024, 768), (640, 480), (1080, 1920)):
    for bits in (16, 32):
        stride = (w * bits // 8 + 63) // 64 * 64; raw = g['picture'](w, h, bits, stride)
        around = {rgb(raw, bits, stride, x, y) for y in (0, h // 50, h - 1) for x in range(0, w, 7)} | {rgb(raw, bits, stride, x, y) for x in (0, w - 1) for y in range(0, h, 7)}
        mid = rgb(raw, bits, stride, w // 2, h // 2)
        good = len(raw) == stride * h and around == {(13, 18, 40) if bits == 32 else (8, 16, 40)} and mid[0] > 200 and 130 < mid[1] < 200 and mid[2] < 110
        bad += not good; print('OK ' if good else 'BAD', f'{w}x{h} {bits}-bit', around, mid)
# the menu's small logo and its start picture must sit on exactly the menu's background, at any size
sys.dont_write_bytecode = True; sys.path.insert(0, src); os.environ['SDL_VIDEODRIVER'] = 'dummy'
import menu
for size in ('1920x1080', '1280x720', '2560x1440', '3840x2160', '1024x600', '1366x768', '1024x768', '640x480', '1080x1920'):
    os.environ['STEAMPIE_SIZE'] = size; ui = menu.UI(); seen = []
    for p in (ui.logo, ui.cover):  # the artwork reaches the middle of the edges, so look at the corners
        w, h = p.get_size(); k = w // 12; px = lambda x, y: tuple(p.get_at((x, y)))[:3]
        seen.append({px(x, y) for x in [*range(k), *range(w - k, w)] for y in [*range(k), *range(h - k, h)]})
    good = seen == [{menu.BG}] * 2; bad += not good; print('OK ' if good else 'BAD', 'menu', size, ui.logo.get_size(), seen if not good else '')
sys.exit(bool(bad))
