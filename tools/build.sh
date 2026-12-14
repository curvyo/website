#!/bin/sh
# Builds the deployable site into _site/ (only publishable files). Usage: tools/build.sh
# The pages index.html and features.html are copied; the documentation is generated from the Markdown
# snapshot in docs/ by tools/build-docs.py, the specs from the snapshot in specs/ by tools/build-specs.py
# (the Markdown files themselves are not published).
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
out="$here/_site"
rm -rf "$out"
mkdir -p "$out"
cd "$here"
cp -r index.html why.html features.html imprint.html privacy.html style.css favicon.svg CNAME assets "$out"/
python3 -I tools/build-docs.py "$out"
python3 -I tools/build-specs.py "$out"
python3 -I tools/build-machines.py "$out"
touch "$out/.nojekyll"
