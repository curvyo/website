#!/usr/bin/env python3
"""Generates the machines page and its downloads from the machine database snapshot in machines/ (stdlib only).

Usage: python3 -I tools/build-machines.py <site-root>   (tools/build.sh calls it with _site)

Writes <site-root>/machines/index.html (one card per entry, grouped by kind, with its values, a pill picker for
variant combinations and its sources), machines.css, every entry as .toml, and per GRBL laser combination and for all of them together a
LightBurn 2 bundle (.lbzip) and a LightBurn 1.x device file (.lbdev). The LightBurn files and the variant
combinations come from the database's own scripts (lightburn.py, machines.py, copied into machines/ by
tools/sync-machines.sh), so the site and the database agree. Page chrome is that of tools/build-docs.py.
"""
import importlib.util
import shutil
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "machines"
DB = "https://github.com/curvyo/machine-database"
BUNDLE = "curvyo-lasers"   # .lbzip for LightBurn 2, .lbdev for LightBurn 1.x
KINDS = [("laser", "Lasers"), ("cnc", "CNC mills and routers")]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bd = load("build_docs", HERE / "build-docs.py")
lightburn = load("lightburn", SRC / "lightburn.py")
machines = load("machines", SRC / "machines.py")
esc = bd.esc


def v(entry, table, key):
    return entry.get(table, {}).get(key, {}).get("v")


def size(value):
    return " × ".join(f"{x:g}" for x in value) + " mm" if value else "not known"


def downloads(combo):
    if lightburn.not_exportable(combo):
        return ""
    cid = esc(combo["id"])
    return (f'<span class="dl">LightBurn <a href="lightburn/{cid}.lbzip" download>2.x</a> · '
            f'<a href="lightburn/{cid}.lbdev" download>1.x</a></span>')


def facts(entry):
    out = [v(entry, "machine", "controller") or "controller not known"]
    for label, table, key, unit in (("", "laser", "optical_power_w", " W"), ("", "laser", "wavelength_nm", " nm"),
                                    ("Z ", "cnc", "z_travel", " mm"), ("", "machine", "max_speed", " mm/min")):
        if v(entry, table, key):
            out.append(f"{label}{v(entry, table, key):g}{unit}")
    return "".join(f"<li>{esc(f)}</li>" for f in out)


def area_and_links(entry, combo, conflicts):
    area = size(v(combo, "machine", "work_area"))
    if ("machine", "work_area") in conflicts:
        area = "not known (sources disagree)"
    dl = downloads(combo)
    return (f'<p class="area"><span>Work area</span> {esc(area)}</p>'
            f'<p class="links"><a href="{esc(entry["id"])}.toml" download>TOML</a>{" " + dl if dl else ""}</p>')


def picker(entry, combos):
    """One row of pills per variant axis (first variant preselected) and one panel per combination; the script at
    the end of the page shows the panel of the chosen pills. Without the script every panel is shown, titled."""
    eid = esc(entry["id"])
    rows = []
    for axis, variants in machines.axes(entry):
        pills = "".join(f'<label class="pill"><input type="radio" name="v-{eid}-{esc(axis)}" value="{esc(var["id"])}"'
                        f'{" checked" if i == 0 else ""}><span>{esc(var["name"])}</span></label>'
                        for i, var in enumerate(variants))
        rows.append(f'<fieldset class="axis"><legend>{esc(axis.replace("-", " ").capitalize())}</legend>'
                    f'<div class="pills">{pills}</div></fieldset>')
    panels = []
    for i, (cid, name, combo, conflicts) in enumerate(combos):
        label = esc(name[len(entry["name"]) + 2:-1])
        panels.append(f'<div class="vpanel{" on" if i == 0 else ""}" data-combo="{esc(cid)}">'
                      f'<p class="vname">{label}</p><ul class="facts">{facts(combo)}</ul>'
                      f'{area_and_links(entry, combo, conflicts)}</div>')
    return f'<div class="vpick" data-entry="{eid}">{"".join(rows)}{"".join(panels)}</div>'


PICK_SCRIPT = """<script>
document.documentElement.classList.add("vpick-on");
for (const card of document.querySelectorAll(".vpick")) {
  const show = () => {
    const id = [card.dataset.entry, ...Array.from(card.querySelectorAll(".axis"),
      (f) => f.querySelector("input:checked").value)].join("--");
    for (const p of card.querySelectorAll(".vpanel")) p.classList.toggle("on", p.dataset.combo === id);
  };
  card.addEventListener("change", show);
  show();
}
</script>
"""


def card(entry):
    eid = esc(entry["id"])
    placeholder = entry.get("status") == "placeholder"
    combos = machines.expand(entry)
    head = (f'<h3 id="{eid}">{esc(entry["name"])}'
            + (' <span class="badge">placeholder</span>' if placeholder else "") + "</h3>"
            + f'<p class="vendor">{esc(entry["vendor"])}</p>')
    note = f'<p class="note-line">{esc(entry["note"])}</p>' if entry.get("note") else ""
    if len(combos) == 1:
        _, _, combo, _ = combos[0]
        body = f'<ul class="facts">{facts(combo)}</ul>{area_and_links(entry, combo, set())}'
    else:
        body = picker(entry, combos)
    sources = "".join(f'<li><a href="{esc(s["url"])}">{esc(s["title"])}</a></li>' if "url" in s
                      else f'<li>{esc(s["title"])}</li>' for s in entry["sources"])
    return (f'<article class="mcard{" is-placeholder" if placeholder else ""}">{head}{note}{body}'
            f'<details><summary>Sources ({len(entry["sources"])})</summary><ul>{sources}</ul></details></article>')


def main():
    out = Path(sys.argv[1]) / "machines"
    (out / "lightburn").mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*.toml"))
    entries = [tomllib.loads(p.read_text(encoding="utf-8")) for p in files]
    entries.sort(key=lambda e: (e["vendor"].lower(), e["name"].lower()))
    ready, _ = lightburn.devices_of(entries)
    placeholders = sum(e.get("status") == "placeholder" for e in entries)

    for path in files:
        shutil.copyfile(path, out / path.name)
    for combo in ready:
        for suffix in (".lbzip", ".lbdev"):
            lightburn.write_devices([combo], out / "lightburn" / f"{combo['id']}{suffix}")
    if ready:
        for suffix in (".lbzip", ".lbdev"):
            lightburn.write_devices(ready, out / "lightburn" / f"{BUNDLE}{suffix}")
    shutil.copyfile(SRC / "LICENSE", out / "LICENSE.txt")
    shutil.copyfile(HERE / "machines.css", out / "machines.css")

    source = dict(line.split(": ", 1) for line in (SRC / "SOURCE.txt").read_text().splitlines()[1:] if ": " in line)
    commit = source.get("commit", "")
    groups = []
    for kind, title in KINDS:
        mine = [e for e in entries if v(e, "machine", "kind") == kind]
        if mine:
            groups.append(f'<section class="mgroup"><h2 id="{kind}">{esc(title)} <span class="count">{len(mine)}</span></h2>'
                          f'<div class="mcards">{"".join(card(e) for e in mine)}</div></section>')
    body = f"""<h1 id="machines">Machines</h1>
<p class="lede">Laser cutters and CNC mills from the open <a href="{DB}">machine database</a>: what each machine is
built with, every value with the vendor document it comes from. Free to use for anything
(<a href="LICENSE.txt">CC0 1.0</a>).</p>
<div class="mintro">
<p><strong>LightBurn.</strong> Every GRBL laser comes as a bundle for LightBurn 2 (<code>.lbzip</code>, open it
with LightBurn) and as a device file for LightBurn 1.x (<code>.lbdev</code>, Devices window, Import). For a machine
with modules or extensions, pick yours on its card; the bundle below holds every combination.
They carry controller, work area, connection and S value scale; check them against
your machine before the first job.</p>
<p class="actions"><a class="btn" href="lightburn/{BUNDLE}.lbzip" download>All {len(ready)} for LightBurn 2</a>
<a class="btn secondary" href="lightburn/{BUNDLE}.lbdev" download>All for LightBurn 1.x</a></p>
<p><span class="badge">placeholder</span> means the machine is known, but vendor documents don't yet give enough to
describe it; the note says what is missing. Have the manual? <a href="{DB}">A pull request is very welcome.</a></p>
</div>
{"".join(groups)}
{PICK_SCRIPT}<p class="muted">{len(entries)} entries ({placeholders} placeholders), snapshot of
<a href="{DB}/tree/{esc(commit)}">machine-database {esc(commit[:7])}</a> ({esc(source.get("commit date", ""))}).</p>
"""
    page = bd.page("../", "Machines - Curvyo", "Open machine database: laser cutters and CNC mills with sourced values, "
                   "as TOML and as LightBurn device files.", body, "", "", current_nav="machines", index_layout=True,
                   layout_extra=" machines-page", head_extra='<link rel="stylesheet" href="machines.css">\n')
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"machines: {len(entries)} entries, {placeholders} placeholders, {len(ready)} LightBurn devices")


if __name__ == "__main__":
    main()
