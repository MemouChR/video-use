"""Effects that process the video itself instead of drawing on top of it.

Each command turns a window of the base video into an opaque clip that
`render.py` composites as an ordinary overlay (same flow as `matte.py`):

    grade-slider   a divider sweeps across the shot: graded on one side, original on the other
    film           the shot turns into a film look (tone, halation, vignette, grain)
    palette        picks 5 colours from the shot (JSON for the `eyedropper` effect)
                   and writes the clip that turns graded once they are picked
    feed           transition: the shot swipes up like a social feed, with motion blur
    thumbs         short frame strips of the video, so storyboard-deck, playing-grid
                   and video-card can show it playing (writes thumbs.json)

Work on `<edit>/base.mp4` so times match `start_in_output`:

    python helpers/look.py grade-slider edit/base.mp4 --start 8 --duration 3.5 -o edit/animations/slot_1/slider.mp4
    python helpers/look.py film         edit/base.mp4 --start 20 --duration 3 -o edit/animations/slot_2/film.mp4
    python helpers/look.py palette      edit/base.mp4 --start 30 --duration 4 -o edit/animations/slot_3/grade.mp4
    python helpers/look.py feed         edit/base.mp4 --start 12.15 --duration 0.5 -o edit/animations/slot_4/feed.mp4
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matte import _rate, _smooth, probe, read_frames, writer  # noqa: E402

LOOKS = ("film", "warm", "cool", "bw")
# palette: an accent is a colour this far from grey in Lab (8-bit, 0-~180)
# covering at least this share of the safe area, and not already one of the clusters
ACCENT_CHROMA = 22
ACCENT_MIN_SHARE = 0.004
ACCENT_MIN_DIST = 14


def _vignette(W: int, H: int, strength: float) -> np.ndarray:
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / (W * 0.72)) ** 2 + ((y - H * 0.46) / (H * 0.62)) ** 2)
    return (1 - strength * np.clip((r - 0.45) / 0.75, 0, 1) ** 1.4)[..., None]


class Grader:
    """BGR uint8 frame -> graded frame. Seeded, so the same window renders the same."""

    def __init__(self, look: str, W: int, H: int, grain: float = 1.0, seed: int = 7):
        self.look, self.W, self.H, self.grain = look, W, H, grain
        self.vig = _vignette(W, H, {"film": 0.72, "warm": 0.3, "cool": 0.4, "bw": 0.4}[look])
        self.rng = np.random.default_rng(seed)

    def __call__(self, fr: np.ndarray) -> np.ndarray:
        x = fr.astype(np.float32) / 255.0
        lum = (x @ np.array([0.114, 0.587, 0.299], np.float32))[..., None]
        sat = {"film": 0.68, "warm": 1.05, "cool": 0.55, "bw": 0.0}[self.look]
        x = lum + (x - lum) * sat
        # S-curve
        k = {"film": 0.85, "warm": 0.3, "cool": 0.25, "bw": 0.55}[self.look]
        x = x * (1 - k) + (x * x * (3 - 2 * x)) * k
        shadows, highs = (1 - lum) ** 2, lum ** 2
        bgr = lambda b, g, r: np.array([b, g, r], np.float32)
        if self.look == "film":                       # teal shadows, amber highlights, lifted black
            x = x * 0.93 + shadows * bgr(0.05, 0.03, -0.045) + highs * bgr(-0.15, -0.02, 0.07)
            x = x * 0.9 + 0.045
        elif self.look == "warm":
            x = x * bgr(0.9, 1.0, 1.08) + highs * bgr(-0.03, 0.01, 0.03)
        elif self.look == "cool":
            x = x * bgr(1.1, 1.0, 0.88) * 0.86 + 0.02
        if self.look in ("film", "warm"):             # halation: bright areas bleed red
            hot = np.clip((lum[..., 0] - 0.72) / 0.28, 0, 1)
            small = cv2.resize(hot, (self.W // 8, self.H // 8), interpolation=cv2.INTER_AREA)
            glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 3), (self.W, self.H))[..., None]
            x = x + glow * bgr(0.03, 0.07, 0.22)
        x = x * self.vig
        if self.grain and self.look in ("film", "bw"):
            n = self.rng.standard_normal((self.H // 2, self.W // 2)).astype(np.float32)
            n = cv2.resize(n, (self.W, self.H), interpolation=cv2.INTER_LINEAR)[..., None]
            x = x + n * 0.045 * self.grain * (1 - 0.5 * lum)
        return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def _fade(t: float, dur: float, at: float, ramp: float, release: float) -> float:
    k = _smooth((t - at) / max(ramp, 1e-3))
    if release > 0:
        k = min(k, 1 - _smooth((t - (dur - release)) / release))
    return k


def _mix(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    return a if k <= 0 else b if k >= 1 else cv2.addWeighted(a, 1 - k, b, k, 0)


def _slider_pos(f: float, keep: bool) -> float:
    """Divider position (0..1 of the width) at fraction f of the window: sweeps
    in, hesitates back, completes, and unless `keep` goes back to the original."""
    keys = [(0.0, 0.0), (0.08, 0.0), (0.34, 0.66), (0.52, 0.36), (0.72, 1.0)]
    keys += [(1.0, 1.0)] if keep else [(0.84, 1.0), (0.98, 0.0), (1.0, 0.0)]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if f <= t1:
            return v0 + (v1 - v0) * _smooth((f - t0) / (t1 - t0))
    return keys[-1][1]


def cmd_grade_slider(a) -> None:
    W, H, fps = probe(a.video)
    rate, U = _rate(fps), min(W, H) / 1080.0
    grade = Grader(a.look, W, H, a.grain, a.seed)
    p = writer(a.output, W, H, fps)
    n, cy, r = 0, int(H * a.handle_y / 100), int(46 * U)
    lw = max(2, int(7 * U))
    for i, fr in enumerate(read_frames(a.video, a.start, a.duration, W, H)):
        x = int(round(_slider_pos(i / rate / a.duration, a.keep) * W))
        out = fr.copy()
        if x > 0:
            out[:, :x] = grade(fr)[:, :x]
        if 0 < x < W:
            cv2.rectangle(out, (x - lw // 2, 0), (x + lw // 2, H), (245, 245, 245), -1)
            cv2.circle(out, (x, cy), r, (245, 245, 245), -1, cv2.LINE_AA)
            for s in (-1, 1):                          # the two arrow heads of the handle
                tri = np.array([[x + s * int(30 * U), cy], [x + s * int(10 * U), cy - int(17 * U)],
                                [x + s * int(10 * U), cy + int(17 * U)]])
                cv2.fillPoly(out, [tri], (42, 48, 23), cv2.LINE_AA)
        p.stdin.write(out.tobytes()); n += 1
    p.stdin.close(); p.wait()
    print(f"grade-slider ({a.look}): {n} frames → {a.output}")


def _graded_clip(a, at: float, ramp: float, release: float) -> int:
    W, H, fps = probe(a.video)
    rate = _rate(fps)
    grade = Grader(a.look, W, H, a.grain, a.seed)
    p = writer(a.output, W, H, fps)
    n = 0
    for i, fr in enumerate(read_frames(a.video, a.start, a.duration, W, H)):
        k = _fade(i / rate, a.duration, at, ramp, release)
        p.stdin.write(_mix(fr, grade(fr), k).tobytes() if k > 0 else fr.tobytes()); n += 1
    p.stdin.close(); p.wait()
    return n


def cmd_film(a) -> None:
    n = _graded_clip(a, a.at, a.ramp, a.release)
    print(f"film ({a.look}): {n} frames → {a.output}")


def pick_colors(frame: np.ndarray, count: int = 5) -> list[dict]:
    """`count` representative colours of a BGR frame, dark to light, each with a
    point of the frame (percent) where that colour really is.

    k-means alone keeps the colours that cover the most area, so a shot with a
    small vivid patch (a plant, a sign, a T-shirt) gives only muted tones. When
    the shot has one, a slot is kept for its accent: the most saturated colour
    that covers at least a little of the safe area."""
    H, W = frame.shape[:2]
    sw = 96
    sh = max(8, int(round(H * sw / W)))
    small = cv2.blur(cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA), (3, 3))
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    yy, xx = np.mgrid[0:sh, 0:sw]
    xy = np.stack([xx.ravel() / sw, yy.ravel() / sh], 1)
    # keep the dropper inside the safe area (not under the swatch panel or the platform UI)
    safe = (xy[:, 0] > 0.1) & (xy[:, 0] < 0.9) & (xy[:, 1] > 0.1) & (xy[:, 1] < 0.6)

    chroma = np.hypot(lab[:, 1] - 128, lab[:, 2] - 128)
    vivid = np.flatnonzero(safe & (chroma >= ACCENT_CHROMA))
    accent = None
    if count > 1 and len(vivid) >= ACCENT_MIN_SHARE * safe.sum():
        top = vivid[chroma[vivid] >= np.percentile(chroma[vivid], 75)]
        accent = np.median(lab[top], 0)

    cv2.setRNGSeed(3)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    k = count - 1 if accent is not None else count
    _, labels, centers = cv2.kmeans(lab, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    labels = labels.ravel()
    if accent is not None and np.sqrt(((centers - accent) ** 2).sum(1)).min() < ACCENT_MIN_DIST:
        # a cluster already holds it: plain k-means with every slot
        accent = None
        _, labels, centers = cv2.kmeans(lab, count, None, crit, 4, cv2.KMEANS_PP_CENTERS)
        labels = labels.ravel()
    pools = [(centers[c], np.flatnonzero((labels == c) & safe), np.flatnonzero(labels == c))
             for c in range(len(centers))]
    if accent is not None:
        pools.append((accent, vivid, vivid))

    out = []
    for center, idx, fallback in sorted(pools, key=lambda p: p[0][0]):
        if not len(idx):
            idx = fallback
        if not len(idx):
            continue
        best = idx[np.argmin(((lab[idx] - center) ** 2).sum(1))]
        b, g, r = small.reshape(-1, 3)[best]
        out.append({"hex": f"#{r:02X}{g:02X}{b:02X}",
                    "x_pct": round(float(xy[best, 0]) * 100, 1), "y_pct": round(float(xy[best, 1]) * 100, 1)})
    return out


def cmd_palette(a) -> None:
    W, H, _ = probe(a.video)
    frames = list(read_frames(a.video, a.start + a.sample, 0.1, W, H))
    if not frames:
        sys.exit("palette: no frame at --start + --sample")
    colors = pick_colors(frames[0])
    out_json = a.colors or a.output.with_name("colors.json")
    out_json.write_text(json.dumps({"colors": colors}, indent=2), encoding="utf-8")
    n = _graded_clip(a, a.at, a.ramp, a.release)
    print(f"palette ({a.look}): {n} frames → {a.output}; {len(colors)} colours → {out_json}")


def cmd_feed(a) -> None:
    W, H, fps = probe(a.video)
    frames = list(read_frames(a.video, a.start, a.duration, W, H))
    if len(frames) < 4:
        sys.exit("feed: window too short")
    rate = _rate(fps)
    cut = int(round((a.cut if a.cut is not None else a.duration / 2) * rate))
    cut = min(max(cut, 1), len(frames) - 1)
    gap = int(H * 0.02)
    total = H + gap

    def pos(i: int) -> float:                          # 0 = old shot, 1 = new shot in place
        f = min(max(i / (len(frames) - 1), 0.0), 1.0)
        return f * f * f * (f * (f * 6 - 15) + 10)

    p = writer(a.output, W, H, fps)
    for i, fr in enumerate(frames):
        old = fr if i < cut else frames[cut - 1]
        new = frames[cut] if i < cut else fr
        strip = np.zeros((H * 2 + gap, W, 3), np.uint8)
        strip[:H] = old
        strip[total:] = new
        y = int(round(pos(i) * total))
        out = strip[y:y + H]
        blur = int(abs(pos(i + 1) - pos(i - 1)) / 2 * total * a.blur)
        if blur > 2:
            out = cv2.blur(out, (1, blur))
        p.stdin.write(np.ascontiguousarray(out).tobytes())
    p.stdin.close(); p.wait()
    print(f"feed: {len(frames)} frames → {a.output}")


def thumb_times(start: float, duration: float, count: int, length: float) -> list[float]:
    """Start second of each strip: spread over the range, each one fitting inside it."""
    room = max(duration - length, 0.0)
    return [round(start + room * (i + 0.5) / count, 3) for i in range(count)]


def cmd_thumbs(a) -> None:
    if a.duration is None:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                              str(a.video)], check=True, capture_output=True, text=True).stdout
        a.duration = float(out) - a.start
    a.output.mkdir(parents=True, exist_ok=True)
    W, H, _ = probe(a.video)
    height = int(round(a.width * H / W / 2) * 2)
    clips = []
    for i, t in enumerate(thumb_times(a.start, a.duration, a.count, a.frames / a.fps)):
        path = (a.output / f"thumb_{i + 1}.jpg").resolve()
        # tpad repeats the last frame, so a strip near the end of the video still has all its frames
        vf = (f"fps={a.fps},scale={a.width}:{height},tpad=stop_mode=clone:stop={a.frames},"
              f"tile={a.frames}x1")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(a.video),
                        "-vf", vf, "-frames:v", "1", "-q:v", "4", "-update", "1", str(path)], check=True)
        clips.append({"src": path.as_posix()})
    out_json = a.output / "thumbs.json"
    out_json.write_text(json.dumps({"clips": clips, "frames": a.frames, "strip_fps": a.fps,
                                    "aspect": round(a.width / height, 4)}, indent=2), encoding="utf-8")
    print(f"thumbs: {len(clips)} strips of {a.frames} frames → {out_json}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Effects that process the video (grade, film look, transitions)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, look=None):
        p.add_argument("video", type=Path, help="base video (use <edit>/base.mp4 so times match the EDL)")
        p.add_argument("--start", type=float, required=True, help="window start, seconds")
        p.add_argument("--duration", type=float, required=True, help="window length, seconds")
        p.add_argument("-o", "--output", type=Path, required=True)
        if look:
            p.add_argument("--look", choices=LOOKS, default=look)
            p.add_argument("--grain", type=float, default=1.0, help="film grain strength (film and bw)")
            p.add_argument("--seed", type=int, default=7)

    def timing(p, at, ramp, release):
        p.add_argument("--at", type=float, default=at, help="seconds into the window when the look starts")
        p.add_argument("--ramp", type=float, default=ramp, help="seconds to reach the full look")
        p.add_argument("--release", type=float, default=release, help="seconds at the end to return (0 = hold)")

    p = sub.add_parser("grade-slider", help="divider sweeping between graded and original")
    common(p, "film")
    p.add_argument("--keep", action="store_true", help="end fully graded instead of sweeping back")
    p.add_argument("--handle-y", type=float, default=70, help="height of the round handle, percent")
    p.set_defaults(fn=cmd_grade_slider)

    p = sub.add_parser("film", help="the shot turns into a film look")
    common(p, "film")
    timing(p, 0.15, 0.35, 0.3)
    p.set_defaults(fn=cmd_film)

    p = sub.add_parser("palette", help="colours for the eyedropper effect + the graded clip")
    common(p, "cool")
    timing(p, 2.4, 0.4, 0.3)
    p.add_argument("--sample", type=float, default=0.3, help="second of the window the colours are taken from")
    p.add_argument("--colors", type=Path, help="JSON output (default: colors.json next to --output)")
    p.set_defaults(fn=cmd_palette)

    p = sub.add_parser("feed", help="swipe-up transition with motion blur (put the window across a cut)")
    common(p)
    p.add_argument("--cut", type=float, help="second of the window where the new shot starts (default: middle)")
    p.add_argument("--blur", type=float, default=1.4, help="motion blur, multiple of the distance per frame")
    p.set_defaults(fn=cmd_feed)

    p = sub.add_parser("thumbs", help="frame strips of the video for the thumbnail effects")
    p.add_argument("video", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True, help="folder for the strips and thumbs.json")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--duration", type=float, help="range to sample (default: to the end)")
    p.add_argument("--frames", type=int, default=24, help="frames per strip")
    p.add_argument("--fps", type=int, default=12, help="playback rate of the strip")
    p.add_argument("--width", type=int, default=360, help="width of each frame in px")
    p.set_defaults(fn=cmd_thumbs)

    a = ap.parse_args()
    if not a.video.exists():
        sys.exit(f"not found: {a.video}")
    a.fn(a)


if __name__ == "__main__":
    main()
