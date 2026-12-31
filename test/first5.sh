#!/bin/bash
# True first starts on the emulated Pi 5, all at the same time: fresh card, full card size, new card ID. first5.sh [how many, at least 2]
# Then Pi 1 is started again after a power cut (the disk check must be left out) and Pi 2 with an error recorded on its card (the check must run and repair it).
# A start counts as stuck when SSH does not answer within LIMIT seconds.
D=$(dirname $0); T=${1:-3}
S() { PORT=$((2225+$1)) timeout 60 bash $D/ssh5.sh "$2" 2>/dev/null; }
up() { s=$SECONDS; r=ok; until [ "$(timeout 4 bash -c "exec 3<>/dev/tcp/127.0.0.1/$((2225+$1)); head -c 3 <&3" 2>/dev/null)" = SSH ]; do sleep 1; [ $((SECONDS-s)) -gt ${LIMIT:-240} ] && { r=STUCK; break; }; done; echo "$2: $r after $((SECONDS-s)) s; $(state $1)"; }
state() { S $1 'sudo sh -c "if [ -s /run/initramfs/fsck.log ]; then echo disk check RAN, exit code \$(sed -n s/.*status.code.//p /run/initramfs/fsck.log); else echo disk check left out; fi; dumpe2fs -h /dev/vda2 2>/dev/null | sed -n s/^Filesystem.state:[[:space:]]*/card:/p"; df -h / | awk "END{print \"size \" \$2}"; echo "failed: $(systemctl --failed --no-legend --plain | cut -d" " -f1 | grep -v rpi-eeprom | xargs)"' | paste -sd';' | sed 's/;/; /g'; }
one() { N=$1 bash $D/pi5.sh start >/dev/null 2>&1; up $1 "first start $1"; grep -aq 'Disk ID set' /w/pi-5-$1/log || echo "first start $1: card ID was not changed"; }
again() { N=$1 KEEP=1 bash $D/pi5.sh start >/dev/null 2>&1; up $1 "$2"; }
for n in $(seq $T); do one $n & done; wait
for n in $(seq $T); do N=$n bash $D/pi5.sh stop 2>/dev/null; done; sleep 1
L=$(losetup --show -f -o $((1064960*512)) /w/pi-5-2/img); e2fsck -p $L >/dev/null; debugfs -w -R 'set_super_value state 2' $L 2>/dev/null; losetup -d $L
again 1 "after a power cut" & again 2 "with a recorded error" & wait
for n in 1 2; do N=$n bash $D/pi5.sh stop 2>/dev/null; done
