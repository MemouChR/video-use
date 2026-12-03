"""Person matte + layers for effects that touch the speaker.

Computes a per-frame matte of the person (or just the head) in a
talking-head window and turns it into layers that `render.py` composites as
ordinary overlays — no change to the render pipeline:

    matte          grey matte video (white = person; --part head = hair + face)
    cutout         the person alone, transparent WebM (put it AFTER an effect
                   overlay in the EDL → the effect passes behind the head)
    rack-focus     opaque clip: background blur ramps, the person stays sharp
    clone-row      transparent WebM: smaller, late copies of the person to the sides
    dolly-zoom     opaque clip: background zooms about the face, person keeps its size
    head-stack     transparent WebM: copies of the head pop up stacked on top of it
    layer-explode  opaque clip: background, person and a graphic split into 3D planes

Backends (--backend auto picks the first available):
  mediapipe  MediaPipe Image Segmenter, selfie multiclass model (person, hair,
             face...). Downloaded once from Google's model storage into
             $VIDEO_USE_CACHE or ~/.cache/video-use/models — never into the repo.
             Edge snapped with a guided filter, motion-aware temporal blend.
  opencv     fallback without extra packages: Haar face + GrabCut. Rough
             (wall leaks beside the shoulders, loses profile turns).
  --matte    any external matte video of the same window (RVM, an editor's
             "remove background"...) overrides both.

dolly-zoom and layer-explode need the background behind the person: a clean
plate is built from the window itself (static camera assumed) and what the
person never uncovers is inpainted and softened.

Work on the base the EDL renders (`<edit>/base.mp4`, made by render.py) so
times match `start_in_output`:

    python helpers/matte.py cutout edit/base.mp4 --start 12.4 --duration 3 -o edit/animations/slot_3/person.webm
    python helpers/matte.py rack-focus edit/base.mp4 --start 12.4 --duration 3 -o edit/animations/slot_4/rack.mp4

Then in edl.json, after the effect overlay of the same window:
    {"file": "edit/animations/slot_3/person.webm", "start_in_output": 12.4, "duration": 3}

If the cuts change, base.mp4 changes: regenerate the layers.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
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


# -------- matte (OpenCV fallback: Haar + GrabCut, tracked) -------------------------------------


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


# -------- matte (MediaPipe Image Segmenter, default) --------------------------

MODEL_BASE = "https://storage.googleapis.com/mediapipe-models/image_segmenter"
# multiclass: 0 background, 1 hair, 2 body skin, 3 face skin, 4 clothes, 5 accessories
MODEL = ("selfie_multiclass_256x256.tflite",
         f"{MODEL_BASE}/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite")


def cache_dir() -> Path:
    """Models live outside the repo: $VIDEO_USE_CACHE or ~/.cache/video-use."""
    return Path(os.environ.get("VIDEO_USE_CACHE") or Path.home() / ".cache" / "video-use")


def model_path() -> Path:
    name, url = MODEL
    dst = cache_dir() / "models" / name
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {name} (once) from {url}", flush=True)
        tmp = dst.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(dst)
    return dst


def mediapipe_available() -> bool:
    try:
        from mediapipe.tasks.python import vision  # noqa: F401
        return True
    except ImportError:
        return False


def _refine(m: np.ndarray, guide_bgr: np.ndarray) -> np.ndarray:
    """Snap the soft edge to image edges (guided filter if opencv-contrib is there)."""
    gx = getattr(cv2, "ximgproc", None)
    if gx is not None and hasattr(gx, "guidedFilter"):
        # float guide: with a uint8 guide guidedFilter can return NaN blocks (opencv 5.1)
        g = cv2.cvtColor(guide_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        out = gx.guidedFilter(g, m, 4, 1e-3)
        if np.isfinite(out).all():
            return np.clip(out, 0, 1)
    return cv2.GaussianBlur(m, (5, 5), 0)


def compute_matte_mp(video: Path, start: float, dur: float, part: str = "person",
                     work_w: int = 540, verbose: bool = True):
    """Yield one float32 matte (0..1) per frame at work resolution.

    part: person (everything but background) | head (hair + face skin)
    Stabilised: hard levels on the confidence, guided-filter edge, and a
    motion-aware blend with the previous frame (still areas settle, moving
    edges follow at once — no ghosting).
    """
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    W, H, fps = probe(video)
    num, den = (fps.split("/") + ["1"])[:2]
    rate = float(num) / float(den)
    ww = work_w
    wh = int(round(H * ww / W / 2) * 2)
    opts = vision.ImageSegmenterOptions(
        base_options=BaseOptions(model_asset_path=str(model_path())),
        running_mode=vision.RunningMode.VIDEO,
        output_confidence_masks=True, output_category_mask=False)
    prev = None
    with vision.ImageSegmenter.create_from_options(opts) as seg:
        for i, fr in enumerate(read_frames(video, start, dur, ww, wh)):
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(fr[..., ::-1]))
            cm = [c.numpy_view().reshape(wh, ww) for c in
                  seg.segment_for_video(img, int(round(i * 1000 / rate))).confidence_masks]
            m = (cm[1] + cm[3]) if part == "head" else (1.0 - cm[0])
            m = np.clip((m.astype(np.float32) - 0.25) / 0.5, 0, 1)
            if part == "head":
                # keep the blob with most head pixels (drops stray skin/hair elsewhere)
                n, lab, stats, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
                if n > 1:
                    keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
                    m = m * cv2.dilate((lab == keep).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
            m = _refine(m, fr)
            if prev is not None:
                w = np.clip(np.abs(m - prev) / 0.25, 0.4, 1.0)
                m = w * m + (1 - w) * prev
            prev = m
            if verbose and i % 30 == 0:
                print(f"  matte frame {i}", flush=True)
            yield m


def mattes_for(video: Path, start: float, dur: float, ext: Path | None, W: int, H: int,
               backend: str = "auto", part: str = "person"):
    """Full-resolution float mattes: external matte video, MediaPipe, or OpenCV."""
    if ext:
        for m in read_frames(ext, 0.0, dur, W, H, gray=True):
            yield m.astype(np.float32) / 255.0
        return
    if backend == "auto":
        backend = "mediapipe" if mediapipe_available() else "opencv"
    if backend == "mediapipe":
        gen = compute_matte_mp(video, start, dur, part=part)
    else:
        if part != "person":
            sys.exit("--part head needs the mediapipe backend")
        gen = compute_matte(video, start, dur)
    for m in gen:
        yield cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)


# -------- commands -------------------------------------------------------------


def cmd_matte(a) -> None:
    W, H, fps = probe(a.video)
    p = writer(a.output, W, H, fps, gray=True)
    n = 0
    for m in mattes_for(a.video, a.start, a.duration, None, W, H, a.backend, a.part):
        p.stdin.write((np.clip(m, 0, 1) * 255).astype(np.uint8).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"matte: {n} frames → {a.output}")


def cmd_cutout(a) -> None:
    W, H, fps = probe(a.video)
    p = writer(a.output, W, H, fps, alpha=True)
    n = 0
    for fr, m in zip(read_frames(a.video, a.start, a.duration, W, H),
                     mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, a.part)):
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
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, a.part))):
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
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, a.part))):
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


# -------- clean plate + camera-style effects --------------------------------------


def _rate(fps: str) -> float:
    num, den = (fps.split("/") + ["1"])[:2]
    return float(num) / float(den)


def _window(a, W: int, H: int, part: str = "person", work_w: int = 540):
    """Mattes of the window kept in memory at work resolution (uint8), so
    effects that need two passes (clean plate, then render) segment once."""
    wh = int(round(H * work_w / W / 2) * 2)
    return [cv2.resize((np.clip(m, 0, 1) * 255).astype(np.uint8), (work_w, wh), interpolation=cv2.INTER_AREA)
            for m in mattes_for(a.video, a.start, a.duration, a.matte if part == "person" else None,
                                W, H, a.backend, part)]


def _full(m8: np.ndarray, W: int, H: int) -> np.ndarray:
    return cv2.resize(m8, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0


def clean_plate(a, W: int, H: int, mattes: list[np.ndarray]) -> np.ndarray:
    """Background without the person: per-pixel mean of the frames where that
    pixel is background (static camera), then inpaint what the person never
    uncovered. Returns BGR uint8."""
    acc = np.zeros((H, W, 3), np.float32)
    wsum = np.zeros((H, W, 1), np.float32)
    k = np.ones((15, 15), np.uint8)
    for fr, m8 in zip(read_frames(a.video, a.start, a.duration, W, H), mattes):
        bgw = 1.0 - _full(cv2.dilate(m8, k), W, H)[..., None]   # stay clear of the soft edge
        bgw = bgw ** 4
        acc += fr.astype(np.float32) * bgw
        wsum += bgw
    plate = (acc / np.maximum(wsum, 1e-3)).astype(np.uint8)
    hole = (wsum[..., 0] < 0.05).astype(np.uint8) * 255
    if hole.any():
        # inpaint at reduced size (fast), then soften the filled area so it reads as out-of-focus wall
        sw, sh = W // 4, H // 4
        small = cv2.inpaint(cv2.resize(plate, (sw, sh), interpolation=cv2.INTER_AREA),
                            cv2.resize(hole, (sw, sh), interpolation=cv2.INTER_NEAREST), 9, cv2.INPAINT_TELEA)
        fill = cv2.GaussianBlur(cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 6)
        hm = cv2.GaussianBlur(hole.astype(np.float32) / 255.0, (0, 0), 8)[..., None]
        plate = (plate.astype(np.float32) * (1 - hm) + fill.astype(np.float32) * hm).astype(np.uint8)
    return plate


def _bg_only(fr: np.ndarray, m: np.ndarray, plate: np.ndarray) -> np.ndarray:
    """Live background with the person replaced by the plate."""
    md = cv2.GaussianBlur(cv2.dilate(m, np.ones((21, 21), np.uint8)), (0, 0), 5)[..., None]
    return (fr.astype(np.float32) * (1 - md) + plate.astype(np.float32) * md).astype(np.uint8)


def _anchor(m: np.ndarray, W: int, H: int) -> tuple[float, float]:
    """Point between the eyes, roughly: centroid of the top third of the person."""
    ys, xs = np.nonzero(m > 0.5)
    if len(ys) == 0:
        return W / 2, H * 0.35
    top = ys.min()
    sel = ys < top + (H - top) * 0.25
    return float(xs[sel].mean()), float(top + (H - top) * 0.16)


def _ease_window(t: float, dur: float, at: float, ramp: float, release: float) -> float:
    k = _smooth((t - at) / ramp) if ramp > 0 else 1.0
    if release > 0:
        k *= 1 - _smooth((t - (dur - release)) / release)
    return k


def cmd_dolly(a) -> None:
    """Opaque clip: the background zooms (in by default) about the face while
    the person keeps their size — the 'vertigo' shot, faked from one take."""
    W, H, fps = probe(a.video)
    rate = _rate(fps)
    mattes = _window(a, W, H)
    plate = clean_plate(a, W, H, mattes)
    p = writer(a.output, W, H, fps)
    cx = cy = None
    n = 0
    for i, (fr, m8) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H), mattes)):
        t = i / rate
        m = _full(m8, W, H)
        ax, ay = _anchor(m, W, H)
        cx, cy = (ax, ay) if cx is None else (0.9 * cx + 0.1 * ax, 0.9 * cy + 0.1 * ay)
        k = _ease_window(t, a.duration, a.at, a.ramp, a.release)
        z = 1 + (a.zoom - 1) * k
        bg = _bg_only(fr, m, plate)
        M = np.float32([[z, 0, cx * (1 - z)], [0, z, cy * (1 - z)]])
        bg = cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if a.blur > 0 and k > 0:
            bg = cv2.GaussianBlur(bg, (0, 0), 0.3 + a.blur * k)
        if a.dim > 0:
            bg = (bg.astype(np.float32) * (1 - a.dim * k)).astype(np.uint8)
        mm = m[..., None]
        out = (fr.astype(np.float32) * mm + bg.astype(np.float32) * (1 - mm)).astype(np.uint8)
        p.stdin.write(out.tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"dolly-zoom: {n} frames → {a.output}")


def cmd_head_stack(a) -> None:
    """Transparent WebM: copies of the head pop up one on top of the other,
    each a little smaller and a few frames late (a totem of heads)."""
    W, H, fps = probe(a.video)
    rate = _rate(fps)
    heads = _window(a, W, H, part="head")
    p = writer(a.output, W, H, fps, alpha=True)
    lag = max(1, int(round(a.lag * rate)))
    hist: list[tuple[np.ndarray, np.ndarray]] = []
    pop = lambda x: 0.0 if x <= 0 else (1.0 if x >= 1 else 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2)
    n = 0
    for i, (fr, h8) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H), heads)):
        t = i / rate
        hm = _full(h8, W, H)
        hist.append((fr.astype(np.float32) / 255.0, hm))
        if len(hist) > lag * a.copies + 1:
            hist.pop(0)
        canvas = np.zeros((H, W, 4), np.float32)
        ys, xs = np.nonzero(hm > 0.5)
        if len(ys):
            x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
            top = float(y0)
            cx = (x0 + x1) / 2
            out_k = 1 - _smooth((t - (a.duration - 0.35)) / 0.3)
            # build the stack bottom-up; draw top-down so lower copies overlap the ones above
            placed = []
            for k in range(1, a.copies + 1):
                f_src, m_src = hist[max(0, len(hist) - 1 - k * lag)]
                sy, sx = np.nonzero(m_src > 0.5)
                if not len(sy):
                    break
                bx0, bx1, by0, by1 = sx.min(), sx.max() + 1, sy.min(), sy.max() + 1
                s = a.scale ** k
                g = pop((t - a.at - (k - 1) * a.gap) / 0.35) * out_k
                if g <= 0:
                    break
                cw, ch = bx1 - bx0, by1 - by0
                sw, sh = max(2, int(cw * s * g)), max(2, int(ch * s * g))
                spr = cv2.resize(f_src[by0:by1, bx0:bx1], (sw, sh), interpolation=cv2.INTER_AREA)
                sm = cv2.resize(m_src[by0:by1, bx0:bx1], (sw, sh), interpolation=cv2.INTER_AREA)
                bottom = int(top + ch * s * a.overlap * g)         # chin tucks into the hair below
                placed.append((spr * (1 - a.dim * k), sm, cx + (k % 2 * 2 - 1) * a.sway * W * g, bottom))
                top = bottom - sh
            for spr, sm, x, bottom in reversed(placed):
                _paste(canvas, spr, sm, x, bottom)
        rgb = np.clip(canvas[..., :3] / np.maximum(canvas[..., 3:], 1e-4), 0, 1)
        rgba = np.dstack([(rgb * 255).astype(np.uint8), (np.clip(canvas[..., 3], 0, 1) * 255).astype(np.uint8)])
        p.stdin.write(rgba.tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"head-stack: {n} frames → {a.output}")


def read_rgba(video: Path, dur: float, w: int, h: int):
    """Frames of a (transparent) overlay from its start; libvpx keeps WebM alpha."""
    pre = ["-c:v", "libvpx-vp9"] if video.suffix.lower() == ".webm" else []
    cmd = ["ffmpeg", "-v", "error", *pre, "-i", str(video), "-t", f"{dur:.3f}",
           "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgra", "-"]
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * 4
    try:
        while True:
            buf = pr.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 4)
    finally:
        pr.stdout.close()
        pr.wait()
    while True:   # overlay shorter than the window: transparent from here on
        yield np.zeros((h, w, 4), np.uint8)


def cmd_explode(a) -> None:
    """Opaque clip: the shot splits into planes — background, person and an
    optional graphic — that swing round in 3D with depth between them, hold,
    and fold back flat."""
    W, H, fps = probe(a.video)
    rate = _rate(fps)
    mattes = _window(a, W, H)
    plate = clean_plate(a, W, H, mattes)
    gfx = read_rgba(a.overlay, a.duration, W, H) if a.overlay else None
    p = writer(a.output, W, H, fps)
    f = W * 1.6                                   # focal length (px)
    ink = np.array(list(bytes.fromhex(a.void.lstrip("#")))[::-1], np.float32)   # BGR
    n = 0
    for i, (fr, m8) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H), mattes)):
        t = i / rate
        m = _full(m8, W, H)
        k = _ease_window(t, a.duration, a.at, a.ramp, a.release)
        ang = np.radians(a.angle) * k
        tilt = np.radians(a.tilt) * k
        depth = a.depth * W * k
        dist = f * (1 + a.pullback * k)          # camera backs off so the planes fit
        layers = [(_bg_only(fr, m, plate), np.ones((H, W), np.float32), depth)]
        layers.append((fr, m, 0.0))
        if gfx is not None:
            g = next(gfx)
            layers.append((g[..., :3], g[..., 3].astype(np.float32) / 255.0, -depth))
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = ink
        src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
        ca, sa, ct, st = np.cos(ang), np.sin(ang), np.cos(tilt), np.sin(tilt)
        for img, al, z in layers:                 # back to front
            pts = []
            for (x, y) in src:
                X, Y, Z = x - W / 2, y - H / 2, z
                X, Z = X * ca + Z * sa, -X * sa + Z * ca          # yaw
                Y, Z = Y * ct - Z * st, Y * st + Z * ct          # pitch
                s = f / (dist + Z)
                pts.append([W / 2 + X * s, H / 2 + Y * s])
            Mp = cv2.getPerspectiveTransform(src, np.float32(pts))
            wi = cv2.warpPerspective(img, Mp, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32)
            wa = cv2.warpPerspective(al, Mp, (W, H), flags=cv2.INTER_LINEAR)[..., None]
            if z > 0 and a.dim > 0:
                wi *= 1 - a.dim * k
            canvas = wi * wa + canvas * (1 - wa)
        p.stdin.write(np.clip(canvas, 0, 255).astype(np.uint8).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"layer-explode: {n} frames → {a.output}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Person matte and layers for talking-head effects")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, ext=True):
        p.add_argument("video", type=Path, help="base video (use <edit>/base.mp4 so times match the EDL)")
        p.add_argument("--start", type=float, required=True, help="window start, seconds")
        p.add_argument("--duration", type=float, required=True, help="window length, seconds")
        p.add_argument("-o", "--output", type=Path, required=True)
        if ext:
            p.add_argument("--matte", type=Path, help="external matte video for the same window (skips segmentation)")
        p.add_argument("--backend", choices=["auto", "mediapipe", "opencv"], default="auto",
                       help="auto = MediaPipe if installed (model cached in ~/.cache/video-use), else OpenCV GrabCut")
        p.add_argument("--part", choices=["person", "head"], default="person",
                       help="what the matte covers (head = hair + face, MediaPipe only)")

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

    def window_args(p, at=0.15, ramp=0.9, release=0.5):
        p.add_argument("--at", type=float, default=at, help="seconds into the window when the move starts")
        p.add_argument("--ramp", type=float, default=ramp, help="seconds to reach the full move")
        p.add_argument("--release", type=float, default=release, help="seconds at the end to return (0 = hold)")

    p = sub.add_parser("dolly-zoom", help="opaque clip: background zooms about the face, person keeps its size")
    common(p)
    window_args(p, ramp=1.6, release=0.0)
    p.add_argument("--zoom", type=float, default=1.35, help="background scale at full move (<1 zooms out)")
    p.add_argument("--blur", type=float, default=2.0, help="background blur sigma added with the move")
    p.add_argument("--dim", type=float, default=0.1, help="darken the background up to this fraction")
    p.set_defaults(fn=cmd_dolly)

    p = sub.add_parser("head-stack", help="transparent WebM: copies of the head pop up stacked on top of it")
    common(p)
    p.add_argument("--copies", type=int, default=3, help="heads in the stack")
    p.add_argument("--scale", type=float, default=0.8, help="size of each head relative to the one below")
    p.add_argument("--overlap", type=float, default=0.22, help="how far each chin tucks into the head below (fraction)")
    p.add_argument("--sway", type=float, default=0.015, help="alternate sideways offset, fraction of width")
    p.add_argument("--lag", type=float, default=0.1, help="seconds each head runs behind the one below")
    p.add_argument("--gap", type=float, default=0.14, help="seconds between pops")
    p.add_argument("--at", type=float, default=0.15, help="first pop, seconds into the window")
    p.add_argument("--dim", type=float, default=0.06, help="darken each head by this fraction per step")
    p.set_defaults(fn=cmd_head_stack)

    p = sub.add_parser("layer-explode", help="opaque clip: background, person and a graphic split into 3D planes")
    common(p)
    window_args(p, ramp=0.8, release=0.6)
    p.add_argument("--overlay", type=Path, help="graphic for the front plane (e.g. an effect's render.webm)")
    p.add_argument("--angle", type=float, default=28, help="yaw in degrees at full separation")
    p.add_argument("--tilt", type=float, default=-6, help="pitch in degrees at full separation")
    p.add_argument("--depth", type=float, default=0.35, help="distance between planes, fraction of width")
    p.add_argument("--pullback", type=float, default=0.45, help="camera backs off by this fraction")
    p.add_argument("--dim", type=float, default=0.25, help="darken the background plane")
    p.add_argument("--void", default="#0E0F12", help="colour behind the planes")
    p.set_defaults(fn=cmd_explode)

    a = ap.parse_args()
    if not a.video.exists():
        sys.exit(f"not found: {a.video}")
    a.fn(a)


if __name__ == "__main__":
    main()
