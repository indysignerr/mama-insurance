#!/usr/bin/env python3
"""Build the scroll-tour pictures for public/index.html.

Input  (local only, not versioned):
  blender/seedance/v2/s_0.png … s_6.png      the seven photos where the camera rests (s_0 = start,
                                             s_N = the view of problem N); they are the first and
                                             last picture given to the video model for each clip
  blender/seedance/v2/seg_01.mp4 … seg_06.mp4  six clips, clip N goes from s_(N-1) to s_N
Output (versioned):
  public/tour/t_000.webp …                   the moving frames
  public/tour/h_0.webp … h_6.webp            the same photos in high definition, faded in when the camera stops
  public/tour/k_<problem>.webp               smaller stills for the reduced-motion fallback
It prints the `N`, `STOPS` and `ROOM_AT` values to paste into the tour script.
Needs ffmpeg and cwebp.

Frames are not taken at a fixed step: each clip starts and ends slowly, so frames are picked at
equal amounts of picture change. The same scroll distance then always moves the camera about as far.
"""
import glob, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.join(ROOT, "blender/seedance/v2"), os.path.join(ROOT, "public/tour")
RATIO = float(os.environ.get("RATIO", "2.2"))      # video frames per kept frame, on average
QUALITY = os.environ.get("QUALITY", "74")
SHARPEN = os.environ.get("SHARPEN", "cas=0.45")    # light sharpening, the clips are a little soft
# segment -> (problem shown at its last frame, room index at that frame)
SEGS = [("soffitto", 0), ("lavandino", 1), ("caldaia", 1), ("lavatrice", 2), ("perdita", 2), ("muffa", 3)]
TW, TH = 96, 54
# The video model does not show its first and last picture exactly as given: every clip shows the photo
# a little smaller, with a few percent of invented picture at the bottom and on the right (measured by
# fitting the photos on the clips' first frames). Both are cut to the part they share, so that a photo
# and the video frame next to it line up.
PHOTO_CROP = "crop=iw*0.9775:ih*0.985:iw*0.0117:ih*0.015"
VIDEO_CROP = "crop=iw*0.9699:ih*0.951:iw*0.0066:0"

def run(*a):
    subprocess.run(a, check=True)

def still(i, h, dst, q):
    """Photo i cut to 16:9, h pixels high, as WebP."""
    with tempfile.NamedTemporaryFile(suffix=".png") as t:
        run("ffmpeg", "-v", "error", "-y", "-i", os.path.join(SRC, "s_%d.png" % i),
            "-vf", "%s,scale=%d:%d:flags=lanczos" % (PHOTO_CROP, h * 16 // 9, h), t.name)
        run("cwebp", "-quiet", "-q", str(q), "-m", "6", t.name, "-o", dst)

def tiny(src, crop):
    """Every frame of src as a tiny grey picture."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", "%s,scale=%d:%d,format=gray" % (crop, TW, TH),
                          "-f", "rawvideo", "-"], check=True, capture_output=True).stdout
    size = TW * TH
    return [raw[i:i + size] for i in range(0, len(raw) - size + 1, size)]

def apart(a, b):
    """How different two tiny pictures are, whatever their overall brightness."""
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum(abs((x - ma) - (y - mb)) for x, y in zip(a, b)) / len(a)

def span(fr, a, b):
    """The clip does not always start or end on the photo it was given (it may start closer and pull back):
    the walk uses the frames from the one nearest photo a to the one nearest photo b."""
    head = [apart(f, a) for f in fr[:45]]
    tail = [apart(f, b) for f in fr[-30:]]
    i = head.index(min(head)) if min(head) < 0.6 * head[0] else 0
    j = len(fr) - 30 + tail.index(min(tail)) if min(tail) < 0.6 * tail[-1] else len(fr) - 1
    return i, j

def motion(fr):
    """Mean absolute change between consecutive frames."""
    return [0.0] + [sum(abs(a - b) for a, b in zip(fr[i], fr[i - 1])) / len(fr[i]) for i in range(1, len(fr))]

def pick(diffs):
    """Frame numbers spaced at equal steps of accumulated change, first and last always kept."""
    n = len(diffs)
    floor = 0.25 * sorted(diffs)[n // 2]             # a still camera must not stall the walk completely
    cum, c = [], 0.0
    for d in diffs:
        c += (d + floor) ** 0.75
        cum.append(c)
    k = max(2, round(n / RATIO))
    out, j = [], 0
    for i in range(k):
        target = cum[0] + (cum[-1] - cum[0]) * i / (k - 1)
        while j < n - 1 and cum[j] < target:
            j += 1
        if not out or j != out[-1]:
            out.append(j)
    out[0], out[-1] = 0, n - 1
    return sorted(set(out))

os.makedirs(OUT, exist_ok=True)
RAW = os.path.join(SRC, "frames"); os.makedirs(RAW, exist_ok=True)
for f in glob.glob(os.path.join(OUT, "t_*.webp")) + glob.glob(os.path.join(OUT, "h_*.webp")):
    os.remove(f)

n, stops, rooms, room, fh = 0, [], [[0, 0]], 0, 720
photos = [tiny(os.path.join(SRC, "s_%d.png" % i), PHOTO_CROP)[0] for i in range(len(SEGS) + 1)]
with tempfile.TemporaryDirectory() as tmp:
    for s, (key, r) in enumerate(SEGS, 1):
        d = os.path.join(tmp, str(s)); os.makedirs(d)
        clip = os.path.join(SRC, "seg_%02d.mp4" % s)
        if not os.path.exists(clip):
            sys.exit("missing " + clip)
        run("ffmpeg", "-v", "error", "-i", clip, "-vf", "%s,scale=1280:720:flags=lanczos,%s" % (VIDEO_CROP, SHARPEN),
            os.path.join(d, "%04d.png"))
        frames = sorted(glob.glob(os.path.join(d, "*.png")))
        small = tiny(clip, VIDEO_CROP)[:len(frames)]
        a, b = span(small, photos[s - 1], photos[s])
        if (a, b) != (0, len(frames) - 1):
            print("seg_%02d: frames %d to %d of %d used" % (s, a, b, len(frames)), file=sys.stderr)
        frames, small = frames[a:b + 1], small[a:b + 1]
        if s == 1:
            fh = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height",
                                     "-of", "csv=p=0", clip], check=True, capture_output=True, text=True).stdout.strip())
            still(0, fh, os.path.join(OUT, "t_000.webp"), QUALITY); n = 1   # the walk starts on photo 0 itself
        keep = pick(motion(small))[1:-1]  # both ends are the photos, taken from the originals
        first = n
        for i in keep:
            run("cwebp", "-quiet", "-q", QUALITY, "-m", "6", frames[i], "-o", os.path.join(OUT, "t_%03d.webp" % n))
            shutil.copy(frames[i], os.path.join(RAW, "t_%03d.png" % n))   # lossless copy, source of the pause photos
            n += 1
        still(s, fh, os.path.join(OUT, "t_%03d.webp" % n), QUALITY); n += 1  # and each clip ends on its photo
        if r != room:                              # the doorway is crossed about halfway through the clip
            rooms.append([first + len(keep) // 2, r]); room = r
        stops.append([key, n - 1, r])

hi = len(SEGS) + 1
for i in range(hi):
    still(i, 1440, os.path.join(OUT, "h_%d.webp" % i), 82)
    if i:
        still(i, 720, os.path.join(OUT, "k_%s.webp" % SEGS[i - 1][0]), 78)

size = sum(os.path.getsize(f) for f in glob.glob(os.path.join(OUT, "t_*.webp")))
hsize = sum(os.path.getsize(f) for f in glob.glob(os.path.join(OUT, "h_*.webp")))
print("const N=%d,DIR='tour/',STOPS=%s,ROOM_AT=%s;" % (n, str(stops).replace(" ", "").replace('"', "'"), str(rooms).replace(" ", "")))
print("%d frames, %.1f MB; %d sharp stills, %.1f MB" % (n, size / 1e6, hi, hsize / 1e6))
