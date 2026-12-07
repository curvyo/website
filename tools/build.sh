#!/bin/sh
# Builds the deployable site into _site/ (only publishable files). Usage: tools/build.sh
# Today it copies; a generator can replace this step without touching the workflow.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
out="$here/_site"
rm -rf "$out"
mkdir -p "$out"
cd "$here"
cp -r index.html features.html style.css favicon.svg CNAME assets docs "$out"/
touch "$out/.nojekyll"
