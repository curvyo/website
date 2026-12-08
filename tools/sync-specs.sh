#!/bin/sh
# Re-copies the feature specs from a Curvyo product checkout and records the source commit.
# Usage: tools/sync-specs.sh [path-to-curvyo-checkout] [git-ref]   (path defaults to ../curvyo, ref to origin/main)
# For every folder specs/<id>-<slug>/ of the product it copies only specification.md to specs/<id>-<slug>.md
# (no adrs, plans, UX notes, spikes or fixtures). Folders without specification.md are skipped.
# Only reads the product checkout (git archive); never changes it. tools/build-specs.py removes personal data at build time.
set -eu

here=$(cd "$(dirname "$0")/.." && pwd)
src=${1:-$here/../curvyo}
ref=${2:-origin/main}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

sha=$(git -C "$src" rev-parse --verify "$ref^{commit}")
git -C "$src" archive "$sha" specs | tar -x -C "$tmp"

mkdir -p "$here/specs"
find "$here/specs" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
copied=0
skipped=""
for d in "$tmp"/specs/*/; do
  name=$(basename "$d")
  if [ -f "$d/specification.md" ]; then
    cp "$d/specification.md" "$here/specs/$name.md"
    copied=$((copied + 1))
  else
    skipped="$skipped $name"
  fi
done

{
  echo "Snapshot of the specs/*/specification.md files of the Curvyo product repository."
  echo "commit: $sha"
  echo "ref: $ref"
  echo "commit date: $(git -C "$src" show -s --format=%cs "$sha")"
  echo "specs copied: $copied"
  echo "not copied: adrs.md, plan.md, ux-notes.md, spikes and fixtures of every spec folder"
  echo "folders without specification.md (skipped):${skipped:- none}"
} > "$here/specs/SOURCE.txt"

python3 -I "$here/tools/build-specs.py" "$tmp/site"   # fails early if the new snapshot does not build
echo "specs snapshot at $sha: $copied specs; see specs/SOURCE.txt"
