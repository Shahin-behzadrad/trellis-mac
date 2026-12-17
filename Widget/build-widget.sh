#!/bin/bash
set -euo pipefail
appex="$1/Contents/PlugIns/TrellisWidget.appex"
temp="$2"
mkdir -p "$appex/Contents/"{MacOS,Resources}
cp Widget/Info.plist "$appex/Contents/"
echo '["AppIntent","Widget","AppEntity","AppEnum","WidgetConfigurationIntent","AppShortcutsProvider"]' > "$temp/protocols.json"
echo "$PWD/Widget/TrellisWidget.swift" > "$temp/sources"
echo "$temp/Widget.swiftconstvalues" > "$temp/constlist"
xcrun swiftc -swift-version 5 -parse-as-library -target arm64-apple-macosx14.0 -application-extension -Xlinker -e -Xlinker _NSExtensionMain -O -module-name TrellisWidget \
  -Xfrontend -const-gather-protocols-file -Xfrontend "$temp/protocols.json" -Xfrontend -emit-const-values-path -Xfrontend "$temp/Widget.swiftconstvalues" \
  "$PWD/Widget/TrellisWidget.swift" -o "$appex/Contents/MacOS/TrellisWidget"
xcrun appintentsmetadataprocessor --toolchain-dir "$(xcode-select -p)/Toolchains/XcodeDefault.xctoolchain" \
 --module-name TrellisWidget --sdk-root "$(xcrun --show-sdk-path)" --xcode-version "$(xcodebuild -version | tail -1 | awk '{print $NF}')" \
 --platform-family macOS --deployment-target 14.0 --target-triple arm64-apple-macosx14.0 --source-file-list "$temp/sources" \
 --swift-const-vals-list "$temp/constlist" --output "$appex/Contents/Resources" --force
codesign --force --sign - --entitlements Widget/Widget.entitlements "$appex"
