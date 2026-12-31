#!/bin/bash
# A complete first start on the emulated Pi 5 (N=1): plug in a virtual controller and touch nothing else. SteamPie must download Steam Link from Valve and start it.
# Then: a power cut and a second start, which must start Steam Link without downloading. With NONET=1 Valve cannot be reached: it must say so and stay in the menu.
D=$(dirname $0); export PORT=$((2225+${N:-1})); W=/w/pi-5-${N:-1}; S() { timeout 60 bash $D/ssh5.sh "$@" 2>/dev/null; }
wait_ssh() { for i in $(seq 200); do S true && return; sleep 1; done; echo 'BAD no SSH'; exit 1; }
pic() { rm -f $W/s.ppm; echo "screendump $W/s.ppm" | socat - UNIX-CONNECT:$W/sock >/dev/null; sleep .7; python3 -c "from PIL import Image; Image.open('$W/s.ppm').resize((960,540)).save('/host/shots/first-$1.png')"; }
pad() { S 'cat >/tmp/pad.py; sudo systemd-run -q --unit pad python3 /tmp/pad.py' <<'P'
import time
from evdev import UInput, AbsInfo, ecodes as c
s, h = AbsInfo(0, -32768, 32767, 16, 128, 0), AbsInfo(0, -1, 1, 0, 0, 0)
u = UInput({c.EV_KEY: [c.BTN_SOUTH, c.BTN_EAST, c.BTN_NORTH, c.BTN_WEST, c.BTN_TL, c.BTN_TR, c.BTN_SELECT, c.BTN_START, c.BTN_MODE, c.BTN_THUMBL, c.BTN_THUMBR],
            c.EV_ABS: [(a, s) for a in (c.ABS_X, c.ABS_Y, c.ABS_RX, c.ABS_RY)] + [(c.ABS_HAT0X, h), (c.ABS_HAT0Y, h)]}, name='Microsoft X-Box 360 pad', vendor=0x45e, product=0x28e, version=0x110, bustype=3)
time.sleep(3600)
P
}
state() { S 'A=/home/steam/.local/share; sudo cat $A/SteamLink/.version 2>/dev/null | sed "s#.*/##"; sudo ls -A $A | xargs; pgrep -u steam -a shell | head -1; sudo cat /home/steam/steampie.log | grep -vE "^pygame|^Hello" | tail -6'; }
one() { N=${N:-1} bash $D/pi5.sh start >/dev/null 2>&1; wait_ssh; [ -n "$NONET" ] && S 'echo 127.0.0.1 media.steampowered.com | sudo tee -a /etc/hosts >/dev/null'
  echo "before: $(S 'sudo ls -A /home/steam/.local/share 2>/dev/null | xargs; ls /usr/bin/steamlink 2>&1 | tail -c 26')"; pad; s=$SECONDS; }
one
if [ -n "$NONET" ]; then sleep 85; pic nonet; state; exit; fi
for i in $(seq 100); do S 'pgrep -u steam -x shell >/dev/null' && break; [ $i = 6 ] && pic download; sleep 1.5; done
echo "Steam Link running after $((SECONDS-s)) s"; sleep 12; pic app; state
sleep 1; KEEP=1 N=${N:-1} bash $D/pi5.sh start >/dev/null 2>&1; wait_ssh; pad; s=$SECONDS
for i in $(seq 60); do S 'pgrep -u steam -x shell >/dev/null' && break; sleep 1.5; done
echo "after a power cut: running after $((SECONDS-s)) s"; state
