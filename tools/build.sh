#!/bin/sh
# Builds the deployable site into _site/ (only publishable files). Usage: tools/build.sh
# The static pages (index, why, features, imprint, privacy) get their shared header and footer from tools/chrome.py;
# snapshot in docs/ by tools/build-docs.py, the specs from the snapshot in specs/ by tools/build-specs.py
# (the Markdown files themselves are not published).
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
out="$here/_site"
rm -rf "$out"
mkdir -p "$out"
cd "$here"
cp -r style.css favicon.svg CNAME assets "$out"/
python3 -I tools/chrome.py "$here" "$out"
python3 -I tools/build-docs.py "$out"
python3 -I tools/build-specs.py "$out"
touch "$out/.nojekyll"
