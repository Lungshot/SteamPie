#!/bin/bash
# Runs inside the arm64 image (chroot). Safe to run again.
set -e
S=/tmp/src; export DEBIAN_FRONTEND=noninteractive
dpkg -s xwayland >/dev/null 2>&1 || apt-get install -y -qq --no-install-recommends xwayland >/tmp/apt2.log 2>&1
install -d /opt/steampie; install -m755 $S/{helper.py,menu.py,escape.py,paint.py,session.sh} /opt/steampie/; install -m644 $S/{menu-logo,splash}.png /opt/steampie/
id steam >/dev/null 2>&1 || useradd -m -s /bin/bash steam
usermod -aG video,render,input,audio,plugdev,bluetooth,netdev,tty steam; passwd -l steam >/dev/null
echo 'steam ALL=(root) NOPASSWD: /opt/steampie/helper.py' >/etc/sudoers.d/steampie-menu; chmod 440 /etc/sudoers.d/steampie-menu; visudo -cq
touch /home/steam/.hushlogin
echo '[ "$(tty)" = /dev/tty1 ] && exec /opt/steampie/session.sh' >/home/steam/.bash_profile
# automatic sign-in on the TV
install -d /etc/systemd/system/getty@tty1.service.d
printf '[Service]\nExecStart=\nExecStart=-/sbin/agetty --skip-login --login-options "-f steam" --noclear --noreset --noissue --nohostname %%I $TERM\nTTYVTDisallocate=no\nTTYReset=no\nTTYVHangup=no\n' >/etc/systemd/system/getty@tty1.service.d/autologin.conf
# Valve app, signature checked with the key in Valve's own launcher
A=$(ls $S/dl/steamlink-rpi-*.tar.gz); G=$(mktemp -d); chmod 700 $G
sed -n '/BEGIN PGP/,/END PGP/p' /usr/bin/steamlink | gpg -q --homedir $G --import 2>/dev/null
gpg --homedir $G --status-fd 1 --verify $A.sig $A 2>/dev/null | grep -q 'VALIDSIG BA23DAE64102FBE0BB140CE5387C648A24C0E740' && echo 'Valve signature: valid' || { echo 'The Steam Link download is not signed by Valve. Stopping.'; exit 1; }
gpgconf --homedir $G --kill all; rm -rf $G
D=/home/steam/.local/share/SteamLink; rm -rf $D; install -d $D; tar xzf $A -C $D --strip-components=1
echo "https://media.steampowered.com/steamlink/rpi/trixie/arm64/$(basename $A)" >$D/.version
install -m644 $D/udev/rules.d/56-steamlink.rules /usr/lib/udev/rules.d/; echo uinput >/etc/modules-load.d/steamlink.conf
chown -R steam:steam /home/steam
# radios on at boot
cat >/etc/systemd/system/steampie-radio.service <<'U'
[Unit]
Description=Turn on Wi-Fi and Bluetooth
Before=NetworkManager.service bluetooth.service
After=systemd-rfkill.service
[Service]
Type=oneshot
ExecStart=/usr/sbin/rfkill unblock all
[Install]
WantedBy=multi-user.target
U
sed -i '/^# steampie/,$d' /etc/bluetooth/main.conf
sed -i 's/^\[General\]$/[General]\nFastConnectable = true\nJustWorksRepairing = always/;' /etc/bluetooth/main.conf
awk '!((/^FastConnectable/||/^JustWorksRepairing/) && seen[$1]++)' /etc/bluetooth/main.conf >/tmp/m && cat /tmp/m >/etc/bluetooth/main.conf
echo steampie >/etc/hostname; sed -i '/^127.0.1.1/d' /etc/hosts; echo '127.0.1.1 steampie' >>/etc/hosts
ln -sf /usr/share/zoneinfo/America/Chicago /etc/localtime; echo America/Chicago >/etc/timezone
touch /etc/cloud/cloud-init.disabled
systemctl -q enable steampie-radio.service tailscaled.service getty@tty1.service
systemctl -q disable userconfig.service NetworkManager-wait-online.service apt-daily.timer apt-daily-upgrade.timer 2>/dev/null || true
systemctl -q mask userconfig.service; systemctl -q set-default multi-user.target
# remote access: SSH is on, by password (no keys), only for steampie, who may administer the Pi. The menu can change the password.
id steampie >/dev/null 2>&1 || { useradd -m -s /bin/bash steampie; echo 'steampie:steampie' | chpasswd; }
rm -f /var/lib/steampie-ssh-password-changed
echo 'steampie ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/steampie; chmod 440 /etc/sudoers.d/steampie; visudo -cq
rm -f /etc/ssh/sshd_config.d/rename_user.conf
printf 'PasswordAuthentication yes\nPubkeyAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nAllowUsers steampie\nMaxAuthTries 4\n' >/etc/ssh/sshd_config.d/10-steampie.conf
systemctl -q enable ssh.service
systemctl -q disable ssh.socket 2>/dev/null || true
# the image ships with Wi-Fi switched off; switch it on from the start
printf '[main]\nNetworkingEnabled=true\nWirelessEnabled=true\nWWANEnabled=true\n' >/var/lib/NetworkManager/NetworkManager.state
# The first start resets services to Debian's defaults (which turn on things we do not want); this list keeps these off.
install -d /etc/systemd/system-preset
for u in ssh.socket sshswitch.service NetworkManager-wait-online.service systemd-networkd.service systemd-networkd.socket \
  systemd-networkd-wait-online.service systemd-network-generator.service apt-daily.timer apt-daily-upgrade.timer apt-listchanges.timer rsync.service \
  nftables.service rpi-usb-gadget-ics.service tailscale-wait-online.service 'systemd-pcrlock-*' avahi-daemon.service avahi-daemon.socket userconfig.service; do
  echo "disable $u"; done >/etc/systemd/system-preset/00-steampie.preset
systemctl -q disable avahi-daemon.service avahi-daemon.socket sshswitch.service 2>/dev/null || true
# Swap in compressed memory only. The default also sets up a swap file, and that job can wait forever at start-up: it looks for a link and only then
# starts watching for it, so a link made in between is missed. It stopped the first start on a real Pi 5.
install -d /etc/rpi/swap.conf.d; printf '[Main]\nMechanism=zram\n' >/etc/rpi/swap.conf.d/10-steampie.conf
# boot picture: the Pi kernel draws it full screen before anything else starts. It is lost when the graphics driver takes over, so a udev rule paints it again.
install -m644 $S/boot.tga /usr/lib/firmware/logo.tga
python3 /opt/steampie/paint.py make
echo 'ACTION=="add", SUBSYSTEM=="graphics", KERNEL=="fb0", TEST=="/opt/steampie/paint.py", RUN+="/opt/steampie/paint.py"' >/etc/udev/rules.d/90-steampie-picture.rules
cat >/etc/initramfs-tools/hooks/steampie-logo <<'H'
#!/bin/sh
[ "$1" = prereqs ] && exit 0
. /usr/share/initramfs-tools/hook-functions
mkdir -p "$DESTDIR/lib/firmware"; cp /usr/lib/firmware/logo.tga "$DESTDIR/lib/firmware/logo.tga"
H
chmod 755 /etc/initramfs-tools/hooks/steampie-logo
# After a power cut the kernel repairs the card by itself in a moment. The separate disk check that normally runs before it made an SD card stop answering for
# minutes, so fsck.mode=skip (below) leaves it out. This step turns it back on for one start when the system has recorded a real error on the card.
cat >/etc/initramfs-tools/scripts/local-premount/steampie-check <<'H'
#!/bin/sh
[ "$1" = prereqs ] && exit 0
case "$ROOT" in *=*) d=$(blkid -l -t "$ROOT" -o device);; *) d=$ROOT;; esac
[ -b "$d" ] || exit 0
set -- $(dd if="$d" bs=1 skip=1082 count=1 2>/dev/null | od -An -tu1)
case "$1" in ''|*[!0-9]*) exit 0;; esac
[ $(($1 & 2)) -eq 0 ] || echo fastboot=n >>/conf/param.conf
exit 0
H
chmod 755 /etc/initramfs-tools/scripts/local-premount/steampie-check
printf 'MODULES=most\nFSTYPE=ext4\n' >/etc/initramfs-tools/conf.d/steampie  # every driver and the disk check, whatever computer builds this
[ -n "$KEEP_INITRAMFS" ] || update-initramfs -u -k all 2>&1 | grep -vE 'qemu|^$' || true
# boot settings: messages go to the debug serial port so none print over the picture, screen background in the logo's blue, 1080p60, US Wi-Fi rules, fast controller polling
C=/boot/firmware/cmdline.txt
sed -i -E '1s/ *\b(console=[^ ]+|quiet|loglevel=[0-9]+|logo\.nologo|fullscreen_logo(_name)?=[^ ]+|vt\.default_(red|grn|blu)=[^ ]+)//g; 1s/^ +//' $C
for w in console=serial0,115200 loglevel=5 fullscreen_logo=1 fullscreen_logo_name=logo.tga vt.global_cursor_default=0 \
  vt.default_red=13,170,0,170,0,170,0,170,85,255,85,255,85,255,85,255 vt.default_grn=18,0,170,85,0,0,170,170,85,85,255,255,85,85,255,255 \
  vt.default_blu=40,0,0,0,170,170,170,170,85,85,85,85,255,255,255,255 \
  video=HDMI-A-1:1920x1080@60 video=HDMI-A-2:1920x1080@60 cfg80211.ieee80211_regdom=US usbhid.mousepoll=2 usbhid.kbpoll=2 fsck.mode=skip; do grep -qw -- "$w" $C || sed -i "1s|\$| $w|" $C; done; cat $C
apt-get clean
