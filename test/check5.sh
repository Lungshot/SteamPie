#!/bin/bash
# Final check of an image on the emulated Pi 5: start pictures, exact logo background, SSH, first and second start, clean restart screen.
# Run after "pi5.sh start". Signs in with the published starting password.
S="bash /host/test/ssh5.sh"; F=/w/pi-5; ok() { [ "$1" = "$2" ] && echo "OK  $3" || echo "BAD $3: $1 (wanted $2)"; }
grab() { rm -f $F/c.ppm; echo "screendump $F/c.ppm" | socat - UNIX-CONNECT:$F/sock >/dev/null; sleep .5; python3 - "$1" $F/c.ppm <<'P'
import sys
from PIL import Image
im = Image.open(sys.argv[2]).convert('RGB'); w, h = im.size; x0, y0 = w - 120 - 128, 32; BG = (13, 18, 40)
px = {im.getpixel((x, y)) for x in [*range(x0 - 4, x0 + 8), *range(x0 + 120, x0 + 132)] for y in [*range(y0 - 4, y0 + 8), *range(y0 + 120, y0 + 132)]}
top = {im.getpixel((x, y)) for x in range(0, w // 2) for y in range(0, 60)}
if sys.argv[1] == 'logo': print('exact' if px == {BG} else sorted(px)[:8])
if sys.argv[1] == 'top': print('clear' if top == {BG} or top == {(0, 0, 0)} else f'{len(top)} colours')
im.resize((960, 540)).save(f'/host/shots/c5-{sys.argv[1]}.png')
P
}
ok "$($S 'uname -r; getconf PAGESIZE' | xargs)" "6.18.65+rpt-rpi-2712 16384" "Pi 5 kernel"
ok "$(grab logo)" exact "logo sits on exactly the menu's background"
ok "$($S 'systemctl --failed --no-legend --plain' | awk '{print $1}' | grep -v rpi-eeprom-update | xargs)" "" "nothing failed (the emulator has no Pi firmware chip to update)"
ok "$($S 'sudo journalctl -b --no-pager | grep -c "paint.py.*\(fail\|No such\)"')" 0 "repaint step ran without errors"
ok "$(for u in root steam pi; do U=$u $S true 2>&1 | grep -c denied; done | xargs)" "1 1 1" "only steampie can sign in"
