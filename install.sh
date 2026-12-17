#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
app="$HOME/Applications/Trellis.app"
if pgrep -x Trellis >/dev/null; then
  echo "Quit Trellis before installing an update."
  exit 1
fi
if [[ -e "$app" ]] && [[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Contents/Info.plist")" != "local.trellis.mac" ]]; then
  echo "A different app already uses $app."
  exit 1
fi
mkdir -p "$HOME/Applications"
temp="$(mktemp -d "$HOME/Applications/.trellis-XXXXXXXX")"
trap 'rm -rf "$temp"' EXIT
./build.sh "$temp/Trellis.app"
codesign --verify --strict "$temp/Trellis.app"
if [[ -e "$app" ]]; then
  mv "$app" "$temp/previous.app"
fi
if ! mv "$temp/Trellis.app" "$app"; then
  if [[ -d "$temp/previous.app" ]]; then
    trap - EXIT
    mv "$temp/previous.app" "$app"
  fi
  exit 1
fi
open "$app"
