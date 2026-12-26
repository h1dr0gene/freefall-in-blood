#!/bin/sh
# Try every way of reaching a model with a pretend server: one dry run each, the lists of models, a
# refused key, and the download of a local model.
#
#   tools/try_models.sh ./actwell
set -eu
program="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
port=8019
python3 "$here/fake_model.py" $port > /dev/null &
server=$!
trap 'kill $server; rm -rf "$work"' EXIT
sleep 1
python3 - "$work/screen.png" <<'PY'
import struct, sys, zlib
chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
rows = b"".join(b"\0" + b"\xff" * 640 for _ in range(400))
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 640, 400, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
PY
url="http://127.0.0.1:$port/v1"
export OPENAI_API_KEY=k ANTHROPIC_API_KEY=k GEMINI_API_KEY=k OPENROUTER_API_KEY=k DEEPSEEK_API_KEY=k AI_GATEWAY_API_KEY=k

for spec in openai: anthropic: gemini: openrouter: deepseek: vercel: ollama: vllm:test anthropic:claude-thinker-5 gemini:gemini-3.8-flash-thinker openrouter:thinker; do
    "$program" run --provider "$spec" --base-url "$url" --image "$work/screen.png" --text hello > "$work/out.txt" 2>&1 || { cat "$work/out.txt"; exit 1; }
    grep -q bonjour "$work/out.txt" && grep -q "refuse.*sudo reboot" "$work/out.txt" && grep -q "all set" "$work/out.txt" || { echo "$spec:"; cat "$work/out.txt"; exit 1; }
    echo "ok: $spec"
done
for spec in anthropic:long gemini:long; do
    "$program" run --provider "$spec" --base-url "$url" --image "$work/screen.png" --text hello --max-turns 1 > "$work/out.txt" 2>&1
    grep -q "click" "$work/out.txt" && ! grep -q "cmd+shi" "$work/out.txt" || { echo "$spec:"; cat "$work/out.txt"; exit 1; }
    echo "ok: $spec, a cut reply"
done

expect() { # vendor, what must be in the answer
    "$program" setup "$1" --base-url "$url" > "$work/out.txt"
    tail -1 "$work/out.txt" | grep -qF "$2" || { echo "$1:"; cat "$work/out.txt"; exit 1; }
    echo "ok: setup $1"
}
expect anthropic '"ready","provider":"anthropic","model":"claude-haiku-5-5","models":["claude-haiku-5-5","friendly"'
expect openai '"model":"gpt-6-luna"'
expect gemini '"model":"gemini-3.8-flash","models":["gemini-3.8-flash","gemini-other"]'
expect ollama '"model":"qwen3-vl:8b"'
expect local '"ready","provider":"ollama","model":"qwen3-vl:4b-instruct"'
[ "$(grep -c progress "$work/out.txt")" -ge 5 ]
(export ACTWELL_KEY=sk-ant-test; expect key '"provider":"anthropic"')
(export ACTWELL_KEY=sk-unknown; expect key '"which"')
for v in ANTHROPIC:anthropic GEMINI:gemini OPENROUTER:openrouter; do
    env "${v%:*}_API_KEY=wrong" "$program" setup "${v#*:}" --base-url "$url" > "$work/out.txt"
    grep -q '"failed".*HTTP 401' "$work/out.txt" && ! grep -q "wrong" "$work/out.txt" || { cat "$work/out.txt"; exit 1; }
    echo "ok: ${v#*:} refuses a wrong key, and the message does not show it"
done
echo "All good."
