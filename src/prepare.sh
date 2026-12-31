#!/bin/bash
# Inside the build container: makes the working image /w/pi.img from Raspberry Pi OS Lite and the packages that SteamPie and Steam Link need.
# Valve's app is downloaded here only to read the list of packages it needs. It is not put in the image.
set -e; SHA=32c714792587ada27dc9fb56fce9fe6f5232705d2321635ee6866078427e8e34; M=/mnt/pi
OS=https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-12-24/2026-12-24-raspios-trixie-arm64-lite.img.xz
APP=https://media.steampowered.com/steamlink/rpi/trixie/arm64
apt-get -qq update; apt-get -qq install -y fdisk e2fsprogs dosfstools qemu-user-static curl ca-certificates xz-utils psmisc zerofree >/dev/null 2>&1
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc x /proc/sys/fs/binfmt_misc
ls /proc/sys/fs/binfmt_misc | grep -q aarch64 || cat /usr/lib/binfmt.d/qemu-aarch64*.conf >/proc/sys/fs/binfmt_misc/register  # run arm64 programs on a PC
mkdir -p /host/download /host/build; cd /host/download
[ -e raspios-lite.img.xz ] || curl -fL -o raspios-lite.img.xz $OS
echo "$SHA  raspios-lite.img.xz" | sha256sum -c
ls steamlink-rpi-*.tar.gz >/dev/null 2>&1 || { curl -fLO "$(curl -fsSL $APP/public_build.txt)"; }
mountpoint -q $M && bash /host/src/mnt.sh umount; rm -f /w/.grown; xz -dc raspios-lite.img.xz >/w/pi.img; truncate -s +1500M /w/pi.img
bash /host/src/mnt.sh mount; cp $M/etc/resolv.conf /w/resolv.orig; cat /etc/resolv.conf >$M/etc/resolv.conf
printf '#!/bin/sh\nexit 101\n' >$M/usr/sbin/policy-rc.d; chmod +x $M/usr/sbin/policy-rc.d  # start nothing while installing
curl -fsSL https://pkgs.tailscale.com/stable/debian/trixie.noarmor.gpg -o $M/usr/share/keyrings/tailscale-archive-keyring.gpg
curl -fsSL https://pkgs.tailscale.com/stable/debian/trixie.tailscale-keyring.list -o $M/etc/apt/sources.list.d/tailscale.list
D=$(tar xzOf steamlink-rpi-*.tar.gz --wildcards '*/steamlinkdeps.txt' | grep -oE '^[a-z0-9.+-]+' | tr '\n' ' ')
chroot $M bash -c "export DEBIAN_FRONTEND=noninteractive; apt-get -qq update && apt-get install -y -qq --no-install-recommends gpgv tailscale cage xwayland wlr-randr \
 python3-pygame python3-qrcode python3-evdev libgl1-mesa-dri libegl-mesa0 mesa-utils-bin pipewire pipewire-alsa pipewire-bin wireplumber alsa-utils fonts-dejavu-core ethtool $D" >/w/apt.log 2>&1 || { tail /w/apt.log; exit 1; }
echo prepared
