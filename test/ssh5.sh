#!/bin/bash
# Runs a command in the emulated Pi 5 over SSH, signing in the way the README says.
SSHPASS=${PW:-steampie} exec sshpass -e ssh -p ${PORT:-2225} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=15 ${U:-steampie}@127.0.0.1 "$@"
