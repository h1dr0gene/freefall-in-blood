#!/bin/sh
# Try the real Mac app on this Mac with a pretend model: it types and clicks in a window of its own.
# Do not touch the mouse or the keyboard meanwhile.
#
#   tools/try_mac_app.sh mac/build/Deskmarshal.app evidence
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
python3 "$here/fake_model.py" 8018 > /dev/null 2>&1 &
model=$!
trap 'kill $model 2>/dev/null' EXIT
sleep 1
DESKMARSHAL_TEST_MODEL="http://127.0.0.1:8018/v1" "$1/Contents/MacOS/Deskmarshal" --self-test "$2"
