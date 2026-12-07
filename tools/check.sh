#!/bin/sh
# Builds the site into _site/, then checks every generated HTML file (pages and docs): lang, title, meta
# description, viewport, unique ids, and that local links and anchors resolve.
# Needs only sh and python3. Usage: tools/check.sh   (run from anywhere)
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
"$here/tools/build.sh"
exec python3 -I - "$here/_site" <<'PY'
import os, re, sys
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote

root = sys.argv[1]
errors = []
pages = {}

class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs, self.meta = set(), [], {}
        self.dups = []
        self.lang = None
        self.title = ""
        self._t = False
        self.viewport = self.desc = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            if a["id"] in self.ids: self.dups.append(a["id"])
            self.ids.add(a["id"])
        if tag == "html": self.lang = a.get("lang")
        if tag == "title": self._t = True
        if tag == "meta":
            if a.get("name") == "viewport": self.viewport = True
            if a.get("name") == "description" and a.get("content", "").strip(): self.desc = True
        for k in ("href", "src"):
            if k in a and a[k] is not None: self.refs.append((tag, a[k]))
        if tag == "img":
            if not a.get("alt", "").strip(): self.refs.append(("img-no-alt", ""))
            if not (a.get("width", "").isdigit() and a.get("height", "").isdigit()): self.refs.append(("img-no-size", a.get("src", "")))
    def handle_endtag(self, tag):
        if tag == "title": self._t = False
    def handle_data(self, d):
        if self._t: self.title += d

for dp, dn, fn in os.walk(root):
    dn[:] = [d for d in dn if d not in (".git",)]
    for f in fn:
        if f.endswith(".html"):
            path = os.path.join(dp, f)
            p = P()
            p.feed(open(path, encoding="utf-8").read())
            pages[os.path.abspath(path)] = p

for path, p in sorted(pages.items()):
    rel = os.path.relpath(path, root)
    if not p.lang: errors.append(f"{rel}: missing lang on <html>")
    if not p.title.strip(): errors.append(f"{rel}: missing or empty <title>")
    if not p.desc: errors.append(f"{rel}: missing meta description")
    for d in p.dups: errors.append(f"{rel}: duplicate id {d}")
    if not p.viewport: errors.append(f"{rel}: missing meta viewport")
    for tag, ref in p.refs:
        if tag == "img-no-alt":
            errors.append(f"{rel}: <img> without alt text"); continue
        if tag == "img-no-size":
            errors.append(f"{rel}: <img {ref}> without numeric width and height"); continue
        u = urlparse(ref)
        if u.scheme in ("http", "https", "mailto", "tel", "data", "javascript"):
            if u.scheme in ("http", "https") and tag in ("script", "link", "img", "source"):
                errors.append(f"{rel}: external resource loaded: {ref}")
            continue
        if ref.startswith("//"):
            errors.append(f"{rel}: protocol-relative link {ref}"); continue
        target = path if not u.path else os.path.normpath(os.path.join(os.path.dirname(path), unquote(u.path)))
        if u.path and os.path.isdir(target): target = os.path.join(target, "index.html")
        if not os.path.exists(target):
            errors.append(f"{rel}: broken link {ref}"); continue
        if u.fragment:
            tp = pages.get(os.path.abspath(target))
            if tp is None: continue
            if u.fragment not in tp.ids and u.fragment != "top":
                errors.append(f"{rel}: missing anchor {ref}")

if errors:
    print("\n".join(errors)); print(f"FAIL: {len(errors)} problem(s) in {len(pages)} page(s)"); sys.exit(1)
print(f"OK: {len(pages)} pages, all links and anchors resolve")
PY
