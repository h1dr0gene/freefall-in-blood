#!/bin/sh
# Build mac/build/Freefall.app: the Swift app, with the Blood program inside.
#
#   mac/bundle.sh
#
# Needs Blood and Apple's command line tools. FREEFALL_SIGN_ID signs with your own identity, so that
# macOS keeps the permissions from one build to the next; without it, the signature is a local one.
set -eu
cd "$(dirname "$0")"
root="$(cd .. && pwd)"
app="build/Freefall.app"

(cd "$root" && blood pkg fetch && blood build --release -o "$root/mac/build-brain")
swift build -c release
rm -rf build
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
mv build-brain "$app/Contents/MacOS/freefall-brain"
cp "$(swift build -c release --show-bin-path)/FreefallApp" "$app/Contents/MacOS/Freefall"
cp Resources/Info.plist "$app/Contents/Info.plist"
cp Resources/AppIcon.icns "$app/Contents/Resources/AppIcon.icns"
cp "$root/LICENSE" "$root/NOTICE" "$app/Contents/Resources/"
sign="${FREEFALL_SIGN_ID:--}"
codesign --force --options runtime --sign "$sign" "$app/Contents/MacOS/freefall-brain"
codesign --force --options runtime --sign "$sign" "$app"
codesign --verify --strict "$app"
echo "built mac/$app"
