#!/bin/sh
# Build desktop/dist/Deskmarshal: the window, with the Blood program beside it. On Windows, run it in
# Git Bash.
#
#   desktop/bundle.sh
#
# Needs Blood and Python 3.12 with Tk (on Debian and Ubuntu: python3-tk python3-venv binutils).
set -eu
cd "$(dirname "$0")"
root="$(cd .. && pwd)"
exe=""
bin="bin"
if [ "${OS:-}" = Windows_NT ]; then exe=".exe" bin="Scripts"; fi

(cd "$root" && blood pkg fetch && blood build --release -o "desktop/deskmarshal-brain$exe")
[ -d venv ] || "$(command -v python3 || command -v python)" -m venv venv
"venv/$bin/python" -m pip install --quiet --disable-pip-version-check -r requirements.txt
rm -rf dist build
"venv/$bin/python" -m PyInstaller --noconfirm --log-level WARN --windowed --name Deskmarshal --icon deskmarshal.ico --add-data "deskmarshal.png:." main.py
mv "deskmarshal-brain$exe" dist/Deskmarshal/
"$root/tools/voice_engine.sh" dist/Deskmarshal/voice
cp -r "$root/LICENSE" "$root/NOTICE" "$root/licenses" deskmarshal.png dist/Deskmarshal/
cat > dist/Deskmarshal/install.sh <<'END'
#!/bin/sh
# Put Deskmarshal in the applications menu of this user. Run it again after a move.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$menu"
printf '[Desktop Entry]\nType=Application\nName=Deskmarshal\nComment=Deskmarshal\nExec="%s/Deskmarshal"\nIcon=%s/deskmarshal.png\nTerminal=false\nCategories=Utility;\n' "$here" "$here" > "$menu/deskmarshal.desktop"
echo "Deskmarshal is in the applications menu."
END
if [ -n "$exe" ]; then rm dist/Deskmarshal/install.sh; else chmod +x dist/Deskmarshal/install.sh; fi
echo "built desktop/dist/Deskmarshal"
