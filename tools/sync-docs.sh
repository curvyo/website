#!/bin/sh
# Re-copies docs/ from a Curvyo product checkout and records the source commit.
# Usage: tools/sync-docs.sh <path-to-curvyo-checkout> [git-ref]   (ref defaults to origin/main)
# Only reads the product checkout (git archive); never changes it.
set -eu

src=${1:?usage: tools/sync-docs.sh <path-to-curvyo-checkout> [git-ref]}
ref=${2:-origin/main}
here=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

sha=$(git -C "$src" rev-parse --verify "$ref^{commit}")
git -C "$src" archive "$sha" docs README.md | tar -x -C "$tmp"

# Raw design work files (mock-ups, images, scripts) are not documentation.
rm -rf "$tmp/docs/design-drafts"

# Withhold files that contain absolute home-directory paths or look like secrets.
withheld="$tmp/withheld.txt"
: > "$withheld"
grep -rIl -e '/home/' -e '/tmp/claude' "$tmp/docs" 2>/dev/null >> "$withheld" || true
grep -rIlE '(ghp_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|AKIA[0-9A-Z]{16}|BEGIN (RSA|OPENSSH|PRIVATE) KEY)' "$tmp/docs" 2>/dev/null >> "$withheld" || true
sort -u "$withheld" | while read -r f; do rm -f "$f"; done

# Replace the snapshot (Markdown source; tools/build-docs.py turns it into the published HTML).
find "$here/docs" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
cp -R "$tmp/docs/." "$here/docs/"
cp "$tmp/README.md" "$here/docs/product-readme.md"

{
  echo "Snapshot of the docs/ folder of the Curvyo product repository."
  echo "commit: $sha"
  echo "ref: $ref"
  echo "commit date: $(git -C "$src" show -s --format=%cs "$sha")"
  echo "also copied: README.md as docs/product-readme.md"
  echo "not copied: docs/design-drafts (raw design work files)"
  echo "withheld (absolute home paths or secret-like content):"
  sed "s|^$tmp/||" "$withheld" | sort -u | sed 's/^/  /'
} > "$here/docs/SOURCE.txt"

python3 -I "$here/tools/build-docs.py" "$tmp/site"   # fails on links that point nowhere in the new snapshot
echo "docs snapshot at $sha; see docs/SOURCE.txt"
