# Curvyo website

Static product website for [Curvyo](https://github.com/curvyo/curvyo): one vector app to draw, prepare and produce work on laser cutters, cutting plotters, embroidery machines and CNC mills.

Plain HTML and CSS; the docs pages are generated from Markdown by one stdlib Python script (`tools/build.sh`). No framework, one tiny script (the light/dark switch), no external fonts, CDNs or trackers.

## Preview

```sh
tools/build.sh && python3 -m http.server 8000 -d _site
# open http://localhost:8000/
```

## Structure

```text
index.html            home: promise, machine families, simple by design, features, how it works, roadmap
features.html         detail per area (Draw, Prepare, Produce, Trust); each item carries data-spec with its source spec
style.css             the only stylesheet for the pages and the docs chrome (light and dark by prefers-color-scheme)
favicon.svg
docs/                 snapshot of the product repository's docs/ (Markdown source; only the generated HTML is published)
docs/SOURCE.txt       the product commit the snapshot comes from, and what was left out
tools/sync-docs.sh    re-copies docs/ from a product checkout
tools/build.sh        builds _site/: copies the pages and assets, generates the docs
tools/build-docs.py   renders docs/**/*.md to _site/docs/**/*.html (stdlib only): docs index, navigation, table of contents, heading anchors
tools/docs.css        styles of the generated docs pages (published as docs/docs.css)
tools/check.sh        builds, then checks every generated page: lang, title, description, viewport, ids, links, anchors, image alt text and size attributes
assets/fonts/         Inter variable font, Latin subset (woff2, self-hosted, SIL OFL 1.1: Inter-OFL.txt)
assets/screens/       editor screenshots (WebP) and, in source/, the demo documents
```

Design: Swiss minimal. Paper off-white and near-black with one accent colour, `#2F6FEE`, the brand accent of the product's `docs/design-system.md`. The accent is used for fills and graphics; text links use a darker shade of the same hue (and a lighter one in dark mode) to keep AA contrast. Type is Inter (self-hosted, `font-display: swap`, system fonts as fallback) with one heading scale; hairline rules and plain white cards, one editorial dark band (Why Curvyo), screenshots in a device-free frame with a soft shadow. The site makes no third-party requests.

## Content rules

- Claim only what a Done spec of the product repository delivers. Planned work appears at most as one line, marked as planned.
- Screenshots only of the real editor (see "Screenshots"), no invented numbers, no email addresses, no personal names.
- Everything in this repository is English.

## Screenshots

`assets/screens/*-light.webp` are real screenshots of the Curvyo browser build (editor 1440x900 CSS px, device scale factor 2, WebP quality 72 to 78, each under 250 KB). Only a light shot exists: the editor has no dark theme yet (product `docs/design-system.md`: "Only one theme exists (light)"). Replace them with real-GPU shots when convenient; headless SwiftShader draws edges slightly differently.

Demo documents (made for this site, no private data) are in `assets/screens/source/`:

- `demo-landscape.svg`: card, sun, two hill paths, two wave lines, a star, two dots, named objects.
- `demo-clip.svg`: a gradient rectangle and a six-pointed star polygon.
- `demo-badge.svg`: a round badge outline, a leaf, a vein line, a wave line and a small star (embroidery shot).
- `demo-parts.svg`: a rounded plate with four holes and a slot, plus a ten-pointed star shape (CNC shot).
- `demo-logo.png`: 700x700 px multicolour raster logo drawn with Pillow, flat colours (trace shot).

How they were made (product checkout `curvyo/`, branch of your choice, nothing in it is changed):

```sh
cd curvyo/frontend && npm run build:wasm && npx vite --port 5391 --host 127.0.0.1
```

Open `http://127.0.0.1:5391/` in Chromium (headless works: `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader`, viewport 1440x900, scale 2, driven over the DevTools protocol), then for each shot:

- `editor-overview`: File > Open `demo-landscape.svg`, Style tab, click the sun.
- `draw-nodes`: open `demo-landscape.svg`, Layers tab, Node tool (N), click the far hill shape, click its second node (the one on the left hump) to show its handles.
- `clip-gradient`: open `demo-clip.svg`, Layers tab, select "Star shape" and "Dusk gradient", click Set clip, click an empty spot of the pasteboard.
- `laser-toolpath`: Machines tab, expand "Generic laser", Add page; Import `demo-landscape.svg` (selected, press the operation Cut), in Layers select Wave 1 and Wave 2 and press Score, select Star and press Engrave; open the Operations tab, press Toolpath view, Ctrl+wheel to zoom out, wheel to pan, Hide panel (this closes the panel; it is only done last, for the shot).
- `plotter-job`: Machines tab, expand "Cricut Maker 3", Add page; Import `demo-landscape.svg` (stays selected), press the operation Cut; in Layers select Wave 2 and Wave 1 (Shift) and press Draw; open the Operations tab, press Toolpath view, click an empty spot, Ctrl+wheel to zoom out and wheel to pan (the panel stays open: it shows Draw 1, Cut 1 and Export job file).
- `embroidery-stitches`: Machines tab, expand "W6 EU7", Add page; Import `demo-badge.svg`; in Layers select Leaf, then Star (each: press Tatami fill), Badge and Ring (each: Satin), Vein (Running stitch); Operations tab, Toolpath view (the stitch simulation), Ctrl+wheel to zoom in.
- `cnc-toolpath`: Machines tab, expand "Generic GRBL router", Add page; Import `demo-parts.svg`; in Layers select Plate, then Gear (each: Profile outside), Slot (Pocket), the four holes with Shift (Profile inside); Operations tab, Toolpath view (tool-width bands, pocket rings, time and passes in the panel). The Material button next to the play slider shows the removed material instead (not used for the shot).
- `fonts-browser`: Fonts tab, press Font preview (grid of the seven included open fonts), clear the preview text and type `Sunny`, set Size to about 76 px by clicking the slider, star Great Vibes, EMS Allure and Source Serif 4 as favourites, press the expand icon at the top right of the browser. Only Curvyo's included fonts are listed; no system fonts appear.
- `trace-multicolour`: Import `demo-logo.png` (Import button), press Trace; open the expander (double chevron) and press Multicolour (palette of 5 colours appears next to the pipette); Ctrl+wheel to zoom out a little and wheel to pan so the whole logo is below the bar. `trace-result`: press Trace again; the result is a group of 5 filled colour shapes.

Screenshot script details: the Chromium driver is the one used for the first four shots (CDP, `Page.setInterceptFileChooserDialog` plus `DOM.setFileInputFiles` to feed Import and Open). Row positions in Layers (CSS px x 1290, first row y 122, 28 px apart, last-drawn object on top) are used to select objects; the machine rows in the Machines tab are 32 px apart.

Convert with Pillow: `Image.open(png).convert("RGB").save(out, "WEBP", quality=75, method=6)`.

## Sync the documentation

```sh
tools/sync-docs.sh /path/to/curvyo            # from origin/main of that checkout
tools/sync-docs.sh /path/to/curvyo some-ref   # or from another ref
```

The script only reads the product checkout (`git archive`). It leaves out `docs/design-drafts` (raw design work files), withholds any file with an absolute home-directory path or a secret-like string, copies the product `README.md` as `docs/product-readme.md`, writes `docs/SOURCE.txt` with the source commit, and rebuilds the generated docs index. Review `git diff --stat` and commit the result.

## Check

```sh
tools/check.sh
```

Needs only `sh` and `python3`. It runs `tools/build.sh` first and checks the generated `_site/` (the docs build itself fails on a Markdown link that points nowhere in the snapshot; links to product files outside `docs/` become GitHub links). Run it before every commit.

## Build

```sh
tools/build.sh   # -> _site/ ; then: python3 -m http.server 8000 -d _site
```

Docs rendering: tables and code scroll inside their box; relative `.md` links become `.html`; files that `sync-docs.sh` withheld (listed in `docs/SOURCE.txt`) link to the product repository.

## Deploy

The site is plain files: copy the repository root (without `.git` and `tools/`) to any static host, or serve it with any web server. No hosting has been chosen.

## Licence

AGPL-3.0-or-later, same as the product (product ADR 0006); see `LICENSE`. The Markdown files under `docs/` (and the pages generated from them) are a copy of the product repository's documents.

## Hosting

GitHub Actions deploys to GitHub Pages on every push to `main` (`.github/workflows/pages.yml`: `tools/check.sh`, then `tools/build.sh` into `_site/`); custom domain `curvyo.org` (`CNAME`). DNS: `A` records for the apex to 185.199.108.153, .109.153, .110.153, .111.153 and a `CNAME` for `www` to `curvyo.github.io`; then enable Pages and "Enforce HTTPS" in the repository settings.
