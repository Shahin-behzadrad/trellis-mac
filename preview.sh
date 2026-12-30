#!/bin/bash
# Local side-by-side preview, independent of the installed app and its widget.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
target="$PWD/build/Trellis Preview.app"
tools="$PWD/build/preview-tools/bin"
if [[ ! -x "$tools/pyinstaller" ]]; then
  uv venv --python 3.13 build/preview-tools
  uv pip install --python "$tools/python" pyinstaller==6.22.3
fi
mkdir -p build/hooks
echo "# Trellis workflow.py is a local module" >build/hooks/hook-workflow.py
"$tools/pyinstaller" --noconfirm --additional-hooks-dir "$PWD/build/hooks" --clean --onedir --name trellis --specpath "$PWD/build" \
  --distpath "$PWD/build/runtime" --workpath "$PWD/build/freeze" \
  --add-data "$PWD/example.json:." --log-level WARN "$PWD/trellis"
mkdir -p "$target/Contents/"{MacOS,Resources}
cp Info.plist "$target/Contents/"
plist="$target/Contents/Info.plist"
plutil -replace CFBundleName -string 'Trellis Preview' "$plist"
plutil -replace CFBundleExecutable -string 'TrellisPreview' "$plist"
plutil -replace CFBundleIdentifier -string local.trellis.preview "$plist"
plutil -replace CFBundleShortVersionString -string 2.0.2 "$plist"
plutil -replace CFBundleVersion -string 22 "$plist"
plutil -remove CFBundleURLTypes "$plist"
plutil -remove NSServices "$plist"
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
mkdir "$temp/AppIcon.iconset"
for n in 16 32 128 256 512; do
 sips -z "$n" "$n" icon.png --out "$temp/AppIcon.iconset/icon_${n}x${n}.png" >/dev/null
 sips -z "$((n*2))" "$((n*2))" icon.png --out "$temp/AppIcon.iconset/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns "$temp/AppIcon.iconset" -o "$target/Contents/Resources/AppIcon.icns"
ditto build/runtime/trellis "$target/Contents/Resources"
ditto ui "$target/Contents/Resources/ui"
xcrun swiftc -swift-version 5 -target arm64-apple-macosx14.0 -O main.swift Workspace.swift Attachments.swift Notifications.swift Updater.swift -o "$target/Contents/MacOS/TrellisPreview"
codesign --force --sign - "$target"
codesign --verify --deep --strict "$target"
