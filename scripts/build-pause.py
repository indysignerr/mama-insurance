#!/usr/bin/env python3
"""Build the sharp "pause" photos of the scroll tour.

The moving frames of the tour are 720p video frames. Wherever the visitor stops scrolling, the camera settles on
the nearest frame that also exists as a real high-definition photo, and that photo is faded in over it.

Input  (local only, not versioned):
  blender/seedance/v2/frames/t_NNN.png   the lossless video frame (written by build-tour.py)
  blender/seedance/v2/pause/p_NNN.png    the same view re-rendered as a 2K photo by an image model
Output (versioned):
  public/tour/q_NNN.webp                 the photo, cut and scaled so that it lines up with frame NNN
It prints the `const PAUSE=[…]` line to paste into the tour script of public/index.html.
Needs numpy, scipy, Pillow and cwebp.

The image model does not return exactly the framing it was given (another aspect ratio, a few pixels of drift):
each photo is fitted on its frame (position and size of the frame inside the photo) before it is cut.
"""
import glob, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from scipy.optimize import minimize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.join(ROOT, "blender/seedance/v2"), os.path.join(ROOT, "public/tour")
W, H = 320, 180            # size at which photo and frame are compared
OW, OH = 2560, 1440
LIMIT = float(os.environ.get("LIMIT", "0.12"))   # faithful photos score 0.01–0.03; above the limit the model recomposed the view: skipped
LOCAL = float(os.environ.get("LOCAL", "1.0"))    # worst zone: faithful photos score 0.05–0.2 (0.7 on a very blurred frame); a vanished stain scored 1.75: skipped

def norm(a):
    return (a - a.mean()) / (a.std() + 1e-6)

def edges(im):
    """Compare outlines rather than tones: the photo is sharper and lit a little differently."""
    a = np.asarray(im, dtype=np.float32)
    gx, gy = np.abs(np.diff(a, axis=1))[:-1, :], np.abs(np.diff(a, axis=0))[:, :-1]
    return norm(a)[:-1, :-1] * 0.5 + norm(gx + gy) * 0.5

def fit(photo, frame):
    """Where the frame sits inside the photo: centre x, centre y, width, height, as fractions of the photo."""
    pw, ph = photo.size
    px, py = int(pw * .08), int(ph * .08)
    pad = Image.fromarray(np.pad(np.asarray(photo), ((py, py), (px, px)), mode="edge"))
    target = edges(frame.resize((W, H), Image.BILINEAR).filter(_blur))
    def cost(p):
        cx, cy, w, h = p
        box = ((cx - w / 2) * pw, (cy - h / 2) * ph, (cx + w / 2) * pw, (cy + h / 2) * ph)
        if box[0] < -px or box[1] < -py or box[2] > pw + px or box[3] > ph + py or w < .8 or h < .8:
            return 9.0
        a = pad.resize((W, H), Image.BILINEAR, box=(box[0] + px, box[1] + py, box[2] + px, box[3] + py)).filter(_blur)
        return float(((edges(a) - target) ** 2).mean())
    best = None
    for w0, h0 in ((1, 1), (.985, .985), (1, .99), (.97, .97)):
        r = minimize(cost, [.5, .5, w0, h0], method="Powell", options={"xtol": 1e-4, "ftol": 1e-6})
        if best is None or r.fun < best.fun:
            best = r
    return [float(v) for v in best.x], float(best.fun)

from PIL import ImageFilter
_blur = ImageFilter.GaussianBlur(1.2)

def worst_zone(cut, frame):
    """The overall difference does not see a thing that vanished (a stain, an object): compare tones zone by zone
    (16 x 9 zones) and return the difference of the worst one."""
    a = norm(np.asarray(cut.resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32))
    b = norm(np.asarray(frame.resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32))
    d = np.abs(a - b).reshape(9, H // 9, 16, W // 16).mean(axis=(1, 3))
    return float(d.max())

done, skipped = [], []
for f in glob.glob(os.path.join(OUT, "q_*.webp")):
    os.remove(f)
for src in sorted(glob.glob(os.path.join(SRC, "pause", "p_*.png"))):
    n = int(os.path.basename(src)[2:5])
    frame = os.path.join(SRC, "frames", "t_%03d.png" % n)
    if not os.path.exists(frame):
        sys.exit("missing " + frame + " (run build-tour.py first)")
    photo = Image.open(src).convert("RGB")
    (cx, cy, w, h), c = fit(photo.convert("L"), Image.open(frame).convert("L"))
    if c > LIMIT:
        skipped.append(n); print("p_%03d: difference %.2f, skipped" % (n, c), file=sys.stderr); continue
    pw, ph = photo.size
    px, py = int(pw * .08), int(ph * .08)
    pad = Image.fromarray(np.pad(np.asarray(photo), ((py, py), (px, px), (0, 0)), mode="edge"))
    box = ((cx - w / 2) * pw + px, (cy - h / 2) * ph + py, (cx + w / 2) * pw + px, (cy + h / 2) * ph + py)
    out = pad.resize((OW, OH), Image.LANCZOS, box=box)
    z = worst_zone(out.convert("L"), Image.open(frame).convert("L"))
    if z > LOCAL:
        skipped.append(n); print("p_%03d: worst zone %.2f, something was removed or added, skipped" % (n, z), file=sys.stderr); continue
    with tempfile.NamedTemporaryFile(suffix=".png") as t:
        out.save(t.name)
        subprocess.run(["cwebp", "-quiet", "-q", "82", "-m", "6", t.name, "-o", os.path.join(OUT, "q_%03d.webp" % n)], check=True)
    done.append(n)
    print("p_%03d: frame at %.3f,%.3f size %.3f x %.3f of the photo, difference %.2f, worst zone %.2f" % (n, cx, cy, w, h, c, z), file=sys.stderr)

size = sum(os.path.getsize(os.path.join(OUT, "q_%03d.webp" % n)) for n in done)
print("const PAUSE=%s;" % str(done).replace(" ", ""))
print("%d pause photos, %.1f MB%s" % (len(done), size / 1e6, "; skipped %s" % skipped if skipped else ""))
