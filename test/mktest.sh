#!/bin/bash
# Make a bootable copy for the emulator: same system, plus a generic kernel. Never written to the card.
set -e; I=/w/test.img; T=/mnt/t; mkdir -p $T; cp --sparse=always /w/pi.img $I
R=$(losetup --show -f -o $((1064960*512)) $I); mount $R $T
for d in dev proc sys; do mount --bind /$d $T/$d; done
cat /etc/resolv.conf >$T/etc/resolv.conf
U=http://deb.debian.org/debian
cd /w; [ -d kern ] || { mkdir kern; cd kern; dpkg --add-architecture arm64; apt-get -qq update; apt-get -qq download $(apt-cache depends linux-image-arm64:arm64 | awk '/Depends: linux-image/{print $2}' | head -1); }
cd /w/kern; ls; cp *.deb $T/root/
chroot $T sh -c 'dpkg-deb -x /root/*.deb / ; ls /usr/lib/modules /lib/modules'
V=$(ls $T/usr/lib/modules | grep -v rpi | head -1); chroot $T depmod $V
cp $T/boot/vmlinuz-$V /w/vmlinuz; echo $V >/w/kver
printf 'virtio_gpu\nvirtio_input\nvirtio_net\nuinput\n' >>$T/etc/modules-load.d/steamlink.conf
printf 'virtio_blk\nvirtio_pci\next4\nvfat\n' >>$T/etc/initramfs-tools/modules
chroot $T sh -c "MODULES=most mkinitramfs -o /tmp/initrd $V" 2>&1 | tail -3; mv $T/tmp/initrd /w/initrd
rm -f $T/root/*.deb; install -m644 /w/resolv.orig $T/etc/resolv.conf
umount $T/dev $T/proc $T/sys $T; losetup -d $R; ls -la /w/vmlinuz /w/initrd
