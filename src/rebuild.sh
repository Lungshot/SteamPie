#!/bin/bash
# Applies build.sh to the working image, seals it, and (unless called with "image") makes a fresh emulator copy.
set -e; exec >/w/rebuild.log 2>&1; trap 'echo "done $?"' EXIT
kill $(pidof qemu-system-aarch64) 2>/dev/null || true
mountpoint -q /mnt/pi && bash /host/src/mnt.sh umount; bash /host/src/mnt.sh mount; M=/mnt/pi; rm -rf $M/tmp/src; mkdir -p $M/tmp/src; cp /host/src/*.{py,sh,png,tga} $M/tmp/src/; mkdir -p $M/tmp/src/dl; cp /host/download/steamlink-rpi-* $M/tmp/src/dl/
chroot $M bash /tmp/src/build.sh; cat $M/etc/systemd/system-preset/00-steampie.preset | wc -l; cat $M/var/lib/NetworkManager/NetworkManager.state
bash /host/src/seal.sh; [ "$1" = image ] && exit 0; bash /host/test/mktest.sh; bash /host/test/addtest.sh
