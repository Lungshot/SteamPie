#!/bin/bash
# Runs a command on the real Pi over the connection signin.sh opened.
exec ssh -o BatchMode=yes -o ControlMaster=no -o ControlPath=/w/pi.sock steampie@pi "$@"
