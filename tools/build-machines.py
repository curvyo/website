#!/usr/bin/env python3
"""Generates the machines page and its downloads from the machine database snapshot in machines/ (stdlib only).

Usage: python3 -I tools/build-machines.py <site-root>   (tools/build.sh calls it with _site)

Writes <site-root>/machines/index.html (one row per entry with its values and sources), every entry as .toml, and per laser
and for all lasers together a LightBurn 2 bundle (.lbzip) and a LightBurn 1.x device file (.lbdev). The LightBurn files are written by the database's
own scripts/lightburn.py (copied into machines/ by tools/sync-machines.sh), so the site and the database agree.
Page chrome and styling are those of tools/build-docs.py (imported, not copied).
"""
import importlib.util
import os
import shutil
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "machines"
DB = "https://github.com/curvyo/machine-database"
BUNDLE = "curvyo-lasers"   # .lbzip for LightBurn 2, .lbdev for LightBurn 1.x


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bd = load("build_docs", HERE / "build-docs.py")
lightburn = load("lightburn", SRC / "lightburn.py")
esc = bd.esc


def v(entry, table, key):
    return entry.get(table, {}).get(key, {}).get("v")


def size(value):
    return " × ".join(f"{x:g}" for x in value) + " mm"


def row(entry):
    eid = entry["id"]
    kind = v(entry, "machine", "kind")
    placeholder = entry.get("status") == "placeholder"
    facts = [kind.upper() if kind == "cnc" else kind, v(entry, "machine", "controller") or "controller not known"]
    if v(entry, "laser", "optical_power_w"):
        facts.append(f"{v(entry, 'laser', 'optical_power_w'):g} W")
    if v(entry, "cnc", "z_travel"):
        facts.append(f"Z {v(entry, 'cnc', 'z_travel'):g} mm")
    sources = ", ".join(f'<a href="{esc(s["url"])}">{esc(s["title"])}</a>' if "url" in s else esc(s["title"])
                        for s in entry["sources"])
    downloads = [f'<a href="{esc(eid)}.toml" download>TOML</a>']
    if not lightburn.not_exportable(entry):
        downloads.append(f'LightBurn <a href="lightburn/{esc(eid)}.lbzip" download>2.x</a> / '
                         f'<a href="lightburn/{esc(eid)}.lbdev" download>1.x</a>')
    area = v(entry, "machine", "work_area")
    name = esc(entry["name"]) + (' <span class="badge">placeholder</span>' if placeholder else "")
    note = f'<br><span class="muted">{esc(entry["note"])}</span>' if entry.get("note") else ""
    return (f'<tr id="{esc(eid)}"><th scope="row">{name}<br><span class="muted">{esc(entry["vendor"])}</span></th>'
            f'<td>{esc(", ".join(facts))}</td><td>{esc(size(area)) if area else "not known"}</td>'
            f'<td>{sources}{note}</td><td>{" · ".join(downloads)}</td></tr>')


def main():
    out = Path(sys.argv[1]) / "machines"
    (out / "lightburn").mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*.toml"))
    entries = [tomllib.loads(p.read_text(encoding="utf-8")) for p in files]
    entries.sort(key=lambda e: (e["vendor"].lower(), e["name"].lower()))
    lasers = [e for e in entries if not lightburn.not_exportable(e)]
    placeholders = sum(e.get("status") == "placeholder" for e in entries)

    for path in files:
        shutil.copyfile(path, out / path.name)
    for entry in lasers:
        for suffix in (".lbzip", ".lbdev"):
            lightburn.write_devices([entry], out / "lightburn" / f"{entry['id']}{suffix}")
    if lasers:
        for suffix in (".lbzip", ".lbdev"):
            lightburn.write_devices(lasers, out / "lightburn" / f"{BUNDLE}{suffix}")
    shutil.copyfile(SRC / "LICENSE", out / "LICENSE.txt")

    source = dict(line.split(": ", 1) for line in (SRC / "SOURCE.txt").read_text().splitlines()[1:] if ": " in line)
    commit = source.get("commit", "")
    body = f"""<h1 id="machines">Machines</h1>
<p>Facts about laser cutters and CNC mills from the <a href="{DB}">Curvyo machine database</a>: what each machine is built
with, every value with the vendor document it comes from. Free to use for anything (<a href="LICENSE.txt">CC0 1.0</a>).</p>
<p>Each laser can be downloaded for LightBurn: as a bundle for LightBurn 2 (<code>.lbzip</code>, open it with LightBurn)
or as a device file for LightBurn 1.x (<code>.lbdev</code>, Devices window, Import).
A bundle carries only controller, work area, connection and S value scale; LightBurn keeps its defaults for the rest.
Only GRBL lasers have LightBurn files. Check the values against your machine before the first job.</p>
<p>Machines marked <span class="badge">placeholder</span> are known, but vendor documents don't yet give
enough to describe them; the note says what is missing. Have the manual? A pull request is very welcome.</p>
<p><a class="btn" href="lightburn/{BUNDLE}.lbzip" download>All {len(lasers)} GRBL lasers for LightBurn 2</a>
<a class="btn secondary" href="lightburn/{BUNDLE}.lbdev" download>for LightBurn 1.x</a></p>
<div class="table-wrap"><table>
<thead><tr><th scope="col">Machine</th><th scope="col">Kind</th><th scope="col">Work area</th><th scope="col">Sources</th><th scope="col">Download</th></tr></thead>
<tbody>
{chr(10).join(row(e) for e in entries)}
</tbody></table></div>
<p class="muted">{len(entries)} entries ({placeholders} placeholders), snapshot of <a href="{DB}/tree/{esc(commit)}">machine-database {esc(commit[:7])}</a>
({esc(source.get("commit date", ""))}). Missing a machine or found a wrong value? Open an issue or a pull request there.</p>
"""
    page = bd.page("../", "Machines - Curvyo", "Curvyo machine database: laser cutters and CNC mills with sourced values, "
                   "as TOML and as LightBurn device bundles.", body, "", "", current_nav="machines", index_layout=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"machines: {len(entries)} entries, {placeholders} placeholders, {len(lasers)} lasers for LightBurn")


if __name__ == "__main__":
    main()
