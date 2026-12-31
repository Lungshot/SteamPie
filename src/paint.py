#!/usr/bin/python3
"""Keeps the boot picture on the screen: the kernel drops it when the Pi 5's graphics driver takes over, so this puts it back.

Started by a udev rule each time a screen appears, and by session.sh when Steam Link closes. "paint.py make" prepares the 1080p pictures
once, while the image is built."""
import fcntl, os, pathlib, sys
HERE = pathlib.Path('/opt/steampie')
MASKS = {16: (0xF800, 0x07E0, 0x001F, 0), 32: (0xFF0000, 0xFF00, 0xFF, 0)}


def picture(w, h, bits, stride):
    os.environ.update(SDL_VIDEODRIVER='dummy', PYGAME_HIDE_SUPPORT_PROMPT='1')
    import pygame
    p = pygame.image.load(str(HERE / 'splash.png'))
    back, side = p.get_at((0, 0)), min(w, h)
    if p.get_height() != side:
        full = pygame.Surface(p.get_size(), 0, 32); full.blit(p, (0, 0))
        p = pygame.transform.smoothscale(full, (round(p.get_width() * side / p.get_height()), side))
        pygame.transform.threshold(p, p.copy(), back, (4, 4, 4), back, 1, None, True)  # resizing shifts the background by a step or two
    s = pygame.Surface((w, h), 0, bits, MASKS[bits])
    s.fill(back); s.blit(p, ((w - p.get_width()) // 2, (h - side) // 2))
    raw, pitch, row = s.get_buffer().raw, s.get_pitch(), w * bits // 8
    return b''.join(raw[y * pitch:y * pitch + row].ljust(stride, b'\0') for y in range(h))


if sys.argv[1:] == ['make']:
    for bits in MASKS:
        (HERE / f'boot-{bits}.raw').write_bytes(picture(1920, 1080, bits, 1920 * bits // 8))
else:
    if os.isatty(0):  # Steam Link can leave the console in picture mode, which would hide any text shown later
        fcntl.ioctl(0, 0x4B3A, 0)  # KDSETMODE, KD_TEXT
    fb = pathlib.Path('/sys/class/graphics/fb0')
    get = lambda name: (fb / name).read_text().strip()
    w, h = map(int, get('virtual_size').split(','))
    bits, stride = int(get('bits_per_pixel')), int(get('stride'))
    ready = HERE / f'boot-{bits}.raw'
    data = ready.read_bytes() if (w, h, stride) == (1920, 1080, 1920 * bits // 8) and ready.exists() else picture(w, h, bits, stride)
    with open('/dev/fb0', 'wb', buffering=0) as f:
        f.write(data)
