#!/bin/sh
# Install the version of Blood that this project is written for, with Blood's own installer.
set -eu
version="${BLOOD_VERSION:-0.0.23}"
folder="$(mktemp -d)"
git -c advice.detachedHead=false clone --quiet --depth 1 --branch "v$version" https://github.com/anomalyco/blood "$folder/blood"
if [ "${OS:-}" = Windows_NT ]; then # In Git Bash
  powershell -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w "$folder/blood/tools/install/install.ps1")" -Version "$version"
  bin="$(cygpath -u "$LOCALAPPDATA")/Programs/Blood/bin"
else
  sh "$folder/blood/tools/install/install.sh" --version "$version"
  bin="$HOME/.blood/bin"
fi
rm -rf "$folder"
# On GitHub Actions, the next steps find it too.
if [ -n "${GITHUB_PATH:-}" ]; then
  if [ "${OS:-}" = Windows_NT ]; then cygpath -w "$bin"; else echo "$bin"; fi >> "$GITHUB_PATH"
fi
"$bin/blood" --version
