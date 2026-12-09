"""The site header and footer: the one place that lists the navigation links (stdlib only).

Imported by build-docs.py (docs and specs pages) and run by build.sh on the static pages, whose
source files carry `<!--site-header-->` and `<!--site-footer-->` markers instead of the markup.
"""
import os
import re
import sys

BRAND = ('<svg class="brand-mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path d="M5 22C5 8 27 8 27 22" '
         'fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/><circle cx="5" cy="22" r="3" fill="currentColor"/>'
         '<circle cx="27" cy="22" r="3" fill="currentColor"/></svg>Curvyo')
THEME_BUTTON = ('<button class="theme-toggle" type="button" hidden aria-label="Switch colour theme"><svg viewBox="0 0 24 24" aria-hidden="true" '
                'focusable="false"><circle class="sun" cx="12" cy="12" r="4.2"/><path class="rays" d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4'
                'M5.3 5.3l1.7 1.7M17 17l1.7 1.7M18.7 5.3 17 7M7 17l-1.7 1.7"/><path class="moon" d="M20 14.2A8 8 0 0 1 9.8 4a8 8 0 1 0 10.2 10.2Z"/>'
                '</svg></button>')
# (key, label, path from the site root). Specs hang under Documentation (docs/specs/).
MAIN_NAV = [("home", "Home", "index.html"), ("why", "Why Curvyo", "why.html"), ("features", "Features", "features.html"),
            ("docs", "Documentation", "docs/index.html")]
FOOT_NAV = MAIN_NAV + [("source", "Source code", "https://github.com/curvyo/curvyo"),
                       ("imprint", "Imprint", "imprint.html"), ("privacy", "Privacy", "privacy.html")]
FOOT_NOTE = ("Free software, AGPL-3.0-or-later. This site makes no third-party requests and uses no trackers; its only scripts are the "
             "light/dark switch and, on the specs list, a filter.")


def _links(items, r, current):
    out = []
    for key, label, path in items:
        href = path if path.startswith("http") else r + path
        cur = ' aria-current="page"' if key == current else ""
        out.append(f'      <a href="{href}"{cur}>{label}</a>')
    return "\n".join(out)


def header(r, current):
    """`r` is the path back to the site root ("" or "../"); `current` the key of this page's entry."""
    return (f'<header class="site-header">\n  <div class="wrap bar">\n    <a class="brand" href="{r}index.html">{BRAND}</a>\n'
            f'    <nav class="site-nav" aria-label="Main">\n{_links(MAIN_NAV, r, current)}\n    </nav>\n    {THEME_BUTTON}\n  </div>\n</header>')


def footer(r, current=""):
    return (f'<footer class="site-footer">\n  <div class="wrap foot">\n    <div>\n      <a class="brand" href="{r}index.html">{BRAND}</a>\n'
            f'      <p>One vector app to draw, prepare and produce.</p>\n    </div>\n'
            f'    <nav class="foot-nav" aria-label="Footer">\n{_links(FOOT_NAV, r, current)}\n    </nav>\n'
            f'    <p class="foot-note">{FOOT_NOTE}</p>\n  </div>\n</footer>')


def fill(src, dest, key):
    """Copies a static page, replacing the two markers by the shared header and footer."""
    text = open(src, encoding="utf-8").read()
    for marker, html in (("<!--site-header-->", header("", key)), ("<!--site-footer-->", footer("", key))):
        if text.count(marker) != 1:
            sys.exit(f"{src}: needs exactly one {marker}")
        text = text.replace(marker, html)
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write(text)


if __name__ == "__main__":
    # chrome.py <site-root> <out>: fills every static page that has the markers.
    root, out = sys.argv[1], sys.argv[2]
    for name in ("index", "why", "features", "imprint", "privacy"):
        fill(os.path.join(root, name + ".html"), os.path.join(out, name + ".html"), name)
