#!/bin/bash
# Opens one shared SSH connection to a real Pi. The password is typed once in this window; onpi.sh then uses that connection.
ok() { ssh -o ControlPath=/w/pi.sock -O check pi 2>/dev/null; }
clear
until ok; do
  echo; echo "  SteamPie at $1 (user steampie)"; echo
  read -rp "  Press Enter to connect, then type the SteamPie password. " _ || exit 0
  ssh -o ControlMaster=yes -o ControlPath=/w/pi.sock -o ControlPersist=12h -o ServerAliveInterval=20 -o NumberOfPasswordPrompts=3 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/w/pi.known steampie@$1 true
done
echo; echo "  Signed in. This window closes by itself."; sleep 4
