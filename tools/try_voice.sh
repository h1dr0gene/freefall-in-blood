#!/bin/sh
# Try the microphone button of the app for Linux or Windows with recorded voices, on this computer. Do
# not touch the mouse or the keyboard meanwhile. The rest of the line starts the app:
#
#   tools/try_voice.sh evidence/voice desktop/dist/App/App
#
# On Linux with PulseAudio or PipeWire (pactl, paplay), the voices are played into a microphone that
# only exists for the test, and the app records it as it would a real one. Elsewhere, a pretend
# microphone gives the sound, and the report says so. The speech model is downloaded if it is not here.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
out="$1"
shift
python="$(command -v python3 || command -v python)"
"$python" "$here/fake_model.py" 8019 > /dev/null 2>&1 &
model=$!
sink="" before=""
finish() {
  kill $model 2> /dev/null || true
  if [ -n "$sink" ]; then
    pactl set-default-source "$before" 2> /dev/null || true
    pactl unload-module "$sink" || true
  fi
}
trap finish EXIT
sleep 1
if [ "$(uname -s)" = Linux ] && command -v pactl > /dev/null && pactl info > /dev/null 2>&1; then
  before="$(pactl get-default-source)"
  sink="$(pactl load-module module-null-sink sink_name=voice_test rate=16000 channels=1)"
  pactl set-default-source voice_test.monitor
  export VOICE_TEST_PLAYER="paplay --device=voice_test"
fi
code=0
sounds="$here/../fixtures/voice"
if [ "${OS:-}" = Windows_NT ]; then sounds="$(cygpath -w "$sounds")"; fi
VOICE_TEST_SOUNDS="$sounds" DESKMARSHAL_TEST_MODEL="http://127.0.0.1:8019/v1" "$@" --voice-test "$out" > /dev/null || code=$?
cat "$out/report.txt"
exit $code
