#!/usr/bin/env python3
"""Builds docs/index.html from the Markdown files in docs/ (grouped list with relative links)."""
import html
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DOCS = os.path.join(ROOT, "docs")


def title_of(path):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"#\s+(.*)", line)
                if m:
                    return m.group(1).strip()
    except OSError:
        pass
    return os.path.basename(path)


def files(sub, ext=".md"):
    base = os.path.join(DOCS, sub) if sub else DOCS
    out = []
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isfile(p) and name.endswith(ext):
            out.append(os.path.relpath(p, DOCS).replace(os.sep, "/"))
    return out


def top(names):
    return [n for n in names if os.path.isfile(os.path.join(DOCS, n))]


used = set()


def take(rels):
    rels = [r for r in rels if r not in used]
    used.update(rels)
    return rels


groups = []
groups.append(("Guides", "How we build, test and run Curvyo.", take(files("guides"))))
adrs = [r for r in files("adr") if not r.endswith("/index.md")]
groups.append(("Architecture decisions (ADRs)",
               "Every decision with its context and consequences. Start with the index.",
               take(top(["adr/index.md"]) + adrs)))
groups.append(("Requirements", "What Curvyo must do, by area.", take(top(["requirements.md"]))))
groups.append(("Design system", "Colours, spacing, interaction rules and the catalogue of UI elements.",
               take(top(["design-system.md", "ui-elements.md"]))))
groups.append(("Playbooks", "How each role works.", take(files("playbooks"))))
groups.append(("Runbooks", "Procedures and test plans.", take(files("runbooks"))))
ref = ["product-readme.md", "deploy-demo.md", "svg-import.md", "tracing-images.md", "importing-images.md",
       "reference-tools.md", "third-party-assets.md", "technical-debt.md"]
ref += [r for r in files("") if r not in ref and r != "SOURCE.txt"]
ref += files("spikes") + files("third-party") + files("licenses", ".txt")
groups.append(("Reference", "Product notes, imports, third-party material, known debts, reviews. product-readme.md is the product README at the snapshot; its status list can be behind the feature list.",
               take(top(ref))))

source = ""
try:
    with open(os.path.join(DOCS, "SOURCE.txt"), encoding="utf-8") as f:
        m = re.search(r"commit: (\w+)", f.read())
        source = m.group(1) if m else ""
except OSError:
    pass

e = html.escape
parts = []
for name, blurb, rels in groups:
    if not rels:
        continue
    items = "\n".join(
        f'        <li><a href="{e(r)}">{e(title_of(os.path.join(DOCS, r)))}</a> <span class="path">{e(r)}</span></li>'
        for r in rels)
    gid = re.sub(r"[^a-z]+", "-", name.lower()).strip("-")
    parts.append(f'''    <section class="doc-group" aria-labelledby="{gid}">
      <h2 id="{gid}">{e(name)} <span class="count">{len(rels)}</span></h2>
      <p>{e(blurb)}</p>
      <ul class="doc-list">
{items}
      </ul>
    </section>''')

page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Documentation - Curvyo</title>
<meta name="description" content="Curvyo documentation: guides, architecture decisions, requirements, design system, playbooks, runbooks and reference.">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap bar">
    <a class="brand" href="../index.html">Curvyo</a>
    <nav aria-label="Main">
      <a href="../index.html">Home</a>
      <a href="../features.html">Features</a>
      <a href="index.html" aria-current="page">Documentation</a>
    </nav>
  </div>
</header>
<main id="main">
  <div class="wrap narrow">
    <h1>Documentation</h1>
    <p class="lead">The documents of the Curvyo product repository, as plain Markdown files. Open one to read it.</p>
    <p class="note">This is a snapshot of the product repository's <code>docs/</code> folder{f" at commit <code>{e(source[:9])}</code>" if source else ""}.
      The script <code>tools/sync-docs.sh</code> in this site repository copies it again from a product checkout and records the source in <a href="SOURCE.txt">SOURCE.txt</a>.
      Links inside the documents that point to files outside <code>docs/</code> (for example <code>specs/</code>) lead nowhere here.</p>
{chr(10).join(parts)}
  </div>
</main>
<footer class="site-footer">
  <div class="wrap">
    <p>Curvyo. One vector app to draw, prepare and produce.</p>
  </div>
</footer>
</body>
</html>
'''
with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
print("docs/index.html written,", sum(len(g[2]) for g in groups), "documents")
