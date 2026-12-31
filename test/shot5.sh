#!/bin/bash
# shot5.sh <name>: picture of the emulated Pi 5's screen, half size, in shots/
echo "screendump /w/pi-5/s.ppm" | socat - UNIX-CONNECT:/w/pi-5/sock >/dev/null; sleep .4; python3 -c "from PIL import Image; Image.open('/w/pi-5/s.ppm').resize((960,540)).save('/host/shots/p5-$1.png')"
