#!/usr/bin/env bash
# Try tools/draft_version.sh with a pretend gh: nothing leaves this computer.
#
#   tools/try_draft.sh
set -euo pipefail
script="$(cd "$(dirname "$0")" && pwd)/draft_version.sh"
work="$(mktemp -d)"
trap 'rm -rf "${work:?}"' EXIT
mkdir "$work/bin"
cat > "$work/bin/gh" <<'END'
#!/usr/bin/env bash
# GitHub, in the folder $HUB. BROKEN says what goes wrong with it.
set -eu
echo "$*" >> "$HUB/calls"
case "$1 $2" in
    "release view") [ "$BROKEN" = version ] ;;
    "api repos/"*)
        if [ "$BROKEN" = api ]; then exit 1; fi
        if [ "$BROKEN" = tag ]; then echo deadbeef; fi ;;
    "run download")
        app="${5%-app}"
        mkdir -p "$app/evidence"
        echo "$app" > "$app/evidence/report.txt"
        case "$app" in
            Linux) echo deb > Linux/Actwell-Linux.deb; echo tar > Linux/Actwell-Linux.tar.gz ;;
            Mac) if [ "$BROKEN" != unbuilt ]; then echo dmg > Mac/Actwell-Mac.dmg; else echo > Mac/Actwell-other; fi ;;
            Windows) echo exe > Windows/Actwell-Windows-Setup.exe ;;
        esac ;;
    "release create")
        mkdir "$HUB/draft"
        cp notes.md "$HUB/"
        for file in "$@"; do case "$file" in Actwell-* | evidence-* | SHA256SUMS) cp "$file" "$HUB/draft/" ;; esac; done
        case "$BROKEN" in
            missing) rm "$HUB/draft/Actwell-Mac.dmg" ;;
            changed) echo other > "$HUB/draft/Actwell-Linux.deb" ;;
            renamed) mv "$HUB/draft/Actwell-Mac.dmg" "$HUB/draft/Actwell-Mac.1.dmg" ;;
        esac ;;
    "release download") cp -R "$HUB/draft" "$5" ;;
    *) echo "gh $*: not expected"; exit 1 ;;
esac
END
chmod +x "$work/bin/gh"

fail() { echo "FAILED: $1"; cat "$HUB/log" "$HUB/calls" 2> /dev/null; exit 1; }

# draft NAME VERSION BROKEN: its log, its calls and the draft are in $HUB, and its exit code in $code.
draft() {
    export HUB="$work/$1"
    mkdir "$HUB"
    code=0
    env PATH="$work/bin:$PATH" TMPDIR="$HUB" VERSION="$2" BROKEN="$3" GH_REPO=o/r GITHUB_SHA=abc123 GITHUB_RUN_ID=7 \
        GITHUB_STEP_SUMMARY=/dev/null bash "$script" > "$HUB/log" 2>&1 || code=$?
    if grep -qE "release (edit|upload|delete)|--draft=false" "$HUB/calls" 2> /dev/null; then fail "$1: it did more than a draft"; fi
}

# refused NAME VERSION BROKEN WORDS: it stops, with these words, before it makes a draft.
refused() {
    draft "$1" "$2" "$3"
    [ "$code" != 0 ] && grep -qF "$4" "$HUB/log" && [ ! -e "$HUB/draft" ] || fail "$1"
    echo "ok: $1"
}

for version in 0.2.0 0.3.0; do
    draft "version $version" "$version" ""
    [ "$code" = 0 ] || fail "version $version"
    grep -q "^release create v$version --draft --target abc123 " "$HUB/calls" || fail "version $version: not a draft of the tested commit"
    [ "$(ls "$HUB/draft" | wc -l)" -eq 8 ] || fail "version $version: not 8 files"
    for file in Actwell-Mac.dmg Actwell-Windows-Setup.exe Actwell-Linux.deb Actwell-Linux.tar.gz SHA256SUMS; do
        grep -qF "(https://github.com/o/r/releases/download/v$version/$file)" "$HUB/notes.md" || fail "version $version: no link to its $file"
    done
    for guide in INSTALL.md INSTALL.fr.md; do
        grep -qF "(https://github.com/o/r/blob/abc123/$guide)" "$HUB/notes.md" || fail "version $version: no link to its $guide"
    done
    if grep -q "latest" "$HUB/notes.md"; then fail "version $version: a link to the latest version"; fi
    echo "ok: version $version links to its own files and guides"
done

for version in "" 0.2 v0.2.0 "0.2.0; id" $'0.2.0\nx'; do refused "no version called '${version//$'\n'/ and }'" "$version" "" "three numbers"; done
refused "a version that exists" 0.2.0 version "exists already"
refused "a tag that exists without a version" 0.2.0 tag "the tag v0.2.0 exists already"
refused "GitHub does not say which tags exist" 0.2.0 api "does not say if the tag"
refused "an app that was not built" 0.2.0 unbuilt "Actwell-Mac.dmg is missing"

for broken in missing changed renamed; do
    draft "a file is $broken in the draft" 0.2.0 "$broken"
    [ "$code" != 0 ] && grep -qF "do not publish it" "$HUB/log" || fail "a file is $broken in the draft"
    if grep -qF "is ready" "$HUB/log"; then fail "a file is $broken, and the draft is said to be ready"; fi
    echo "ok: a file is $broken in the draft"
done
echo "All good."
