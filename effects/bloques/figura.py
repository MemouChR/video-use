"""Synthetic stand-in for a person, for the public contact sheets.

The fork is public: no frame of a real person goes into the repo. The block C
effects transform the person, so their sheet needs *someone*: this draws a
shaded mannequin bust (head with brow, eye sockets, nose, mouth and a cap of
hair; neck; shoulders) in front of a plain set with a few frames on the wall,
gently swaying, plus its exact matte. Feed both to matte.py with --matte.

    python effects/bloques/figura.py --duration 4 -o fig.mp4 --matte-out fig-matte.mp4
    python helpers/matte.py engrave fig.mp4 --start 0 --duration 4 --matte fig-matte.mp4 -o note.mp4
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
LIGHT = np.array([-0.45, -0.55, 0.70])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def _g(x, y, cx, cy, sx, sy):
    return np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2))


def _shade(h: np.ndarray, albedo: np.ndarray, amb: float = 0.32) -> np.ndarray:
    gy, gx = np.gradient(h)
    n = np.dstack([-gx, -gy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    lam = np.clip(n @ LIGHT, 0, 1)
    spec = np.clip(n @ np.array([0, 0, 1.0]), 0, 1) ** 24 * 0.12
    return albedo * (amb + (1 - amb) * lam)[..., None] + spec[..., None] * 255


def head_layer():
    """Head (+ hair cap and ears) as RGB float, alpha, in its own 600x760 box."""
    bw, bh = 600, 760
    y, x = np.mgrid[0:bh, 0:bw].astype(np.float32)
    cx, cy, rx, ry = bw / 2, bh / 2 + 10, 205, 265
    e = 1 - ((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2
    inside = e > 0
    h = np.sqrt(np.clip(e, 0, 1)) * 200
    # features as relief
    h += 26 * _g(x, y, cx, cy - 70, 150, 26)                       # brow ridge
    h -= 30 * (_g(x, y, cx - 78, cy - 30, 48, 30) + _g(x, y, cx + 78, cy - 30, 48, 30))   # eye sockets
    h += 42 * _g(x, y, cx, cy + 35, 24, 70) * (y < cy + 95)         # nose
    h += 12 * (_g(x, y, cx - 105, cy + 50, 60, 50) + _g(x, y, cx + 105, cy + 50, 60, 50))  # cheeks
    h -= 10 * _g(x, y, cx, cy + 150, 70, 9)                          # mouth line
    h += 14 * _g(x, y, cx, cy + 205, 80, 40)                         # chin
    skin = np.array([150, 170, 196], np.float32)                     # BGR, neutral mannequin
    albedo = np.empty((bh, bw, 3), np.float32)
    albedo[:] = skin
    eye = (_g(x, y, cx - 78, cy - 28, 24, 12) + _g(x, y, cx + 78, cy - 28, 24, 12))[..., None]
    albedo = albedo * (1 - 0.55 * eye)
    lip = _g(x, y, cx, cy + 152, 62, 12)[..., None]
    albedo = albedo * (1 - 0.25 * lip)
    hair_line = cy - ry * 0.45 - 30 * np.cos((x - cx) / rx * 1.6)
    hair = (y < hair_line) & inside
    albedo[hair] = np.array([52, 58, 62], np.float32)
    h = h + hair * 14
    rgb = _shade(h, albedo)
    a = np.clip(e * min(rx, ry) / 2 + 0.5, 0, 1)
    # ears
    for sx in (-1, 1):
        ex, ey = cx + sx * (rx - 6), cy - 6
        ee = 1 - ((x - ex) / 30) ** 2 - ((y - ey) / 58) ** 2
        ea = np.clip(ee * 12 + 0.5, 0, 1) * (a < 0.99)
        er = _shade(np.sqrt(np.clip(ee, 0, 1)) * 30, np.broadcast_to(skin * 0.92, rgb.shape).copy())
        rgb = rgb * (1 - ea[..., None]) + er * ea[..., None]
        a = np.maximum(a, ea)
    return rgb, a, (cx, cy + ry)


def torso_layer():
    """Neck + shoulders (a dark sweater), full frame."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, top = W / 2, 1180
    # shoulders: superellipse dome
    sx, sy = 520, 520
    e = 1 - np.abs((x - cx) / sx) ** 2.6 - np.abs((y - (top + sy)) / sy) ** 2.6
    e = np.where(y > top + sy, 1 - np.abs((x - cx) / sx) ** 2.6, e)
    body = e > 0
    hb = np.sqrt(np.clip(e, 0, 1)) * 260
    nk = 1 - ((x - cx) / 105) ** 2
    neck = (nk > 0) & (y > 1000) & (y < top + 140)
    hn = np.sqrt(np.clip(nk, 0, 1)) * 90 + 120
    h = np.where(neck & (hn > hb), hn, hb)
    alb = np.empty((H, W, 3), np.float32)
    alb[:] = np.array([66, 74, 58], np.float32)                      # sweater
    alb[neck & ~(body & (hb >= hn))] = np.array([140, 160, 186], np.float32)
    collar = (np.abs(y - (top + 40 + 0.0008 * (x - cx) ** 2)) < 14) & body
    alb[collar] = np.array([90, 100, 84], np.float32)
    rgb = _shade(h, alb, amb=0.4)
    a = np.clip(e * 60 + 0.5, 0, 1)
    a = np.maximum(a, np.clip(nk * 40 + 0.5, 0, 1) * ((y > 1000) & (y < top + 140)))
    return rgb, a


def set_layer():
    """Plain set: a wall with a soft gradient, a shelf, three frames and a lamp glow."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    wall = np.array([118, 124, 112], np.float32) * (0.82 + 0.25 * _g(x, y, 260, 380, 700, 600))[..., None]
    img = wall.copy()
    cv2.rectangle(img, (0, 640), (W, 668), (70, 84, 96), -1)          # shelf
    for (x0, y0, w, h, c) in [(90, 360, 220, 270, (60, 90, 120)), (360, 420, 170, 210, (120, 98, 70)),
                              (760, 300, 250, 330, (80, 110, 90))]:
        cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), (40, 44, 48), -1)
        cv2.rectangle(img, (x0 + 16, y0 + 16), (x0 + w - 16, y0 + h - 16), c, -1)
    glow = _g(x, y, 900, 1000, 160, 160)[..., None]
    img = img * (1 - 0.4 * glow) + np.array([150, 220, 245], np.float32) * 0.4 * glow
    plant = (_g(x, y, 120, 1150, 110, 260) > 0.35)
    img[plant] = img[plant] * 0.45 + np.array([40, 90, 50], np.float32) * 0.55
    return img


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--duration", type=float, default=4)
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--matte-out", type=Path, required=True)
    a = ap.parse_args()
    bg = set_layer()
    hr, ha, (hx, hb) = head_layer()
    tr, ta = torso_layer()
    hh, hw = ha.shape
    enc = ["-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p"]
    pv = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", *enc, str(a.output)], stdin=subprocess.PIPE)
    pm = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", *enc, str(a.matte_out)], stdin=subprocess.PIPE)
    for i in range(int(round(a.duration * FPS))):
        t = i / FPS
        # torso sways a little; the head nods and turns about the neck
        ang_t = 1.2 * np.sin(t * 1.3)
        Mt = cv2.getRotationMatrix2D((W / 2, H), ang_t, 1.0)
        Mt[0, 2] += 8 * np.sin(t * 0.9)
        trw = cv2.warpAffine(tr, Mt, (W, H), flags=cv2.INTER_LINEAR)
        taw = cv2.warpAffine(ta, Mt, (W, H), flags=cv2.INTER_LINEAR)
        ang_h = 3.0 * np.sin(t * 1.7 + 0.4) + ang_t
        dx, dy = W / 2 - hx + 10 * np.sin(t * 1.1), 1150 - hb + 6 * np.sin(t * 2.3)
        Mh = cv2.getRotationMatrix2D((hx, hb - 40), ang_h, 1.0)
        Mh[0, 2] += dx
        Mh[1, 2] += dy
        hrw = cv2.warpAffine(hr, Mh, (W, H), flags=cv2.INTER_LINEAR)
        haw = cv2.warpAffine(ha, Mh, (W, H), flags=cv2.INTER_LINEAR)
        img = bg * (1 - taw[..., None]) + trw * taw[..., None]
        img = img * (1 - haw[..., None]) + hrw * haw[..., None]
        al = np.maximum(taw, haw)
        pv.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
        pm.stdin.write((np.clip(al, 0, 1) * 255).astype(np.uint8).tobytes())
    for p in (pv, pm):
        p.stdin.close()
        p.wait()
    print(f"figura: {a.output}, {a.matte_out}")


if __name__ == "__main__":
    main()
