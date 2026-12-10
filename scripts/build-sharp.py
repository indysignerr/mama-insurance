#!/usr/bin/env python3
"""Build the high-definition frames of the scroll tour (public/tour/u_NNN.webp, 1920x1080).

The tour is a 720p video: stretched over a large screen it is soft. About thirty of its frames also exist as real
high-definition photos (h_N.webp at the problems, q_NNN.webp in between, see build-pause.py). This script carries the
detail of those photos onto every frame in between:

  1. it follows the picture from one video frame to the next (dense optical flow, at 640x360), and chains those small
     moves to know, for every pixel of a frame, where it sits in the photo before it and in the photo after it;
  2. it brings both photos into the frame's point of view, keeps the light and tones of the video frame, and passes
     smoothly from the photo behind to the photo ahead;
  3. where the tracking is not trustworthy (something hides the view, the picture moves too fast), it keeps the video
     frame itself, enlarged. Three checks: the video frame of the photo, carried the same way, must look like the frame;
     going to the photo and back must land on the starting point (it does not where a wall in the foreground hides the
     view); and the picture must not be stretched or folded on the way. Without the last two, stray lines appear on the
     blurred walls of the doorways.

Input : blender/seedance/v2/frames/t_NNN.png (written by build-tour.py), public/tour/t_NNN.webp for the resting
        frames, public/tour/h_N.webp and q_NNN.webp.
Output: public/tour/u_NNN.webp. Prints how much of each stretch of the tour is covered by photo detail.
Needs numpy, scipy, scikit-image, Pillow and cwebp. About a quarter of an hour on four cores.
"""
import glob, os, re, subprocess, sys, tempfile
from multiprocessing import Pool
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.registration import optical_flow_tvl1

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAMES, PUB = os.path.join(ROOT, "blender/seedance/v2/frames"), os.path.join(ROOT, "public/tour")
FW, FH = 640, 360          # size at which the motion is followed
OW, OH = 1920, 1080        # size of the frames written
QUALITY = os.environ.get("QUALITY", "64")  # 80 weighs 40 % more for no visible gain

page = open(os.path.join(ROOT, "public/index.html"), encoding="utf-8").read()
N = int(re.search(r"\bN=(\d+)", page).group(1))
REST = [0] + [int(x) for x in re.findall(r"\['[a-z]+',(\d+),\d\]", re.search(r"STOPS=\[(.*?)\];", page).group(1))]
PAUSE = sorted(int(os.path.basename(f)[2:5]) for f in glob.glob(os.path.join(PUB, "q_*.webp")))
SHARP = sorted(set(REST + PAUSE))

yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float32)
oy, ox = np.mgrid[0:OH, 0:OW].astype(np.float32)

def video(n):
    p = os.path.join(FRAMES, "t_%03d.png" % n)
    return Image.open(p if os.path.exists(p) else os.path.join(PUB, "t_%03d.webp" % n)).convert("RGB")

def photo(n):
    return Image.open(os.path.join(PUB, "h_%d.webp" % REST.index(n) if n in REST else "q_%03d.webp" % n)).convert("RGB")

def small(im, grey=False):
    a = np.asarray((im.convert("L") if grey else im).resize((FW, FH), Image.BILINEAR), dtype=np.float32)
    return a / 255 if grey else a

def flow(a, b):
    """For every pixel of a, where it is in b (dy, dx)."""
    return optical_flow_tvl1(a, b, attachment=12, tightness=.3, num_warp=6, num_iter=12).astype(np.float32)

def at(field, dy, dx):
    return np.stack([map_coordinates(c, [yy + dy, xx + dx], order=1, mode="nearest") for c in field])

def big(a):
    return np.asarray(Image.fromarray(a).resize((OW, OH), Image.BICUBIC), dtype=np.float32)

def carry(P, G, R, L, cur):
    """The photo P seen from the current frame, and how far that can be trusted (0..1).
    G: frame -> photo, R: photo -> frame, L: the video frame of the photo, cur: the current video frame."""
    ph, pw = P.shape[:2]
    sy, sx = (oy + big(G[0]) * (OH / FH)) * (ph / OH), (ox + big(G[1]) * (OW / FW)) * (pw / OW)
    S = np.stack([map_coordinates(P[..., c], [sy, sx], order=1, mode="nearest") for c in range(3)], -1)
    wl = np.stack([map_coordinates(L[..., c], [yy + G[0], xx + G[1]], order=1, mode="nearest") for c in range(3)], -1)
    err = np.abs(gaussian_filter(wl, (1.5, 1.5, 0)) - gaussian_filter(cur, (1.5, 1.5, 0))).mean(-1)
    inside = ((yy + G[0] >= 0) & (yy + G[0] <= FH - 1) & (xx + G[1] >= 0) & (xx + G[1] <= FW - 1)).astype(np.float32)
    back = G + at(R, G[0], G[1])                              # there and back: should be zero
    trip = np.hypot(back[0], back[1]) - .04 * np.hypot(G[0], G[1])
    jy, jx = np.gradient(G[0]), np.gradient(G[1])              # local stretch of the picture: 1 = none
    det = (1 + jy[0]) * (1 + jx[1]) - jy[1] * jx[0]
    conf = np.clip(1 - (err - 10) / 14, 0, 1) * inside * np.clip(1 - (trip - 1) / 1.5, 0, 1) * np.clip(1 - (np.abs(np.log(np.maximum(det, .05))) - .3) / .3, 0, 1)
    conf = gaussian_filter(np.minimum(conf, gaussian_filter(conf, 2)), 2)
    return S, big(conf).clip(0, 1)

def write(arr, n):
    with tempfile.NamedTemporaryFile(suffix=".png") as t:
        Image.fromarray(arr.clip(0, 255).astype(np.uint8)).save(t.name, compress_level=1)
        subprocess.run(["cwebp", "-quiet", "-q", QUALITY, "-m", "5", "-sharp_yuv", t.name, "-o", os.path.join(PUB, "u_%03d.webp" % n)], check=True)

def stretch(job):
    """All the frames from one photo (fa) up to, not including, the next (fb)."""
    fa, fb, last = job
    g = {n: small(video(n), True) for n in range(fa, fb + 1)}
    F = {n: flow(g[n], g[n + 1]) for n in range(fa, fb)}
    B = {n: flow(g[n], g[n - 1]) for n in range(fa + 1, fb + 1)}
    GB = {fb: np.zeros((2, FH, FW), np.float32)}          # frame -> photo ahead
    for n in range(fb - 1, fa - 1, -1):
        GB[n] = F[n] + at(GB[n + 1], F[n][0], F[n][1])
    GA = {fa: np.zeros((2, FH, FW), np.float32)}          # frame -> photo behind
    for n in range(fa + 1, fb + 1):
        GA[n] = B[n] + at(GA[n - 1], B[n][0], B[n][1])
    RA = {fa: np.zeros((2, FH, FW), np.float32)}          # photo behind -> frame
    for n in range(fa, fb):
        RA[n + 1] = RA[n] + at(F[n], RA[n][0], RA[n][1])
    RB = {fb: np.zeros((2, FH, FW), np.float32)}          # photo ahead -> frame
    for n in range(fb, fa, -1):
        RB[n - 1] = RB[n] + at(B[n], RB[n][0], RB[n][1])
    PA, PB = np.asarray(photo(fa), dtype=np.float32), np.asarray(photo(fb), dtype=np.float32)
    LA, LB = small(video(fa)), small(video(fb))
    cover = []
    for n in range(fa, fb + (1 if last else 0)):
        t = (n - fa) / (fb - fa)
        im = video(n)
        base, cur = np.asarray(im.resize((OW, OH), Image.LANCZOS), dtype=np.float32), small(im)
        tone = lambda S: S + gaussian_filter(base - S, (9, 9, 0))   # light and tones of the video, detail of the photo
        SA, cA = carry(PA, GA[n], RA[n], LA, cur)
        SB, cB = carry(PB, GB[n], RB[n], LB, cur)
        k = min(1, max(0, (t - .3) / .4)); k = k * k * (3 - 2 * k)  # photo behind until 30 % of the way, photo ahead from 70 %
        a, b = cA * (1 - k) + 1e-4, cB * k + 1e-4
        # where one photo cannot be trusted the other takes over, whatever the distance
        a, b = a + (1 - cB) * cA * k, b + (1 - cA) * cB * (1 - k)
        mix = (tone(SA) * a[..., None] + tone(SB) * b[..., None]) / (a + b)[..., None]
        cov = np.maximum(cA, cB)
        write(mix * cov[..., None] + base * (1 - cov[..., None]), n)
        cover.append(float(cov.mean()))
    return fa, fb, cover

if __name__ == "__main__":
    only = [int(x) for x in sys.argv[1:]]                  # optional: first frames of the stretches to rebuild
    jobs = [(a, b, b == SHARP[-1]) for a, b in zip(SHARP, SHARP[1:]) if not only or a in only]
    if not only:
        for f in glob.glob(os.path.join(PUB, "u_*.webp")):
            os.remove(f)
    with Pool(int(os.environ.get("JOBS", "4"))) as pool:
        for fa, fb, cover in pool.imap_unordered(stretch, jobs):
            print("%03d-%03d: photo detail on %3d %% of the picture on average, %3d %% on the worst frame" % (fa, fb, 100 * np.mean(cover), 100 * min(cover)), flush=True)
    files = glob.glob(os.path.join(PUB, "u_*.webp"))
    print("%d frames, %.1f MB" % (len(files), sum(os.path.getsize(f) for f in files) / 1e6))
