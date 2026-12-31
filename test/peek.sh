#!/bin/bash
# Look inside the finished image without changing it: peek.sh "<commands>" ; the image is at $M, its start partition at $B. Uses mtools-free read-only mounts.
M=$(mktemp -d); B=$(mktemp -d); I=${IMG:-/w/pi.img}
R=$(losetup --show -rf -o $((1064960*512)) $I); K=$(losetup --show -rf -o $((16384*512)) --sizelimit $((1048576*512)) $I)
mount -o ro,noload $R $M; mount -o ro $K $B; export M B; bash -c "$1"; umount $M $B; losetup -d $R $K; rmdir $M $B
