#!/usr/bin/env bash
# Put the apps that this run of GitHub's tests made in the draft of a new version. It publishes
# nothing: a person looks at the draft, then publishes it on the releases page.
#
#   VERSION=0.2.0 tools/draft_version.sh
#
# Needs gh, and what a job of GitHub knows (GITHUB_SHA, GITHUB_RUN_ID). tools/try_draft.sh tries it.
set -euo pipefail
cd "$(mktemp -d)"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "a version is three numbers, such as 0.2.0"; exit 1; }
tag="v$VERSION"
if gh release view "$tag" > /dev/null 2>&1; then echo "$tag exists already: choose the next number"; exit 1; fi
# A tag left without a version would keep its old commit.
taken=$(gh api "repos/$GH_REPO/git/matching-refs/tags/$tag" --jq ".[] | select(.ref == \"refs/tags/$tag\") | .object.sha") || { echo "GitHub does not say if the tag $tag exists"; exit 1; }
if [ -n "$taken" ]; then echo "the tag $tag exists already, on $taken"; exit 1; fi
for app in Linux Windows Mac; do
  gh run download "$GITHUB_RUN_ID" -n "$app-app" -D "$app"
  (cd "$app" && zip -qr "../evidence-Actwell-$app.zip" evidence)
  mv "$app"/Actwell-* .
done
for file in Actwell-Mac.dmg Actwell-Windows-Setup.exe Actwell-Linux.deb Actwell-Linux.tar.gz; do [ -s "$file" ] || { echo "$file is missing"; exit 1; }; done
{ echo "# commit $GITHUB_SHA, run $GITHUB_RUN_ID"; sha256sum Actwell-* evidence-Actwell-*.zip; } | tee SHA256SUMS
# The links of this version, and not of the latest one: this page stays true after the next.
files="https://github.com/$GH_REPO/releases/download/$tag"
guide="https://github.com/$GH_REPO/blob/$GITHUB_SHA"
cat > notes.md <<END
Actwell for Mac, Windows and Linux.

- [Mac]($files/Actwell-Mac.dmg)
- [Windows]($files/Actwell-Windows-Setup.exe)
- [Ubuntu and Debian]($files/Actwell-Linux.deb)
- [Another Linux]($files/Actwell-Linux.tar.gz)

Download your file here, then open the section for your computer in the [guide of this version]($guide/INSTALL.md) ([en français]($guide/INSTALL.fr.md)), and skip only its download step.

The apps are not signed: macOS and Windows warn before they open them. To check a file, compare its SHA-256 with the one in [SHA256SUMS]($files/SHA256SUMS), which also says from which commit it is. The evidence files hold what the tests saw.
END
# Nobody sees a draft: a person looks at it, then publishes it on the releases page.
gh release create "$tag" --draft --target "$GITHUB_SHA" --title "Actwell $VERSION" --notes-file notes.md Actwell-* evidence-Actwell-*.zip SHA256SUMS
# What GitHub holds now is what the tests made: the same names, and the same content.
gh release download "$tag" -D sent
names="$(ls Actwell-* evidence-Actwell-*.zip SHA256SUMS)"
[ "$(ls sent)" = "$names" ] && cmp SHA256SUMS sent/SHA256SUMS && (cd sent && sha256sum --strict -c SHA256SUMS) || { echo "the files of the draft are not the tested ones: do not publish it"; exit 1; }
echo "The draft of $tag is ready. To publish it: https://github.com/$GH_REPO/releases" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
