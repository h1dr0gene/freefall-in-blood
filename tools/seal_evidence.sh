#!/bin/sh
# Write to a folder of evidence what made it (environment.txt), and the hash of every file
# (SHA256SUMS), so that somebody else can check that nothing changed since.
set -eu
mkdir -p "$1"
cd "$1"
{
  date -u
  uname -a
  if command -v sw_vers > /dev/null; then sw_vers; fi
  blood --version
  git -C "${GITHUB_WORKSPACE:-.}" rev-parse HEAD
  echo "run: ${GITHUB_RUN_ID:-none}"
} > environment.txt 2>&1
if command -v sha256sum > /dev/null; then hash="sha256sum"; else hash="shasum -a 256"; fi
find . -type f ! -name SHA256SUMS -exec $hash {} + | sort -k 2 > SHA256SUMS
cat SHA256SUMS
