#!/usr/bin/env python3
"""Generates the HTML documentation (docs/**.html) from the Markdown snapshot in docs/ (stdlib only).

Usage: python3 -I tools/build-docs.py <site-root>   (tools/build.sh calls it with _site)

Reads docs/**/*.md and docs/**/*.txt, writes <site-root>/docs/**/*.html plus docs.css, with the site header and
footer, a docs navigation, a table of contents and heading anchors. The build fails (exit 1) on a link that
points nowhere in the snapshot or on a missing anchor. Links that leave docs/ go to the product repository.
"""
import html
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.path.join(ROOT, "docs")
REPO = "https://github.com/curvyo/curvyo"
# Files of the product repository that the snapshot carries under another name (path in the product repo -> docs/ path).
RENAMED = {"README.md": "product-readme.md"}
# Markdown whose relative links are relative to the product repository root, not to docs/.
ROOT_BASED = {"product-readme.md"}

esc = html.escape
# Product files that sync-docs.sh withheld (listed in docs/SOURCE.txt): links to them go to the product repository.
WITHHELD = set()


# ---------------------------------------------------------------- inline

class Ctx:
    """Per-page state: link resolver, collected headings and ids."""

    def __init__(self, src_rel, known):
        self.src_rel = src_rel          # path of the source file relative to docs/
        self.known = known              # set of docs-relative source paths
        self.errors = []                # (message)
        self.links = []                 # (target docs path, fragment) of local links
        self.headings = []              # (level, text, id)
        self.used_ids = {"main", "page-toc", "docs-nav", "content"}
        self.stash = []

    def code_span(self, body):
        """HTML of one code span (the specs build links spec ids here)."""
        return "<code>" + esc(body, quote=False) + "</code>"

    def hold(self, s):
        self.stash.append(s)
        return "\x00%d\x00" % (len(self.stash) - 1)

    def restore(self, s):
        while "\x00" in s:
            s2 = re.sub(r"\x00(\d+)\x00", lambda m: self.stash[int(m.group(1))], s)
            if s2 == s:
                break
            s = s2
        return s

    # -- link resolution
    def resolve(self, url):
        """Returns the href for a Markdown link target, relative to the generated page, and records local links."""
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url) or url.startswith("//"):
            return url
        path, _, frag = url.partition("#")
        if not path:
            self.links.append((self.src_rel, frag))
            return "#" + frag
        here = os.path.dirname(self.src_rel)
        base = "" if self.src_rel in ROOT_BASED else "docs"
        joined = os.path.normpath(os.path.join(base, here, path.split("?")[0]))
        is_dir = path.endswith("/")
        joined = joined.replace(os.sep, "/")
        if joined == ".." or joined.startswith("../"):
            self.errors.append(f"{self.src_rel}: link leaves the repository: {url}")
            return url
        if joined in RENAMED:
            joined = "docs/" + RENAMED[joined]
        if joined.startswith("docs/") or joined == "docs":
            rel = joined[5:]
            cand = [rel]
            if is_dir or rel == "" or os.path.isdir(os.path.join(SRC, rel)):
                cand = [rel.rstrip("/") + "/index.md" if rel else "index.md"]
            for c in cand:
                c = c.lstrip("/")
                if c in self.known:
                    self.links.append((c, frag))
                    return "@@DOC:" + c + ("#" + frag if frag else "")
            if joined in WITHHELD:
                return f"{REPO}/blob/main/{joined}" + ("#" + frag if frag else "")
            self.errors.append(f"{self.src_rel}: link to a file that is not in the docs snapshot: {url}")
            return url
        suffix = "tree" if is_dir else "blob"
        return f"{REPO}/{suffix}/main/{joined.rstrip('/')}" + ("#" + frag if frag else "")


LINK_RE = re.compile(r'\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(\s*(<[^>]*>|[^()\s]*(?:\([^()]*\)[^()\s]*)*)(?:\s+"([^"]*)")?\s*\)')


def inline(text, ctx):
    s = _inline(text, ctx)
    return ctx.restore(s)


def _inline(text, ctx):
    # code spans
    def code(m):
        body = m.group(2).replace("\n", " ")
        if body.startswith(" ") and body.endswith(" ") and body.strip():
            body = body[1:-1]
        return ctx.hold(ctx.code_span(body))
    text = re.sub(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", code, text, flags=re.S)
    # backslash escapes
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|<>~])", lambda m: ctx.hold(esc(m.group(1), quote=False)), text)
    # autolinks
    text = re.sub(r"<(https?://[^>\s]+)>", lambda m: ctx.hold(f'<a href="{esc(m.group(1))}">{esc(m.group(1), quote=False)}</a>'), text)

    # images
    def image(m):
        alt = re.sub(r"\x00(\d+)\x00", lambda k: re.sub(r"<[^>]+>", "", ctx.stash[int(k.group(1))]), m.group(1))
        src = m.group(2).strip("<>")
        return ctx.hold(f'<img src="{esc(ctx.resolve(src))}" alt="{esc(alt)}" loading="lazy">')
    text = re.sub(r"!\[([^\]]*)\]\(\s*(<[^>]*>|[^()\s]*)(?:\s+\"[^\"]*\")?\s*\)", image, text)

    # links
    def link(m):
        label, url, title = m.group(1), m.group(2).strip("<>"), m.group(3)
        href = ctx.resolve(url)
        t = f' title="{esc(title)}"' if title else ""
        return ctx.hold(f'<a href="{esc(href)}"{t}>{_inline(label, ctx)}</a>')
    text = LINK_RE.sub(link, text)
    # bare URLs
    def bare(m):
        u = m.group(0)
        tail = ""
        while u and u[-1] in ".,;:!?":
            tail = u[-1] + tail
            u = u[:-1]
        return ctx.hold(f'<a href="{esc(u)}">{esc(u, quote=False)}</a>') + tail
    text = re.sub(r"(?<![\w\"=/])https?://[^\s<>\x00)\]]+", bare, text)
    text = esc(text, quote=False)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text, flags=re.S)
    text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", text, flags=re.S)
    text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", text, flags=re.S)
    text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>", text, flags=re.S)
    text = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", text, flags=re.S)
    text = re.sub(r"(?: {2,}|\\)\n", "<br>\n", text)
    return text


# ---------------------------------------------------------------- blocks

FENCE_RE = re.compile(r"^( *)(`{3,}|~{3,})\s*([^\s`]*)[^`]*$")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
HR_RE = re.compile(r"^ {0,3}([-*_])(?: *\1){2,}\s*$")
LIST_RE = re.compile(r"^( *)([-*+]|\d{1,9}[.)])( +)(\S.*)$")
QUOTE_RE = re.compile(r"^ {0,3}>")
DELIM_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def github_slug(text):
    t = text.strip().lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def starts_block(lines, i):
    l = lines[i]
    if FENCE_RE.match(l) or HEADING_RE.match(l) or HR_RE.match(l) or QUOTE_RE.match(l):
        return True
    m = LIST_RE.match(l)
    if m and indent_of(l) < 4 and (not m.group(2)[0].isdigit() or m.group(2).startswith("1")):
        return True
    if "|" in l and i + 1 < len(lines) and "|" in lines[i + 1] and DELIM_RE.match(lines[i + 1]) and len(split_row(l)) == len(split_row(lines[i + 1])):
        return True
    return False


def parse_blocks(lines, ctx, tight=False):
    out = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        m = FENCE_RE.match(line)
        if m:
            ind, fence, lang = len(m.group(1)), m.group(2), m.group(3)
            body = []
            i += 1
            while i < n:
                s = lines[i].strip()
                if s and set(s) == {fence[0]} and len(s) >= len(fence):
                    i += 1
                    break
                body.append(lines[i][min(ind, indent_of(lines[i])):])
                i += 1
            cls = f' class="language-{esc(lang)}"' if lang else ""
            out.append(f'<pre tabindex="0"><code{cls}>' + esc("\n".join(body), quote=False) + "\n</code></pre>")
            continue
        m = HEADING_RE.match(line)
        if m:
            level = len(m.group(1))
            body = inline(m.group(2), ctx)
            plain = html.unescape(re.sub(r"<[^>]+>", "", body))
            base = github_slug(plain) or "section"
            hid, k = base, 0
            while hid in ctx.used_ids:
                k += 1
                hid = f"{base}-{k}"
            ctx.used_ids.add(hid)
            ctx.headings.append((level, plain, hid))
            out.append(f'<h{level} id="{hid}">{body}<a class="anchor" href="#{hid}" aria-label="Link to this section">#</a></h{level}>')
            i += 1
            continue
        if HR_RE.match(line):
            out.append("<hr>")
            i += 1
            continue
        if QUOTE_RE.match(line):
            q = []
            while i < n and lines[i].strip():
                if QUOTE_RE.match(lines[i]):
                    q.append(re.sub(r"^ {0,3}> ?", "", lines[i]))
                elif q and q[-1].strip() and not starts_block(lines, i):
                    q.append(lines[i].strip())
                else:
                    break
                i += 1
            out.append("<blockquote>\n" + parse_blocks(q, ctx) + "\n</blockquote>")
            continue
        if "|" in line and i + 1 < n and "|" in lines[i + 1] and DELIM_RE.match(lines[i + 1]) and len(split_row(line)) == len(split_row(lines[i + 1])):
            head = split_row(line)
            aligns = []
            for c in split_row(lines[i + 1]):
                aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left" if c.startswith(":") else "")
            i += 2
            rows = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(split_row(lines[i]))
                i += 1

            def cell(tag, text, a):
                st = f' style="text-align:{a}"' if a else ""
                sc = ' scope="col"' if tag == "th" else ""
                return f"<{tag}{sc}{st}>{inline(text, ctx)}</{tag}>"
            t = ["<div class=\"table-wrap\" role=\"region\" aria-label=\"Table\" tabindex=\"0\">", "<table>", "<thead><tr>" + "".join(cell("th", c, aligns[k]) for k, c in enumerate(head)) + "</tr></thead>", "<tbody>"]
            for r in rows:
                r = (r + [""] * len(head))[:len(head)]
                t.append("<tr>" + "".join(cell("td", c, aligns[k]) for k, c in enumerate(r)) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("\n".join(t))
            continue
        m = LIST_RE.match(line)
        if m and indent_of(line) < 4:
            html_list, i = parse_list(lines, i, ctx)
            out.append(html_list)
            continue
        # paragraph
        p = [line]
        i += 1
        while i < n and lines[i].strip() and not starts_block(lines, i):
            p.append(lines[i])
            i += 1
        text = "\n".join(l.lstrip() for l in p).rstrip()
        body = inline(text, ctx)
        out.append(body if tight else f"<p>{body}</p>")
    return "\n".join(out)


def parse_list(lines, i, ctx):
    n = len(lines)
    m = LIST_RE.match(lines[i])
    base = len(m.group(1))
    ordered = m.group(2)[0].isdigit()
    start = int(re.match(r"\d+", m.group(2)).group(0)) if ordered else None
    items = []
    loose = False
    while i < n:
        m = LIST_RE.match(lines[i])
        if not m or indent_of(lines[i]) != base or m.group(2)[0].isdigit() != ordered:
            break
        spaces = len(m.group(3))
        content_indent = base + len(m.group(2)) + (spaces if spaces <= 4 else 1)
        item = [m.group(4)]
        has_blank = False
        in_fence = None
        j = i + 1
        while j < n:
            l = lines[j]
            if in_fence:
                item.append(l[min(content_indent, indent_of(l)):])
                s = l.strip()
                if s and set(s) == {in_fence[0]} and len(s) >= len(in_fence):
                    in_fence = None
                j += 1
                continue
            if not l.strip():
                k = j + 1
                while k < n and not lines[k].strip():
                    k += 1
                if k < n and (indent_of(lines[k]) > base or (indent_of(lines[k]) == base and LIST_RE.match(lines[k]) and LIST_RE.match(lines[k]).group(2)[0].isdigit() == ordered)):
                    item.append("")
                    has_blank = True
                    j += 1
                    continue
                break
            ind = indent_of(l)
            if ind > base:
                item.append(l[min(ind, content_indent):])
                fm = FENCE_RE.match(item[-1])
                if fm:
                    in_fence = fm.group(2)
                j += 1
                continue
            lm = LIST_RE.match(l)
            if ind == base and lm and lm.group(2)[0].isdigit() == ordered:
                break
            if item[-1].strip() and not starts_block(lines, j):
                item.append(l.strip())
                j += 1
                continue
            break
        # blank between siblings -> loose
        next_is_item = j < n and indent_of(lines[j]) == base and LIST_RE.match(lines[j]) is not None
        if next_is_item and j > 0 and not lines[j - 1].strip():
            loose = True
        if has_blank:
            # blank lines inside an item outside code only count when they separate paragraphs
            pass
        items.append((item, has_blank))
        # skip blank lines between items
        while j < n and not lines[j].strip():
            j += 1
        i = j
        if not (i < n and indent_of(lines[i]) == base and LIST_RE.match(lines[i])):
            break
    tag = "ol" if ordered else "ul"
    attr = f' start="{start}"' if ordered and start not in (None, 1) else ""
    parts = []
    task_list = False
    for item, has_blank in items:
        first = item[0]
        box = ""
        tm = re.match(r"^\[( |x|X)\]\s+(.*)$", first)
        if tm:
            task_list = True
            checked = tm.group(1) != " "
            first = tm.group(2)
            box = '<input type="checkbox" disabled' + (" checked" if checked else "") + ' aria-label="' + ("done" if checked else "open") + '"> '
        sub = [first] + item[1:]
        body = parse_blocks(sub, ctx, tight=not loose and not has_blank)
        parts.append(f"<li>{box}{body}</li>")
    cls = ' class="task-list"' if task_list else ""
    return f"<{tag}{attr}{cls}>\n" + "\n".join(parts) + f"\n</{tag}>", i


# ---------------------------------------------------------------- site

def rel_href(from_html, to_html):
    return os.path.relpath(to_html, os.path.dirname(from_html) or ".").replace(os.sep, "/")


def doc_title(text, fallback):
    m = re.search(r"^#\s+(.*)$", text, re.M)
    if m:
        return re.sub(r"[`*_]", "", m.group(1)).strip()
    return fallback


def short_title(rel, title):
    if rel.startswith("adr/"):
        m = re.match(r"ADR\s+(\d+):\s*(.*)", title)
        if m:
            return f"{m.group(1)} {m.group(2)}"
    return title


def build_groups(entries):
    """entries: {rel_md: title}. Returns [(name, blurb, [rel])]."""
    used = set()

    def take(rels):
        rels = [r for r in rels if r in entries and r not in used]
        used.update(rels)
        return rels

    def folder(d):
        return sorted(r for r in entries if r.startswith(d + "/"))

    groups = []
    groups.append(("Guides", "How we build, test and run Curvyo.", take(folder("guides"))))
    adrs = [r for r in folder("adr") if r != "adr/index.md"]
    groups.append(("Architecture decisions", "Every decision with its context and consequences. Start with the index.", take(["adr/index.md"] + adrs)))
    groups.append(("Requirements", "What Curvyo must do, by area.", take(["requirements.md"])))
    groups.append(("Design system", "Colours, spacing, interaction rules and the catalogue of UI elements.", take(["design-system.md", "ui-elements.md"])))
    groups.append(("Playbooks", "How each role works.", take(folder("playbooks"))))
    groups.append(("Runbooks", "Procedures and test plans.", take(folder("runbooks"))))
    groups.append(("Spikes", "Time-boxed experiments and their findings.", take(folder("spikes"))))
    groups.append(("Third-party", "Notes on third-party code and assets, and licence texts.", take(folder("third-party") + ["third-party-assets.md"] + folder("licenses"))))
    pref = ["product-readme.md", "deploy-demo.md", "svg-import.md", "tracing-images.md", "importing-images.md", "reference-tools.md", "technical-debt.md"]
    groups.append(("Reference", "Product notes, imports, known debts and reviews. The product README is the one at the snapshot; its status list can be behind the feature list.",
                   take(pref + sorted(r for r in entries if "/" not in r and r != "SOURCE.txt"))))
    groups.append(("Snapshot", "Where this copy of the documentation comes from.", take(["SOURCE.txt"])))
    return [g for g in groups if g[2]]


def page(depth_to_root, title, description, body_html, nav_html, toc_html, current_nav="docs", index_layout=False, layout_extra="", head_extra=""):
    r = depth_to_root
    layout_cls = "docs-layout" + (" has-toc" if toc_html else "") + (" no-nav" if index_layout else "") + layout_extra
    cur_docs = ' aria-current="page"' if current_nav == "docs" else ""
    cur_specs = ' aria-current="page"' if current_nav == "specs" else ""
    cur_machines = ' aria-current="page"' if current_nav == "machines" else ""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="{r}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{r}style.css">
<script src="{r}assets/theme.js"></script>
<link rel="stylesheet" href="{r}docs/docs.css">
{head_extra}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap bar">
    <a class="brand" href="{r}index.html"><svg class="brand-mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path d="M5 22C5 8 27 8 27 22" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/><circle cx="5" cy="22" r="3" fill="currentColor"/><circle cx="27" cy="22" r="3" fill="currentColor"/></svg>Curvyo</a>
    <nav class="site-nav" aria-label="Main">
      <a href="{r}index.html">Home</a>
      <a href="{r}why.html">Why Curvyo</a>
      <a href="{r}features.html">Features</a>
      <a href="{r}docs/index.html"{cur_docs}>Documentation</a>
      <a href="{r}specs/index.html"{cur_specs}>Specs</a>
      <a href="{r}machines/index.html"{cur_machines}>Machines</a>
    </nav>
    <button class="theme-toggle" type="button" hidden aria-label="Switch colour theme"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle class="sun" cx="12" cy="12" r="4.2"/><path class="rays" d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5.3 5.3l1.7 1.7M17 17l1.7 1.7M18.7 5.3 17 7M7 17l-1.7 1.7"/><path class="moon" d="M20 14.2A8 8 0 0 1 9.8 4a8 8 0 1 0 10.2 10.2Z"/></svg></button>
  </div>
</header>
<div class="wrap {layout_cls}">
{nav_html}{toc_html}<main id="main" class="doc">
{body_html}
</main>
</div>
<footer class="site-footer">
  <div class="wrap foot">
    <div>
      <a class="brand" href="{r}index.html"><svg class="brand-mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path d="M5 22C5 8 27 8 27 22" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/><circle cx="5" cy="22" r="3" fill="currentColor"/><circle cx="27" cy="22" r="3" fill="currentColor"/></svg>Curvyo</a>
      <p>One vector app to draw, prepare and produce.</p>
    </div>
    <nav class="foot-nav" aria-label="Footer">
      <a href="{r}index.html">Home</a>
      <a href="{r}why.html">Why Curvyo</a>
      <a href="{r}features.html">Features</a>
      <a href="{r}docs/index.html">Documentation</a>
      <a href="{r}specs/index.html">Specs</a>
      <a href="{r}machines/index.html">Machines</a>
      <a href="https://github.com/curvyo/curvyo">Source code</a>
      <a href="{r}imprint.html">Imprint</a>
      <a href="{r}privacy.html">Privacy</a>
    </nav>
    <p class="foot-note">Free software, AGPL-3.0-or-later. This site makes no third-party requests and uses no trackers; its only scripts are the light/dark switch, on the specs list a filter and on the machines page the variant picker.</p>
  </div>
</footer>
</body>
</html>
'''


def plain(s, limit=200):
    s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    return s


def main():
    site = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_site"))
    out_docs = os.path.join(site, "docs")
    files = []
    for dp, dn, fn in os.walk(SRC):
        dn.sort()
        for f in sorted(fn):
            if f.endswith((".md", ".txt")):
                files.append(os.path.relpath(os.path.join(dp, f), SRC).replace(os.sep, "/"))
    known = set(files)
    texts = {r: open(os.path.join(SRC, r), encoding="utf-8").read() for r in files}
    titles = {}
    for r in files:
        if r.endswith(".md"):
            titles[r] = doc_title(texts[r], os.path.basename(r))
        else:
            titles[r] = {"SOURCE.txt": "Snapshot source"}.get(r, os.path.splitext(os.path.basename(r))[0] + " licence text")
    groups = build_groups(titles)
    group_of = {r: g[0] for g in groups for r in g[2]}
    source_sha = ""
    wh = texts.get("SOURCE.txt", "").split("withheld", 1)[-1]
    WITHHELD.update(re.findall(r"^\s+(docs/\S+)$", wh, re.M))
    m = re.search(r"commit: (\w+)", texts.get("SOURCE.txt", ""))
    if m:
        source_sha = m.group(1)

    def html_of(rel):
        return os.path.splitext(rel)[0] + ".html"

    def nav_for(rel):
        cur = html_of(rel)
        parts = ['<nav class="docs-nav" id="docs-nav" aria-label="Documentation">',
                 f'<p class="docs-nav-all"><a href="{rel_href(cur, "index.html")}">All documentation</a></p>']
        for name, _, rels in groups:
            opened = " open" if group_of.get(rel) == name else ""
            parts.append(f"<details{opened}><summary>{esc(name)} <span class=\"count\">{len(rels)}</span></summary><ul>")
            for r in rels:
                cur_attr = ' aria-current="page"' if r == rel else ""
                parts.append(f'<li><a href="{rel_href(cur, html_of(r))}"{cur_attr}>{esc(short_title(r, titles[r]))}</a></li>')
            parts.append("</ul></details>")
        parts.append("</nav>\n")
        return "\n".join(parts)

    errors = []
    anchors = {}   # rel -> set of ids
    pending = []   # (src, target, fragment)
    rendered = {}

    os.makedirs(out_docs, exist_ok=True)
    for rel in files:
        ctx = Ctx(rel, known)
        text = texts[rel]
        cur = html_of(rel)
        if rel.endswith(".txt"):
            body = f'<h1 id="{github_slug(titles[rel])}">{esc(titles[rel])}</h1>\n<pre tabindex="0"><code>{esc(text, quote=False)}</code></pre>'
            ctx.headings.append((1, titles[rel], github_slug(titles[rel])))
            ctx.used_ids.add(github_slug(titles[rel]))
            desc = f"{titles[rel]}, part of the Curvyo documentation snapshot."
        else:
            body = parse_blocks(text.replace("\t", "    ").split("\n"), ctx)
            first_p = re.search(r"<p>(.*?)</p>", body, re.S)
            desc = plain(first_p.group(1)) if first_p else ""
            if not desc:
                desc = f"{titles[rel]}, part of the Curvyo documentation."
        # resolve internal document markers
        def fix(m):
            target = m.group(1)
            frag = m.group(2) or ""
            return rel_href(cur, html_of(target)) + frag
        body = re.sub(r"@@DOC:([^\"#]+)(#[^\"]*)?", fix, body)
        errors += ctx.errors
        for tgt, frag in ctx.links:
            if frag:
                pending.append((rel, tgt, frag))
        anchors[rel] = {h[2] for h in ctx.headings}
        # breadcrumbs and source line
        r = rel_href(cur, "index.html")
        crumb = f'<nav class="crumbs" aria-label="Breadcrumb"><a href="{r}">Documentation</a> <span aria-hidden="true">/</span> {esc(group_of.get(rel, ""))}</nav>'
        github_path = "README.md" if rel == "product-readme.md" else "docs/" + rel
        src_line = ""
        if source_sha:
            src_line = (f'<p class="doc-source">Snapshot of <a href="{REPO}/blob/{source_sha}/{github_path}">{esc(github_path)}</a> '
                        f'at commit <code>{esc(source_sha[:9])}</code>. The product repository is the source of truth.</p>')
        toc = [h for h in ctx.headings if 2 <= h[0] <= 3]
        toc_html = ""
        if len(toc) >= 3:
            lis = "\n".join(f'<li class="l{h[0]}"><a href="#{h[2]}">{esc(h[1])}</a></li>' for h in toc)
            toc_html = f'<aside class="page-toc" id="page-toc" aria-label="On this page"><details open><summary>On this page</summary><ol>\n{lis}\n</ol></details></aside>\n'
        title = f"{titles[rel]} - Curvyo docs"
        full = page("../" * (cur.count("/") + 1), title, desc, crumb + "\n" + body + "\n" + src_line, nav_for(rel), toc_html)
        dest = os.path.join(out_docs, cur)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(full)
        rendered[rel] = True

    # index page
    cur = "index.html"
    blocks = []
    for name, blurb, rels in groups:
        gid = re.sub(r"[^a-z]+", "-", name.lower()).strip("-")
        items = "\n".join(
            f'<li><a href="{html_of(r)}">{esc(short_title(r, titles[r]))}</a> <span class="path">{esc(r)}</span></li>' for r in rels)
        blocks.append(f'<section class="doc-group" aria-labelledby="{gid}"><h2 id="{gid}">{esc(name)} <span class="count">{len(rels)}</span></h2>\n<p>{esc(blurb)}</p>\n<ul class="doc-list">\n{items}\n</ul></section>')
    snap = f" at commit <code>{esc(source_sha[:9])}</code>" if source_sha else ""
    body = (f'<h1>Documentation</h1>\n<p class="lead">How Curvyo is built, decided and run: guides, architecture decisions, requirements, the design system and the working playbooks.</p>\n'
            f'<p class="note">This is a snapshot of the product repository\'s <code>docs/</code> folder{snap}, rendered as pages. '
            f'Links to files outside <code>docs/</code>, such as specs and source code, lead to the product repository on GitHub. See <a href="SOURCE.html">the snapshot source</a>.</p>\n'
            + "\n".join(blocks))
    full = page("../", "Documentation - Curvyo",
                "Curvyo documentation: guides, architecture decisions, requirements, design system, playbooks, runbooks and reference.",
                body, "", "", index_layout=True)
    with open(os.path.join(out_docs, "index.html"), "w", encoding="utf-8") as f:
        f.write(full)

    # cross-page anchors
    for src, tgt, frag in pending:
        if tgt in anchors and frag not in anchors[tgt] and frag != "top":
            errors.append(f"{src}: link to missing anchor #{frag} in {tgt}")

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(out_docs, "docs.css"), "w", encoding="utf-8") as f:
        f.write(css)

    if errors:
        print("\n".join(sorted(set(errors))))
        print(f"FAIL: {len(set(errors))} documentation link problem(s)")
        sys.exit(1)
    print(f"docs: {len(files)} pages + index generated into {out_docs}")


if __name__ == "__main__":
    main()
