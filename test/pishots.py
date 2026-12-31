"""Take many quick screenshots of the emulated Pi and report each different one."""
import socket, time, sys, os, hashlib
from PIL import Image
s = socket.socket(socket.AF_UNIX); A = sys.argv[2] if len(sys.argv) > 2 else 'a'; W = '/w' if A == 'vm' else '/w/pi-' + A; s.connect(W + ('/m.sock' if A == 'vm' else '/sock')); s.settimeout(5); s.recv(4096); last = None; n = 0; t0 = time.time()
while time.time() - t0 < float(sys.argv[1]):
    if os.path.exists(W + '/q.ppm'): os.remove(W + '/q.ppm')
    s.sendall(f'screendump {W}/q.ppm\n'.encode()); b = b''
    while b.count(b'(qemu)') < 1: b += s.recv(4096)
    time.sleep(.15)
    try: im = Image.open(W + '/q.ppm'); im.load()
    except Exception: continue
    h = hashlib.md5(im.tobytes()).hexdigest()
    if h != last:
        last = h; n += 1; im.resize((960, 540)).save(f'/host/shots/pis-{A}-{n:02d}.png'); print(f'{time.time() - t0:5.1f}s', n, im.size, im.getpixel((2, 2)), im.getpixel((im.width // 2, im.height // 2)), flush=True)
        if n > 40: break
    time.sleep(.2)
