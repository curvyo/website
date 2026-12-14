# Curvyo website

Static product website for [Curvyo](https://github.com/curvyo/curvyo): one vector app to draw, prepare and produce work on laser cutters, cutting plotters, embroidery machines and CNC mills.

Plain HTML and CSS; the docs and specs pages are generated from Markdown by stdlib Python scripts (`tools/build.sh`). No framework, two tiny scripts (the light/dark switch, and a search box on the specs list that is optional), no external fonts, CDNs or trackers.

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
specs/                snapshot of the product's feature specs: one <id>-<slug>.md per product folder specs/<id>-<slug>/specification.md (nothing else of those folders)
specs/SOURCE.txt     the product commit the specs snapshot comes from, and the folders that had no specification.md
tools/sync-docs.sh    re-copies docs/ from a product checkout
tools/sync-specs.sh   re-copies the specification.md of every spec folder from a product checkout
machines/             snapshot of the machine database (entries, scripts/lightburn.py, SCHEMA.md, LICENSE; CC0 1.0)
machines/SOURCE.txt   the machine-database commit the snapshot comes from
tools/sync-machines.sh re-copies machines/ from a machine-database checkout
tools/build-machines.py builds _site/machines/: the list page, every entry as TOML, per laser and for all lasers a LightBurn 2 .lbzip and a LightBurn 1.x .lbdev
tools/build.sh        builds _site/: copies the pages and assets, generates the docs
tools/build-docs.py   renders docs/**/*.md to _site/docs/**/*.html (stdlib only): docs index, navigation, table of contents, heading anchors
tools/docs.css        styles of the generated docs pages (published as docs/docs.css)
tools/build-specs.py  renders specs/*.md to _site/specs/*.html and the index (stdlib only; imports the renderer and page chrome of build-docs.py): state from the Status line, badges, state filter, link rewriting, removal of personal data
tools/specs.css       styles of the specs pages (published as specs/specs.css)
tools/specs.js        optional text search on the specs list (published as specs/specs.js)
tools/check.sh        builds, then checks every generated page: lang, title, description, viewport, ids, links, anchors, image alt text and size attributes
assets/fonts/         Inter variable font, Latin subset (woff2, self-hosted, SIL OFL 1.1: Inter-OFL.txt)
assets/screens/       editor screenshots (WebP) and, in source/, the demo documents
```

Design: Swiss minimal. Paper off-white and near-black with one accent colour, `#2F6FEE`, the brand accent of the product's `docs/design-system.md`. The accent is used for fills and graphics; text links use a darker shade of the same hue (and a lighter one in dark mode) to keep AA contrast. Type is Inter (self-hosted, `font-display: swap`, system fonts as fallback) with one heading scale; hairline rules and plain white cards, one editorial dark band (Why Curvyo), screenshots in a device-free frame with a soft shadow. The site makes no third-party requests.

## Content rules

- Claim only what a Done spec of the product repository delivers. Planned work appears at most as one line, marked as planned.
- Specs are published as working documents, with their state and the raw `Status:` line. The specs index says that only Done specs describe built features and that Draft, Ready and Partly done specs are plans, not promises. Never describe a spec that is not Done as a feature on the pages of the site.
- Spec text is scanned when it is built: example person names are replaced, email addresses, absolute home paths and secret-like lines are removed (`scrub` in `tools/build-specs.py`; it prints what it changed). Add a rule there when a new kind of personal data shows up.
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

## Sync the specs

```sh
tools/sync-specs.sh /path/to/curvyo            # from origin/main of that checkout (default path: ../curvyo)
tools/sync-specs.sh /path/to/curvyo some-ref   # or from another ref
```

Like the docs sync it only reads the product checkout (`git archive`). For every folder `specs/<id>-<slug>/` it copies `specification.md` to `specs/<id>-<slug>.md` (not adrs, plans, UX notes, spikes or fixtures; folders without `specification.md` are skipped) and writes `specs/SOURCE.txt` with the source commit. Review `git diff --stat`, check the report of `tools/build-specs.py` (unmapped statuses, redactions, link notes) and commit.

State of a spec, derived from its `Status:` line: starts with `Done` is Done (`Done except ...` is Partly done); starts with `In progress`, `Ready` or `Draft` is that state; any other line that mentions `Done` (`Slice 1 Done`, `Part A Done`, `Stage 1 Done`) is Partly done; anything else is Draft and listed as unmapped in the build output. Links to other specs (Markdown links, and code spans such as `0112` or `specs/0049-.../`) point to the generated page; links to files that are not published (adrs.md, plan.md, source files, docs/) go to the product repository on GitHub; an anchor that does not exist is dropped.

## Sync the machine database

```sh
tools/sync-machines.sh /path/to/machine-database            # from origin/main of that checkout (default path: ../machine-database)
tools/sync-machines.sh /path/to/machine-database some-ref   # or from another ref
```

Copies `data/machines/*.toml`, `scripts/lightburn.py`, `SCHEMA.md` and `LICENSE` into `machines/` and writes
`machines/SOURCE.txt`. The build writes the LightBurn bundles with that copied `lightburn.py`, so the downloads always
match the database snapshot. Review `git diff --stat` and commit.

## Check

```sh
tools/check.sh
```

Needs only `sh` and `python3`. It runs `tools/build.sh` first and checks the generated `_site/`, docs and specs pages alike (the docs build itself fails on a Markdown link that points nowhere in the snapshot; links to product files outside `docs/` become GitHub links). Run it before every commit.

## Build

```sh
tools/build.sh   # -> _site/ ; then: python3 -m http.server 8000 -d _site
```

Docs rendering: tables and code scroll inside their box; relative `.md` links become `.html`; files that `sync-docs.sh` withheld (listed in `docs/SOURCE.txt`) link to the product repository.

## Deploy

The site is plain files: copy the repository root (without `.git` and `tools/`) to any static host, or serve it with any web server. No hosting has been chosen.

## Licence

AGPL-3.0-or-later, same as the product (product ADR 0006); see `LICENSE`. The Markdown files under `docs/` and `specs/` (and the pages generated from them) are a copy of the product repository's documents. `machines/` and the files generated from it are a copy of the machine database, CC0 1.0 (`machines/LICENSE`).

## Hosting

GitHub Actions deploys to GitHub Pages on every push to `main` (`.github/workflows/pages.yml`: `tools/check.sh`, then `tools/build.sh` into `_site/`); custom domain `curvyo.org` (`CNAME`). DNS: `A` records for the apex to 185.199.108.153, .109.153, .110.153, .111.153 and a `CNAME` for `www` to `curvyo.github.io`; then enable Pages and "Enforce HTTPS" in the repository settings.
