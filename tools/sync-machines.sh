#!/bin/sh
# Re-copies the machine database (entries, schema, LightBurn converter, licence) and records the source commit.
# Usage: tools/sync-machines.sh [path-to-machine-database-checkout] [git-ref]
#   (path defaults to ../machine-database, ref to origin/main)
# Only reads that checkout (git archive); never changes it. tools/build-machines.py builds the page and downloads.
set -eu

here=$(cd "$(dirname "$0")/.." && pwd)
src=${1:-$here/../machine-database}
ref=${2:-origin/main}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

sha=$(git -C "$src" rev-parse --verify "$ref^{commit}")
git -C "$src" archive "$sha" data/machines scripts/lightburn.py scripts/machines.py SCHEMA.md LICENSE | tar -x -C "$tmp"

rm -rf "$here/machines"
mkdir -p "$here/machines"
cp "$tmp"/data/machines/*.toml "$here/machines/"
cp "$tmp/scripts/lightburn.py" "$tmp/scripts/machines.py" "$tmp/SCHEMA.md" "$tmp/LICENSE" "$here/machines/"
count=$(ls "$here"/machines/*.toml | wc -l)

{
  echo "Snapshot of the Curvyo machine database (https://github.com/curvyo/machine-database), CC0 1.0."
  echo "commit: $sha"
  echo "ref: $ref"
  echo "commit date: $(git -C "$src" show -s --format=%cs "$sha")"
  echo "entries: $count"
  echo "copied: data/machines/*.toml, scripts/lightburn.py, scripts/machines.py, SCHEMA.md, LICENSE"
} > "$here/machines/SOURCE.txt"

python3 -I "$here/tools/build-machines.py" "$tmp/site"   # fails early if the new snapshot does not build
echo "machine database snapshot at $sha: $count entries; see machines/SOURCE.txt"
