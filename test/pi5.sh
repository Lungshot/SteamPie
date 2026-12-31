#!/bin/bash
# Starts the finished image, unchanged, with the Raspberry Pi 5's own kernel, start-up file and settings on an emulated Cortex-A76.
# QEMU has no Raspberry Pi 5 board, so screen, network and storage are virtual ones. start [extra kernel settings] | stop
# SSH is at 127.0.0.1:2225 inside the container. Set N=1, N=2 ... to run several at once (SSH at 2226, 2227 ...).
W=/w/pi-5${N:+-$N}; mkdir -p $W; PORT=$((2225+${N:-0}))
case $1 in
start) kill $(cat $W/pid 2>/dev/null) 2>/dev/null; sleep 1; rm -f $W/sock $W/log
  [ -e $W/img ] && [ -n "$KEEP" ] || { cp --sparse=always ${IMG:-/w/pi.img} $W/img; truncate -s ${SIZE:-128177930240} $W/img; }
  B=$(losetup --show -rf -o $((16384*512)) --sizelimit $((1048576*512)) $W/img); mkdir -p $W/b; mount -o ro $B $W/b
  zcat $W/b/kernel_2712.img >$W/kernel; cp $W/b/initramfs_2712 $W/initrd; truncate -s %512 $W/initrd; 
  # A real Pi has a hardware random number source, which the first start needs to give the card a new ID. Use the kernel's instead.
  rm -rf $W/o; f=scripts/local-bottom/set_partuuid; mkdir -p $W/o/${f%/*}; (cd $W/o && unmkinitramfs $W/b/initramfs_2712 $W/o/x; sed 's#/dev/hwrng#/dev/urandom#' "$(find x -path "*/$f" | head -1)" >$f; chmod 755 $f; rm -rf x; find . | cpio -o -H newc --quiet >$W/o.cpio); truncate -s %512 $W/o.cpio
  cat /w/k5/test.cpio $W/o.cpio >>$W/initrd; A="$(tr -d '\n' <$W/b/cmdline.txt | sed 's/console=serial0,/console=ttyAMA0,/')"; umount $W/b; losetup -d $B
  Q="qemu-system-aarch64 -M virt,gic-version=2 -cpu cortex-a76 -smp 4 -accel tcg,thread=multi -m 4G"
  # the board calls itself a Raspberry Pi 5, so programs that check the model behave as they do on one
  command -v dtc >/dev/null || apt-get -qq install -y device-tree-compiler >/dev/null 2>&1
  $Q -machine dumpdtb=$W/dtb0 -display none 2>/dev/null; dtc -q -I dtb -O dts $W/dtb0 | sed '0,/compatible = "linux,dummy-virt";/s//compatible = "raspberrypi,5-model-b", "brcm,bcm2712", "linux,dummy-virt";/; 0,/model = "linux,dummy-virt";/s//model = "Raspberry Pi 5 Model B Rev 1.0";/' | dtc -q -I dts -O dtb -o $W/dtb
  $Q -kernel $W/kernel -initrd $W/initrd -dtb $W/dtb -append "$A $2" -drive file=$W/img,format=raw,if=none,id=d,cache=unsafe -device virtio-blk-device,drive=d \
   -device virtio-gpu-device,xres=1920,yres=1080 -netdev user,id=n,hostfwd=tcp:127.0.0.1:$PORT-:22 -device virtio-net-device,netdev=n,mac=52:54:00:12:34:55 \
   -global virtio-mmio.force-legacy=false -serial file:$W/log -monitor unix:$W/sock,server=on,wait=off -display none -pidfile $W/pid -daemonize && echo started;;
stop) kill $(cat $W/pid);;
esac
