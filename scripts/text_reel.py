"""Text reel: black background, big title, short lines. Fills the 9:16 frame.

Usage: python3 -I scripts/text_reel.py <folder>
Reads <folder>/text_reel.json:
{
  "title": "의지력\n[키우지] 마세요",     # [red]  {yellow}  *bold label*
  "blocks": ["의지 강해 보이는 사람들\n유혹을 이긴 게 아니에요", ...],
  "static": true,          # all text from the first frame (default true)
  "duration": 9.0,         # static length
  "per_block": 2.2, "hold": 3.0,  # only when static is false (lines appear one by one)
  "bg": "<url or path>",   # optional photo background (darkened by "dim", default 0.55)
  "kicker": "STEP 01.",    # optional small light line above the title
  "title_light_first": true,  # first title line thin, rest bold (henry-style)
  "underline": true,       # thin underline under every body line
  "day": 3,                # series counter -> kicker "오늘의 1% · DAY 003" (unless kicker given)
  "brand": true,           # withgrow__ header (avatar + handle) at the top (default true)
  "brand_sub": "",         # optional small line under the handle (default none)
  "pages": [{"title": ..., "blocks": [...]}, ...],  # multi-page: pages shown one after another
  "page_sec": 3.5          # seconds per page (multi-page), cross-fade between pages
}
Page keys: "theme": dark | light | orange | yellow (bg colour), "mark": true ([word] = highlighter box),
"hero": true (title only, huge, centred). Lines pop in one after another on pages 2+.
Multi-page: each page inherits the other keys (kicker, underline...) and all pages
use the same body size (the smallest that fits every page). "last_bold" applies per page.
Sizes are fitted automatically: the text block is as large as fits inside
x 90..990 and y 430..1600 (above the caption overlay), centered vertically.
Font: Paperlogy (thin body, semibold title). Writes reel.mp4 (1080x1920, 30fps,
music: assets/music/solemn.wav at 0.25 volume, "music": false for silence) and text_sheet.jpg.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "assets/fonts"
F_TITLE = str(F / "Paperlogy-6SemiBold.ttf")
F_BODY = str(F / "Paperlogy-3Light.ttf")
F_STRONG = str(F / "Paperlogy-6SemiBold.ttf")   # *label* and last line
WHITE, GREY = (246, 246, 246), (200, 200, 200)
RED, YEL = (255, 84, 84), (255, 214, 10)
X0, X1, TOP, BOTTOM = 90, 990, 430, 1600
MARK = None   # (box colour, text colour): [word] drawn as a highlighter box instead of red text
BGCOL = (0, 0, 0)
THEMES = {   # bg, title, body, [ ] colour, {{ }} colour, marker box/text
    "dark":   ((0, 0, 0), (246, 246, 246), (200, 200, 200), (255, 84, 84), (255, 214, 10), ((255, 214, 10), (12, 12, 12))),
    "light":  ((243, 239, 231), (28, 28, 30), (88, 86, 84), (226, 96, 44), (226, 96, 44), ((226, 96, 44), (255, 255, 255))),
    "orange": ((226, 92, 46), (255, 255, 255), (255, 228, 214), (255, 240, 120), (255, 240, 120), ((255, 255, 255), (226, 92, 46))),
    "yellow": ((255, 214, 10), (18, 18, 18), (58, 52, 30), (18, 18, 18), (18, 18, 18), ((18, 18, 18), (255, 214, 10))),
}


def set_theme(name, mark=False):
    global WHITE, GREY, RED, YEL, MARK, BGCOL
    bg, WHITE, GREY, RED, YEL, mk = THEMES[name]
    BGCOL, MARK = bg, (mk if mark else None)


def runs(line):
    out = []
    for m in re.finditer(r"\[([^\]]+)\]|\{([^}]+)\}|\*([^*]+)\*|([^\[{*]+)", line):
        if m.group(1):
            out.append((m.group(1), RED, False))
        elif m.group(2):
            out.append((m.group(2), YEL, False))
        elif m.group(3):
            out.append((m.group(3), WHITE, True))
        else:
            out.append((m.group(4), None, False))
    return out


def width(d, line, font, strong):
    return sum(d.textlength(t, font=strong if b else font) for t, _, b in runs(line))


def draw_line(d, x, y, line, font, strong, base, alpha=1.0):
    def mix(c):   # fade from the page background, not from black
        return tuple(int(b + (v - b) * alpha) for v, b in zip(c, BGCOL))
    for t, col, b in runs(line):
        f = strong if b else font
        w = d.textlength(t, font=f)
        if MARK and col == RED:
            pad = int(f.size * 0.12)
            top, bot = y + int(f.size * 0.12), y + int(f.size * 1.12)
            d.rectangle((x - pad, top, x + w + pad, bot), fill=mix(MARK[0]))
            d.text((x, y), t, font=f, fill=mix(MARK[1]))
        else:
            d.text((x, y), t, font=f, fill=mix(col or base))
        x += w


def brand(im, sub=""):
    """Post-like header: avatar circle + handle, above the safe box."""
    d = ImageDraw.Draw(im)
    av, x, y = 84, X0, 300
    p = ROOT / "assets/avatar.jpg"
    if p.exists():
        a = ImageOps.fit(Image.open(p).convert("RGB"), (av, av))
        m = Image.new("L", (av, av), 0)
        ImageDraw.Draw(m).ellipse((0, 0, av, av), fill=255)
        im.paste(a, (x, y), m)
    else:
        d.ellipse((x, y, x + av, y + av), fill=(47, 58, 47), outline=(90, 104, 90), width=2)
        d.text((x + av // 2, y + av // 2), "W", font=ImageFont.truetype(F_TITLE, 40), fill=WHITE, anchor="mm")
    if sub:
        d.text((x + av + 22, y + 6), "withgrow__", font=ImageFont.truetype(F_TITLE, 38), fill=WHITE)
        d.text((x + av + 22, y + 50), sub, font=ImageFont.truetype(F_BODY, 28), fill=GREY)
    else:
        d.text((x + av + 22, y + av // 2), "withgrow__", font=ImageFont.truetype(F_TITLE, 40), fill=WHITE, anchor="lm")


def fit(spec):
    """Largest title/body sizes that fit the safe box. Returns positioned lines."""
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    tlines = spec["title"].split("\n")
    blocks = [b.split("\n") for b in spec["blocks"]]
    last_bold = spec.get("last_bold", True)
    for bs in range(spec.get("max_body", 64), 29, -2):
        ts = min(spec.get("max_title", 132), int(bs * 2.3)) if blocks else spec.get("max_title", 200)
        fb, fs = ImageFont.truetype(F_BODY, bs), ImageFont.truetype(F_STRONG, bs)
        while ts > bs:  # shrink title until its widest line fits
            ft = ImageFont.truetype(F_TITLE, ts)
            if max(width(d, l, ft, ft) for l in tlines) <= X1 - X0:
                break
            ts -= 4
        ft = ImageFont.truetype(F_TITLE, ts)
        if any(width(d, l, fs if (last_bold and bi == len(blocks) - 1) else fb, fs) > X1 - X0
               for bi, b in enumerate(blocks) for l in b):
            continue
        th, lh = int(ts * 1.2), int(bs * 1.55)
        kh = int(ts * 0.62) if spec.get("kicker") else 0
        h = kh + th * len(tlines) + (int(bs * 1.6) + sum(lh * len(b) for b in blocks) + int(bs * 0.75) * (len(blocks) - 1) if blocks else 0)
        if h <= BOTTOM - TOP:
            break
    else:
        raise SystemExit("text too long even at the smallest size: cut lines")
    spec["_h"] = h
    y = spec["_top"] if "_top" in spec else TOP + (BOTTOM - TOP - h) // 2
    items = []
    if spec.get("kicker"):
        fk = ImageFont.truetype(F_BODY, int(ts * 0.42))
        items.append((spec["kicker"], fk, fk, WHITE, y, -2))
        y += int(ts * 0.62)
    for i, l in enumerate(tlines):
        f = ImageFont.truetype(F_BODY, ts) if (spec.get("title_light_first") and i == 0 and len(tlines) > 1) else ft
        items.append((l, f, f, WHITE, y, -1))
        y += th
    y += int(bs * 1.6)
    for bi, b in enumerate(blocks):
        strong = last_bold and bi == len(blocks) - 1
        for l in b:
            items.append((l, fs if strong else fb, fs, WHITE if strong else GREY, y, bi))
            y += lh
        y += int(bs * 0.75)
    print(f"title {ts}px, body {bs}px, block {h}px")
    spec["_bs"] = bs
    return items


def background(spec, folder):
    src = spec.get("bg")
    if not src:
        return Image.new("RGB", (W, H), BGCOL)
    if src.startswith("http"):
        cache = ROOT / ".cache"
        cache.mkdir(exist_ok=True)
        p = cache / (hashlib.md5(src.encode()).hexdigest() + ".jpg")
        if not p.exists():
            subprocess.run(["curl", "-sfL", "-o", str(p), src], check=True)
        src = p
    else:
        src = folder / src
    im = ImageOps.fit(Image.open(src).convert("RGB"), (W, H))
    return Image.blend(im, Image.new("RGB", (W, H), (0, 0, 0)), spec.get("dim", 0.55))


BG = None


def render(items, t, spec):
    im = BG.copy() if BG is not None else Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    static = spec.get("static", True)
    t0, step = 1.2, spec.get("per_block", 2.2)
    for l, f, s, col, y, bi in items:
        if static:
            a = 1.0
        else:
            start = 0 if bi < 0 else t0 + bi * step
            a = max(0.0, min(1.0, (t - start) / 0.3))
        if a > 0:
            yy = y + int((1 - a) * 18)
            draw_line(d, X0, yy, l, f, s, col, a)
            if spec.get("underline") and bi >= 0:
                w = width(d, l, f, s)
                uy = yy + int(f.size * 1.22)
                d.line((X0, uy, X0 + w, uy), fill=tuple(int(v * a) for v in col), width=max(2, f.size // 18))
    return im


def main():
    folder = Path(sys.argv[1])
    spec = json.loads((folder / "text_reel.json").read_text())
    if spec.get("day") and not spec.get("kicker"):
        spec["kicker"] = f"오늘의 1% · DAY {int(spec['day']):03d}"
    pages = spec.get("pages")
    if pages:
        subs = [{**{k: v for k, v in spec.items() if k != "pages"}, **pg} for pg in pages]
        for sp in subs:
            fit(sp)
        mb = min(sp["_bs"] for sp in subs if sp.get("blocks"))
        hs = []
        for sp in subs:
            sp["max_body"] = mb
            fit(sp)
            if not sp.get("hero"):
                hs.append(sp["_h"])
        top = TOP + (BOTTOM - TOP - max(hs or [0])) // 2   # same top on every normal page: no jumping
        page_data = []
        for sp in subs:
            set_theme(sp.get("theme", "dark"), sp.get("mark", False))
            if sp.get("bg"):
                bgi = background(sp, folder)
            else:
                bgi = Image.new("RGB", (W, H), BGCOL)
            if sp.get("brand", True):
                brand(bgi, sp.get("brand_sub", ""))
            its = fit(sp if sp.get("hero") else {**sp, "_top": top})
            page_data.append((sp.get("theme", "dark"), sp.get("mark", False), bgi, its))
        spec["static"] = True
    else:
        set_theme(spec.get("theme", "dark"), spec.get("mark", False))
        items = fit(spec)
    global BG
    BG = background(spec, folder)
    if spec.get("brand", True) and not pages:
        brand(BG, spec.get("brand_sub", ""))
    static = spec.get("static", True)
    if pages:
        sec = spec.get("page_sec", 3.5)
        total = sec * len(pages) + spec.get("hold", 1.0)
    elif static:
        total = spec.get("duration", 9.0)
    else:
        total = 1.2 + len(spec["blocks"]) * spec.get("per_block", 2.2) + spec.get("hold", 3.0)
    out = folder / "reel.mp4"
    music = ROOT / spec.get("music_file", "assets/music/solemn.wav")
    if spec.get("music", True) and music.exists():
        # original slow solemn piece (scripts/make_music.py solemn), quiet, fade out at the end
        vol = spec.get("music_volume", 0.25)
        audio = ["-stream_loop", "-1", "-i", str(music),
                 "-af", f"volume={vol},afade=t=in:d=0.4,afade=t=out:st={max(0, total - 1.2):.2f}:d=1.2,aformat=channel_layouts=stereo"]
    else:
        audio = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *audio, "-t", f"{total:.2f}", "-shortest",
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                          "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    if pages:
        def page_frame(k, t):
            theme, mark, bgi, its = page_data[k]
            set_theme(theme, mark)
            im = bgi.copy()
            d = ImageDraw.Draw(im)
            for n, (l, f, st, col, y, bi) in enumerate(its):
                a = max(0.0, min(1.0, (t - n * 0.08) / 0.22))   # lines pop in one after another
                if a <= 0:
                    continue
                yy = y + int((1 - a) ** 2 * 40)
                draw_line(d, X0, yy, l, f, st, col, a)
                if spec.get("underline") and bi >= 0:
                    w = width(d, l, f, st)
                    uy = yy + int(f.size * 1.22)
                    d.line((X0, uy, X0 + w, uy), fill=col, width=max(2, f.size // 18))
            return im
        finals = [page_frame(k, 99) for k in range(len(page_data))]
        for i in range(int(total * FPS)):
            t = i / FPS
            k = min(int(t // sec), len(page_data) - 1)
            into = t - k * sec
            anim_end = len(page_data[k][3]) * 0.08 + 0.25
            im = page_frame(k, into) if (k > 0 and into < anim_end) else finals[k]   # page 1 full from frame 1 (hook/thumbnail)
            p.stdin.write(im.tobytes())
        p.stdin.close()
        p.wait()
        sheet = Image.new("RGB", (360 * len(finals), 640))
        for k, f in enumerate(finals):
            sheet.paste(f.resize((360, 640)), (360 * k, 0))
        sheet.save(folder / "text_sheet.jpg", quality=88)
        print(f"{out} {total:.1f}s, {len(finals)} pages")
        return
    cache = render(items, 0, spec).tobytes() if static else None
    for i in range(int(total * FPS)):
        p.stdin.write(cache if static else render(items, i / FPS, spec).tobytes())
    p.stdin.close()
    p.wait()
    render(items, total, spec).resize((540, 960)).save(folder / "text_sheet.jpg", quality=88)
    print(f"{out} {total:.1f}s")


if __name__ == "__main__":
    main()
