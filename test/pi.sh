#!/bin/bash
# The Pi's own 64-bit kernel and start-up file in an emulated Raspberry Pi 4 or 3. QEMU has no Raspberry Pi 5, so this checks the boot picture, not the Pi 5's hardware.
# Several can run at once: N=<name>. Other start files or image: D=<folder> IMG=<image>.
N=${N:-a}; W=/w/pi-$N; D=${D:-/w/irnew}; IMG=${IMG:-/w/pi.img}; M=${2:-raspi4b}; mkdir -p $W
[ $M = raspi4b ] && T=bcm2711-rpi-4-b.dtb || T=bcm2710-rpi-3-b-plus.dtb
case $1 in
start) kill $(cat $W/pid 2>/dev/null) 2>/dev/null; sleep 1; rm -f $W/sock $W/log; cp --sparse=always $IMG $W/img; truncate -s 8G $W/img
  zcat $D/kernel8.img >$W/k8 2>/dev/null || cp $D/kernel8.img $W/k8
  qemu-system-aarch64 -M $M -kernel $W/k8 -dtb $D/$T -initrd $D/initramfs8 -drive file=$W/img,format=raw,if=sd,cache=unsafe $Q \
   -append "$(tr -d '\n' <$D/cmdline.txt) bcm2708_fb.fbwidth=1920 bcm2708_fb.fbheight=1080 bcm2708_fb.fbdepth=32 $3" -serial file:$W/log -monitor unix:$W/sock,server=on,wait=off -display none -pidfile $W/pid -daemonize && echo started $N $M;;
stop) kill $(cat $W/pid) && rm -rf $W;;
esac
