#!/bin/sh
# Build desktop/dist/Freefall: the window, with the Blood program beside it. On Windows, run it in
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

(cd "$root" && blood pkg fetch && blood build --release -o "desktop/freefall-brain$exe")
[ -d venv ] || "$(command -v python3 || command -v python)" -m venv venv
"venv/$bin/python" -m pip install --quiet --disable-pip-version-check -r requirements.txt
rm -rf dist build
"venv/$bin/python" -m PyInstaller --noconfirm --log-level WARN --windowed --name Freefall --icon freefall.ico --add-data "freefall.png:." main.py
mv "freefall-brain$exe" dist/Freefall/
cp "$root/LICENSE" "$root/NOTICE" freefall.png dist/Freefall/
cat > dist/Freefall/install.sh <<'END'
#!/bin/sh
# Put Freefall in the applications menu of this user. Run it again after a move.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$menu"
printf '[Desktop Entry]\nType=Application\nName=Freefall\nComment=Freefall in Blood\nExec="%s/Freefall"\nIcon=%s/freefall.png\nTerminal=false\nCategories=Utility;\n' "$here" "$here" > "$menu/freefall-in-blood.desktop"
echo "Freefall is in the applications menu."
END
if [ -n "$exe" ]; then rm dist/Freefall/install.sh; else chmod +x dist/Freefall/install.sh; fi
echo "built desktop/dist/Freefall"
