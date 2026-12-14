#!/usr/bin/env python3
"""Converts between LightBurn device files (.lbdev, .lbzip) and entries of this database. Standard library only.

Usage:
  python3 -I scripts/lightburn.py import FILE.lbdev|FILE.lbzip --vendor NAME (--url URL | --own) [--title TEXT] [--write]
  python3 -I scripts/lightburn.py export ENTRY.toml [ENTRY.toml ...] -o OUT.lbdev|OUT.lbzip

import prints one draft entry per device in the file (or writes data/machines/<id>.toml with --write). Only
values a LightBurn device states about the machine are taken: controller, work area, connection type, baud
rate and S value scale. Everything else (simulation speeds, dock layout, port names) is LightBurn or user state
and is ignored. The file must be the machine vendor's own published profile; cite its download URL with --url,
or use --own for a profile you made for your own machine. The file itself is never added to this repository.

export writes a LightBurn device file from GRBL laser entries, one device per variant combination (placeholders,
other controllers and combinations without a known work area are skipped). A .lbzip bundles them with
a LightBurn manifest. Values the entry does not state are left at LightBurn's defaults.
"""
import argparse
import base64
import hashlib
import io
import json
import pathlib
import re
import sys
import tomllib
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import machines  # noqa: E402  (scripts/machines.py: variant combinations)

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = "LightBurnSoftware.json"
TRANSPORTS = {"Serial": "usb-serial"}  # the only device type seen in vendor profiles so far


def controller_of(name):
    """LightBurn device name -> schema controller, or None. GRBL variants (GRBL-M3, GRBL-LPC) speak GRBL."""
    name = str(name or "")
    if name.lower() == "grblhal":
        return "grblhal"
    return "grbl" if name.upper().startswith("GRBL") else None


class Problem(Exception):
    """A file this script cannot convert; the message says why."""


# ---------------------------------------------------------------- reading LightBurn files


def read_devices(path):
    """Returns [(file name inside the bundle or the file itself, device dict)] from a .lbdev or .lbzip."""
    raw = path.read_bytes()
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
            names = [n for n in bundle.namelist() if n.lower().endswith(".lbdev")]
            if not names:
                raise Problem(f"{path.name}: the bundle holds no .lbdev file")
            return [(n, d) for n in names for d in device_list(bundle.read(n), n)]
    return [(path.name, d) for d in device_list(raw, path.name)]


def device_list(raw, name):
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise Problem(f"{name}: not a LightBurn device file ({err})") from err
    devices = doc.get("DeviceList") if isinstance(doc, dict) else None
    if not isinstance(devices, list) or not devices:
        raise Problem(f"{name}: no DeviceList")
    return devices


def slug(text):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", text.lower())).strip("-")[:48]


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


def whole(v):
    return int(v) if float(v).is_integer() else v


def to_entry(file_name, device, vendor, source):
    """Maps one LightBurn device to (id, TOML text, [ignored note]). Raises Problem for unsupported devices."""
    display = str(device.get("DisplayName") or "").strip()
    controller = controller_of(device.get("Name"))
    if not display:
        raise Problem(f"{file_name}: device without DisplayName")
    if controller is None:
        raise Problem(f"{file_name}: {display}: controller {device.get('Name')!r} is not GRBL or grblHAL; only GRBL devices are supported")
    width, height = device.get("Width"), device.get("Height")
    if not (number(width) and number(height)):
        raise Problem(f"{file_name}: {display}: no work area")
    settings = device.get("Settings") if isinstance(device.get("Settings"), dict) else {}

    at = f"{file_name}: device {display!r}"
    value = lambda v, key: f'{{ v = {json.dumps(v)}, src = "{source["id"]}", at = "{at}, {key}" }}'
    lines = [
        "schema = 1",
        f'id     = "{slug(display)}"',
        f"name   = {json.dumps(display)}",
        f"vendor = {json.dumps(vendor)}",
        "",
        "[[sources]]",
        f'id    = "{source["id"]}"',
        f"title = {json.dumps(source['title'])}",
    ]
    if "url" in source:
        lines.append(f"url   = {json.dumps(source['url'])}")
    lines += [
        "",
        "[machine]",
        f'kind       = {{ v = "laser", src = "{source["id"]}", at = "{at}: a LightBurn device is a laser" }}',
        f"controller = {value(controller, 'Name')}",
        f"work_area  = {value([whole(width), whole(height)], 'Width, Height')}",
    ]
    if number(settings.get("S_Scale")):
        lines += ["", "[laser]", f"s_max = {value(whole(settings['S_Scale']), 'Settings.S_Scale')}"]
    connection = []
    transport = TRANSPORTS.get(device.get("Type"))
    if transport:
        connection.append(f"transport = {value(transport, 'Type')}")
    if transport == "usb-serial" and isinstance(settings.get("BaudRate"), int) and settings["BaudRate"] > 0:
        connection.append(f"baud      = {value(settings['BaudRate'], 'Settings.BaudRate')}")
    if connection:
        lines += ["", "[connection]", *connection]

    ignored = []
    if device.get("MirrorX") or device.get("MirrorY"):
        ignored.append("origin (MirrorX/MirrorY): schema 1 has no origin field")
    if str(settings.get("StartGCode") or "").strip() or str(settings.get("EndGCode") or "").strip():
        ignored.append("start/end G-code: schema 1 has no field for it")
    if device.get("EnableProcessOffset"):
        ignored.append("process offset: schema 1 has no field for it")
    return slug(display), "\n".join(lines) + "\n", ignored


# ---------------------------------------------------------------- writing LightBurn files


def guid(entry_id):
    """A stable 10-character id in LightBurn's style, so an export is reproducible."""
    return base64.b64encode(hashlib.sha256(entry_id.encode()).digest()).decode()[:10].replace("+", "A").replace("/", "B")


def not_exportable(entry):
    """Why an entry cannot become a LightBurn GRBL device, or None when it can."""
    v = lambda table, key: entry.get(table, {}).get(key, {}).get("v")
    if v("machine", "kind") != "laser":
        return f"LightBurn devices are lasers; this entry is {v('machine', 'kind')!r}"
    if entry.get("status") == "placeholder":
        return "a placeholder"
    if v("machine", "controller") not in ("grbl", "grblhal"):
        return f"controller {v('machine', 'controller')!r}: only GRBL lasers are exported"
    if not v("machine", "work_area"):
        return "work area not known"
    return None


def devices_of(entries):
    """Every combination of the given entries that can become a LightBurn device, and notes on the rest."""
    ready, skipped = [], []
    for entry in entries:
        for combo_id, _, combo in machines.combinations(entry):
            why = not_exportable(combo)
            (skipped.append(f"{combo_id}: skipped, {why}") if why else ready.append(combo))
    return ready, skipped


def to_device(entry):
    """Maps one exportable laser entry (parsed TOML) to a LightBurn device dict. Raises Problem otherwise."""
    machine = entry.get("machine", {})
    v = lambda table, key: entry.get(table, {}).get(key, {}).get("v")
    why = not_exportable(entry)
    if why:
        raise Problem(f"{entry.get('id')}: {why}")
    width, height = machine["work_area"]["v"]
    transport = v("connection", "transport") or "usb-serial"
    if transport != "usb-serial":
        raise Problem(f"{entry.get('id')}: only USB serial devices are exported so far, not {transport!r}")
    settings = {"EnableZ": False}
    if v("laser", "s_max"):
        settings["S_Scale"] = v("laser", "s_max")
    if transport == "usb-serial" and v("connection", "baud"):
        settings["BaudRate"] = v("connection", "baud")
    # Every top-level key of the vendor profiles seen so far, with LightBurn's neutral values. grblHAL speaks the
    # GRBL protocol, so both controllers are written as LightBurn's "GRBL" device.
    return {
        "Checklist": "",
        "DefaultCutList": [],
        "DefaultToolCutList": [],
        "DisplayName": entry["name"],
        "EnableLaser2Offset": False,
        "EnableProcessOffset": False,
        "GUID": guid(entry["id"]),
        "Height": height,
        "HomeOnStartup": False,
        "Info": f"Exported from the Curvyo machine database, entry {entry['id']}",
        "Laser2OffsetX": 0,
        "Laser2OffsetY": 0,
        "LastCamera": "",
        "LastDevLibraryPath": "",
        "MirrorX": False,
        "MirrorY": False,
        "Name": "GRBL",
        "ProcessOffsetX": 0,
        "ProcessOffsetY": 0,
        "ProfilePath": "GRBL",
        "ReverseIntervalCompensation": False,
        "Settings": settings,
        "Type": "Serial",
        "Width": width,
    }


def write_devices(entries, out):
    devices = [to_device(e) for e in entries]
    if out.suffix.lower() == ".lbdev":
        out.write_text(json.dumps({"DeviceList": devices}, indent=4) + "\n", encoding="utf-8")
        return
    if out.suffix.lower() != ".lbzip":
        raise Problem(f"{out.name}: output must end in .lbdev or .lbzip")
    manifest = []
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for device in devices:
            name = f"{device['GUID']}.lbdev"
            data = json.dumps({"DeviceList": [device]}, indent=4).encode()
            bundle.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
            manifest.append({
                "action": "import-device", "filename": name, "source": name, "group": "Devices",
                "icon": f"protocol:{device['Name']}", "icon-pixmap": None, "link-checked": True,
                "link-filename": None, "name": device["DisplayName"], "size": len(data),
            })
        doc = {"LightBurnSoftware": {"guid": guid(",".join(d["GUID"] for d in devices)), "manifest": manifest,
                                     "version": {"Bundle": "1.0", "LightBurn": "2.1.00"}}}
        bundle.writestr(zipfile.ZipInfo(MANIFEST, (1980, 1, 1, 0, 0, 0)), json.dumps(doc, indent=4).encode(),
                        zipfile.ZIP_DEFLATED)
    out.write_bytes(buffer.getvalue())


# ---------------------------------------------------------------- command line


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="LightBurn device file -> draft entries")
    imp.add_argument("file", type=pathlib.Path)
    imp.add_argument("--vendor", required=True)
    who = imp.add_mutually_exclusive_group(required=True)
    who.add_argument("--url", help="where the vendor publishes this file (https)")
    who.add_argument("--own", action="store_true", help="a profile you made for your own machine")
    imp.add_argument("--title", help="source title; default names the file and the vendor")
    imp.add_argument("--write", action="store_true", help="write data/machines/<id>.toml instead of printing")
    exp = sub.add_parser("export", help="laser entries -> LightBurn device file")
    exp.add_argument("entries", type=pathlib.Path, nargs="+")
    exp.add_argument("-o", "--out", type=pathlib.Path, required=True)
    args = parser.parse_args(argv)

    try:
        if args.command == "export":
            entries = [tomllib.loads(p.read_text(encoding="utf-8")) for p in args.entries]
            entries, skipped = devices_of(entries)
            for note in skipped:
                print(note, file=sys.stderr)
            if not entries:
                raise Problem("no GRBL laser entries to export")
            write_devices(entries, args.out)
            print(f"{len(entries)} devices -> {args.out}", file=sys.stderr)
            return 0
        if args.url is not None and not args.url.startswith("https://"):
            raise Problem("--url must be an https URL")
        source = {"id": "own", "title": args.title or f"LightBurn profile {args.file.name}, own machine"} if args.own \
            else {"id": "lightburn", "title": args.title or f"LightBurn device profile {args.file.name}, {args.vendor}",
                  "url": args.url}
        for file_name, device in read_devices(args.file):
            entry_id, text, ignored = to_entry(file_name, device, args.vendor, source)
            for note in ignored:
                print(f"{entry_id}: ignored {note}", file=sys.stderr)
            if args.write:
                target = ROOT / "data" / "machines" / f"{entry_id}.toml"
                if target.exists():
                    raise Problem(f"{target.name} exists; merge by hand")
                target.write_text(text, encoding="utf-8")
                print(f"wrote {target.relative_to(ROOT)}", file=sys.stderr)
            else:
                print(text)
        return 0
    except Problem as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
