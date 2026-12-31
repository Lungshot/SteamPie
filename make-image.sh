#!/bin/bash
# Builds SteamPie from scratch and leaves it in build/steampie.img, with a compressed copy to share. Needs Docker, about 15 GB of free space and an internet connection.
set -e; cd "$(dirname "$0")"; export MSYS_NO_PATHCONV=1; V=${V:-steampie-build}
docker run --rm --privileged -v "$V:/w" -v "$(pwd -W 2>/dev/null || pwd):/host" -v /dev:/dev debian:trixie \
  bash -c 'set -e; bash /host/src/prepare.sh; bash /host/src/rebuild.sh image || { tail -20 /w/rebuild.log; exit 1; }; tail -12 /w/rebuild.log; cp --sparse=always /w/pi.img /host/build/steampie.img; cp /w/packages.txt /host/build/SteamPie-$0-packages.txt
   cd /w; mv pi.img SteamPie-$0.img; xz -T0 -6 -k SteamPie-$0.img; sha256sum SteamPie-$0.img.xz >/host/build/SteamPie-$0.img.xz.sha256; cp SteamPie-$0.img.xz /host/build/; cat /host/build/SteamPie-$0.img.xz.sha256' "$(cat VERSION)"
docker volume rm "$V" >/dev/null
