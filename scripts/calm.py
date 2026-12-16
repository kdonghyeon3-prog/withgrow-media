"""깔끔한 감성 캐러셀 (1080x1350). 필요한 것만, 여백 넉넉히, 사진이 주인공.

사용: python3 -I scripts/calm.py <폴더>   (calm_spec.json 읽음 -> 01_01.jpg ...)

spec:
{
  "font": "Paperlogy" | "Pretendard",
  "slides": [
    {"type": "cover", "photo": "...", "sub": "작은 부제", "title": "큰 제목\\n두 줄"},
    {"type": "card", "photo": "...", "title": "1. 제목", "body": "설명\\n여러 줄",
     "stickers": [{"text": "하나만!", "x": 0.1, "y": 0.2}]},   # x,y = 사진 기준 비율(0~1)
    {"type": "text", "title": "...", "body": "...", "mark": true}
  ]
}
"""
import json
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carousel import load_photo, sprout  # noqa: E402

W, H = 1080, 1350
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")
PAPER = (244, 242, 237)
INK = (26, 26, 26)
SOFT = (110, 108, 104)
GREEN = (60, 160, 108)
FAMILY = "Paperlogy"
PL = {"Medium": "5Medium", "Bold": "7Bold", "ExtraBold": "8ExtraBold", "Black": "9Black"}


def font(weight, size):
    if FAMILY == "Paperlogy":
        return ImageFont.truetype(os.path.join(FONT_DIR, f"Paperlogy-{PL[weight]}.ttf"), size)
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Pretendard-{weight}.otf"), size)


def paper(seed=1):
    """아주 옅은 종이 결: 고운 입자 + 희미한 섬유. 눈에 띄지 않을 정도로."""
    rng = np.random.default_rng(seed)
    base = np.ones((H, W, 3), np.float32) * np.array(PAPER, np.float32)
    grain = rng.normal(0, 2.2, (H, W, 1)).astype(np.float32)
    blot = Image.fromarray((rng.random((H // 40, W // 40)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    blot = (np.asarray(blot, np.float32)[..., None] / 255 - 0.5) * 5
    im = Image.fromarray(np.clip(base + grain + blot, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")
    r = random.Random(seed)
    for _ in range(260):
        x, y = r.uniform(0, W), r.uniform(0, H)
        a = r.uniform(0, 6.28)
        ln = r.uniform(10, 40)
        d.line([(x, y), (x + ln * np.cos(a), y + ln * np.sin(a))], fill=(150, 145, 135, r.randint(8, 22)), width=1)
    return im


def grade(im):
    """사진 톤 통일: 채도 살짝 빼고, 따뜻하게, 검정을 살짝 띄워 필름 느낌."""
    a = np.asarray(im, np.float32)
    g = a.mean(axis=2, keepdims=True)
    a = a * 0.82 + g * 0.18
    a = a * np.array([1.03, 1.0, 0.94]) * 0.93 + 12
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def cover_crop(im, w, h, fy=0.5):
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * fy)
    return im.crop((x, y, x + w, y + h))


def lines_h(d, text, fnt, lh):
    return lh * len(text.split("\n"))


def center_text(d, y, text, fnt, lh, fill):
    for k, ln in enumerate(text.split("\n")):
        d.text((W / 2, y + k * lh), ln, font=fnt, fill=fill, anchor="ma")
    return y + lh * len(text.split("\n"))


def sticker(d, x, y, text):
    f = font("Bold", 36)
    tw = f.getlength(text)
    pad_x, h = 24, 70
    d.rectangle([x, y, x + tw + pad_x * 2, y + h], fill=(255, 255, 255), outline=INK, width=3)
    d.text((x + pad_x, y + h / 2), text, font=f, fill=INK, anchor="lm")


def handle(d, color):
    d.text((W / 2, H - 62), "@withgrow__", font=font("Medium", 28), fill=color, anchor="ma")


def render(s, cache):
    t = s["type"]
    if t == "cover":
        im = grade(cover_crop(load_photo(s["photo"], cache), W, H, s.get("focus_y", 0.5)))
        # 아래쪽만 살짝 어둡게 (글자 자리)
        g = Image.new("L", (1, H))
        for y in range(H):
            v = max(0.0, (y / H - 0.45) / 0.55)
            g.putpixel((0, y), int(255 * min(0.62, v ** 1.4 * 0.75)))
        im = Image.composite(Image.new("RGB", (W, H), (10, 10, 10)), im, g.resize((W, H)))
        d = ImageDraw.Draw(im)
        tf, lh = font("Bold", s.get("size", 108)), int(s.get("size", 108) * 1.2)
        n = len(s["title"].split("\n"))
        y0 = H - 150 - lh * n
        d.text((96, y0 - 80), s.get("sub", ""), font=font("Medium", 40), fill=(235, 235, 235))
        for k, ln in enumerate(s["title"].split("\n")):
            d.text((96, y0 + k * lh), ln, font=tf, fill=(255, 255, 255))
        return im

    im = paper(s.get("seed", 3))
    d = ImageDraw.Draw(im)
    tf, tlh = font("Bold", 72), 94
    bf, blh = font("Medium", 42), 66
    size = s.get("photo_size", 500) if t == "card" else 0
    block = (size + 90 if size else 0) + lines_h(d, s["title"], tf, tlh) + 44 + lines_h(d, s.get("body", ""), bf, blh)
    if s.get("mark"):
        block += 90
    y = (H - block) // 2 - 10
    if s.get("mark"):
        sprout(d, W / 2 - 22, y, GREEN, 1.5)
        y += 90
    if size:
        ph = grade(cover_crop(load_photo(s["photo"], cache), size, size, s.get("focus_y", 0.5)))
        px = (W - size) // 2
        im.paste(ph, (px, y))
        for st in s.get("stickers", []):
            sticker(d, px + st["x"] * size, y + st["y"] * size, st["text"])
        y += size + 90
    y = center_text(d, y, s["title"], tf, tlh, INK) + 44
    center_text(d, y, s.get("body", ""), bf, blh, SOFT)
    handle(d, (150, 147, 140))
    return im


def main():
    global FAMILY
    folder = sys.argv[1]
    spec = json.load(open(os.path.join(folder, "calm_spec.json")))
    FAMILY = spec.get("font", "Paperlogy")
    cache = os.path.join(os.environ.get("TMPDIR", "/tmp"), "withgrow_photos")
    os.makedirs(cache, exist_ok=True)
    for i, s in enumerate(spec["slides"], 1):
        render(s, cache).save(os.path.join(folder, f"01_{i:02d}.jpg"), quality=93)
    print("done", len(spec["slides"]))


if __name__ == "__main__":
    main()
