#!/bin/sh
# Build desktop/dist/Actwell: the window, with the Blood program beside it. On Windows, run it in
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

(cd "$root" && blood pkg fetch && blood build --release -o "desktop/actwell-brain$exe")
[ -d venv ] || "$(command -v python3 || command -v python)" -m venv venv
"venv/$bin/python" -m pip install --quiet --disable-pip-version-check -r requirements.txt
rm -rf dist build
"venv/$bin/python" -m PyInstaller --noconfirm --log-level WARN --windowed --name Actwell --icon actwell.ico --add-data "actwell.png:." main.py
mv "actwell-brain$exe" dist/Actwell/
"$root/tools/voice_engine.sh" dist/Actwell/voice
cp -r "$root/LICENSE" "$root/NOTICE" "$root/licenses" actwell.png dist/Actwell/
cat > dist/Actwell/install.sh <<'END'
#!/bin/sh
# Put Actwell in the applications menu of this user. Run it again after a move.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$menu"
printf '[Desktop Entry]\nType=Application\nName=Actwell\nComment=Actwell\nExec="%s/Actwell"\nIcon=%s/actwell.png\nTerminal=false\nCategories=Utility;\n' "$here" "$here" > "$menu/actwell.desktop"
echo "Actwell is in the applications menu."
END
if [ -n "$exe" ]; then rm dist/Actwell/install.sh; else chmod +x dist/Actwell/install.sh; fi
echo "built desktop/dist/Actwell"
