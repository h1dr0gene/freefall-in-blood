#!/bin/sh
# Make what a user downloads out of desktop/dist, which desktop/bundle.sh built: an installer for
# Windows; a .deb for Ubuntu and Debian and a .tar.gz for the others.
#
#   desktop/package.sh [VERSION]
#
# Windows needs Inno Setup 6.
set -eu
cd "$(dirname "$0")"
version="${1:-0.1.0}"
if [ "${OS:-}" = Windows_NT ]; then
    iscc="$(command -v iscc || echo "/c/Program Files (x86)/Inno Setup 6/ISCC.exe")"
    MSYS2_ARG_CONV_EXCL="*" "$iscc" /Qp "/DVersion=$version" windows.iss
    exit
fi
tar -C dist -czf ../Actwell-Linux.tar.gz Actwell
deb="build/deb"
rm -rf "$deb"
mkdir -p "$deb/DEBIAN" "$deb/opt" "$deb/usr/share/applications" "$deb/usr/share/icons/hicolor/256x256/apps"
cp -R dist/Actwell "$deb/opt/actwell"
rm "$deb/opt/actwell/install.sh"
cp actwell.png "$deb/usr/share/icons/hicolor/256x256/apps/"
cat > "$deb/usr/share/applications/actwell.desktop" <<'END'
[Desktop Entry]
Type=Application
Name=Actwell
Comment=Say what to do, and it uses the computer for you
Comment[fr]=Dis ce qu'il faut faire, et il utilise l'ordinateur pour toi
Exec=/opt/actwell/Actwell
Icon=actwell
Terminal=false
Categories=Utility;
StartupWMClass=Actwell
END
cat > "$deb/DEBIAN/control" <<END
Package: actwell
Version: $version
Architecture: amd64
Maintainer: h1dr0gene <https://github.com/h1dr0gene/freefall-in-blood>
Depends: libc6 (>= 2.39), xdg-utils, bubblewrap
Recommends: pulseaudio-utils | alsa-utils
Section: utils
Priority: optional
Installed-Size: $(du -sk "$deb/opt" | cut -f1)
Homepage: https://github.com/h1dr0gene/freefall-in-blood
Description: an agent that uses the computer for you
 Say what to do: it looks at the screen, clicks and types, and asks first.
END
chmod -R go-w "$deb"
dpkg-deb --root-owner-group --build "$deb" ../Actwell-Linux.deb > /dev/null
