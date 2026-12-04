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

  block C — the person is transformed (pairs with an effect mode where noted):
    code-body      transparent WebM: the person (or --part head) turns into typed code
    blow-away      opaque clip: the person turns to dust, the empty set remains
    engrave        opaque clip: full-screen note, the person engraved (banknote mode=portrait)
    ink-frame      opaque clip: the person as an ink drawing (impact-frame mode=ink)
    paper-bg       opaque clip: background to paper, person cut out (sketch-words mode=paper)
    halftone       transparent PNG: the person in halftone (press-front photo)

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

# Windows consoles default to cp1252 and crash on the arrows in the progress lines.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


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


def _largest_blob(m: np.ndarray) -> np.ndarray:
    """Keep the blob with most head pixels (drops stray skin/hair elsewhere)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
    if n > 1:
        keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        m = m * cv2.dilate((lab == keep).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
    return m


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
            lv = lambda x: np.clip((x.astype(np.float32) - 0.25) / 0.5, 0, 1)
            if part == "both":
                # person and head from the same inference, stacked as two channels
                m = np.dstack([_refine(lv(1.0 - cm[0]), fr), _refine(_largest_blob(lv(cm[1] + cm[3])), fr)])
            else:
                m = lv((cm[1] + cm[3]) if part == "head" else (1.0 - cm[0]))
                if part == "head":
                    m = _largest_blob(m)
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
    """Full-resolution float mattes: external matte video, MediaPipe, or OpenCV.

    part="both" yields (H, W, 2): person and head. Without MediaPipe (external
    matte, OpenCV) the head is estimated from the person's outline."""
    if backend == "auto":
        backend = "mediapipe" if mediapipe_available() else "opencv"
    if ext:
        gen = (m.astype(np.float32) / 255.0 for m in read_frames(ext, 0.0, dur, W, H, gray=True))
    elif backend == "mediapipe":
        gen = compute_matte_mp(video, start, dur, part=part)
    else:
        if part == "head":
            sys.exit("--part head needs the mediapipe backend")
        gen = compute_matte(video, start, dur)
    for m in gen:
        m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)
        if part == "both" and m.ndim == 2:
            m = np.dstack([m, _head_from_person(m)])
        yield m


def _head_from_person(m: np.ndarray) -> np.ndarray:
    """Rough head matte from a person matte: from the top of the outline down
    to the neck (the row where the width narrows after the skull), as an
    ellipse. Used only when the segmenter has no head class."""
    H, W = m.shape
    rows = np.nonzero((m > 0.5).any(axis=1))[0]
    out = np.zeros((H, W), np.float32)
    if not len(rows):
        return out
    top = rows[0]
    widths = (m > 0.5).sum(axis=1)
    maxw, neck = 0, None
    for y in range(top, H):
        maxw = max(maxw, widths[y])
        if y - top > 0.6 * maxw and widths[y] < 0.82 * maxw:
            neck = y
            break
    if neck is None:   # close-up: no neck in view; a head is ~1.3x as tall as wide
        neck = min(H - 1, int(top + 1.3 * widths[min(H - 1, top + int(0.15 * (H - top)))]))
    xs = np.nonzero((m[top:neck] > 0.5).any(axis=0))[0]
    if not len(xs):
        return out
    cv2.ellipse(out, (int((xs[0] + xs[-1]) / 2), int((top + neck) / 2)),
                (int((xs[-1] - xs[0]) / 2), int((neck - top) / 2)), 0, 0, 360, 1.0, -1)
    return out * (m > 0.2)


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


def clean_plate(a, W: int, H: int, mattes: list[np.ndarray], fill: str = "inpaint") -> np.ndarray:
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
    if fill == "blur":
        return _plate_blur_fill(plate, wsum[..., 0], W, H)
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


def _plate_blur_fill(plate: np.ndarray, wsum: np.ndarray, W: int, H: int) -> np.ndarray:
    """Fill what the person never uncovered with the surrounding wall, very out
    of focus (normalized convolution at a few scales), instead of inpainting:
    with a close-up the hole is half the frame and inpainting smears streaks
    and leftover hair across it. Seen pixels that were uncovered only briefly
    (low weight) are dropped too: they carry the edge of the hair."""
    sw, sh = W // 4, H // 4
    valid = (wsum > 0.35).astype(np.float32)
    valid = cv2.erode(valid, np.ones((9, 9), np.uint8))
    vs = cv2.resize(valid, (sw, sh), interpolation=cv2.INTER_AREA)
    ps = cv2.resize(plate, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
    fill = np.zeros_like(ps)
    got = np.zeros((sh, sw), np.float32)
    for sig in (6, 16, 40, 90):                               # nearest wall first, then wider
        num = cv2.GaussianBlur(ps * vs[..., None], (0, 0), sig)
        den = cv2.GaussianBlur(vs, (0, 0), sig)[..., None]
        est = num / np.maximum(den, 1e-4)
        take = np.clip(den[..., 0] * 4, 0, 1) * (1 - got)
        fill += est * take[..., None]
        got += take
    fill = fill / np.maximum(got, 1e-4)[..., None]
    fill = cv2.GaussianBlur(fill, (0, 0), 4)
    fill = cv2.resize(fill, (W, H), interpolation=cv2.INTER_CUBIC)
    k = cv2.GaussianBlur(valid, (0, 0), 10)[..., None]
    return np.clip(plate.astype(np.float32) * k + fill * (1 - k), 0, 255).astype(np.uint8)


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


# -------- block C: effects that transform the person ----------------------------------------
#
# Colours are flags with the same names as the HyperFrames params they pair
# with (`--ink`, `--paper`, `--card`, `--accent`), defaults "Pino y lima", so
# a brand theme fills both layers with the same values.

PINO, BLANCO, LIMA = "#17302A", "#F2F3EF", "#C9F05A"


def _color(c: str) -> np.ndarray:
    """'#RRGGBB' / '#RGB' / 'rgb(a)(r,g,b[,a])' -> BGR float32 0..255 (alpha ignored)."""
    c = str(c).strip()
    if c.startswith("#"):
        h = c[1:]
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h[:3])
        if len(h) not in (6, 8):
            sys.exit(f"bad colour {c!r} (use #RRGGBB)")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    else:
        import re
        mm = re.match(r"rgba?\(([^)]*)\)", c)
        if not mm:
            sys.exit(f"bad colour {c!r} (use #RRGGBB)")
        r, g, b = (float(x) for x in mm.group(1).split(",")[:3])
    return np.array([b, g, r], np.float32)


def _unit(W: int, H: int) -> float:
    return min(W, H) / 1080.0


def _wipe_rows(t: float, dur: float, at: float, wipe: float, H: int) -> tuple[float, float]:
    """Rows [y0, y1) where a full-frame layer shows: it wipes in top-down from
    `at`, and out top-down over the last `wipe` seconds. The HyperFrames side
    of the same effect computes the same numbers from tl.time()."""
    if wipe <= 0:
        return (0.0, float(H)) if at <= t < dur else (0.0, 0.0)
    p_in = _smooth((t - at) / wipe)
    p_out = _smooth((t - (dur - wipe)) / wipe)
    return p_out * H, p_in * H


def _wipe_mix(fr: np.ndarray, layer: np.ndarray, y0: float, y1: float, edge: np.ndarray | None = None) -> np.ndarray:
    """Layer between rows y0..y1 (optionally a ragged edge offset per column), live frame elsewhere."""
    H, W = fr.shape[:2]
    if y1 - y0 >= H - 0.5 and edge is None:
        return layer
    yy = np.arange(H, dtype=np.float32)[:, None]
    off = edge[None, :] if edge is not None else 0.0
    k = np.clip(yy - (y0 + off) + 0.5, 0, 1) * np.clip((y1 + off) - yy + 0.5, 0, 1)
    if edge is not None:   # the ragged edge only exists while the layer is moving
        k = np.where(y1 >= H and y0 <= 0, 1.0, k)
    k = k[..., None]
    return (layer.astype(np.float32) * k + fr.astype(np.float32) * (1 - k)).astype(np.uint8)


def _box_track(boxes: list, alpha: float = 0.85) -> list:
    """EMA over head boxes (x0, y0, x1, y1) so a crop that follows the face does not jitter."""
    out, s = [], None
    for b in boxes:
        if b is None:
            b = s
        if b is None:
            out.append(None)
            continue
        b = np.asarray(b, np.float32)
        s = b if s is None else alpha * s + (1 - alpha) * b
        out.append(s.copy())
    first = next((b for b in out if b is not None), None)
    return [first if b is None else b for b in out]


def _head_box(hm: np.ndarray):
    ys, xs = np.nonzero(hm > 0.5)
    if len(ys) < 50:
        return None
    x0, y0, x1, y1 = float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1)
    # "face skin" runs down the neck: a head is at most ~1.3x as tall as wide
    return (x0, y0, x1, min(y1, y0 + 1.3 * (x1 - x0)))


def _portrait_crop(box, ow: float, oh: float, head_frac: float, head_top: float, W: int, H: int):
    """Crop (x, y, w, h) in frame px, aspect ow:oh, the head `head_frac` of its
    height; zoomed in and shifted if needed so it never leaves the frame."""
    x0, y0, x1, y1 = box
    ch = (y1 - y0) / head_frac
    cw = ch * ow / oh
    k = min(1.0, W / cw, H / ch)
    cw, ch = cw * k, ch * k
    x = min(max((x0 + x1) / 2 - cw / 2, 0.0), W - cw)
    y = min(max(y0 - head_top * ch, 0.0), H - ch)
    return x, y, cw, ch


def _warp_crop(img: np.ndarray, crop, ow: int, oh: int, border=cv2.BORDER_REPLICATE) -> np.ndarray:
    x, y, w, h = crop
    s = ow / w
    M = np.float32([[s, 0, -s * x], [0, oh / h, -(oh / h) * y]])
    return cv2.warpAffine(img, M, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=border)


def _mono_font(path: str | None, size: int):
    """A monospace font for code-body: --font, $VIDEO_USE_MONO_FONT, or a system one."""
    from PIL import ImageFont
    # bold cuts first: thin strokes at 15 px carry too little light to draw a face
    cands = [path, os.environ.get("VIDEO_USE_MONO_FONT"),
             "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/consola.ttf",
             "/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Monaco.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
             "/usr/share/fonts/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
    try:
        import matplotlib
        cands.append(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSansMono-Bold.ttf"))
    except ImportError:
        pass
    for c in cands:
        if c and Path(c).exists():
            return ImageFont.truetype(c, size)
    if path:
        sys.exit(f"font not found: {path}")
    print("warning: no monospace font found; using Pillow's default", file=sys.stderr)
    return ImageFont.load_default(size)


_CODE_TOKENS = ("const let if for return await async => { } ( ) [ ] ; = == + - * / < > && || ! . , : "
                "fn map filter next plan cliente agenda hora grupo pago cupo id i j x y 0 1 2 3 7 9 "
                "true null new this.ok .then( .push( ?? 0x1F len() data[i] res.json() import from def "
                "while try catch el.style ui.render() #fff 404 200").split()


def _code_grid(rows: int, cols: int, seed: int) -> list[str]:
    """Rows of pseudo-code (no real language), dense enough that the face reads through it."""
    rng = np.random.default_rng(seed)
    lines = []
    for _ in range(rows):
        s = ""
        while len(s) < cols:
            s += _CODE_TOKENS[int(rng.integers(len(_CODE_TOKENS)))] + (" " if rng.random() < 0.35 else "")
        lines.append(s[:cols])
    return lines


def cmd_code_body(a) -> None:
    """Transparent WebM: the person (or only the head, --part head) turns into
    characters that type in row by row; each character's brightness is the
    brightness of the face under it, so the person stays recognisable. The
    background is untouched. At the end the code dissolves back to the person."""
    from PIL import Image, ImageDraw
    W, H, fps = probe(a.video)
    rate, U = _rate(fps), _unit(W, H)
    ch = max(6, int(round(a.cell * U)))
    cw = max(4, int(round(ch * 0.6)))
    rows, cols = H // ch, W // cw
    oy, ox = (H - rows * ch) // 2, (W - cols * cw) // 2
    font = _mono_font(a.font, int(round(ch * 0.92)))
    lines = _code_grid(rows, cols, a.seed)
    chars = sorted(set("".join(lines)))
    atlas = np.zeros((len(chars), ch, cw), np.float32)
    for k, c in enumerate(chars):
        if c == " ":
            continue
        im = Image.new("L", (cw * 2, ch * 2), 0)
        d = ImageDraw.Draw(im)
        x0, y0, x1, y1 = d.textbbox((0, 0), c, font=font)
        d.text(((cw * 2 - (x1 - x0)) / 2 - x0, (ch * 2 - (y1 - y0)) / 2 - y0), c, fill=255, font=font)
        atlas[k] = np.asarray(im.crop((cw // 2, ch // 2, cw // 2 + cw, ch // 2 + ch)), np.float32) / 255.0
    lut = {c: k for k, c in enumerate(chars)}
    idx = np.array([[lut[c] for c in ln] for ln in lines], np.int32)
    glyphs = atlas[idx].transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw)
    blank = idx == lut.get(" ", -1)
    rng = np.random.default_rng(a.seed + 1)
    jitter = rng.random((rows, cols)).astype(np.float32)
    hot = rng.random((rows, cols)) < a.accent_share           # "syntax-highlighted" characters
    ink, accent, card = _color(a.ink), _color(a.accent), _color(a.card)
    p = writer(a.output, W, H, fps, alpha=True)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    lv_prev, lo_hi, span = None, None, None
    n = 0
    for i, (fr, m) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H),
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, a.part))):
        t = i / rate
        m = _largest_blob(m)              # stray bits of the matte would become floating code
        # local contrast first: inside a face the tones are close (skin ~150/255);
        # CLAHE pulls brows, eyes, nose and mouth apart so they survive the grid
        g = clahe.apply(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)).astype(np.float32) / 255.0
        mc = cv2.resize(m[oy:oy + rows * ch, ox:ox + cols * cw], (cols, rows), interpolation=cv2.INTER_AREA)
        lc = cv2.resize(g[oy:oy + rows * ch, ox:ox + cols * cw], (cols, rows), interpolation=cv2.INTER_AREA)
        lv_prev = lc if lv_prev is None else 0.5 * lc + 0.5 * lv_prev          # calm per-cell flicker
        inside = mc > 0.5
        if inside.sum() > 20:
            st = np.percentile(lv_prev[inside], [3, 97]).astype(np.float32)
            lo_hi = st if lo_hi is None else 0.9 * lo_hi + 0.1 * st            # stable contrast stretch
        if span is None and inside.any():
            r_in = np.nonzero(inside.any(axis=1))[0]
            span = (r_in[0], max(r_in[-1], r_in[0] + 1))
        lo, hi = (lo_hi if lo_hi is not None else (0.0, 1.0))
        lev = np.clip((lv_prev - lo) / max(1e-3, hi - lo), 0, 1) ** 1.6
        # reveal: rows from the top of the person, left to right in each row
        r0, r1 = span if span else (0, rows)
        rr = np.clip((np.arange(rows, dtype=np.float32)[:, None] - r0) / (r1 - r0), 0, 1)
        cc = np.arange(cols, dtype=np.float32)[None, :] / cols
        rev = a.at + a.type * (0.6 * rr + 0.4 * cc) * 0.92 + jitter * a.type * 0.08
        vis = t >= rev
        if a.release > 0:
            vis &= ((t - (a.duration - a.release)) / a.release) < jitter
        fresh = vis & ((t - rev) < 0.12)
        up = lambda x: np.repeat(np.repeat(x, ch, 0), cw, 1)
        canvas_a = np.zeros((H, W), np.float32)
        canvas_rgb = np.zeros((H, W, 3), np.float32)
        sl = (slice(oy, oy + rows * ch), slice(ox, ox + cols * cw))
        card_a = m[sl] * up(vis.astype(np.float32))
        # the face is carried by two things: how bright each character is, and
        # a faint mosaic of the same tones behind them; shadows have no characters
        show = vis & (mc > 0.35) & ~blank & (lev > a.floor)
        ga = glyphs * up(show.astype(np.float32))
        k = (0.12 + 0.88 * lev)[..., None]
        col = card + (ink - card) * k
        acc = card + (accent - card) * np.maximum(k, 0.6)
        col = np.where((hot & (lev > 0.35) | fresh)[..., None], acc, col)
        colu = up(col)
        under = up(card + (ink - card) * (a.mosaic * lev)[..., None])
        gk = ga[..., None]
        canvas_rgb[sl] = colu * gk + under * (1 - gk)
        canvas_a[sl] = np.maximum(card_a, ga)
        rgba = np.dstack([np.clip(canvas_rgb, 0, 255).astype(np.uint8), (np.clip(canvas_a, 0, 1) * 255).astype(np.uint8)])
        p.stdin.write(rgba.tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"code-body: {n} frames → {a.output}")


def cmd_blow_away(a) -> None:
    """Opaque clip: the person breaks into particles that the wind carries off,
    from the downwind side, leaving the empty background (clean plate or
    --plate). Then the person comes back: particles fly back (reverse), fade
    in (fade), or the background holds until the cut (cut)."""
    W, H, fps = probe(a.video)
    rate, U = _rate(fps), _unit(W, H)
    mattes = _window(a, W, H)
    if a.plate:
        img = cv2.imread(str(a.plate))
        if img is None:
            sys.exit(f"cannot read --plate {a.plate}")
        plate = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    else:
        plate = clean_plate(a, W, H, mattes, fill="blur")
    g = max(2, int(round(a.grain * U)))
    bx, by = W // g, H // g
    i0 = min(len(mattes) - 1, max(0, int(round(a.at * rate))))
    rel = a.duration - a.release if a.back != "cut" else a.duration + 1
    rng = np.random.default_rng(a.seed)
    d = 1 if a.direction >= 0 else -1
    parts = None
    p = writer(a.output, W, H, fps)
    n = 0
    for i, (fr, m8) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H), mattes)):
        t = i / rate
        m = _full(m8, W, H)
        if i == i0:
            cov = cv2.resize(m[:by * g, :bx * g], (bx, by), interpolation=cv2.INTER_AREA)
            colr = cv2.resize(fr[:by * g, :bx * g].astype(np.float32), (bx, by), interpolation=cv2.INTER_AREA)
            sel = cov > 0.3
            yy, xx = np.nonzero(sel)
            if len(yy):
                sx = (xx - xx.min()) / max(1, xx.max() - xx.min())
                sx = 1 - sx if d > 0 else sx                    # the downwind side goes first
                sy = (yy - yy.min()) / max(1, yy.max() - yy.min())
                s = 0.72 * sx + 0.28 * sy + 0.14 * rng.random(len(yy))
                s = (s - s.min()) / max(1e-6, s.max() - s.min())
                dep = a.at + a.sweep * s
                depmap = np.full((by, bx), np.inf, np.float32)
                depmap[yy, xx] = dep
                # blocks the snapshot missed (person moved) leave with their neighbours
                depmap = np.minimum(depmap, cv2.erode(depmap, np.ones((5, 5), np.uint8)))
                parts = dict(x=(xx + 0.5) * g, y=(yy + 0.5) * g, dep=dep, col=colr[yy, xx],
                             vx=rng.normal(0, 40 * U, len(yy)), ph=rng.random(len(yy)) * 6.28,
                             life=a.life * (0.75 + 0.5 * rng.random(len(yy))), depmap=depmap)
        if parts is None or t < a.at:
            p.stdin.write(fr.tobytes()); n += 1
            continue
        te = t
        if a.back == "reverse" and t > rel:
            te = rel - (t - rel) * (rel - a.at) / max(1e-3, a.release)
        remain = cv2.resize((parts["depmap"] > te).astype(np.float32), (bx * g, by * g), interpolation=cv2.INTER_NEAREST)
        rm = np.ones((H, W), np.float32)
        rm[:by * g, :bx * g] = remain
        rm = m * cv2.GaussianBlur(rm, (0, 0), 0.8 * U + 0.3)
        if a.back == "fade" and t > rel:
            rm = np.maximum(rm, m * _smooth((t - rel) / max(1e-3, a.release)))
        bg = _bg_only(fr, m, plate).astype(np.float32)
        out = fr.astype(np.float32) * rm[..., None] + bg * (1 - rm[..., None])
        age = te - parts["dep"]
        live = (age > 0) & (age < parts["life"])
        if live.any():
            ag, lf = age[live], parts["life"][live]
            k = ag / lf
            x = parts["x"][live] + d * a.wind * U * k ** 1.5 + parts["vx"][live] * ag
            y = parts["y"][live] - a.rise * U * k ** 1.3 + 26 * U * np.sin(5 * ag + parts["ph"][live]) * k
            al = ((1 - k) ** 1.4)[:, None]
            size = np.maximum(1, np.round(g * (1 - 0.55 * k))).astype(np.int32)
            col = parts["col"][live]
            xi, yi = np.round(x - size / 2).astype(np.int32), np.round(y - size / 2).astype(np.int32)
            for dy in range(g):
                for dx in range(g):
                    s_ = (size > max(dx, dy))
                    xs, ys = xi + dx, yi + dy
                    s_ &= (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
                    if not s_.any():
                        continue
                    out[ys[s_], xs[s_]] = out[ys[s_], xs[s_]] * (1 - al[s_]) + col[s_] * al[s_]
        p.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"blow-away: {n} frames → {a.output}")


def _engrave_lines(L: np.ndarray, Lb: np.ndarray, sp: float, U: float) -> np.ndarray:
    """Ink coverage of a line engraving: horizontal lines bent by the shape
    (smooth luminance) and as thick as the tone is dark; a cross-hatch adds
    weight in the shadows."""
    h, w = L.shape
    vv, uu = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.clip(1.0 - L, 0, 1)
    ph = (vv + 1.8 * sp * Lb + 5 * U * np.sin(uu / w * np.pi * 2)) / sp
    f = ph - np.floor(ph)
    dist = np.minimum(f, 1 - f) * sp
    a1 = np.clip(d ** 1.15 * sp * 0.52 - dist + 0.5, 0, 1)
    ang = np.radians(32)
    ph2 = (uu * np.sin(ang) + vv * np.cos(ang) * 0.35) / (sp * 0.95) + 0.6 * Lb
    f2 = ph2 - np.floor(ph2)
    d2 = np.clip((d - 0.55) / 0.45, 0, 1)
    a2 = np.clip(d2 * sp * 0.36 - np.minimum(f2, 1 - f2) * sp * 0.95 + 0.5, 0, 1)
    return np.maximum(a1, a2)


def _guilloche_field(w: int, h: int, cx: float, cy: float, sp: float) -> np.ndarray:
    """Static pattern behind the portrait: fine rays and rings (no time term: it never shimmers)."""
    vv, uu = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = uu - cx, vv - cy
    r = np.hypot(dx, dy) + 1e-3
    th = np.arctan2(dy, dx)
    nr = 150
    fa = th / (2 * np.pi) * nr
    fa = fa - np.floor(fa)
    ray = np.clip(0.55 - np.minimum(fa, 1 - fa) * (2 * np.pi * r / nr) + 0.5, 0, 1) * np.clip((r - 30) / 60, 0, 1)
    fr_ = r / (sp * 2.2) + 0.25 * np.sin(th * 12)
    fr_ = fr_ - np.floor(fr_)
    ring = np.clip(0.5 - np.minimum(fr_, 1 - fr_) * sp * 2.2 + 0.5, 0, 1)
    return np.maximum(ray * 0.55, ring * 0.5)


def _oval_mask(w: int, h: int) -> np.ndarray:
    vv, uu = np.mgrid[0:h, 0:w].astype(np.float32)
    e = ((uu + 0.5 - w / 2) / (w / 2)) ** 2 + ((vv + 0.5 - h / 2) / (h / 2)) ** 2
    return np.clip((1 - e) * min(w, h) / 4 + 0.5, 0, 1)


def cmd_engrave(a) -> None:
    """Opaque clip: a full-screen note; the person's head and shoulders, live,
    as a line engraving inside an oval. Pairs with `banknote` mode=portrait
    (frame, guilloche, the counting figure), rendered over it with the same
    --wipe-at/--wipe and oval params."""
    W, H, fps = probe(a.video)
    rate, U = _rate(fps), _unit(W, H)
    ow, oh = int(round(a.oval_w * U)), int(round(a.oval_h * U))
    ocx, ocy = W / 2, a.oval_y * H
    ox0, oy0 = int(round(ocx - ow / 2)), int(round(ocy - oh / 2))
    # keep the window's mattes small in memory (full-res float x2 would be GBs)
    sw_, sh_ = 540, int(round(H * 540 / W / 2) * 2)
    both, heads = [], []
    for mm in mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, "both"):
        both.append(cv2.resize((np.clip(mm[..., 0], 0, 1) * 255).astype(np.uint8), (sw_, sh_), interpolation=cv2.INTER_AREA))
        heads.append(_head_box(mm[..., 1]))
    boxes = _box_track(heads)
    paper, ink = _color(a.paper), _color(a.ink)
    sp = a.line * U
    field = _guilloche_field(ow, oh, ow / 2, oh * 0.36, sp)
    oval = _oval_mask(ow, oh)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(4, 4))
    p = writer(a.output, W, H, fps)
    L_prev = None
    n = 0
    for i, fr in enumerate(read_frames(a.video, a.start, a.duration, W, H)):
        if i >= len(both):
            break
        t = i / rate
        y0, y1 = _wipe_rows(t, a.duration, a.wipe_at, a.wipe, H)
        if y1 - y0 < 0.5 or boxes[i] is None:
            p.stdin.write(fr.tobytes()); n += 1
            continue
        crop = _portrait_crop(boxes[i], ow, oh, a.head, 0.16, W, H)
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        gc = clahe.apply(_warp_crop(g, crop, ow, oh))
        pm = _warp_crop(_full(both[i], W, H), crop, ow, oh, cv2.BORDER_CONSTANT)
        L = gc.astype(np.float32) / 255.0
        L_prev = L if L_prev is None else 0.55 * L + 0.45 * L_prev
        Lb = cv2.GaussianBlur(L_prev, (0, 0), 1.0 * U + 0.2)
        Lbb = cv2.GaussianBlur(L_prev, (0, 0), 7 * U)
        lines = _engrave_lines(Lb, Lbb, sp, U)
        cover = (pm * lines + (1 - pm) * field) * oval
        note = np.empty((H, W, 3), np.float32)
        note[:] = paper
        box = note[oy0:oy0 + oh, ox0:ox0 + ow]
        box[:] = paper + (ink - paper) * cover[..., None]
        p.stdin.write(_wipe_mix(fr, np.clip(note, 0, 255).astype(np.uint8), y0, y1).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"engrave: {n} frames → {a.output}")


def _ink_style(fr: np.ndarray, m: np.ndarray, anchor: tuple[float, float], a, U: float) -> np.ndarray:
    """High-contrast ink drawing: XDoG lines + solid shadows + outline on the
    person; speed lines toward the face on paper behind."""
    H, W = m.shape
    m = _largest_blob(m)                 # a stray leaf in the matte would become a floating ink blot
    paper, ink = _color(a.paper), _color(a.ink)
    # local contrast so the face's own shading (not just the black shirt) becomes ink
    g = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY))
    small = cv2.resize(g, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    small = cv2.bilateralFilter(small, 9, 50, 7)
    gf = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    s = 1.4 * U + 0.4
    dog = cv2.GaussianBlur(gf, (0, 0), s) - cv2.GaussianBlur(gf, (0, 0), s * 1.7)
    lines = dog < -a.edge
    pm = m > 0.5
    thr = np.percentile(gf[pm], a.shadow * 100) if pm.sum() > 100 else 60
    dark = gf < thr
    mask = (lines | dark).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    inkm = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.6)
    # background: paper + radial speed lines toward the face
    bg = np.empty((H, W, 3), np.float32)
    bg[:] = paper
    if a.lines > 0:
        rng = np.random.default_rng(a.seed)
        cx, cy = anchor
        R = float(np.hypot(W, H))
        sl = np.zeros((H, W), np.uint8)
        for k in range(a.lines):
            ang = k / a.lines * 2 * np.pi + rng.random() * 0.05
            spread = 0.003 + rng.random() * 0.009
            r0 = R * (a.clear + rng.random() * 0.1)
            pts = np.array([[cx + np.cos(ang) * r0, cy + np.sin(ang) * r0],
                            [cx + np.cos(ang - spread) * R, cy + np.sin(ang - spread) * R],
                            [cx + np.cos(ang + spread) * R, cy + np.sin(ang + spread) * R]], np.int32)
            cv2.fillPoly(sl, [pts], 255, lineType=cv2.LINE_AA)
        slf = (sl.astype(np.float32) / 255.0)[..., None]
        bg = bg * (1 - slf) + ink * slf
    person = paper + (ink - paper) * inkm[..., None]
    mm = np.clip((m - 0.1) / 0.8, 0, 1)
    out = person * mm[..., None] + bg * (1 - mm[..., None])
    # comic outline around the person
    mb = (m > 0.5).astype(np.uint8)
    k = max(3, int(round(a.outline * U)))
    edge = cv2.dilate(mb, np.ones((k, k), np.uint8)) - mb
    ef = cv2.GaussianBlur(edge.astype(np.float32), (0, 0), 0.7)[..., None]
    return out * (1 - ef) + ink * ef


def cmd_ink_frame(a) -> None:
    """Opaque clip: on the hit the shot snaps to an ink drawing of the person
    (frozen on that frame unless --live) over paper with speed lines, holds,
    and cuts back. Pairs with `impact-frame` mode=ink (word + flash) with
    hit_at = --at."""
    W, H, fps = probe(a.video)
    rate, U = _rate(fps), _unit(W, H)
    i0 = int(round(a.at * rate))
    i_out = int(round((a.duration - a.release) * rate))
    p = writer(a.output, W, H, fps)
    frozen = None
    n = 0
    for i, (fr, m) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H),
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, "person"))):
        t = i / rate
        if i < i0 or i >= i_out:
            p.stdin.write(fr.tobytes()); n += 1
            continue
        if frozen is None or a.live:
            anchor = _anchor(m, W, H)
            frozen = (_ink_style(fr, m, anchor, a, U), anchor)
        img, (cx, cy) = frozen
        z = 1 + a.punch * (1 - _smooth((t - a.at) / 0.2))               # slam: zooms in, settles
        M = np.float32([[z, 0, cx * (1 - z)], [0, z, cy * (1 - z)]])
        out = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) if z > 1.001 else img
        p.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"ink-frame: {n} frames → {a.output}")


def _paper_texture(W: int, H: int, color: np.ndarray, seed: int, U: float) -> np.ndarray:
    rng = np.random.default_rng(seed)
    low = cv2.resize(rng.normal(0, 1, (H // 160 + 2, W // 160 + 2)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    mid = cv2.resize(rng.normal(0, 1, (H // 14 + 2, W // 14 + 2)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    fine = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.6)
    # a few long fibres
    fib = np.zeros((H, W), np.float32)
    for _ in range(int(160 * W * H / (1080 * 1920))):
        x, y = rng.random() * W, rng.random() * H
        ang, ln = rng.random() * np.pi, (30 + rng.random() * 90) * U
        cv2.line(fib, (int(x), int(y)), (int(x + np.cos(ang) * ln), int(y + np.sin(ang) * ln)), 1.0, 1, cv2.LINE_AA)
    tex = 1 + 0.018 * low + 0.006 * mid + 0.014 * fine - 0.035 * cv2.GaussianBlur(fib, (0, 0), 0.7)
    return color * tex[..., None]


def cmd_paper_bg(a) -> None:
    """Opaque clip: the background turns to paper (it slides in with a torn
    edge) while the person stays, cut out, with a soft shadow on the sheet.
    Pairs with `sketch-words` mode=paper (dark text and a highlighter mark)."""
    W, H, fps = probe(a.video)
    rate, U = _rate(fps), _unit(W, H)
    sheet = _paper_texture(W, H, _color(a.paper), a.seed, U)
    rng = np.random.default_rng(a.seed + 7)
    xs = np.arange(W, dtype=np.float32)
    edge = (np.sin(xs / W * np.pi * 3 + rng.random() * 6) * 10 + np.sin(xs / W * np.pi * 11 + rng.random() * 6) * 5) * U
    edge += np.repeat(rng.normal(0, 4 * U, W // 6 + 1), 6)[:W].astype(np.float32)
    edge -= edge.max()                                     # never ahead of the wipe line
    band = 30 * U
    p = writer(a.output, W, H, fps)
    n = 0
    sh_off = np.float32([[1, 0, 8 * U], [0, 1, 14 * U]])
    for i, (fr, m) in enumerate(zip(read_frames(a.video, a.start, a.duration, W, H),
                                    mattes_for(a.video, a.start, a.duration, a.matte, W, H, a.backend, "person"))):
        t = i / rate
        y0, y1 = _wipe_rows(t, a.duration, a.at, a.wipe, H)
        if y1 - y0 < 0.5:
            p.stdin.write(fr.tobytes()); n += 1
            continue
        mc = np.clip((_largest_blob(m) - a.choke) / max(1e-3, 1 - a.choke), 0, 1)
        shadow = cv2.warpAffine(cv2.GaussianBlur(mc, (0, 0), 16 * U), sh_off, (W, H))
        bg = sheet * (1 - a.shadow * shadow[..., None])
        layer = fr.astype(np.float32) * mc[..., None] + bg * (1 - mc[..., None])
        # the ragged edge runs a band ahead so it clears the frame at the end of the wipe
        y1e = y1 * (H + band) / H if y1 < H else H + band
        y0e = y0 * (H + band) / H if y0 > 0 else -band
        out = _wipe_mix(fr, np.clip(layer, 0, 255).astype(np.uint8), y0e, y1e, edge)
        # the person never wipes: keep it from the live frame on both sides
        out = (fr.astype(np.float32) * mc[..., None] + out.astype(np.float32) * (1 - mc[..., None]))
        p.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
        n += 1
    p.stdin.close(); p.wait()
    print(f"paper-bg: {n} frames → {a.output}")


def cmd_halftone(a) -> None:
    """Transparent PNG: one frame of the person (head and shoulders) as a
    halftone in --ink, for `press-front` --set photo=<png>. The background of
    the shot is kept but washed out so the person carries the picture."""
    W, H, fps = probe(a.video)
    dur = 0.4                                     # a few frames so the matte settles
    frames = list(read_frames(a.video, a.at, dur, W, H))
    mats = list(mattes_for(a.video, a.at, dur, a.matte, W, H, a.backend, "both"))
    if not frames or not mats:
        sys.exit("no frames at --at")
    fr, mm = frames[min(len(frames), len(mats)) - 1], mats[min(len(frames), len(mats)) - 1]
    box = _head_box(mm[..., 1])
    if box is None:
        sys.exit("no head found in that frame")
    ow = a.size * 2                               # supersample, then downscale for clean dots
    oh = int(round(ow / a.aspect))
    crop = _portrait_crop(box, ow, oh, a.head, 0.12, W, H)
    g = _warp_crop(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), crop, ow, oh).astype(np.float32)
    pm = _warp_crop(mm[..., 0], crop, ow, oh, cv2.BORDER_CONSTANT)
    g = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4)).apply(g.astype(np.uint8)).astype(np.float32)
    g = g * pm + (g * (1 - a.wash) + 255 * a.wash) * (1 - pm)
    c = ow / a.cells                              # dot pitch
    blur = cv2.GaussianBlur(g, (0, 0), c * 0.45) / 255.0
    vv, uu = np.mgrid[0:oh, 0:ow].astype(np.float32)
    ang = np.radians(45)
    ru, rv = uu * np.cos(ang) + vv * np.sin(ang), -uu * np.sin(ang) + vv * np.cos(ang)
    cu, cv_ = (np.floor(ru / c) + 0.5) * c, (np.floor(rv / c) + 0.5) * c
    cx, cy = cu * np.cos(ang) - cv_ * np.sin(ang), cu * np.sin(ang) + cv_ * np.cos(ang)
    dk = 1 - cv2.remap(blur, cx.astype(np.float32), cy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    rad = c * 0.7 * np.sqrt(np.clip(dk, 0, 1) ** a.gamma)      # gamma > 1 lightens the midtones (skin)
    dist = np.hypot(ru - cu, rv - cv_)
    al = np.clip(rad - dist + 0.5, 0, 1)
    al = cv2.resize(al, (a.size, int(round(a.size / a.aspect))), interpolation=cv2.INTER_AREA)
    ink = _color(a.ink)
    rgba = np.dstack([np.full(al.shape + (3,), ink, np.float32), al * 255]).astype(np.uint8)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(a.output), rgba)
    print(f"halftone: {a.size}x{rgba.shape[0]} → {a.output}")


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

    # ---- block C: the person is transformed -------------------------------------------------
    p = sub.add_parser("code-body", help="transparent WebM: the person (or --part head) turns into typed code")
    common(p)
    p.add_argument("--cell", type=float, default=15, help="character height in px at 1080")
    p.add_argument("--at", type=float, default=0.25, help="seconds into the window when typing starts")
    p.add_argument("--type", type=float, default=1.0, help="seconds to type the whole body")
    p.add_argument("--release", type=float, default=0.5, help="seconds at the end to dissolve back (0 = hold)")
    p.add_argument("--ink", default=BLANCO, help="character colour (bright parts of the face)")
    p.add_argument("--accent", default=LIMA, help="highlighted characters and the typing edge")
    p.add_argument("--card", default=PINO, help="fill behind the characters, inside the person")
    p.add_argument("--accent-share", type=float, default=0.06, help="fraction of characters in accent")
    p.add_argument("--mosaic", type=float, default=0.32, help="tone of the face behind the characters (0 = flat card)")
    p.add_argument("--floor", type=float, default=0.22, help="cells darker than this get no character")
    p.add_argument("--font", help="monospace .ttf (default: Consolas / Menlo / DejaVu Sans Mono)")
    p.add_argument("--seed", type=int, default=7)
    p.set_defaults(fn=cmd_code_body)

    p = sub.add_parser("blow-away", help="opaque clip: the person turns to dust in the wind, the empty set remains")
    common(p)
    p.add_argument("--at", type=float, default=0.4, help="seconds into the window when the dust starts")
    p.add_argument("--sweep", type=float, default=0.9, help="seconds for the front to cross the body")
    p.add_argument("--life", type=float, default=1.1, help="seconds each particle flies")
    p.add_argument("--grain", type=float, default=5, help="particle size in px at 1080")
    p.add_argument("--wind", type=float, default=620, help="distance travelled in px at 1080")
    p.add_argument("--rise", type=float, default=160, help="how far particles rise, px at 1080")
    p.add_argument("--direction", type=int, default=1, help="1 = wind to the right, -1 = to the left")
    p.add_argument("--back", choices=["reverse", "fade", "cut"], default="reverse",
                   help="how the person returns: particles fly back, fade in, or stay gone (cut in the edit)")
    p.add_argument("--release", type=float, default=0.8, help="seconds the return takes (reverse/fade)")
    p.add_argument("--plate", type=Path, help="photo of the empty set (better than the estimated clean plate)")
    p.add_argument("--seed", type=int, default=3)
    p.set_defaults(fn=cmd_blow_away)

    p = sub.add_parser("engrave", help="opaque clip: full-screen note with the person engraved in an oval (+ banknote mode=portrait)")
    common(p)
    p.add_argument("--wipe-at", type=float, default=0.15, help="seconds into the window when the note wipes in")
    p.add_argument("--wipe", type=float, default=0.35, help="wipe in/out length; the exit ends with the window")
    p.add_argument("--paper", default=BLANCO, help="note paper (same as banknote `paper`)")
    p.add_argument("--ink", default=PINO, help="engraving ink (same as banknote `ink`)")
    p.add_argument("--oval-y", type=float, default=0.4, help="oval centre, fraction of H (banknote `oval_y`)")
    p.add_argument("--oval-w", type=float, default=620, help="oval width, px at 1080 (banknote `oval_w`)")
    p.add_argument("--oval-h", type=float, default=800, help="oval height, px at 1080 (banknote `oval_h`)")
    p.add_argument("--line", type=float, default=7, help="engraving line spacing, px at 1080")
    p.add_argument("--head", type=float, default=0.5, help="head height as a fraction of the oval")
    p.set_defaults(fn=cmd_engrave)

    p = sub.add_parser("ink-frame", help="opaque clip: the person snaps to an ink drawing with speed lines (+ impact-frame mode=ink)")
    common(p)
    p.add_argument("--at", type=float, default=0.25, help="the hit, seconds into the window (impact-frame `hit_at`)")
    p.add_argument("--release", type=float, default=0.3, help="seconds at the end back on the live shot")
    p.add_argument("--live", action="store_true", help="redraw every frame instead of freezing the hit frame")
    p.add_argument("--paper", default=BLANCO)
    p.add_argument("--ink", default=PINO)
    p.add_argument("--edge", type=float, default=3.0, help="line sensitivity (lower = more lines)")
    p.add_argument("--shadow", type=float, default=0.28, help="fraction of the person filled as solid shadow")
    p.add_argument("--outline", type=float, default=7, help="outline width px at 1080")
    p.add_argument("--lines", type=int, default=80, help="speed lines (0 = none)")
    p.add_argument("--clear", type=float, default=0.2, help="radius around the face without lines, fraction of the diagonal")
    p.add_argument("--punch", type=float, default=0.07, help="zoom of the slam")
    p.add_argument("--seed", type=int, default=11)
    p.set_defaults(fn=cmd_ink_frame)

    p = sub.add_parser("paper-bg", help="opaque clip: background turns to paper, the person stays cut out (+ sketch-words mode=paper)")
    common(p)
    p.add_argument("--at", type=float, default=0.1, help="seconds into the window when the paper slides in")
    p.add_argument("--wipe", type=float, default=0.4, help="wipe in/out length; the exit ends with the window")
    p.add_argument("--paper", default=BLANCO)
    p.add_argument("--shadow", type=float, default=0.22, help="strength of the person's shadow on the paper")
    p.add_argument("--choke", type=float, default=0.12, help="tighten the soft edge (0–0.6)")
    p.add_argument("--seed", type=int, default=5)
    p.set_defaults(fn=cmd_paper_bg)

    p = sub.add_parser("halftone", help="transparent PNG: one frame of the person in halftone, for press-front photo")
    p.add_argument("video", type=Path)
    p.add_argument("--at", type=float, required=True, help="second of the video to take")
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--matte", type=Path, help="external matte video starting at --at")
    p.add_argument("--backend", choices=["auto", "mediapipe", "opencv"], default="auto")
    p.add_argument("--ink", default="#1A1A1A", help="dot colour (press-front `ink`)")
    p.add_argument("--size", type=int, default=900, help="output width in px")
    p.add_argument("--aspect", type=float, default=0.8, help="width / height of the picture")
    p.add_argument("--cells", type=float, default=85, help="dots across the width")
    p.add_argument("--head", type=float, default=0.5, help="head height as a fraction of the picture")
    p.add_argument("--wash", type=float, default=0.7, help="how much the background is washed out (0–1)")
    p.add_argument("--gamma", type=float, default=1.7, help="dot size curve; higher = lighter midtones")
    p.set_defaults(fn=cmd_halftone)

    a = ap.parse_args()
    if not a.video.exists():
        sys.exit(f"not found: {a.video}")
    a.fn(a)


if __name__ == "__main__":
    main()
