# Curvyo website

Static product website for [Curvyo](https://github.com/curvyo/curvyo): one vector app to draw, prepare and produce work on laser cutters, cutting plotters, embroidery machines and CNC mills.

Plain HTML and one CSS file. No build step, no framework, no scripts, no external fonts, CDNs or trackers.

## Preview

```sh
python3 -m http.server 8000
# open http://localhost:8000/
```

## Structure

```text
index.html            home: promise, machine families, simple by design, features, how it works, roadmap
features.html         detail per area (Draw, Prepare, Produce, Trust); each item carries data-spec with its source spec
style.css             the only stylesheet (system fonts, light and dark by prefers-color-scheme)
favicon.svg
docs/                 snapshot of the product repository's docs/ (Markdown, not converted)
docs/index.html       generated entry page that links the documents by group
docs/SOURCE.txt       the product commit the snapshot comes from, and what was left out
tools/sync-docs.sh    re-copies docs/ from a product checkout
tools/build-docs-index.py  rebuilds docs/index.html (called by sync-docs.sh)
tools/check.sh        checks lang, title, description, viewport, links and anchors
```

Design: off-white and near-black with one accent colour, `#2F6FEE`, the brand accent of the product's `docs/design-system.md`. The accent is used for fills and graphics; text links use a darker shade of the same hue (and a lighter one in dark mode) to keep AA contrast.

## Content rules

- Claim only what a Done spec of the product repository delivers. Planned work appears at most as one line, marked as planned.
- No screenshots, no invented numbers, no email addresses, no personal names.
- Everything in this repository is English.

## Sync the documentation

```sh
tools/sync-docs.sh /path/to/curvyo            # from origin/main of that checkout
tools/sync-docs.sh /path/to/curvyo some-ref   # or from another ref
```

The script only reads the product checkout (`git archive`). It leaves out `docs/design-drafts` (raw design work files), withholds any file with an absolute home-directory path or a secret-like string, copies the product `README.md` as `docs/product-readme.md`, writes `docs/SOURCE.txt` with the source commit, and rebuilds `docs/index.html`. Review `git diff --stat` and commit the result.

## Check

```sh
tools/check.sh
```

Needs only `sh` and `python3`. Run it before every commit.

## Deploy

The site is plain files: copy the repository root (without `.git` and `tools/`) to any static host, or serve it with any web server. No hosting has been chosen.

## Licence

Licence to be decided. Until then no licence is granted for the contents of this repository. The product itself is AGPL-3.0-or-later (product ADR 0006, `docs/adr/0006-license.md`); the Markdown files under `docs/` are a copy of the product repository's documents.
