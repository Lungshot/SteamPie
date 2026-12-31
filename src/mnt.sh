#!/bin/bash
# mount|umount the working image at /mnt/pi
set -e; I=/w/pi.img; M=/mnt/pi
if [ "$1" = mount ]; then
  mkdir -p $M
  if [ ! -e /w/.grown ]; then echo ', +' | sfdisk -q -N 2 $I; fi
  L=$(losetup --show -f -o $((1064960*512)) $I); echo $L >/w/.root
  if [ ! -e /w/.grown ]; then e2fsck -fy $L >/dev/null || true; resize2fs $L >/dev/null 2>&1; touch /w/.grown; fi
  B=$(losetup --show -f -o $((16384*512)) --sizelimit $((1048576*512)) $I); echo $B >/w/.boot
  mount $L $M; mount $B $M/boot/firmware
  for d in dev dev/pts proc sys; do mount --bind /$d $M/$d; done
  mount -t tmpfs tmpfs $M/run
else
  umount $M/run $M/sys $M/proc $M/dev/pts $M/dev $M/boot/firmware $M; losetup -d $(cat /w/.boot) $(cat /w/.root); sync
fi
