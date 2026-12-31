#!/bin/bash
# Clean the working image, unmount it and check its filesystems.
set -e; M=/mnt/pi
for f in helper.py menu.py getapp.py escape.py paint.py session.sh; do cmp /host/src/$f $M/opt/steampie/$f; done
grep -l $'\r' $M/opt/steampie/*.py $M/opt/steampie/*.sh && { echo 'CR line endings found'; exit 1; } || true
rm -rf $M/tmp/* $M/var/tmp/* $M/var/lib/apt/lists/* $M/usr/sbin/policy-rc.d $M/root/.bash_history $M/root/.cache $M/home/steam/steampie.log*
rm -f $M/etc/resolv.conf; install -m644 /w/resolv.orig $M/etc/resolv.conf
chroot $M dpkg-query -W -f '${Package} ${Version} ${Architecture}\n' >/w/packages.txt
find $M/var/log -type f -exec truncate -s0 {} +
echo "machine-id: $(cat $M/etc/machine-id) | dbus id: $(ls -la $M/var/lib/dbus/machine-id 2>&1 | tail -c 60)"
echo "ssh host keys: $(ls $M/etc/ssh/ssh_host_* 2>/dev/null | wc -l) | saved wifi: $(ls $M/etc/NetworkManager/system-connections | wc -l) | tailscale state: $(ls -A $M/var/lib/tailscale 2>/dev/null | wc -l)"
ls -la $M/etc/resolv.conf; df -h $M | tail -1
B=$(cat /w/.boot); R=$(cat /w/.root); bash /host/src/mnt.sh umount
R=$(losetup --show -f -o $((1064960*512)) /w/pi.img); zerofree $R; losetup -d $R  # blank the unused space, so the image compresses well
B=$(losetup --show -f -o $((16384*512)) --sizelimit $((1048576*512)) /w/pi.img); R=$(losetup --show -f -o $((1064960*512)) /w/pi.img)
fsck.fat -n $B | tail -2; e2fsck -fn $R | tail -2; losetup -d $B $R
