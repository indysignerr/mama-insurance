#!/usr/bin/env python3
"""Motion between each frame of the tour and the next one, for the page to move the picture continuously.

The tour is 346 still frames. Shown one after the other they step; faded into each other they show every edge twice.
The page instead slides each frame along the real motion towards the next one (a few lines of WebGL). This script
measures that motion (optical flow, frame n -> frame n+1), shrinks it to a coarse grid and packs every pair into one
picture, public/tour/flow.png: tile n holds the motion from frame n to n+1, red = horizontal, green = vertical,
128 = no motion, one step = 1/STEP pixel of a 640-pixel-wide frame.

    python3 scripts/build-flow.py            # all pairs, about five minutes on four cores
    python3 scripts/build-flow.py check 143 200   # no atlas: writes a control sheet for these pairs in the temp folder

Prints the lines `FLOW=…` and `MOT=[…]` (pixels the picture travels from each frame to the next) to copy into the tour
script of public/index.html; `python3 scripts/build-flow.py mot` prints them again from the atlas already built.
Needs numpy, scipy, scikit-image and Pillow.
"""
import os, re, sys, tempfile
from multiprocessing import Pool
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter
from skimage.registration import optical_flow_tvl1

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, "public/tour")
FW, FH = 640, 360          # size the motion is measured at
GW, GH = 96, 54            # grid kept for the page
COLS = 23                  # tiles per row of the atlas; each tile has a 1-pixel border so neighbours never bleed
STEP = 2                   # 1/2 pixel (of 640) per step: +-63 pixels at most; in the doorways a frame moves by 40

page = open(os.path.join(ROOT, "public/index.html"), encoding="utf-8").read()
N = int(re.search(r"\bN=(\d+)", page).group(1))


def frame(n, grey=True):
    p = os.path.join(PUB, "u_%03d.webp" % n)
    im = Image.open(p if os.path.exists(p) else os.path.join(PUB, "t_%03d.webp" % n))
    im = im.convert("L" if grey else "RGB").resize((FW, FH), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32) / (255 if grey else 1)


def pair(n):
    """Motion from frame n to n+1 on the coarse grid, in pixels of the 640-wide frame: (dx, dy)."""
    f = optical_flow_tvl1(frame(n), frame(n + 1), attachment=12, tightness=.3, num_warp=6, num_iter=14).astype(np.float32)
    f = gaussian_filter(f, (0, 2, 2))
    dy, dx = (np.asarray(Image.fromarray(c).resize((GW, GH), Image.BOX), dtype=np.float32) for c in f)
    return n, dx, dy


def tile(dx, dy):
    q = lambda a: np.clip(np.round(128 + a * STEP), 0, 255).astype(np.uint8)
    t = np.stack([q(dx), q(dy), np.zeros_like(dx, dtype=np.uint8)], -1)
    return np.pad(t, ((1, 1), (1, 1), (0, 0)), mode="edge")


def between(n, dx, dy, t=.5):
    """What the page shows halfway: both frames slid along the (coarse, rounded) motion, then mixed."""
    a, b = frame(n, False), frame(n + 1, False)
    d = [np.asarray(Image.fromarray(((np.round(128 + c * STEP).clip(0, 255) - 128) / STEP).astype(np.float32)).resize((FW, FH), Image.BILINEAR)) for c in (dx, dy)]
    yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float32)
    wa = np.stack([map_coordinates(a[..., c], [yy - t * d[1], xx - t * d[0]], order=1, mode="nearest") for c in range(3)], -1)
    wb = np.stack([map_coordinates(b[..., c], [yy + (1 - t) * d[1], xx + (1 - t) * d[0]], order=1, mode="nearest") for c in range(3)], -1)
    return (a + b) / 2, wa * (1 - t) + wb * t


def lines(atlas, rows):
    """The two lines of the tour script: the shape of the atlas, and how far the picture travels from each frame to the next."""
    mot = []
    for n in range(N - 1):
        r, c = divmod(n, COLS)
        t = atlas[r * (GH + 2) + 1:(r + 1) * (GH + 2) - 1, c * (GW + 2) + 1:(c + 1) * (GW + 2) - 1, :2].astype(np.float32)
        mot.append(int(round(float(np.median(np.hypot(*((t - 128) / STEP).transpose(2, 0, 1)))))))
    print("FLOW={w:%d,h:%d,cols:%d,rows:%d,step:%d}" % (GW, GH, COLS, rows, STEP))
    print("MOT=[%s]" % ",".join(map(str, mot)))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        ns = [int(x) for x in sys.argv[2:]] or [60, 143, 200]
        sheet = Image.new("RGB", (FW * 2 + 8, (FH + 6) * len(ns)), "white")
        for r, n in enumerate(ns):
            _, dx, dy = pair(n)
            fade, slid = between(n, dx, dy)
            print("pair %d: motion median %.1f px, largest %.1f px (of 640)" % (n, np.median(np.hypot(dx, dy)), np.hypot(dx, dy).max()))
            sheet.paste(Image.fromarray(fade.clip(0, 255).astype(np.uint8)), (0, r * (FH + 6)))
            sheet.paste(Image.fromarray(slid.clip(0, 255).astype(np.uint8)), (FW + 8, r * (FH + 6)))
        out = os.path.join(tempfile.gettempdir(), "flow-check.jpg")
        sheet.save(out, quality=92)
        print("left: the two frames faded, right: slid along the motion ->", out)
        sys.exit()
    rows = -(-(N - 1) // COLS)
    if len(sys.argv) > 1 and sys.argv[1] == "mot":      # only print the lines to copy, from the atlas already built
        atlas = np.asarray(Image.open(os.path.join(PUB, "flow.png")).convert("RGB"))
        lines(atlas, rows)
        sys.exit()
    atlas = np.zeros((rows * (GH + 2), COLS * (GW + 2), 3), np.uint8)
    atlas[..., :2] = 128
    big = []
    with Pool(int(os.environ.get("JOBS", "4"))) as pool:
        for n, dx, dy in pool.imap_unordered(pair, range(N - 1)):
            r, c = divmod(n, COLS)
            atlas[r * (GH + 2):(r + 1) * (GH + 2), c * (GW + 2):(c + 1) * (GW + 2)] = tile(dx, dy)
            m = np.hypot(dx, dy)
            big.append((float(np.median(m)), float(m.max()), n))
    Image.fromarray(atlas).save(os.path.join(PUB, "flow.png"), optimize=True)
    med = sorted(b[0] for b in big)
    print("%d pairs, median motion %.1f px per frame (of 640), largest %.1f px (pair %d); beyond %.1f px it is cut" % (len(big), med[len(med) // 2], max(big, key=lambda b: b[1])[1], max(big, key=lambda b: b[1])[2], 127 / STEP))
    print("flow.png %d x %d, %.0f KB" % (atlas.shape[1], atlas.shape[0], os.path.getsize(os.path.join(PUB, "flow.png")) / 1000))
    lines(atlas, rows)
