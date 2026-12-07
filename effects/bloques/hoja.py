"""Contact sheets of the effects over the synthetic figure (no real person).

The fork is public: every sheet here is drawn over `figura.py`, never over a
frame of a real video. Each effect is built with `helpers/effect.py build
--no-render` and one instant is captured with `hyperframes snapshot` (a
transparent PNG), then composited over a frame of the figure.

    # the catalogue in effects/README.md (all effects, defaults)
    python effects/bloques/hoja.py catalogo -o effects/catalogo.png

    # one still: an effect with params at a given second, over the figure
    python effects/bloques/hoja.py cuadro eyedropper --params p.json --at 3.2 -o out.png

Snapshots take ~20 s each; `catalogo` runs them in parallel (--jobs).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[2]
EFFECTS = REPO / "effects"
HYPERFRAMES = "hyperframes@0.10.10"
W, H = 1080, 1920

# Instant shown in the catalogue (seconds). Default: 0.45 s before the end,
# with the effect fully built and before its exit. These need another moment.
AT = {
    "blade-slice": 1.4,       # mid-slice, both halves visible
    "blow-away": 1.3,         # while the text crumbles
    "gravity-drop": 1.0,      # before the letters fall
    "impact-frame": 0.5,
    "letter-dive": 2.4,
    "paper-tear": 1.4,
    "title-card": 1.2,
    "jiggle-delete": 1.2,
    "icon-strike": 2.0,
}


def _npx() -> str:
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        sys.exit("npx not found on PATH (HyperFrames needs Node.js 22+)")
    return npx


def figure_frame(work: Path, t: float = 1.0) -> Path:
    """One frame of the synthetic figure (figura.py), cached in `work`."""
    out = work / f"figura-{t:g}.png"
    if out.exists():
        return out
    mp4, matte = work / "figura.mp4", work / "figura-matte.mp4"
    if not mp4.exists():
        subprocess.run([sys.executable, str(EFFECTS / "bloques" / "figura.py"), "--duration", "2",
                        "-o", str(mp4), "--matte-out", str(matte)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t}", "-i", str(mp4), "-frames:v", "1", str(out)],
                   check=True)
    return out


def snapshot(effect: str, at: float | None, work: Path, params: dict | None = None,
             duration: float | None = None, tag: str = "") -> Image.Image:
    """Transparent RGBA still of `effect` at `at` seconds (None = default instant)."""
    slot = work / f"slot-{effect}{tag}"
    shutil.rmtree(slot, ignore_errors=True)
    cmd = [sys.executable, str(REPO / "helpers" / "effect.py"), "build", effect, "--slot", str(slot), "--no-render"]
    if params:
        pj = work / f"params-{effect}{tag}.json"
        pj.write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
        cmd += ["--params", str(pj)]
    if duration:
        cmd += ["--duration", str(duration)]
    subprocess.run(cmd, check=True, capture_output=True)
    dur = json.loads((slot / "params.used.json").read_text(encoding="utf-8"))["duration"]
    if at is None:
        at = AT.get(effect, max(0.3, dur - 0.45))
    snaps = slot / "snaps"
    subprocess.run([_npx(), "--yes", HYPERFRAMES, "snapshot", str(slot), "--at", f"{at:g}", "--no-end",
                    "-o", str(snaps), "--timeout", "90000"], check=True, capture_output=True)
    png = next(snaps.glob("frame-*.png"))
    return Image.open(png).convert("RGBA")


def over(still: Image.Image, bg: Path) -> Image.Image:
    base = Image.open(bg).convert("RGBA").resize(still.size)
    return Image.alpha_composite(base, still).convert("RGB")


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("consola.ttf", "DejaVuSansMono.ttf", "Menlo.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def grid(tiles: list[tuple[str, Image.Image]], cols: int, tile_w: int, out: Path) -> None:
    tile_h = tile_w * H // W
    label_h = tile_w // 9
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w, rows * (tile_h + label_h)), "#000000")
    draw = ImageDraw.Draw(sheet)
    font = _font(int(label_h * 0.62))
    for i, (label, im) in enumerate(tiles):
        x, y = (i % cols) * tile_w, (i // cols) * (tile_h + label_h)
        sheet.paste(im.resize((tile_w, tile_h), Image.LANCZOS), (x, y))
        draw.text((x + 8, y + tile_h + label_h * 0.15), label, fill="#F2F3EF", font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    print(f"{out}: {len(tiles)} cuadros, {sheet.size[0]}x{sheet.size[1]}")


def cmd_catalogo(a) -> None:
    ids = sorted(p.parent.name for p in EFFECTS.glob("*/effect.json"))
    if a.only:
        ids = [i for i in ids if i in a.only.split(",")]
    work = Path(a.work or tempfile.mkdtemp(prefix="hoja-"))
    work.mkdir(parents=True, exist_ok=True)
    bg = figure_frame(work)

    def one(effect: str):
        try:
            return effect, over(snapshot(effect, None, work), bg)
        except subprocess.CalledProcessError as e:
            print(f"{effect}: falló ({(e.stderr or b'').decode(errors='replace')[-300:]})", file=sys.stderr)
            return effect, Image.open(bg).convert("RGB")

    with ThreadPoolExecutor(a.jobs) as pool:
        tiles = list(pool.map(one, ids))
    grid(tiles, a.cols, a.tile, Path(a.output))


def cmd_cuadro(a) -> None:
    work = Path(a.work or tempfile.mkdtemp(prefix="hoja-"))
    work.mkdir(parents=True, exist_ok=True)
    params = json.loads(Path(a.params).read_text(encoding="utf-8")) if a.params else None
    bg = Path(a.bg) if a.bg else figure_frame(work)
    over(snapshot(a.effect, a.at, work, params, a.duration), bg).save(a.output)
    print(a.output)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("catalogo", help="all effects with defaults, one tile each")
    p.add_argument("-o", "--output", default=str(EFFECTS / "catalogo.png"))
    p.add_argument("--cols", type=int, default=6)
    p.add_argument("--tile", type=int, default=360, help="tile width in px")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--only", help="comma-separated ids (to check a few)")
    p.add_argument("--work", help="scratch dir (default: a temp dir)")
    p.set_defaults(fn=cmd_catalogo)
    p = sub.add_parser("cuadro", help="one effect at one instant over the figure")
    p.add_argument("effect")
    p.add_argument("--params")
    p.add_argument("--at", type=float)
    p.add_argument("--duration", type=float)
    p.add_argument("--bg", help="background PNG (default: a frame of figura.py)")
    p.add_argument("--work")
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(fn=cmd_cuadro)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
