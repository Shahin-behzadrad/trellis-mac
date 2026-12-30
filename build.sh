#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
target="${1:-../Trellis.app}"
mkdir -p "$target/Contents/"{MacOS,Resources/ui}
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
mkdir "$temp/AppIcon.iconset"
for n in 16 32 128 256 512; do
 sips -z "$n" "$n" icon.png --out "$temp/AppIcon.iconset/icon_${n}x${n}.png" >/dev/null
 sips -z "$((n*2))" "$((n*2))" icon.png --out "$temp/AppIcon.iconset/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns "$temp/AppIcon.iconset" -o "$target/Contents/Resources/AppIcon.icns"
cp -R ui/. "$target/Contents/Resources/ui/"
cp sprints.py team.py workflow.py activity.py github_sync.py example.json trellis "$target/Contents/Resources/"
chmod +x "$target/Contents/Resources/trellis"
cp Info.plist "$target/Contents/"
xcrun swiftc -swift-version 5 -target arm64-apple-macosx14.0 ${FLAGS:--O} main.swift Workspace.swift Attachments.swift Notifications.swift Updater.swift -o "$target/Contents/MacOS/Trellis"
Widget/build-widget.sh "$target" "$temp"
codesign --force --sign - "$target"
