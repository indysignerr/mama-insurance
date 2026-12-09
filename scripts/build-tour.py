#!/usr/bin/env python3
"""Build the scroll-tour frames for public/index.html.

Input  (local only, not versioned):
  blender/seedance/seg_01.mp4 … seg_06.mp4   six clips, each ending on one problem
  blender/seedance/real/r_XXXX.png           the photoreal key views
Output (versioned):
  public/tour/t_000.webp …                   one frame every STEP video frames (default 2)
  public/tour/k_<problem>.webp               stills for the reduced-motion fallback
It prints the `N`, `STOPS` and `ROOM_AT` values to paste into the tour script.
Needs ffmpeg and cwebp.
"""
import glob, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.join(ROOT, "blender/seedance"), os.path.join(ROOT, "public/tour")
STEP = int(os.environ.get("STEP", "2"))
QUALITY = os.environ.get("QUALITY", "72")
SHARPEN = os.environ.get("SHARPEN", "cas=0.45")   # light sharpening, the clips are a little soft
# segment -> (problem shown at its last frame, room index at that frame)
SEGS = [("soffitto", 0), ("lavandino", 1), ("caldaia", 1), ("lavatrice", 2), ("perdita", 2), ("muffa", 3)]
KEYS = {"0024": "soffitto", "0072": "lavandino", "0094": "caldaia", "0136": "lavatrice", "0156": "perdita", "0200": "muffa"}

def run(*a):
    subprocess.run(a, check=True)

os.makedirs(OUT, exist_ok=True)
for f in glob.glob(os.path.join(OUT, "t_*.webp")):
    os.remove(f)

n, stops, rooms, room = 0, [], [[0, 0]], 0
with tempfile.TemporaryDirectory() as tmp:
    for s, (key, r) in enumerate(SEGS, 1):
        d = os.path.join(tmp, str(s)); os.makedirs(d)
        clip = os.path.join(SRC, "seg_%02d.mp4" % s)
        if not os.path.exists(clip):
            sys.exit("missing " + clip)
        run("ffmpeg", "-v", "error", "-i", clip, "-vf", SHARPEN, os.path.join(d, "%04d.png"))
        frames = sorted(glob.glob(os.path.join(d, "*.png")))
        pick = list(range(0, len(frames), STEP))
        if pick[-1] != len(frames) - 1:
            pick.append(len(frames) - 1)          # always keep the frame the camera stops on
        if s > 1:
            pick = pick[1:]                        # same picture as the previous clip's last frame
        first = n
        for i in pick:
            run("cwebp", "-quiet", "-q", QUALITY, "-m", "6", frames[i], "-o", os.path.join(OUT, "t_%03d.webp" % n))
            n += 1
        if r != room:                              # the doorway is crossed about halfway through the clip
            rooms.append([first + len(pick) // 2, r]); room = r
        stops.append([key, n - 1, r])

for num, key in KEYS.items():
    run("cwebp", "-quiet", "-q", "76", "-m", "6", os.path.join(SRC, "real", "r_%s.png" % num), "-o", os.path.join(OUT, "k_%s.webp" % key))

size = sum(os.path.getsize(f) for f in glob.glob(os.path.join(OUT, "t_*.webp")))
print("const N=%d,DIR='tour/',STOPS=%s,ROOM_AT=%s;" % (n, str(stops).replace(" ", "").replace('"', "'"), str(rooms).replace(" ", "")))
print("%d frames, %.1f MB" % (n, size / 1e6))
