#!/bin/sh
# Put the program that reads speech in a folder: sherpa-onnx's own build, from PyPI, checked against
# the hashes below. The model is not in it: the app downloads it when the microphone is first used.
#
#   tools/voice_engine.sh desktop/dist/App/voice
#
# Needs curl and Python 3.
set -eu
version=2.0.4
out="$1"
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) tag=manylinux2014_x86_64 lib=libonnxruntime.so
    bin_sum=6d833cf1226f5686b4a885eb22c774b9ed2c5b708b37cc02fb0e8f6e4219de0e
    core_sum=085a997fd0d12f1b0dcc98c72dfeed8127be31d88399fb28122c524cb4585698 ;;
  Darwin-arm64) tag=macosx_11_0_arm64 lib=libonnxruntime.dylib
    bin_sum=27c2da777f08037356a086182057995a109bdf064dcede5f502fd42cde2720f9
    core_sum=e5ee190b0ec1ffb00b8bacb1b4b3aed1ad6ae4d4d16b9a4f245244cfe9c18e4a ;;
  MINGW*-x86_64 | MSYS*-x86_64) tag=win_amd64 lib=onnxruntime.dll
    bin_sum=9e5f3b53046bcc065a6ea8bd8624b754515b2b7a43c94c66616df0c15488ba3d
    core_sum=c4ae7a06bedc35b52f1278c2dbddd5d33758ae0573a11357bcf87577c8502574 ;;
  *) echo "no speech program for $(uname -sm)" >&2; exit 1 ;;
esac
sha256() { if command -v sha256sum > /dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d ' ' -f 1; }
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
get() { # NAME SHA256
  file="sherpa_onnx_$1-$version-py3-none-$tag.whl"
  curl -fsSL --retry 3 -o "$work/$1.zip" "https://files.pythonhosted.org/packages/py3/s/sherpa-onnx-$1/$file"
  if [ "$(sha256 "$work/$1.zip")" != "$2" ]; then echo "$file is not the expected file" >&2; exit 1; fi
}
get bin "$bin_sum"
get core "$core_sum"
rm -rf "$out"
mkdir -p "$out"
# The program finds its library beside itself.
"$(command -v python3 || command -v python)" -I - "$work" "$out" "$lib" <<'END'
import pathlib, sys, zipfile
work, out, lib = sys.argv[1:]
for pack, names in (("bin", ("sherpa-onnx-offline", "sherpa-onnx-offline.exe")), ("core", (lib,))):
    with zipfile.ZipFile(f"{work}/{pack}.zip") as z:
        for path in z.namelist():
            name = path.rsplit("/", 1)[-1]
            if name in names:
                pathlib.Path(out, name).write_bytes(z.read(path))
END
chmod +x "$out"/sherpa-onnx-offline*
ls -l "$out"
