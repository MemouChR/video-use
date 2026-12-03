"""Person matte + layers for effects that touch the speaker (prototype).

Computes an approximate per-frame matte of the person in a talking-head
window and turns it into layers that `render.py` composites as ordinary
overlays — no change to the render pipeline:

    matte       grey matte video (white = person) for a time window
    cutout      the person alone, transparent WebM (put it AFTER an effect
                overlay in the EDL → the effect passes behind the head)
    rack-focus  opaque clip of the window: background blur ramps while the
                person stays sharp (or the reverse)

Backend: OpenCV only (Haar face detector + GrabCut seeded from the face box
and the previous frame's matte). No model download, no extra dependency.
It is rough: hair edges are soft, objects close in colour to the clothes
can leak into the matte, and fast head turns lag a frame or two. For a clean
result, make the matte with a real segmentation model (MediaPipe Selfie
Segmentation, rembg, RobustVideoMatting, an editor's "remove background")
and pass it with --matte: every command accepts an external matte video
(grey or RGB, same window, any size).

Work on the base the EDL renders (`<edit>/base.mp4`, made by render.py) so
times match `start_in_output`:

    python helpers/matte.py matte  edit/base.mp4 --start 12.4 --duration 3 -o edit/animations/slot_3/matte.mp4
    python helpers/matte.py cutout edit/base.mp4 --start 12.4 --duration 3 --matte edit/animations/slot_3/matte.mp4 \
        -o edit/animations/slot_3/person.webm
    python helpers/matte.py rack-focus edit/base.mp4 --start 12.4 --duration 3 -o edit/animations/slot_4/rack.mp4 \
        --blur 22 --ramp 0.5 --at 0.2

Then in edl.json, after the effect overlay of the same window:
    {"file": "edit/animations/slot_3/person.webm", "start_in_output": 12.4, "duration": 3}

If the cuts change, base.mp4 changes: regenerate the layers.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np


# -------- ffmpeg I/O ---------------------------------------------------------


def probe(video: Path) -> tuple[int, int, str]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", str(video)],
        check=True, capture_output=True, text=True).stdout
    s = json.loads(out)["streams"][0]
    return int(s["width"]), int(s["height"]), s["r_frame_rate"]


def read_frames(video: Path, start: float, dur: float, w: int, h: int, gray: bool = False):
    """Yield frames of [start, start+dur) decoded by ffmpeg (same seek as the render)."""
    pix, ch = ("gray", 1) if gray else ("bgr24", 3)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-i", str(video), "-t", f"{dur:.3f}",
           "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", pix, "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * ch
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            a = np.frombuffer(buf, np.uint8)
            yield a.reshape(h, w) if gray else a.reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.wait()


def writer(out: Path, w: int, h: int, fps: str, alpha: bool = False, gray: bool = False) -> subprocess.Popen:
    if alpha:
        pix_in, enc = "bgra", ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24",
                               "-deadline", "good", "-row-mt", "1", "-auto-alt-ref", "0"]
    else:
        pix_in = "gray" if gray else "bgr24"
        enc = ["-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p"]
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix_in, "-s", f"{w}x{h}",
           "-r", fps, "-i", "-", *enc, "-an", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# -------- matte (Haar + GrabCut, tracked) -------------------------------------


_CASCADE = None


def _face(gray_small: np.ndarray):
    global _CASCADE
    if _CASCADE is None:
        _CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    m = gray_small.shape[1] // 10
    faces = _CASCADE.detectMultiScale(gray_small, 1.1, 5, minSize=(m, m))
    if len(faces) == 0:
        return None
    return max(faces, key=lambda f: f[2] * f[3]).astype(np.float32)


def _priors(shape, face) -> tuple[np.ndarray, np.ndarray]:
    """Probable-person region and sure-person core from a face box."""
    H, W = shape
    fx, fy, fw, fh = face
    cx = fx + fw / 2
    prob = np.zeros((H, W), np.uint8)
    cv2.ellipse(prob, (int(cx), int(fy + fh * 0.40)), (int(fw * 0.66), int(fh * 0.98)), 0, 0, 360, 255, -1)
    # neck → shoulders → chest: narrow beside the head, so the wall next to it stays out
    neck, sh = fy + fh * 1.0, fy + fh * 1.5
    torso = np.array([[cx - fw * 0.42, neck], [cx + fw * 0.42, neck], [cx + fw * 1.3, sh],
                      [cx + fw * 1.9, H], [cx - fw * 1.9, H], [cx - fw * 1.3, sh]], np.int32)
    cv2.fillPoly(prob, [torso], 255)
    core = np.zeros((H, W), np.uint8)
    cv2.ellipse(core, (int(cx), int(fy + fh * 0.55)), (int(fw * 0.33), int(fh * 0.42)), 0, 0, 360, 255, -1)
    cv2.rectangle(core, (int(cx - fw * 0.45), int(fy + fh * 1.5)), (int(cx + fw * 0.45), H - 1), 255, -1)
    return prob, core


def compute_matte(video: Path, start: float, dur: float, work_w: int = 288, verbose: bool = True):
    """Yield one float32 matte (0..1) per frame at work resolution."""
    W, H, _ = probe(video)
    ww = work_w
    wh = int(round(H * ww / W / 2) * 2)
    face_s = None
    prev = None
    soft = None
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    for i, fr in enumerate(read_frames(video, start, dur, ww, wh)):
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        f = _face(g)
        if f is not None:
            face_s = f if face_s is None else 0.6 * face_s + 0.4 * f   # smooth the box
        if face_s is None:
            # no face yet: centre-frame guess
            face_s = np.array([ww * 0.3, wh * 0.2, ww * 0.4, ww * 0.4], np.float32)
        prob, core = _priors((wh, ww), face_s)
        mask = np.full((wh, ww), cv2.GC_BGD, np.uint8)
        if prev is None:
            mask[prob > 0] = cv2.GC_PR_FGD
            mask[core > 0] = cv2.GC_FGD
            iters = 5
        else:
            # the priors bound the person every frame; the previous matte only adds a
            # sure-person core (eroded), so errors cannot ratchet outwards frame after frame
            shrunk = cv2.erode(prev, k, iterations=3)
            mask[prob > 0] = cv2.GC_PR_FGD
            mask[(shrunk > 0) & (prob > 0)] = cv2.GC_FGD
            mask[core > 0] = cv2.GC_FGD
            iters = 3
        bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(fr, mask, None, bgd, fgd, iters, cv2.GC_INIT_WITH_MASK)
        hard = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        # keep the blob that holds the face, fill holes
        n, lab, stats, _ = cv2.connectedComponentsWithStats(hard)
        if n > 1:
            fx, fy, fw, fh = face_s
            cl = lab[min(wh - 1, int(fy + fh / 2)), min(ww - 1, int(fx + fw / 2))]
            if cl == 0:
                cl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            hard = np.where(lab == cl, 255, 0).astype(np.uint8)
        hard = cv2.morphologyEx(hard, cv2.MORPH_CLOSE, k, iterations=2)
        prev = hard
        cur = hard.astype(np.float32) / 255.0
        soft = cur if soft is None else 0.8 * cur + 0.2 * soft   # damp flicker
        if verbose and i % 30 == 0:
            print(f"  matte frame {i}", flush=True)
        yield cv2.GaussianBlur(soft, (5, 5), 0)


def mattes_for(video: Path, start: float, dur: float, ext: Path | None, W: int, H: int):
    """Full-resolution float mattes, from an external matte video or computed."""
    if ext:
        for m in read_frames(ext, 0.0, dur, W, H, gray=True):
            yield m.astype(np.float32) / 255.0
    else:
        for m in compute_matte(video, start, dur):
            yield cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)


# -------- commands -------------------------------------------------------------


def cmd_matte(a) -> None:
    W, H, fps = probe(a.video)
    p = writer(a.output, W, H, fps, gray=True)
    n = 0
    for m in mattes_for(a.video, a.start, a.duration, None, W, H):
        p.stdin.write((np.clip(m, 0, 1) * 255).astype(np.uint8).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"matte: {n} frames → {a.output}")


def cmd_cutout(a) -> None:
    W, H, fps = probe(a.video)
    p = writer(a.output, W, H, fps, alpha=True)
    n = 0
    for fr, m in zip(read_frames(a.video, a.start, a.duration, W, H),
                     mattes_for(a.video, a.start, a.duration, a.matte, W, H)):
        if a.choke:
            m = np.clip((m - a.choke) / max(1e-3, 1 - a.choke), 0, 1)
        rgba = np.dstack([fr, (m * 255).astype(np.uint8)])
        p.stdin.write(rgba.tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"cutout: {n} frames → {a.output}")


def _smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _paste(canvas: np.ndarray, rgb: np.ndarray, alpha: np.ndarray, cx: float, bottom: int) -> None:
    """Alpha-over a (rgb, alpha) sprite onto a premultiplied float RGBA canvas,
    horizontally centred on cx with its last row at `bottom`."""
    H, W = canvas.shape[:2]
    h, w = alpha.shape
    x0, y0 = int(round(cx - w / 2)), bottom - h
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(W, x0 + w), min(H, y0 + h)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    a = alpha[sy0:sy0 + dy1 - dy0, sx0:sx0 + dx1 - dx0, None]
    c = rgb[sy0:sy0 + dy1 - dy0, sx0:sx0 + dx1 - dx0]
    reg = canvas[dy0:dy1, dx0:dx1]
    reg[..., :3] = c * a + reg[..., :3] * (1 - a)
    reg[..., 3:] = a + reg[..., 3:] * (1 - a)


def cmd_clones(a) -> None:
    """Transparent WebM: copies of the person slide out to both sides, smaller,
    darker and a few frames late (an echo), with the real person on top."""
    W, H, fps = probe(a.video)
    num, den = (fps.split("/") + ["1"])[:2]
    rate = float(num) / float(den)
    p = writer(a.output, W, H, fps, alpha=True)
    lag = max(1, int(round(a.lag * rate)))
    hist: list[tuple[np.ndarray, np.ndarray]] = []
    n = 0
    for i, (fr, m) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H),
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H))):
        t = i / rate
        if a.choke:
            m = np.clip((m - a.choke) / max(1e-3, 1 - a.choke), 0, 1)
        f = fr.astype(np.float32) / 255.0
        hist.append((f, m))
        if len(hist) > lag * a.copies + 1:
            hist.pop(0)
        canvas = np.zeros((H, W, 4), np.float32)
        out_k = 1 - _smooth((t - (a.duration - 0.35)) / 0.3)       # fold back at the end
        for k in range(a.copies, 0, -1):                             # farthest first
            src_f, src_m = hist[max(0, len(hist) - 1 - k * lag)]
            prog = _smooth((t - a.at - (k - 1) * 0.08) / 0.4) * out_k
            if prog <= 0:
                continue
            s = a.scale ** k
            sw, sh = max(2, int(W * s)), max(2, int(H * s))
            spr = cv2.resize(src_f, (sw, sh), interpolation=cv2.INTER_AREA) * (1 - a.dim * k)
            sm = cv2.resize(src_m, (sw, sh), interpolation=cv2.INTER_AREA) * prog
            # fade the cut-off bottom of the copy instead of a hard horizontal edge
            ramp = np.clip((sh - np.arange(sh, dtype=np.float32)) / (0.22 * sh), 0, 1)
            sm = sm * ramp[:, None]
            for side in (-1, 1):
                # scale about the eye line so the heads stay in a row
                bottom = int(a.anchor * H + (1 - a.anchor) * H * s)
                _paste(canvas, spr, sm, W / 2 + side * k * a.spacing * W * prog, bottom)
        _paste(canvas, f, m, W / 2, H)                                # the real person on top
        rgb = np.clip(canvas[..., :3] / np.maximum(canvas[..., 3:], 1e-4), 0, 1)
        rgba = np.dstack([(rgb * 255).astype(np.uint8), (np.clip(canvas[..., 3], 0, 1) * 255).astype(np.uint8)])
        p.stdin.write(rgba.tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"clones: {n} frames → {a.output}")


def cmd_rack(a) -> None:
    W, H, fps = probe(a.video)
    num, den = (fps.split("/") + ["1"])[:2]
    rate = float(num) / float(den)
    p = writer(a.output, W, H, fps)
    n = 0
    for i, (fr, m) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H),
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H))):
        t = i / rate
        k = _smooth((t - a.at) / a.ramp) if a.ramp > 0 else 1.0
        if a.reverse:
            k = 1 - k
        # optional release at the end so the cut back to the base is not a jump
        if a.release > 0:
            k *= 1 - _smooth((t - (a.duration - a.release)) / a.release)
        sigma = a.blur * k
        out = fr
        if sigma > 0.3:
            bg = cv2.GaussianBlur(fr, (0, 0), sigma)
            if a.dim:
                bg = (bg.astype(np.float32) * (1 - a.dim * k)).astype(np.uint8)
            mm = m[..., None]
            out = (fr.astype(np.float32) * mm + bg.astype(np.float32) * (1 - mm)).astype(np.uint8)
        p.stdin.write(out.tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"rack-focus: {n} frames → {a.output}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Person matte and layers for talking-head effects (prototype)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, ext=True):
        p.add_argument("video", type=Path, help="base video (use <edit>/base.mp4 so times match the EDL)")
        p.add_argument("--start", type=float, required=True, help="window start, seconds")
        p.add_argument("--duration", type=float, required=True, help="window length, seconds")
        p.add_argument("-o", "--output", type=Path, required=True)
        if ext:
            p.add_argument("--matte", type=Path, help="external matte video for the same window (skips GrabCut)")

    p = sub.add_parser("matte", help="write a grey matte video (white = person)")
    common(p, ext=False)
    p.set_defaults(fn=cmd_matte)

    p = sub.add_parser("cutout", help="person only, transparent WebM; stack it after an effect overlay")
    common(p)
    p.add_argument("--choke", type=float, default=0.15, help="tighten the soft edge (0–0.6)")
    p.set_defaults(fn=cmd_cutout)

    p = sub.add_parser("rack-focus", help="opaque clip: background blur ramps, person stays sharp")
    common(p)
    p.add_argument("--blur", type=float, default=20, help="max blur sigma in px (at 1080 wide ≈ 15–30)")
    p.add_argument("--at", type=float, default=0.2, help="ramp start, seconds into the window")
    p.add_argument("--ramp", type=float, default=0.5, help="ramp length, seconds")
    p.add_argument("--release", type=float, default=0.4, help="seconds at the end to bring focus back (0 = hold)")
    p.add_argument("--dim", type=float, default=0.15, help="darken the background up to this fraction")
    p.add_argument("--reverse", action="store_true", help="start blurred and pull focus to the whole frame")
    p.set_defaults(fn=cmd_rack)

    p = sub.add_parser("clone-row", help="transparent WebM: smaller, late copies of the person to both sides")
    common(p)
    p.add_argument("--copies", type=int, default=2, help="copies per side")
    p.add_argument("--scale", type=float, default=0.7, help="size of each copy relative to the previous one")
    p.add_argument("--spacing", type=float, default=0.34, help="horizontal step per copy, fraction of the width")
    p.add_argument("--lag", type=float, default=0.12, help="seconds each copy runs behind the previous one")
    p.add_argument("--dim", type=float, default=0.18, help="darken each copy by this fraction per step")
    p.add_argument("--at", type=float, default=0.15, help="seconds into the window when the copies slide out")
    p.add_argument("--anchor", type=float, default=0.3, help="height (fraction of H) the copies scale about; ~eye line")
    p.add_argument("--choke", type=float, default=0.15, help="tighten the soft edge (0–0.6)")
    p.set_defaults(fn=cmd_clones)

    a = ap.parse_args()
    if not a.video.exists():
        sys.exit(f"not found: {a.video}")
    a.fn(a)


if __name__ == "__main__":
    main()
