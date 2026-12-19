"""Carousel that looks like a thread of posts on H's own account (style 4, H 2026-12-19).

Usage: python3 -I scripts/post_card.py <folder>
Reads <folder>/post_spec.json:
{
  "time": "7시간",                      # shown next to the handle
  "posts": [
    {"text": "*의지력 키우지 마.*\n\n운동 가겠다고 ...", "photo": "<url or path>"},  # photo optional
    ...
  ]
}
Markup: *bold line part*. Empty line = paragraph gap. Text size is fitted per slide
(same size on every slide = the smallest fit, so the set looks uniform).
The first slide is the cover (bigger text allowed). Slides after the first show the
thread line coming from above, so it reads as one continuing thread.
Avatar: assets/avatar.jpg if present (H's profile picture), else a "W" circle.
Writes 01_01.jpg ... and post_sheet.jpg (contact sheet).
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1080, 1350
ROOT = Path(__file__).resolve().parent.parent
FD = ROOT / "assets/fonts"
F_B, F_M, F_X = str(FD / "Pretendard-Bold.otf"), str(FD / "Pretendard-Medium.otf"), str(FD / "Pretendard-ExtraBold.otf")
INK, GREY, LINE = (17, 17, 17), (153, 153, 153), (220, 220, 220)
HANDLE, SUB = "withgrow__", "실행하는 사람들의 기록"
TX0, TX1 = 70, 1010          # text box
AV = 100                     # avatar size


def font(p, s):
    return ImageFont.truetype(p, s)


def load_photo(src, cache):
    if src.startswith("http"):
        cache.mkdir(exist_ok=True)
        p = cache / (hashlib.md5(src.encode()).hexdigest() + ".jpg")
        if not p.exists():
            subprocess.run(["curl", "-sfL", "-o", str(p), src], check=True)
        src = p
    return Image.open(src).convert("RGB")


def avatar():
    p = ROOT / "assets/avatar.jpg"
    m = Image.new("L", (AV, AV), 0)
    ImageDraw.Draw(m).ellipse((0, 0, AV, AV), fill=255)
    if p.exists():
        im = ImageOps.fit(Image.open(p).convert("RGB"), (AV, AV))
    else:
        im = Image.new("RGB", (AV, AV), (47, 58, 47))
        ImageDraw.Draw(im).text((AV // 2, AV // 2), "W", font=font(F_X, 46), fill="white", anchor="mm")
    return im, m


def wrap(d, text, fb, fm):
    """Split into (line, bold) rows, wrapping long lines by words."""
    rows = []
    for raw in text.split("\n"):
        if not raw.strip():
            rows.append(("", False))
            continue
        bold = raw.startswith("*") and raw.endswith("*")
        t = raw.strip("*")
        f = fb if bold else fm
        cur = ""
        for w in t.split(" "):
            nxt = (cur + " " + w).strip()
            if d.textlength(nxt, font=f) > TX1 - TX0 and cur:
                rows.append((cur, bold))
                cur = w
            else:
                cur = nxt
        rows.append((cur, bold))
    return rows


def layout_h(rows, size, photo_h):
    lh, gap = int(size * 1.45), int(size * 0.7)
    h = sum(lh if t else gap for t, _ in rows)
    return h + (photo_h + 40 if photo_h else 0)


def fit_size(d, posts, hi, lo=38):
    for s in range(hi, lo - 1, -2):
        fb, fm = font(F_B, s), font(F_M, s)
        ok = True
        for p in posts:
            ph = 420 if p.get("photo") else 0
            if layout_h(wrap(d, p["text"], fb, fm), s, ph) > 820:
                ok = False
                break
        if ok:
            return s
    raise SystemExit("text too long: cut lines")


def icons(d, x, y):
    c = (34, 34, 34)
    hx, hy = x + 26, y + 26
    d.ellipse((hx - 24, hy - 20, hx, hy + 4), outline=c, width=4)
    d.ellipse((hx - 2, hy - 20, hx + 22, hy + 4), outline=c, width=4)
    d.polygon([(hx - 23, hy - 2), (hx, hy + 24), (hx + 21, hy - 2)], fill="white")
    d.line((hx - 23, hy - 2, hx, hy + 24, hx + 21, hy - 2), fill=c, width=4)
    x2 = x + 110
    d.ellipse((x2, y + 2, x2 + 48, y + 48), outline=c, width=4)
    d.polygon([(x2 + 2, y + 50), (x2 + 8, y + 34), (x2 + 18, y + 44)], fill=c)
    x3 = x + 220
    d.arc((x3, y + 4, x3 + 50, y + 48), 200, 340, fill=c, width=4)
    d.arc((x3, y + 4, x3 + 50, y + 48), 20, 160, fill=c, width=4)
    x4 = x + 330
    d.polygon([(x4, y + 10), (x4 + 52, y + 2), (x4 + 24, y + 50)], outline=c, width=4)


def slide(p, idx, n, size, spec, cache, av):
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    fb, fm = font(F_B, size), font(F_M, size)
    rows = wrap(d, p["text"], fb, fm)
    ph = 420 if p.get("photo") else 0
    body = layout_h(rows, size, ph)
    total = AV + 50 + body + 50 + 52
    top = max(90, (H - total) // 2)
    if idx > 0:  # thread line from the previous post
        d.line((70 + AV // 2, 0, 70 + AV // 2, top - 16), fill=LINE, width=5)
    im.paste(av[0], (70, top), av[1])
    hf = font(F_B, 40)
    d.text((196, top + 10), HANDLE, font=hf, fill=INK)
    d.text((196 + d.textlength(HANDLE, font=hf) + 16, top + 14), spec.get("time", "7시간"), font=font(F_M, 36), fill=GREY)
    d.text((196, top + 58), SUB, font=font(F_M, 28), fill=GREY)
    if n > 1:
        d.text((TX1, top + 14), f"{idx + 1}/{n}", font=font(F_M, 34), fill=GREY, anchor="ra")
    y = top + AV + 50
    lh, gap = int(size * 1.45), int(size * 0.7)
    for t, b in rows:
        if t:
            d.text((TX0, y), t, font=fb if b else fm, fill=INK)
            y += lh
        else:
            y += gap
    if ph:
        y += 20
        pic = ImageOps.fit(load_photo(p["photo"], cache), (TX1 - TX0, ph))
        m = Image.new("L", pic.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, *pic.size), 28, fill=255)
        im.paste(pic, (TX0, y), m)
        y += ph + 20
    icons(d, TX0, y + 50)
    return im


def main():
    folder = Path(sys.argv[1])
    spec = json.loads((folder / "post_spec.json").read_text())
    posts = spec["posts"]
    cache = ROOT / ".cache"
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    cover = fit_size(d, posts[:1], spec.get("cover_max", 78))
    rest = fit_size(d, posts[1:], spec.get("max", 62)) if len(posts) > 1 else cover
    av = avatar()
    thumbs = []
    for i, p in enumerate(posts):
        im = slide(p, i, len(posts), cover if i == 0 else rest, spec, cache, av)
        out = folder / f"01_{i + 1:02d}.jpg"
        im.save(out, quality=93)
        thumbs.append(im.resize((270, 338)))
    cols = min(5, len(thumbs))
    rowsn = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 280 + 10, rowsn * 348 + 10), (210, 210, 210))
    for i, t in enumerate(thumbs):
        sheet.paste(t, (10 + (i % cols) * 280, 10 + (i // cols) * 348))
    sheet.save(folder / "post_sheet.jpg", quality=88)
    print(f"{len(posts)} slides, cover {cover}px, body {rest}px")


if __name__ == "__main__":
    main()
