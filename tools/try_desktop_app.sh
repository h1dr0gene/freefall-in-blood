#!/bin/sh
# Try the real app for Linux or Windows on this computer with a pretend model: it types and clicks in
# a window of its own. Do not touch the mouse or the keyboard meanwhile. The rest of the line starts it:
#
#   tools/try_desktop_app.sh evidence dist/Deskmarshal/Deskmarshal
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
out="$1"
shift
python="$(command -v python3 || command -v python)"
"$python" "$here/fake_model.py" 8018 > /dev/null 2>&1 &
model=$!
trap 'kill $model 2>/dev/null' EXIT
sleep 1
code=0
DESKMARSHAL_TEST_MODEL="http://127.0.0.1:8018/v1" "$@" --self-test "$out" > /dev/null || code=$?
cat "$out/report.txt"
exit $code
