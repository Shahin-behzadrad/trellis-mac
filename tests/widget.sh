#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
echo '{"op":"project","name":"Workspace"}' | TRELLIS_DATA="$temp" HOME="$temp" ./trellis ui >/dev/null
xcrun swiftc -swift-version 5 -parse-as-library -target arm64-apple-macosx14.0 -D TEST_WIDGET_STORE Widget/TrellisWidget.swift tests/WidgetTest.swift -o "$temp/test"
"$temp/test" "$temp"
