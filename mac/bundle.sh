#!/bin/sh
# Build mac/build/Deskmarshal.app: the Swift app, with the Blood program inside.
#
#   mac/bundle.sh
#
# Needs Blood and Apple's command line tools. DESKMARSHAL_SIGN_ID signs with your own identity, so that
# macOS keeps the permissions from one build to the next; without it, the signature is a local one.
set -eu
cd "$(dirname "$0")"
root="$(cd .. && pwd)"
app="build/Deskmarshal.app"

(cd "$root" && blood pkg fetch && blood build --release -o "$root/mac/build-brain")
swift build -c release
rm -rf build
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
mv build-brain "$app/Contents/MacOS/deskmarshal-brain"
cp "$(swift build -c release --show-bin-path)/DeskmarshalApp" "$app/Contents/MacOS/Deskmarshal"
cp Resources/Info.plist "$app/Contents/Info.plist"
cp Resources/AppIcon.icns "$app/Contents/Resources/AppIcon.icns"
cp "$root/LICENSE" "$root/NOTICE" "$app/Contents/Resources/"
sign="${DESKMARSHAL_SIGN_ID:--}"
codesign --force --options runtime --sign "$sign" "$app/Contents/MacOS/deskmarshal-brain"
codesign --force --options runtime --sign "$sign" "$app"
codesign --verify --strict "$app"
echo "built mac/$app"
