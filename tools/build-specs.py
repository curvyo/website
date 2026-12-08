#!/usr/bin/env python3
"""Generates the published feature specs (specs/**.html) from the Markdown snapshot in specs/ (stdlib only).

Usage: python3 -I tools/build-specs.py <site-root>   (tools/build.sh calls it with _site)

Reads specs/<id>-<slug>.md (one specification.md per product spec folder, see tools/sync-specs.sh) and writes
<site-root>/specs/<id>-<slug>.html plus an index with state badges, specs.css and specs.js. The Markdown renderer,
page chrome and styling are those of tools/build-docs.py (imported, not copied). Each spec's state is derived from
its "Status:" line (derive_state). Personal data is removed before rendering (scrub). Links between specs become
links between the generated pages; links to files that are not published (adrs.md, plan.md, source files, docs/)
become links to the product repository on GitHub. A link anchor that does not exist is dropped, never left broken.
"""
import importlib.util
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "specs")

_spec = importlib.util.spec_from_file_location("build_docs", os.path.join(HERE, "build-docs.py"))
bd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bd)
esc = bd.esc
REPO = bd.REPO

# ---------------------------------------------------------------- state

# Order of the groups on the index: (state, slug, blurb).
STATES = [
    ("In progress", "in-progress", "Being built now. Some slices may be built, the spec as a whole is not."),
    ("Ready", "ready", "Fully specified and waiting to be built. A plan, not a promise: it can change or be dropped."),
    ("Partly done", "partly-done", "Some slices or parts are built, others are not. The status line of each spec says which."),
    ("Draft", "draft", "Ideas and sketches that are not ready to build. A plan, not a promise: they can change or be dropped."),
    ("Done", "done", "Built and merged. Each spec records what was specified; a later spec may amend it."),
]
SLUG = {name: slug for name, slug, _ in STATES}
STATE_NOTE = {
    "In progress": "Being built; not finished as a whole.",
    "Ready": "A plan, not a promise: specified, not built.",
    "Partly done": "Some slices or parts are built, others are not (see the status line).",
    "Draft": "A plan, not a promise: a draft that may change or be dropped.",
    "Done": "Built. This text records what was specified; later specs may amend it.",
}


def derive_state(status):
    """Returns (state, mapped): the state of a spec from its Status line, and False when the line fitted no rule."""
    s = re.sub(r"^[\s*_]+", "", status)
    if re.match(r"Done\b", s):
        # "Done except two criteria" still has built-but-open work: shown as partly done, not as done.
        return ("Partly done", True) if re.match(r"Done,? except\b", s) else ("Done", True)
    for key in ("In progress", "Ready", "Draft"):
        if s.startswith(key):
            return key, True
    if re.search(r"\bDone\b", s):
        return "Partly done", True   # "Slice 1 Done", "Part A Done", "Stage 1 Done", "Slices 1 to 4 Done" ...
    return "Draft", False


# ---------------------------------------------------------------- content safety

# Example persons in UI strings of the specs; the first one is the customer's own first name.
NAMES = [(re.compile(r"\bMarc\b"), "Alex"), (re.compile(r"\bLena\b"), "Sam")]
EMAIL_RE = re.compile(r"\b[\w.+-]+@(?!example\.)[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b")
PATH_RE = re.compile(r"(?:/home/|/Users/|/tmp/claude|[A-Za-z]:\\Users\\)[^\s`'\")]*")
SECRET_RE = re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|\bsk-[A-Za-z0-9]{20,}")


def scrub(text, folder, findings):
    """Removes personal data from the text of one spec; every change is appended to findings as (folder, kind, count)."""
    out = []
    for line in text.split("\n"):
        if SECRET_RE.search(line):
            findings.append((folder, "line with a secret-like string dropped", 1))
            continue
        for rx, repl, kind in ([(rx, r, f"name {rx.pattern.strip(chr(92) + 'b')} replaced by {r}") for rx, r in NAMES]
                               + [(EMAIL_RE, "<email removed>", "email address removed"), (PATH_RE, "<path removed>", "absolute path removed")]):
            line, n = rx.subn(repl, line)
            if n:
                findings.append((folder, kind, n))
        out.append(line)
    return "\n".join(out)


# ---------------------------------------------------------------- links

SPEC_REF = re.compile(r"^(?:specs/)?([0-9a-z]{4})(?:-[a-z0-9-]+)?(/specification\.md|/)?$")


class SpecCtx(bd.Ctx):
    """Link resolver for one spec: other specs become their generated page, everything else goes to the product repository."""

    def __init__(self, folder, known):
        super().__init__(folder, known)
        self.ids = {k.split("-")[0]: k for k in known}

    def resolve(self, url):
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url) or url.startswith("//"):
            return url
        path, _, frag = url.partition("#")
        f = "#" + frag if frag else ""
        if not path:
            self.links.append((self.src_rel, frag))
            return "#" + frag
        is_dir = path.endswith("/")
        joined = os.path.normpath(os.path.join("specs", self.src_rel, path.split("?")[0])).replace(os.sep, "/")
        if joined == ".." or joined.startswith("../"):
            self.errors.append(f"{self.src_rel}: link leaves the repository: {url}")
            return "#"
        m = re.match(r"^specs/([^/]+)(?:/specification\.md|/)?$", joined)
        if m and m.group(1) in self.known:
            if frag:
                self.links.append((m.group(1), frag))
            return "@@SPEC:" + m.group(1) + f
        return f"{REPO}/{'tree' if is_dir else 'blob'}/main/{joined}{f}"

    def code_span(self, body):
        """`0112`, `0112-slug` and `specs/0112-slug/` (also with /specification.md) link to that spec's page."""
        m = SPEC_REF.match(body.strip())
        if m and m.group(1) in self.ids:
            target = self.ids[m.group(1)]
            return f'<a class="specref" href="@@SPEC:{target}"><code>{esc(body, quote=False)}</code></a>'
        return super().code_span(body)


def unwrap_nested(body):
    """A spec reference inside an explicit link would nest two anchors: keep the outer link, drop the inner one."""
    def fix(m):
        inner = re.sub(r'<a class="specref" href="[^"]*">(.*?)</a>', r"\1", m.group(2), flags=re.S)
        return m.group(1) + inner + "</a>"
    return re.sub(r'(<a (?!class="specref")[^>]*>)(.*?)</a>', fix, body, flags=re.S)


# ---------------------------------------------------------------- parsing one spec

META_LINE = re.compile(r"^[A-Z][A-Za-z ]{1,24}:(\s|$)")


def split_spec(text):
    """Returns (title, status, body_lines): the first H1, the Status header (with continuation lines) and the rest."""
    lines = text.replace("\t", "    ").split("\n")
    title = None
    status = None
    out = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if title is None and re.match(r"^#\s+\S", l):
            title = re.sub(r"[`*]", "", l[1:]).strip()
            i += 1
            continue
        m = re.match(r"^\**Status:?\**:?\s*(.*)$", l)
        if status is None and m and i < 20:
            parts = [m.group(1)]
            i += 1
            while i < len(lines) and lines[i].strip() and not META_LINE.match(lines[i]):
                parts.append(lines[i].strip())
                i += 1
            status = " ".join(parts).strip()
            continue
        out.append(l)
        i += 1
    return title, status, out


def summary_of(lines, limit=230):
    """One line for the index: the first paragraph under 'User value' (or the first paragraph), plain text, shortened."""
    start = 0
    for k, l in enumerate(lines):
        if re.match(r"^##\s+User value\b", l):
            start = k + 1
            break
    para = []
    for l in lines[start:]:
        if not l.strip():
            if para:
                break
            continue
        if re.match(r"^(#|\||```|>|[-*] |\d+[.)] |[A-Z][A-Za-z ]{1,24}:\s)", l) and not para:
            if l.startswith("#") and start:
                break
            continue
        para.append(l.strip())
    s = " ".join(para)
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[`*_]|\\(?=[^\w\s])", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;:-") + "..."
    return s


# ---------------------------------------------------------------- pages

def badge(state):
    return f'<span class="badge st-{SLUG[state]}">{esc(state)}</span>'


def main():
    site = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_site"))
    out = os.path.join(site, "specs")
    files = sorted(f for f in os.listdir(SRC) if f.endswith(".md") and f != "README.md")
    known = {f[:-3] for f in files}
    source = open(os.path.join(SRC, "SOURCE.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(SRC, "SOURCE.txt")) else ""
    m = re.search(r"commit: (\w+)", source)
    sha = m.group(1) if m else ""

    findings, warnings, unmapped = [], [], []
    specs = {}    # folder -> dict
    rendered = {}
    os.makedirs(out, exist_ok=True)

    for f in files:
        folder = f[:-3]
        text = scrub(open(os.path.join(SRC, f), encoding="utf-8").read(), folder, findings)
        title, status, lines = split_spec(text)
        title = title or folder
        status = status or ""
        state, mapped = derive_state(status)
        if not mapped:
            unmapped.append((folder, status))
        ctx = SpecCtx(folder, known)
        h1 = bd.github_slug(title) or "title"
        ctx.used_ids.add(h1)
        body = bd.parse_blocks(lines, ctx)
        body = unwrap_nested(body)
        specs[folder] = dict(folder=folder, id=folder.split("-")[0], title=title, status=status, state=state,
                             summary=summary_of(lines), body=body, ctx=ctx, h1=h1)
        specs[folder]["ids"] = {h[2] for h in ctx.headings} | {h1}
        if len(specs) % 40 == 0:
            print(f"specs: rendered {len(specs)} of {len(files)}", flush=True)

    # resolve markers and anchors now that every page's ids are known
    for s in specs.values():
        ctx, folder = s["ctx"], s["folder"]

        def spec_href(mm):
            target, frag = mm.group(1), mm.group(2) or ""
            if frag and frag[1:] not in specs[target]["ids"] and frag != "#top":
                warnings.append(f"{folder}: anchor {frag} not in {target}: link goes to the page")
                frag = ""
            return f"{target}.html{frag}"
        s["body"] = re.sub(r"@@SPEC:([^\"#]+)(#[^\"]*)?", spec_href, s["body"])

        def local_anchor(mm):
            if mm.group(1) in s["ids"] or mm.group(1) == "top":
                return mm.group(0)
            warnings.append(f"{folder}: link to missing anchor #{mm.group(1)} shown as text")
            return mm.group(3)
        s["body"] = re.sub(r'<a href="#([^"]+)"([^>]*)>(.*?)</a>', local_anchor, s["body"], flags=re.S)
        warnings += ctx.errors

    head_extra = '<link rel="stylesheet" href="specs.css">\n'
    counts = {n: 0 for n, _, _ in STATES}
    for s in specs.values():
        counts[s["state"]] += 1

    for s in specs.values():
        ctx = s["ctx"]
        src = f"{REPO}/blob/{sha or 'main'}/specs/{s['folder']}/specification.md"
        toc = [h for h in ctx.headings if 2 <= h[0] <= 3 and h[2] in s["ids"]]
        toc_html = ""
        if len(toc) >= 3:
            lis = "\n".join(f'<li class="l{h[0]}"><a href="#{h[2]}">{esc(h[1])}</a></li>' for h in toc)
            toc_html = f'<aside class="page-toc" id="page-toc" aria-label="On this page"><details open><summary>On this page</summary><ol>\n{lis}\n</ol></details></aside>\n'
        status_html = ""
        if s["status"]:
            raw = bd.inline(s["status"], SpecCtx(s["folder"], known))
            raw = re.sub(r"@@SPEC:([^\"#]+)(#[^\"]*)?", lambda mm: f"{mm.group(1)}.html", raw)
            raw = re.sub(r'<a href="#[^"]*"[^>]*>(.*?)</a>', r"\1", unwrap_nested(raw), flags=re.S)
            if len(s["status"]) > 420:
                short = esc(bd.plain(raw, 200), quote=False)
                status_html = f'<details class="spec-status-raw"><summary>{short}</summary><p>{raw}</p></details>'
            else:
                status_html = f'<p class="spec-status-raw">{raw}</p>'
        head = (f'<nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Specs</a> <span aria-hidden="true">/</span> {esc(s["state"])}</nav>\n'
                f'<h1 id="{s["h1"]}">{esc(s["title"])}<a class="anchor" href="#{s["h1"]}" aria-label="Link to this section">#</a></h1>\n'
                f'<div class="spec-box" id="spec-status">\n'
                f'<p class="spec-box-head">{badge(s["state"])} <span class="spec-id">{esc(s["id"])}</span> <span class="spec-state-note">{esc(STATE_NOTE[s["state"]])}</span></p>\n'
                f'<p class="spec-box-label">Status line as written in the spec</p>\n{status_html or "<p>The spec has no status line.</p>"}\n</div>')
        foot = (f'<p class="doc-source">Working document: a copy of <a href="{src}">specs/{esc(s["folder"])}/specification.md</a>'
                f'{(" at commit <code>" + esc(sha[:9]) + "</code>") if sha else ""}. Names of example users and personal data are removed. '
                f'The product repository is the source of truth. <a href="index.html">All specs</a>.</p>')
        desc = (s["summary"] or s["title"])[:200]
        full = bd.page("../", f"{s['title']} - Curvyo specs", f"{s['state']}: {desc}", head + "\n" + s["body"] + "\n" + foot, "", toc_html,
                       current_nav="specs", layout_extra=" spec-layout", head_extra=head_extra)
        with open(os.path.join(out, s["folder"] + ".html"), "w", encoding="utf-8") as fh:
            fh.write(full)
        rendered[s["folder"]] = True

    # index
    radios, groups = [], []
    radios.append(f'<input type="radio" name="spec-state" id="f-all" checked><label for="f-all">All <span class="count">{len(specs)}</span></label>')
    for name, slug, blurb in STATES:
        items = sorted((s for s in specs.values() if s["state"] == name), key=lambda s: s["folder"])
        if not items:
            continue
        radios.append(f'<input type="radio" name="spec-state" id="f-{slug}"><label for="f-{slug}">{esc(name)} <span class="count">{len(items)}</span></label>')
        li = []
        for s in items:
            data = esc(f"{s['title']} {s['id']} {s['summary']}".lower())
            li.append(f'<li class="spec-item" data-text="{data}"><a class="spec-title" href="{s["folder"]}.html">{esc(s["title"])}</a>\n'
                      f'<p class="spec-line">{badge(name)} <span class="spec-id">{esc(s["id"])}</span></p>\n'
                      f'<p class="spec-sum">{esc(s["summary"])}</p></li>')
        groups.append(f'<section class="spec-group" data-state="{slug}" aria-labelledby="g-{slug}"><h2 id="g-{slug}">{esc(name)} <span class="count">{len(items)}</span></h2>\n'
                      f'<p class="spec-blurb">{esc(blurb)}</p>\n<ul class="spec-list">\n' + "\n".join(li) + "\n</ul></section>")
    snap = f" at commit <code>{esc(sha[:9])}</code>" if sha else ""
    summary_counts = ", ".join(f"{counts[n]} {n.lower()}" for n, _, _ in STATES if counts[n])
    body = (f'<h1>Specs</h1>\n<p class="lead">What Curvyo is built from: one spec per feature, with its acceptance criteria and its status.</p>\n'
            f'<div class="note spec-intro"><p><strong>These are working documents, published as they are.</strong> They are written before the work, '
            f'changed while it is built, and they quote the customer\'s decisions and open questions. <strong>Only a spec marked Done describes something that is built.</strong> '
            f'Draft and Ready specs are plans, not promises: they can change, be reordered or be dropped. Partly done means some slices are built and others are not.</p>\n'
            f'<p>The state is read from the "Status:" line of each spec; that line is shown on the spec page as written. '
            f'{len(specs)} specs ({esc(summary_counts)}), a snapshot of the product repository{snap}. See <a href="SOURCE.html">the snapshot source</a>.</p></div>\n'
            f'<div class="spec-filter" role="radiogroup" aria-label="Show specs by state">\n' + "\n".join(radios) + "\n"
            f'<div class="spec-search" id="spec-search" hidden><label for="spec-q">Search titles and summaries</label><input type="search" id="spec-q" autocomplete="off"> '
            f'<span id="spec-count" role="status" aria-live="polite"></span></div>\n'
            f'<div class="spec-groups">\n' + "\n".join(groups) + "\n</div>\n</div>")
    full = bd.page("../", "Specs - Curvyo", "Curvyo feature specs: working documents with their status. Only Done specs describe built features; Draft and Ready are plans.",
                   body, "", "", current_nav="specs", index_layout=True, layout_extra=" spec-index",
                   head_extra=head_extra + '<script src="specs.js" defer></script>\n')
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(full)

    # snapshot source page
    src_title = "Snapshot source"
    src_html = (f'<nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Specs</a></nav>\n<h1 id="snapshot-source">{src_title}</h1>\n'
                f'<pre tabindex="0"><code>{esc(source, quote=False)}</code></pre>')
    with open(os.path.join(out, "SOURCE.html"), "w", encoding="utf-8") as fh:
        fh.write(bd.page("../", f"{src_title} - Curvyo specs", "Where this copy of the specs comes from.", src_html, "", "",
                         current_nav="specs", index_layout=True, layout_extra=" spec-index", head_extra=head_extra))

    for name in ("specs.css", "specs.js"):
        with open(os.path.join(HERE, name), encoding="utf-8") as fh, open(os.path.join(out, name), "w", encoding="utf-8") as fo:
            fo.write(fh.read())

    # report (the lead reads this; it also goes into the PR description)
    print(f"specs: {len(specs)} specs + index generated into {out}")
    print("specs per state: " + ", ".join(f"{n} {counts[n]}" for n, _, _ in STATES))
    for folder, st in unmapped:
        print(f"UNMAPPED status (shown as Draft): {folder}: {st[:100]}")
    agg = {}
    for folder, kind, n in findings:
        agg.setdefault(kind, []).append((folder, n))
    for kind, rows in agg.items():
        print(f"REDACTED {kind}: {sum(n for _, n in rows)} in {', '.join(sorted({f for f, _ in rows}))}")
    if warnings:
        print(f"specs: {len(warnings)} link note(s), links kept working (anchor dropped or shown as text):")
        for w in sorted(set(warnings))[:60]:
            print("  " + w)


if __name__ == "__main__":
    main()
