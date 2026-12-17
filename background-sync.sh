#!/bin/bash
# Optional user-level timer for Macs where the board should sync even after Quit.
set -euo pipefail
label="local.trellis.mac.sync"
domain="gui/$(id -u)"
file="$HOME/Library/LaunchAgents/$label.plist"
tool="$HOME/Applications/Trellis.app/Contents/Resources/trellis"
case "${1:-}" in
 enable)
   test -x "$tool" || { echo "Install Trellis in ~/Applications first."; exit 1; }
   mkdir -p "$HOME/Library/LaunchAgents"
   /usr/bin/python3 -I - "$file" "$tool" "$label" <<'PY'
import os,sys,plistlib,pathlib
path,tool,label=sys.argv[1:]
file=pathlib.Path(path)
if file.exists() and plistlib.loads(file.read_bytes()).get("ProgramArguments")!=[tool,"tick"]:
    sys.exit("A different service uses the same label.")
data=dict(Label=label,ProgramArguments=[tool,"tick"],RunAtLoad=True,StartInterval=60,ProcessType="Background",StandardOutPath="/dev/null",StandardErrorPath="/dev/null")
file.write_bytes(plistlib.dumps(data))
os.chmod(file,0o600)
PY
   if ! launchctl print "$domain/$label" >/dev/null 2>&1; then
     launchctl bootstrap "$domain" "$file"
   fi
   ;;
 disable)
   if launchctl print "$domain/$label" >/dev/null 2>&1; then
     launchctl bootout "$domain/$label"
   fi
   if [[ -f "$file" ]] && [[ "$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$file")" == "$tool" ]]; then
     rm "$file"
   fi
   ;;
 *) echo "Use ./background-sync.sh enable or ./background-sync.sh disable"; exit 1;;
esac
