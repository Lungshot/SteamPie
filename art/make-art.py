#!/usr/bin/python3
"""Makes the boot picture and menu logo from logo-original.jpg. Needs python3-pil and python3-numpy."""
import pathlib, numpy as np
from PIL import Image, ImageDraw
here = pathlib.Path(__file__).resolve().parent; to = here.parent / 'src'; BG = (13, 18, 40)
im = Image.open(here / 'logo-original.jpg').convert('RGB'); n = im.width
# The background has slight noise: find everything connected to the edges and make it one exact colour.
m = (np.abs(np.asarray(im).astype(int) - BG).max(axis=2) < 16).astype('uint8') * 255
m = Image.fromarray(m, 'L').copy()
for p in ((0, 0), (n - 1, 0), (0, n - 1), (n - 1, n - 1)):
    if m.getpixel(p) == 255: ImageDraw.floodfill(m, p, 128)
fg = np.asarray(m) != 128
# Drop specks and edge lines: keep large separate shapes that do not touch the picture's edge (the pie and the letters).
small = Image.fromarray((fg.reshape(n // 4, 4, n // 4, 4).any(axis=(1, 3)) * 255).astype('uint8'), 'L').copy(); keep = np.zeros((n // 4, n // 4), bool)
while True:
    ys, xs = np.where(np.asarray(small) == 255)
    if not len(ys): break
    ImageDraw.floodfill(small, (int(xs[0]), int(ys[0])), 100); part = np.asarray(small) == 100; ys, xs = np.where(part)
    if len(ys) > 60 and min(ys.min(), xs.min()) > 1 and max(ys.max(), xs.max()) < n // 4 - 2: keep |= part; print('shape', len(ys), 'x', xs.min() * 4, xs.max() * 4, 'y', ys.min() * 4, ys.max() * 4)
    small.paste(0, mask=Image.fromarray((part * 255).astype('uint8')))
back = ~(fg & keep.repeat(4, 0).repeat(4, 1))
a = np.asarray(im).copy(); a[back] = BG; clean = Image.fromarray(a)
ys, xs = np.where(~back); print('artwork spans x', xs.min(), xs.max(), 'y', ys.min(), ys.max(), 'of', n)
# Boot picture: full height, centred, background carried out to 1920x1080, at most 224 colours.
full = Image.new('RGB', (1920, 1080), BG); full.paste(clean.resize((1080, 1080), Image.LANCZOS), (420, 0))
f = np.asarray(full); near = np.abs(f.astype(int) - BG).max(axis=2) < 3
q = np.asarray(full.quantize(200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB')).copy(); q[near] = BG
out = Image.fromarray(q); colours = len(np.unique(q.reshape(-1, 3), axis=0)); print('boot picture colours', colours); assert colours < 224
out.save(to / 'boot.tga', compression=None); full.save(to / 'splash.png', optimize=True)
# Menu logo: the pie without the word, which is unreadable at that size.
row = (~back).any(axis=1); gap = next(y for y in range(n * 7 // 10, n) if not row[y]); print('gap under pie at', gap)
pie = ~back[:gap]; ys, xs = np.where(pie); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); s = max(x1 - x0, y1 - y0) + 24
cx, cy = (x0 + x1) // 2, (y0 + y1) // 2; box = (cx - s // 2, cy - s // 2, cx - s // 2 + s, cy - s // 2 + s)
b = a.copy(); b[gap:] = BG; Image.fromarray(b).crop(box).resize((256, 256), Image.LANCZOS).save(to / 'menu-logo.png', optimize=True)
