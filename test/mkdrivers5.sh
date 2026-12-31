#!/bin/bash
# The Raspberry Pi 5's stock kernel has no drivers for an emulator's virtual hardware. This builds only those drivers, from Raspberry Pi's
# source for exactly that kernel, and adds them to a copy of the Pi 5's start-up file. The kernel itself and the image stay untouched.
set -eo pipefail; K=/w/k5; R=http://archive.raspberrypi.com/debian; V=6.18.65+rpt-rpi-2712; cd $K
if [ ! -d src ]; then
  echo 'deb-src [signed-by=/w/k5/raspberrypi-archive-keyring.pgp] '$R' trixie main
deb [arch=arm64 signed-by=/w/k5/raspberrypi-archive-keyring.pgp] '$R' trixie main' >/etc/apt/sources.list.d/raspi.list
  printf 'Package: *\nPin: origin archive.raspberrypi.com\nPin-Priority: 100\n' >/etc/apt/preferences.d/raspi  # compilers and headers come from Debian
  dpkg --add-architecture arm64; apt-get -qq update
  apt-get -qq install -y dpkg-dev gcc-aarch64-linux-gnu gcc make bc bison flex libssl-dev libelf-dev cpio kmod xz-utils zstd python3 >/dev/null 2>&1
  (apt-get -qq download linux-headers-$V:arm64 && dpkg-deb -x linux-headers-*2712*.deb hdr) & apt-get -qq source --download-only linux=1:6.18.65-1+rpt1; wait
  dpkg-source --no-check -x linux_*.dsc src >/dev/null; fi
cd src; cp ../config .config
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
for o in VIRTIO VIRTIO_MMIO VIRTIO_BLK VIRTIO_NET VIRTIO_INPUT DRM_VIRTIO_GPU; do scripts/config -m $o; done; scripts/config -e DRM_VIRTIO_GPU_KMS -d LOCALVERSION_AUTO --set-str LOCALVERSION "+rpt-rpi-2712"
make -s olddefconfig; make -s -j20 modules_prepare; echo "#define UTS_RELEASE \"$V\"" >include/generated/utsrelease.h; echo $V >include/config/kernel.release
cp $(find ../hdr -name Module.symvers | head -1) Module.symvers; diff <(sort ../config) <(sort .config) | grep '^[<>]' || true
# the Pi's screen accepts pictures with transparency; let the emulated screen accept them too
sed -i '/^static const uint32_t virtio_gpu_formats/,/^};/s/^\tDRM_FORMAT_HOST_XRGB8888,$/\tDRM_FORMAT_HOST_XRGB8888, DRM_FORMAT_HOST_ARGB8888,/' drivers/gpu/drm/virtio/virtgpu_plane.c
X=/w/k5/ext; rm -rf $X ../ko; mkdir -p $X ../ko; cp -r drivers/virtio $X/; cp -r drivers/gpu/drm/virtio $X/gpu
cp drivers/block/virtio_blk.c drivers/net/virtio_net.c drivers/net/net_failover.c net/core/failover.c $X/
echo 'obj-m += virtio/ gpu/ virtio_blk.o virtio_net.o net_failover.o failover.o' >$X/Kbuild
sed -i 's/^obj-.*virtio_anchor.o/obj-m += virtio_anchor.o/' $X/virtio/Makefile; printf '#include <linux/module.h>\nMODULE_LICENSE("GPL");\n' >>$X/virtio/virtio_anchor.c
make -s -j20 M=$X modules 2>&1 | head -30; find $X -name '*.ko' -exec cp {} ../ko/ \;
modinfo -F vermagic ../ko/virtio.ko; for m in ../ko/*.ko; do echo "$(basename $m): $(modinfo -F depends $m)"; done
# add them to a copy of the Pi 5's start-up file (a later archive is laid over the earlier one)
I=$(mktemp -d); mkdir -p $I/test $I/conf/conf.d; cp ../ko/*.ko $I/test/
printf 'for m in virtio_anchor virtio_ring virtio virtio_dma_buf virtio_mmio virtio_blk failover net_failover virtio_net virtio_input; do insmod /test/$m.ko || echo "test driver $m failed"; done\n' >$I/conf/conf.d/zz-test
# the screen driver is loaded when the real Pi 5's is: after the system has started from the card. Only temporary files (/run) are used.
cat >$I/conf/param.conf <<'H'
if grep -q ' /run ' /proc/mounts && [ ! -e /run/test ]; then
  mkdir -p /run/test /run/systemd/system/sysinit.target.wants; cp /test/virtio-gpu.ko /run/test/
  printf '[Unit]\nDefaultDependencies=no\nAfter=systemd-udevd.service\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/usr/sbin/modprobe -a drm_kms_helper drm_shmem_helper drm_client_lib\nExecStart=/usr/sbin/insmod /run/test/virtio-gpu.ko\n' >/run/systemd/system/testgpu.service
  ln -s ../testgpu.service /run/systemd/system/sysinit.target.wants/testgpu.service
fi
H
(cd $I; find . | cpio -o -H newc --quiet) >../test.cpio; rm -rf $I; ls -la ../test.cpio
