#!/bin/bash
# Prints the time each time a Pi stops or starts answering on SSH. updown.sh <ip> <stop after this many starts> <seconds limit>
up() { [ "$(timeout 1 bash -c "exec 3<>/dev/tcp/$1/22; head -c 3 <&3" 2>/dev/null)" = SSH ]; }
s=1; n=0; t0=$SECONDS; last=$SECONDS
while [ $n -lt $2 ] && [ $((SECONDS-t0)) -lt $3 ]; do
  if up $1; then c=1; else c=0; fi
  if [ $c != $s ]; then
    [ $c = 1 ] && { n=$((n+1)); echo "$(TZ=America/Chicago date +%T) up   start $n: $((SECONDS-last)) s without an answer"; } || { echo "$(TZ=America/Chicago date +%T) down"; last=$SECONDS; }
    s=$c
  fi
  sleep 0.5
done
echo "end: $n starts"
