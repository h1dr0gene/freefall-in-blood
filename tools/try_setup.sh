#!/bin/bash
# Try the first launch against the real services, without an account: each one must refuse a made-up
# key, and ChatGPT must get as far as the page to sign in on, with a Codex downloaded for it.
#
#   tools/try_setup.sh ./deskmarshal
set -eu
program="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

for v in OPENAI:openai ANTHROPIC:anthropic GEMINI:gemini OPENROUTER:openrouter DEEPSEEK:deepseek AI_GATEWAY:vercel; do
    said="$(env "${v%:*}_API_KEY=made-up-key-for-a-test" "$program" setup "${v#*:}")"
    echo "${v#*:}: $said"
    echo "$said" | grep -qE '"failed".*HTTP 40[013]' || { echo "not the answer to a wrong key"; exit 1; }
done

# A home of its own: no Codex and no sign-in there.
home="$work"
if command -v cygpath > /dev/null; then home="$(cygpath -w "$work")"; fi
env -u DESKMARSHAL_CODEX_BIN HOME="$home" USERPROFILE="$home" APPDATA="$home" LOCALAPPDATA="$home" CODEX_HOME= "$program" setup chatgpt > "$work/out.txt" &
running=$!
for _ in $(seq 180); do
    grep -qE '"open"|"failed"' "$work/out.txt" && break
    sleep 1
done
kill $running 2> /dev/null || true
wait $running 2> /dev/null || true
echo "chatgpt: $(grep -c progress "$work/out.txt") steps, then $(tail -1 "$work/out.txt" | cut -c1-150)"
ls -l "$work/.deskmarshal/codex"
grep -q '"open","url":"https://auth.openai.com/' "$work/out.txt"
echo "All good."
