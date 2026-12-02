#!/usr/bin/env bash
# Publishes the installers as release files, so GitHub counts every install:
#   ./scripts/release.sh v0.1.1        (creates the release, or updates the files of an existing one)
# See the numbers:  gh api repos/boychukmk/rentmap/releases --jq '.[] | .tag_name, (.assets[] | "  \(.name): \(.download_count)")'
set -e
cd "$(dirname "$0")/.."
TAG="${1:?usage: scripts/release.sh vX.Y.Z}"
if gh release view "$TAG" >/dev/null 2>&1; then
  gh release upload "$TAG" docs/install.sh docs/install.ps1 --clobber
else
  gh release create "$TAG" docs/install.sh docs/install.ps1 --title "rentmap $TAG" --notes "Install: see the README. The assets are the installer scripts; GitHub counts their downloads."
fi
