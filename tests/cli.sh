#!/bin/bash
# Deskmarshal, command line (Linux and Mac): build, full test suite, `check`, and `run` against the pretend model.
# Writes what each one printed to the folder $OUT, as evidence.
set -eux
blood pkg fetch
blood build --release -o "$OUT/../deskmarshal"; F="$OUT/../deskmarshal"; shasum -a 256 "$F" | tee "$OUT/binary.sha256"
blood test --release --show-output > "$OUT/blood-test.log" 2>&1; cat "$OUT/blood-test.log"
printf 'click 400 300\ntype "sudo reboot"\npress cmd+q\npress cmd+c\n' > "$OUT/check-input.txt"
"$F" check --platform macos < "$OUT/check-input.txt" | tee "$OUT/check.txt"
"$F" check --platform macos --json < "$OUT/check-input.txt" | tee "$OUT/check.jsonl"
[ "$(awk '/^[a-z]/{print $1}' "$OUT/check.txt" | paste -sd, -)" = score,refuse,ask,run ]
python3 - "$OUT/screen.png" <<'PY'
import struct, sys, zlib   # 640x400 white picture with a black rectangle
rows = b"".join(b"\0" + bytes(0 if 100 <= x < 300 and 100 <= y < 200 else 255 for x in range(640)) for y in range(400))
chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 640, 400, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
PY
python3 tools/fake_model.py 8000 & FM=$!; trap 'kill $FM' EXIT; sleep 1
"$F" run --provider vllm:test --platform macos --image "$OUT/screen.png" --text hello --json > "$OUT/run.jsonl" 2> "$OUT/run.stderr"; cat "$OUT/run.jsonl" "$OUT/run.stderr"
python3 - "$OUT/run.jsonl" <<'PY'
import re, sys
t = open(sys.argv[1]).read(); got = re.findall(r'"(score|refuse|ask|run)"', t); print("run verdicts:", got)
assert got == ["score", "score", "refuse", "score", "run"] and "all set" in t
PY
for m in missing broken long; do rc=0; "$F" run --provider vllm:$m --platform macos --image "$OUT/screen.png" --text hello --json --max-turns 2 > "$OUT/run-$m.txt" 2>&1 || rc=$?; echo "$m exit=$rc" | tee -a "$OUT/failures.txt"; cat "$OUT/run-$m.txt"; done
[ "$(paste -sd, "$OUT/failures.txt")" = "missing exit=1,broken exit=1,long exit=0" ]
grep -q 'no model called "missing"' "$OUT/run-missing.txt"
grep -q 'the model crashed' "$OUT/run-broken.txt"
# The reply was cut in the middle of a key press, which must not show up as a command.
grep -q 'click 100 200' "$OUT/run-long.txt"
! grep -q 'cmd+shi' "$OUT/run-long.txt" || exit 1
