"""WithGrow kinetic-text reel renderer (1080x1920, 30fps, no music).

Usage: python3 -I scripts/text_reel.py <folder>
Reads <folder>/reel_spec.json and writes <folder>/reel.mp4.

Spec:
{
  "duration": 15.5,
  "scenes": [
    {"start": 0, "end": 2.2, "items": [
       {"type": "text", "y": 700, "size": 140, "weight": "Black", "at": 0.1,
        "parts": [["21일", "orange"], ["이면", "white"]], "underline": false},
       {"type": "counter", "y": 760, "size": 300, "from": 21, "to": 66, "at": 0.3,
        "dur": 1.8, "suffix": "일"},
       {"type": "grid", "y": 1060, "total": 66, "from": 21, "to": 66, "at": 0.3, "dur": 1.8}
    ]}
  ]
}
Colors: white, orange, grey, or "#RRGGBB". Text stays inside Instagram's safe
zone (top 14% / bottom 35% are covered by the UI), so keep y in 300..1240.
"""
import json
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
COLORS = {"white": (245, 245, 245), "orange": (240, 137, 74), "grey": (150, 150, 155)}
BG = (14, 14, 16)
SAFE_TOP, SAFE_BOTTOM = int(H * 0.14), int(H * 0.65)

_font_cache = {}


def font(weight, size):
    key = (weight, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(str(FONTS / f"Pretendard-{weight}.otf"), size)
    return _font_cache[key]


def color(name):
    if name in COLORS:
        return COLORS[name]
    name = name.lstrip("#")
    return tuple(int(name[i:i + 2], 16) for i in (0, 2, 4))


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def make_background():
    img = Image.new("RGB", (W, H), BG)
    # soft warm glow in the middle
    glow = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glow)
    d.ellipse((W * -0.2, H * 0.22, W * 1.2, H * 0.72), fill=38)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    warm = Image.new("RGB", (W, H), (60, 32, 18))
    img = Image.composite(warm, img, glow)
    return img


def make_grain(seed):
    rnd = random.Random(seed)
    small = Image.new("L", (W // 3, H // 3))
    small.putdata([rnd.randint(0, 255) for _ in range(small.width * small.height)])
    return small.resize((W, H), Image.NEAREST)


def draw_fixed(d):
    f = font("Bold", 30)
    x = 72
    for ch in "WITHGROW":
        d.text((x, SAFE_TOP + 20), ch, font=f, fill=COLORS["white"])
        x += f.getlength(ch) + 9
    f2 = font("Medium", 30)
    d.text((72, SAFE_BOTTOM - 40), "@withgrow__", font=f2, fill=COLORS["grey"])


def render_text(layer, item, t):
    p = ease_out((t - item.get("at", 0)) / 0.35)
    if p <= 0:
        return
    size = item["size"]
    f = font(item.get("weight", "ExtraBold"), size)
    parts = item["parts"]
    total = sum(f.getlength(s) for s, _ in parts)
    scale = 1.12 - 0.12 * p
    tmp = Image.new("RGBA", (int(total) + 40, int(size * 1.6)), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    x = 20
    for s, c in parts:
        td.text((x, 0), s, font=f, fill=color(c) + (255,))
        if item.get("underline") and c == "orange":
            w = f.getlength(s)
            td.rectangle((x, size * 1.22, x + w, size * 1.22 + max(6, size // 18)),
                         fill=COLORS["orange"] + (255,))
        x += f.getlength(s)
    if scale != 1:
        tmp = tmp.resize((int(tmp.width * scale), int(tmp.height * scale)), Image.LANCZOS)
    alpha = tmp.split()[3].point(lambda a: int(a * p))
    tmp.putalpha(alpha)
    y = item["y"] + int((1 - p) * 30)
    if item.get("align", "center") == "left":
        x0 = 72 - 20
    else:
        x0 = (W - tmp.width) // 2
    layer.alpha_composite(tmp, (x0, y - int(size * 0.1)))


def render_counter(layer, item, t):
    start = item.get("at", 0)
    if t < start:
        return
    p = ease_out((t - start) / item.get("dur", 1.5))
    val = round(item["from"] + (item["to"] - item["from"]) * p)
    size = item["size"]
    f = font("Black", size)
    fs = font("ExtraBold", size // 3)
    num = str(val)
    wnum = f.getlength(num)
    wsuf = fs.getlength(item.get("suffix", ""))
    x = (W - wnum - wsuf - 10) / 2
    d = ImageDraw.Draw(layer)
    d.text((x, item["y"]), num, font=f, fill=COLORS["orange"])
    d.text((x + wnum + 10, item["y"] + size * 0.62), item.get("suffix", ""), font=fs,
           fill=COLORS["white"])


def render_grid(layer, item, t):
    start = item.get("at", 0)
    if t < start - 0.3:
        return
    total = item["total"]
    cols = item.get("cols", 11)
    rows = math.ceil(total / cols)
    cell, gap = 54, 14
    gw = cols * cell + (cols - 1) * gap
    x0 = (W - gw) // 2
    p = ease_out((t - start) / item.get("dur", 1.5))
    filled = round(item["from"] + (item["to"] - item["from"]) * p)
    appear = ease_out((t - start + 0.3) / 0.3)
    d = ImageDraw.Draw(layer)
    for i in range(total):
        r, c = divmod(i, cols)
        x = x0 + c * (cell + gap)
        y = item["y"] + r * (cell + gap)
        if i < filled:
            fill = COLORS["orange"] + (int(255 * appear),)
        else:
            fill = (255, 255, 255, int(40 * appear))
        d.rounded_rectangle((x, y, x + cell, y + cell), radius=10, fill=fill)
    _ = rows


def render_frame(spec, t, base, grains):
    frame = base.copy().convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for sc in spec["scenes"]:
        if not (sc["start"] <= t < sc["end"]):
            continue
        lt = t - sc["start"]
        sub = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for item in sc["items"]:
            {"text": render_text, "counter": render_counter, "grid": render_grid}[item["type"]](sub, item, lt)
        fade = min(1.0, (sc["end"] - t) / 0.18) if sc.get("fade_out", True) else 1.0
        if fade < 1:
            a = sub.split()[3].point(lambda v: int(v * fade))
            sub.putalpha(a)
        # punch: tiny shake at scene start
        if sc.get("punch") and lt < 0.25:
            off = int(10 * math.sin(lt * 60) * (1 - lt / 0.25))
            sub = sub.transform(sub.size, Image.AFFINE, (1, 0, off, 0, 1, 0))
        layer.alpha_composite(sub)
    frame.alpha_composite(layer)
    d = ImageDraw.Draw(frame)
    draw_fixed(d)
    g = grains[int(t * FPS) % len(grains)]
    out = Image.blend(frame.convert("RGB"), Image.merge("RGB", (g, g, g)), 0.045)
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    spec = json.loads((folder / "reel_spec.json").read_text(encoding="utf-8"))
    for sc in spec["scenes"]:
        for it in sc["items"]:
            y = it.get("y", SAFE_TOP)
            if not (SAFE_TOP <= y <= SAFE_BOTTOM):
                sys.exit(f"y={y} is outside the safe zone {SAFE_TOP}..{SAFE_BOTTOM}: {it}")
    dur = spec["duration"]
    base = make_background()
    grains = [make_grain(s) for s in range(4)]
    out = folder / "reel.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-c:a", "aac", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for i in range(n):
        proc.stdin.write(render_frame(spec, i / FPS, base, grains).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    print(f"wrote {out} ({n} frames, {dur}s)")


if __name__ == "__main__":
    main()
