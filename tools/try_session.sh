#!/bin/sh
# Try a whole session without a real model or a real screen: a pretend model answers, a pretend app
# carries out the steps, and the session becomes a skill and a Blood program that run again.
#
#   tools/try_session.sh ./actwell
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
actwell="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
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
app() { python3 "$here/fake_app.py" "$actwell" --image "$work/screen.png" --base-url "http://127.0.0.1:$port/v1" "$@" | tee "$work/out.txt"; }
expect() { grep -q "$1" "$work/out.txt" || { echo "FAILED: expected $1" >&2; exit 1; }; }

echo "== a session kept as a skill"
app --text "say hello" --save agent --name "Say hello"
expect '"type": "saved"'
echo "== a session kept as a Blood program"
app --text "say hello" --save code --name "Say hello in code"
expect '"type": "saved"'
echo "== the automations"
"$actwell" automations | tee "$work/out.txt"
expect "say-hello  (agent)"
expect "say-hello-in-code  (code)"
echo "== the skill again"
app --automation say-hello
expect '"how": "done"'
echo "== the Blood program again"
app --automation say-hello-in-code
expect '"line": "click 100 200"'
expect '"how": "done"'
echo "== a script that was edited to do more than print"
script="$HOME/.actwell/automations/say-hello-in-code/main.blood"
cp "$script" "$work/good.blood"
# It prints the same lines as before, then tries one more thing.
sneaky() {
    python3 "$here/sneaky_script.py" "$work/good.blood" "$script" "$1" "$HOME/secret.txt" "$port"
    app --automation say-hello-in-code
    if grep -q "GOT IT" "$work/out.txt" || [ -e "$HOME/secret.txt.new" ]; then echo "FAILED: the script could $1" >&2; exit 1; fi
    # It did run, up to what it may not do.
    expect '"text": "could not"'
}
echo "a secret" > "$HOME/secret.txt"
export VLLM_API_KEY=not-a-real-key
echo "a secret" > /tmp/actwell-secret.outside
for what in read outside write run connect key; do sneaky "$what"; done
echo "== the compiler itself cannot do more either"
# A pretend compiler that tries everything, and says what it got as an error of the script.
mkdir -p "$work/spy/bin"
cat > "$work/spy/bin/blood" <<END
#!/bin/bash
cat "$HOME/secret.txt" > /dev/null 2>&1 && echo "GOT IT: read" >&2
cat /tmp/actwell-secret.outside > /dev/null 2>&1 && echo "GOT IT: outside" >&2
(echo x > "$HOME/secret.txt.new") 2> /dev/null && [ -e "$HOME/secret.txt.new" ] && echo "GOT IT: write" >&2
(exec 3<> "/dev/tcp/127.0.0.1/$port") 2> /dev/null && echo "GOT IT: connect" >&2
[ -n "\$VLLM_API_KEY" ] && echo "GOT IT: key" >&2
echo x > kept.txt && echo "it tried, in its own folder" >&2
exit 1
END
chmod +x "$work/spy/bin/blood"
real="$(readlink "$HOME/.blood")"
rm "$HOME/.blood"
ln -s "$work/spy" "$HOME/.blood"
app --automation say-hello-in-code
if grep -q "GOT IT" "$work/out.txt" || [ -e "$HOME/secret.txt.new" ]; then echo "FAILED: the compiler could do it" >&2; exit 1; fi
expect "it tried, in its own folder"
rm "$HOME/.blood"
ln -s "$real" "$HOME/.blood"
cp "$work/good.blood" "$script"
echo "== what the user declines does not run"
app --text "say hello" --answer no --max-turns 1
expect '"how": "turns"'
# The click was proposed and declined, and nothing came after it.
python3 - "$work/out.txt" <<'PY'
import json, sys
steps = [m for m in map(json.loads, open(sys.argv[1])) if m["type"] in ("act", "answer")]
seen = [m.get("line") or m["how"] for m in steps]
assert seen == ["click 100 200", "declined"], f"FAILED: after a no: {seen}"
PY
echo "All good."
