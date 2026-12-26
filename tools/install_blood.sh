#!/bin/sh
# Install the version of Blood that this project is written for, with Blood's own installer.
set -eu
version="${BLOOD_VERSION:-0.0.23}"
folder="$(mktemp -d)"
git -c advice.detachedHead=false clone --quiet --depth 1 --branch "v$version" https://github.com/anomalyco/blood "$folder/blood"
sh "$folder/blood/tools/install/install.sh" --version "$version"
rm -rf "$folder"
# On GitHub Actions, the next steps find it too.
if [ -n "${GITHUB_PATH:-}" ]; then echo "$HOME/.blood/bin" >> "$GITHUB_PATH"; fi
"$HOME/.blood/bin/blood" --version
