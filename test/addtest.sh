#!/bin/bash
# Adds the harness to the emulator copy only.
set -e; T=/mnt/t; R=$(losetup --show -f -o $((1064960*512)) /w/test.img); mount $R $T
for d in dev proc sys; do mount --bind /$d $T/$d; done; cat /etc/resolv.conf >$T/etc/resolv.conf
printf '#!/bin/sh\nexit 101\n' >$T/usr/sbin/policy-rc.d; chmod +x $T/usr/sbin/policy-rc.d
chroot $T sh -c 'apt-get -qq update; apt-get -qq install -y --no-install-recommends hostapd dnsmasq-base' >/w/addtest.apt 2>&1 || tail /w/addtest.apt
rm $T/usr/sbin/policy-rc.d; install -m644 /w/resolv.orig $T/etc/resolv.conf
cp /w/x.so $T/opt/x.so; chmod 755 $T/opt/x.so; echo /opt/x.so >$T/etc/ld.so.preload
cp /host/test/testagent.py $T/opt/testagent.py
printf '[Unit]\nAfter=systemd-modules-load.service\n[Service]\nExecStart=/usr/bin/python3 /opt/testagent.py\nRestart=always\n[Install]\nWantedBy=multi-user.target\n' >$T/etc/systemd/system/testagent.service
ln -sf /etc/systemd/system/testagent.service $T/etc/systemd/system/multi-user.target.wants/
echo 'options mac80211_hwsim radios=2' >$T/etc/modprobe.d/t.conf; echo mac80211_hwsim >>$T/etc/modules-load.d/steamlink.conf
printf '[keyfile]\nunmanaged-devices=interface-name:wlan1\n' >$T/etc/NetworkManager/conf.d/t.conf
printf 'interface=wlan1\nssid=TestNet 5G\nhw_mode=g\nchannel=6\nwpa=2\nwpa_key_mgmt=WPA-PSK\nrsn_pairwise=CCMP\nwpa_passphrase=Pass#word1\n' >$T/opt/ap.conf
printf '[Service]\nExecStartPre=/usr/sbin/ip addr replace 10.77.0.1/24 dev wlan1\nExecStart=/usr/sbin/hostapd /opt/ap.conf\nExecStartPost=/usr/sbin/dnsmasq -i wlan1 -z -F 10.77.0.50,10.77.0.99,1h -p 0\nType=simple\nRestart=on-failure\nRestartSec=3\n[Install]\nWantedBy=multi-user.target\n' >$T/etc/systemd/system/testap.service
ln -sf /etc/systemd/system/testap.service $T/etc/systemd/system/multi-user.target.wants/
# stand-in for the Pi kernel's boot picture (this kernel has none): painted as early as possible, to see that nothing wipes it before the menu
python3 -c "from PIL import Image; open('$T/opt/fb.raw','wb').write(Image.open('/host/src/boot.tga').convert('RGB').resize((1024,576)).convert('RGBA').tobytes('raw','BGRA'))"
printf '[Unit]\nDefaultDependencies=no\n[Service]\nExecStart=/bin/sh -c "until [ -e /dev/fb0 ]; do sleep .2; done; cat /opt/fb.raw >/dev/fb0; touch /run/painted"\n[Install]\nWantedBy=sysinit.target\n' >$T/etc/systemd/system/testpaint.service
mkdir -p $T/etc/systemd/system/sysinit.target.wants; ln -sf /etc/systemd/system/testpaint.service $T/etc/systemd/system/sysinit.target.wants/
umount $T/dev $T/proc $T/sys $T; losetup -d $R; truncate -s 8G /w/test.img; echo added
