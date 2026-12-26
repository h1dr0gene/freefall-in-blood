#!/bin/sh
# Try the microphone button of the real Mac app with recorded voices. Do not touch the mouse or the
# keyboard meanwhile. The speech model is downloaded if it is not here.
#
#   tools/try_mac_voice.sh mac/build/App.app evidence/voice
#
# VOICE_TEST_PLAYER=/usr/bin/afplay sends the voices to the speakers, and the app listens to the
# default microphone: use it with a virtual device that joins the two, such as BlackHole. Without it, a
# pretend microphone gives the sound, and the report says so.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
python3 "$here/fake_model.py" 8019 > /dev/null 2>&1 &
model=$!
trap 'kill $model 2>/dev/null' EXIT
sleep 1
VOICE_TEST_SOUNDS="$here/../fixtures/voice" DESKMARSHAL_TEST_MODEL="http://127.0.0.1:8019/v1" "$1/Contents/MacOS/Deskmarshal" --voice-test "$2"
