#!/bin/sh
# Make Deskmarshal-Mac.dmg out of the app that mac/bundle.sh built: the user drags the app to Applications.
#
#   mac/package.sh
set -eu
cd "$(dirname "$0")"
rm -rf build/dmg
mkdir -p build/dmg
ditto build/Deskmarshal.app build/dmg/Deskmarshal.app
ln -s /Applications build/dmg/Applications
# The disk image service is now and then busy for a moment.
for wait in 5 15 0; do
    hdiutil create -quiet -volname Deskmarshal -srcfolder build/dmg -ov -format UDZO ../Deskmarshal-Mac.dmg && exit
    sleep "$wait"
done
exit 1
