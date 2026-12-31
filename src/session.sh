#!/bin/bash
# Runs on the TV after automatic sign-in: menu -> Steam Link -> menu -> ...
cd "$HOME"; LOG="$HOME/steampie.log"; B=/opt/steampie
[ -f "$LOG" ] && [ "$(stat -c%s "$LOG")" -gt 2000000 ] && mv -f "$LOG" "$LOG.old"
setting() { python3 -c 'import json,sys,pathlib
try: print(int(bool(json.loads((pathlib.Path.home()/".config/steampie.json").read_text()).get(sys.argv[1]))))
except Exception: print(0)' "$1"; }
# Steam Link leaves its last page on the console. Put the SteamPie picture there instead; it shows whenever nothing else is open.
picture() { python3 $B/paint.py >>"$LOG" 2>&1; }
why=boot; bad=0
while true; do
  setterm --cursor off 2>/dev/null
  SDL_VIDEODRIVER=${SDL_VIDEODRIVER:-kmsdrm} python3 $B/menu.py $why >>"$LOG" 2>&1; next=$?
  echo "$(date '+%F %T') menu($why) exit $next" >>"$LOG"
  case $next in
    0) args=(--skip-update); bad=0;;
    10) args=(--skip-update); bad=0; clear; echo; echo '  Checking for a Steam Link update...'; /usr/bin/steamlink --version </dev/null; sleep 2; picture;;
    *) why=menu; bad=$((bad+1)); sleep 2
       # The menu itself keeps failing: show why, so the screen is not just black.
       [ $bad -ge 3 ] && { clear; echo; echo '  The menu cannot start. Last messages:'; echo; tail -n 20 "$LOG"; sleep 20; picture; }
       continue;;
  esac
  [ "$(setting autoconnect)" = 1 ] && args+=(--autoconnect)
  start=$SECONDS
  rm -f "$HOME/.escaped"; python3 $B/escape.py >>"$LOG" 2>&1 & esc=$!
  if [ "$(setting compat)" = 1 ]; then
    env -u SDL_VIDEODRIVER cage -d -- /usr/bin/steamlink "${args[@]}" </dev/null >>"$LOG" 2>&1; rc=$?
  else
    env -u SDL_VIDEODRIVER /usr/bin/steamlink "${args[@]}" </dev/null >>"$LOG" 2>&1; rc=$?
  fi
  kill $esc 2>/dev/null; wait $esc 2>/dev/null; picture
  echo "$(date '+%F %T') steamlink exit $rc after $((SECONDS-start))s" >>"$LOG"
  why=menu
  if [ -f "$HOME/.escaped" ]; then :
  elif [ $rc -ge 128 ] && [ $rc -ne 143 ] || { [ $rc -ne 0 ] && [ $((SECONDS-start)) -lt 15 ]; }; then why=crash; fi
done
