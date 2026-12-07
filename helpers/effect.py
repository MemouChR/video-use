"""Overlay effects catalog for talking-head edits.

Each effect lives in `effects/<id>/` next to this repo's SKILL.md:

    effects/<id>/effect.json   metadata + default params
    effects/<id>/index.html    HyperFrames composition with tokens:
                               __W__, __H__, __DUR__, __U__, __FX_JSON__

`build` copies the template into a slot directory, merges params
(defaults <- --params file <- --set key=value), substitutes the tokens and
renders a transparent WebM with HyperFrames. `render.py` composites that
file like any other overlay (it decodes .webm with libvpx-vp9 to keep alpha).

Usage:
    python helpers/effect.py list
    python helpers/effect.py show comment-drop
    python helpers/effect.py build comment-drop --slot <edit>/animations/slot_1 \
        --size 1080x1920 --duration 4 --params params.json --set accent=#FF5A00
    python helpers/effect.py build comment-drop --slot ... --no-render   # only write HTML
    python helpers/effect.py build counter-punch --slot ... --font-file brand/Brand-Black.ttf
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

# Windows consoles default to cp1252 and crash on non-ASCII output (arrows,
# accented effect names); print UTF-8 and replace what the console can't show.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

REPO = Path(__file__).resolve().parent.parent
EFFECTS_DIR = REPO / "effects"
HYPERFRAMES = "hyperframes@0.10.10"


def load_effect(effect_id: str) -> tuple[dict, Path]:
    d = EFFECTS_DIR / effect_id
    meta_path = d / "effect.json"
    if not meta_path.exists():
        ids = ", ".join(sorted(p.name for p in EFFECTS_DIR.iterdir() if (p / "effect.json").exists()))
        sys.exit(f"unknown effect '{effect_id}'. Available: {ids}")
    return json.loads(meta_path.read_text(encoding="utf-8")), d


def all_effects() -> list[dict]:
    out = []
    for d in sorted(EFFECTS_DIR.iterdir()):
        meta = d / "effect.json"
        if meta.exists():
            out.append(json.loads(meta.read_text(encoding="utf-8")))
    return out


def coerce(value: str):
    """--set values: JSON if it parses (numbers, lists, objects, true/false), else raw string."""
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def parse_size(size: str) -> tuple[int, int]:
    try:
        w, h = size.lower().split("x")
        return int(w), int(h)
    except ValueError:
        sys.exit(f"bad --size '{size}', expected WxH like 1080x1920")


def render_html(template: str, params: dict, w: int, h: int, dur: float) -> str:
    unit = min(w, h) / 1080.0
    fx_json = json.dumps(params, ensure_ascii=False).replace("</", "<\\/")
    return (
        template.replace("__FX_JSON__", fx_json)
        .replace("__W__", str(w))
        .replace("__H__", str(h))
        .replace("__DUR__", f"{dur:g}")
        .replace("__U__", f"{unit:.6f}")
    )


FONT_FORMATS = {".ttf": "truetype", ".otf": "opentype", ".woff": "woff", ".woff2": "woff2"}


def install_fonts(files: list[str], family: str, slot: Path) -> str:
    """Copy brand font files into <slot>/fonts/ and return the @font-face CSS.

    Several files may share the family (e.g. Regular + Bold); the weight is
    guessed from the file name so `font-weight: 900` picks the Black cut.
    """
    weights = [("thin", 100), ("extralight", 200), ("light", 300), ("medium", 500), ("semibold", 600),
               ("extrabold", 800), ("black", 900), ("heavy", 900), ("bold", 700)]
    (slot / "fonts").mkdir(parents=True, exist_ok=True)
    css = []
    for f in files:
        src = Path(f).expanduser().resolve()
        if not src.exists():
            sys.exit(f"font file not found: {src}")
        fmt = FONT_FORMATS.get(src.suffix.lower())
        if not fmt:
            sys.exit(f"unsupported font type '{src.suffix}' (use .ttf, .otf, .woff, .woff2)")
        shutil.copy2(src, slot / "fonts" / src.name)
        stem = src.stem.lower().replace("-", "").replace("_", "").replace(" ", "")
        weight = next((w for k, w in weights if k in stem), None)
        style = "italic" if "italic" in stem else "normal"
        rng = f"font-weight: {weight};" if weight else "font-weight: 100 900;"
        css.append(f'@font-face {{ font-family: "{family}"; src: url("fonts/{src.name}") format("{fmt}"); '
                   f"{rng} font-style: {style}; font-display: block; }}")
    return "\n".join(css)


EDITORIAL_DIR = EFFECTS_DIR / "_editorial"
EDITORIAL_MARK = "<!-- fx:editorial -->"


def install_editorial(slot: Path) -> str:
    """Shared editorial style (fonts + base CSS) for templates with EDITORIAL_MARK.

    The OFL fonts are copied into <slot>/fonts/ so the render never needs the
    network or system fonts; returns the <style> block that replaces the mark.
    """
    (slot / "fonts").mkdir(parents=True, exist_ok=True)
    for f in (EDITORIAL_DIR / "fonts").iterdir():
        if f.suffix.lower() in FONT_FORMATS:
            shutil.copy2(f, slot / "fonts" / f.name)
    css = (EDITORIAL_DIR / "editorial.css").read_text(encoding="utf-8")
    return f"<style>\n{css}\n    </style>"


def needed_duration(effect_id: str, params: dict) -> float | None:
    """Seconds an effect needs to play out with these params (None = no rule)."""
    if effect_id == "sketch-words":
        words = sum(len(str(line).split(" ")) for line in params.get("lines", []))
        # entry + words + hand-drawn mark + hold + exit (matches the template's timeline)
        return 0.2 + words * float(params.get("word_gap", 0.18)) + 0.55             + float(params.get("hold_after_mark", 1.2)) + 0.35
    return None


def cmd_list(_: argparse.Namespace) -> None:
    for m in all_effects():
        print(f"{m['id']:<18} {m.get('default_duration', '?'):>4}s  {m['name']} — {m['summary']}")


def cmd_show(a: argparse.Namespace) -> None:
    meta, _ = load_effect(a.effect)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


def merge_params(meta: dict, given: dict) -> dict:
    """defaults <- mode_defaults[mode] <- given.

    An effect with several looks (`mode`) keeps one `defaults` (every key, the
    original look) and lists in `mode_defaults` only what a mode changes
    (colours, fonts...). Whatever is given explicitly wins over both, so a
    brand theme or a hand-written param is never overridden by the mode.
    """
    params = dict(meta.get("defaults", {}))
    mode = given.get("mode", params.get("mode"))
    modes = meta.get("mode_defaults", {})
    if mode not in (None, "") and modes and mode not in modes and mode != params.get("mode"):
        sys.exit(f"{meta['id']}: unknown mode '{mode}'. Modes: {', '.join(sorted(modes))}")
    params.update(modes.get(mode, {}))
    params.update(given)
    return params


def install_files(meta: dict, params: dict, slot: Path) -> None:
    """Params listed in `file_params` (e.g. press-front `photo`) may be a local
    file: it is copied into <slot>/assets/ and the param points at the copy, so
    the render does not depend on the caller's working directory. The param
    can also be a list of paths or of objects with a `src` path."""
    def install(key: str, val):
        if not isinstance(val, str) or not val or "://" in val or val.startswith("data:"):
            return val
        src = Path(val).expanduser()
        if not src.is_absolute() and (slot / src).exists():
            return val                                # already relative to the slot
        if not src.exists():
            sys.exit(f"{key}: file not found: {src}")
        (slot / "assets").mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, slot / "assets" / src.name)
        return f"assets/{src.name}"

    for key in meta.get("file_params", []):
        val = params.get(key)
        if isinstance(val, list):
            params[key] = [{**v, "src": install(key, v.get("src"))} if isinstance(v, dict) else install(key, v)
                           for v in val]
        elif val is not None:
            params[key] = install(key, val)


def cmd_build(a: argparse.Namespace) -> None:
    meta, src = load_effect(a.effect)
    given: dict = {}
    if a.params:
        given.update(json.loads(Path(a.params).read_text(encoding="utf-8")))
    for kv in a.set or []:
        if "=" not in kv:
            sys.exit(f"bad --set '{kv}', expected key=value")
        k, v = kv.split("=", 1)
        given[k] = coerce(v)
    explicit: set[str] = set(given)
    params = merge_params(meta, given)
    # brand font: unless `font` was set explicitly, put the family first in it
    if a.font_file and "font" in params and "font" not in explicit:
        params["font"] = f'"{a.font_name}", {params["font"]}'

    w, h = parse_size(a.size)
    dur = float(a.duration or meta.get("default_duration", 4))
    need = needed_duration(meta["id"], params)
    if need is not None:
        if not a.duration and need > dur:
            dur = round(need + 0.05, 2)
            print(f"duration: {dur:g}s (computed from the params)")
        elif a.duration and need > dur + 1e-6:
            print(f"warning: {meta['id']} needs ~{need:.2f}s with these params; at {dur:g}s the "
                  "template tightens the word gap to keep the hold", file=sys.stderr)

    slot = Path(a.slot).resolve()
    slot.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.name in ("index.html", "effect.json"):
            continue
        dst = slot / f.name
        if f.is_dir():
            shutil.copytree(f, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(f, dst)
    install_files(meta, params, slot)

    template = (src / "index.html").read_text(encoding="utf-8")
    html = render_html(template, params, w, h, dur)
    if EDITORIAL_MARK in html:
        html = html.replace(EDITORIAL_MARK, install_editorial(slot), 1)
    if a.font_file:
        css = install_fonts(a.font_file, a.font_name, slot)
        html = html.replace("</head>", f"  <style>\n{css}\n    </style>\n  </head>", 1)
        print(f"font: {a.font_name} <- {', '.join(Path(f).name for f in a.font_file)}")
    (slot / "index.html").write_text(html, encoding="utf-8")
    (slot / "params.used.json").write_text(
        json.dumps({"effect": meta["id"], "size": [w, h], "duration": dur, "params": params},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"wrote {slot / 'index.html'}  ({meta['id']}, {w}x{h}, {dur:g}s)")

    if a.no_render:
        return

    out = slot / ("render.webm" if not a.opaque else "render.mp4")
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        sys.exit("npx not found on PATH (HyperFrames needs Node.js 22+)")
    cmd = [npx, "--yes", HYPERFRAMES, "render", str(slot), "-o", str(out), "--quality", a.quality]
    if not a.opaque:
        cmd += ["--format", "webm"]
    print("rendering:", " ".join(cmd[1:]))
    try:
        subprocess.run(cmd, check=True)
    finally:
        # HyperFrames leaves its working cache in the slot; it is not needed after the render
        shutil.rmtree(slot / ".hyperframes", ignore_errors=True)
    print(f"done -> {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Talking-head overlay effects (HyperFrames templates)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list effects").set_defaults(fn=cmd_list)

    p = sub.add_parser("show", help="print an effect's metadata and params")
    p.add_argument("effect")
    p.set_defaults(fn=cmd_show)

    p = sub.add_parser("build", help="instantiate an effect into a slot and render it")
    p.add_argument("effect")
    p.add_argument("--slot", required=True, help="output dir, e.g. <edit>/animations/slot_1")
    p.add_argument("--size", default="1080x1920", help="WxH, match the edit output (default 1080x1920)")
    p.add_argument("--duration", type=float, help="seconds (default: effect's default_duration)")
    p.add_argument("--params", help="JSON file with params to override")
    p.add_argument("--set", action="append", help="key=value override (value parsed as JSON if possible)")
    p.add_argument("--quality", default="standard", choices=["draft", "standard", "high"])
    p.add_argument("--opaque", action="store_true", help="render MP4 instead of transparent WebM")
    p.add_argument("--no-render", action="store_true", help="only write index.html")
    p.add_argument("--font-file", action="append",
                   help="brand font file (.ttf/.otf/.woff/.woff2), copied to the slot and declared with "
                        "@font-face; repeat for several weights. Put first in `font` unless --set font=...")
    p.add_argument("--font-name", default="Brand",
                   help="family name for --font-file (default 'Brand'); use it in --set font=... or serif=...")
    p.set_defaults(fn=cmd_build)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
