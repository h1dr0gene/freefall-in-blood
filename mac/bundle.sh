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
"$root/tools/voice_engine.sh" "$app/Contents/MacOS/voice"
cp "$(swift build -c release --show-bin-path)/DeskmarshalApp" "$app/Contents/MacOS/Deskmarshal"
cp Resources/Info.plist "$app/Contents/Info.plist"
cp Resources/AppIcon.icns "$app/Contents/Resources/AppIcon.icns"
cp -r "$root/LICENSE" "$root/NOTICE" "$root/licenses" "$app/Contents/Resources/"
sign="${DESKMARSHAL_SIGN_ID:--}"
codesign --force --options runtime --sign "$sign" "$app/Contents/MacOS/deskmarshal-brain"
# Without the hardened runtime, which only loads libraries of the same signer: a local signature has none.
codesign --force --sign "$sign" "$app/Contents/MacOS/voice/libonnxruntime.dylib"
codesign --force --sign "$sign" "$app/Contents/MacOS/voice/sherpa-onnx-offline"
codesign --force --options runtime --entitlements Resources/App.entitlements --sign "$sign" "$app"
codesign --verify --strict "$app"
echo "built mac/$app"
