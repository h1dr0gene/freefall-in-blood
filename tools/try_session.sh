#!/bin/sh
# Try a whole session without a real model or a real screen: a pretend model answers, a pretend app
# carries out the steps, and the session becomes a skill and a Blood program that run again.
#
#   tools/try_session.sh ./freefall
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
freefall="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
work="$(mktemp -d)"
# The automations go to this folder, not to yours. Blood stays where it is installed.
export HOME="$work/home"
mkdir -p "$HOME"
ln -s "${BLOOD_HOME:-$(dirname "$(dirname "$(command -v blood)")")}" "$HOME/.blood"
port=8017
python3 "$here/fake_model.py" "$port" > "$work/model.log" 2>&1 &
model=$!
trap 'kill $model 2>/dev/null; rm -rf "$work"' EXIT
python3 - "$work/screen.png" <<'PY'
import struct, sys, zlib
def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
w, h = 1440, 900
rows = b"".join(b"\0" + b"\xff" * (3 * w) for _ in range(h))
head = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
PY
sleep 1
app() { python3 "$here/fake_app.py" "$freefall" --image "$work/screen.png" --base-url "http://127.0.0.1:$port/v1" "$@" | tee "$work/out.txt"; }
expect() { grep -q "$1" "$work/out.txt" || { echo "FAILED: expected $1" >&2; exit 1; }; }

echo "== a session kept as a skill"
app --text "say hello" --save agent --name "Say hello"
expect '"type": "saved"'
echo "== a session kept as a Blood program"
app --text "say hello" --save code --name "Say hello in code"
expect '"type": "saved"'
echo "== the automations"
"$freefall" automations | tee "$work/out.txt"
expect "say-hello  (agent)"
expect "say-hello-in-code  (code)"
echo "== the skill again"
app --automation say-hello
expect '"how": "done"'
echo "== the Blood program again"
app --automation say-hello-in-code
expect '"line": "click 100 200"'
expect '"how": "done"'
echo "== what the user declines does not run"
app --text "say hello" --answer no --max-turns 1
expect '"how": "turns"'
echo "All good."
