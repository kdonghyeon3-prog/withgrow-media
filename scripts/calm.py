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
import re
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


HILITE = (255, 206, 120)   # 강조: 따뜻한 노랑


def phone_look(im, seed=0):
    """스톡 사진 티 줄이기: 폰 카메라 같은 입자, 살짝 부드럽게, 가장자리 어둡게, 하이라이트 눌러 주기."""
    rng = np.random.default_rng(seed)
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    a = np.asarray(im, np.float32)
    h, w = a.shape[:2]
    a = 255 * (a / 255) ** 1.04                         # 살짝 낮은 대비
    a = np.minimum(a, 238)                               # 하이라이트 눌러 폰 사진처럼
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    a *= (1 - 0.22 * np.clip(r - 0.55, 0, 1) ** 1.5)[..., None]
    a += rng.normal(0, 7, (h, w, 1))                     # 센서 입자
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def rich_segments(line):
    out = []
    for m in re.finditer(r"\{([^}]*)\}|([^{]+)", line):
        out.append((m.group(1), True) if m.group(1) is not None else (m.group(2), False))
    return out


def draw_lines(base, x, y, lines, fnt, lh, color, shadow=True):
    """글자 뒤에 부드러운 그림자를 깔아 어떤 사진에서도 읽히게. {강조}는 노랑."""
    if shadow:
        sh = Image.new("L", base.size, 0)
        sd = ImageDraw.Draw(sh)
        yy = y
        for ln in lines:
            sd.text((x, yy + 3), ln.replace("{", "").replace("}", ""), font=fnt, fill=170)
            yy += lh
        sh = sh.filter(ImageFilter.GaussianBlur(9))
        base.paste(Image.new("RGB", base.size, (0, 0, 0)), (0, 0), sh)
    d = ImageDraw.Draw(base)
    for ln in lines:
        xx = x
        for part, acc in rich_segments(ln):
            d.text((xx, y), part, font=fnt, fill=HILITE if acc else color)
            xx += fnt.getlength(part)
        y += lh
    return y


def photo_card(s, cache):
    """종이 위 큰 사진 + 사진 안 아래쪽에 큰 글씨 (그라데이션 + 글자 그림자로 가독성)."""
    m, top, bottom = 48, 48, 116
    pw, ph = W - 2 * m, H - top - bottom
    im = paper(s.get("seed", 3))
    photo = phone_look(grade(cover_crop(load_photo(s["photo"], cache), pw, ph, s.get("focus_y", 0.5))), s.get("seed", 3))
    size = s.get("size", 92)
    tf, tlh = font("ExtraBold", size), int(size * 1.2)
    bf, blh = font("Bold", 50), 74
    lab = font("Bold", 38)
    title, body = s["title"].split("\n"), s.get("body", "").split("\n") if s.get("body") else []
    text_h = (66 if s.get("label") else 0) + tlh * len(title) + (34 + blh * len(body) if body else 0)
    y0 = ph - 76 - text_h
    start = max(0, y0 - 300)
    g = Image.new("L", (1, ph), 0)
    for y in range(start, ph):
        v = min(1.0, (y - start) / max(1, ph - start) * 1.5)
        g.putpixel((0, y), int(255 * s.get("scrim", 0.86) * v ** 1.1))
    photo = Image.composite(Image.new("RGB", (pw, ph), (10, 10, 10)), photo, g.resize((pw, ph)))
    x, y = 58, y0
    if s.get("label"):
        y = draw_lines(photo, x, y, [s["label"]], lab, 66, (215, 215, 208), shadow=False)
    y = draw_lines(photo, x, y, title, tf, tlh, (255, 255, 255))
    if body:
        draw_lines(photo, x, y + 34, body, bf, blh, (238, 238, 234))
    im.paste(photo, (m, top))
    d = ImageDraw.Draw(im)
    d.text((W - m, H - 76), "@withgrow__", font=font("Medium", 28), fill=(150, 147, 140), anchor="ra")
    return im


# ---------- 절제된 무드 (spec "mood": "quiet") ----------
MOOD = "default"
# 절제된 무드 제목 글꼴: 가독성 좋은 고딕 (명조 원하면 GowunBatang-Regular/Bold.ttf)
Q_REG, Q_BOLD = "Pretendard-Bold.otf", "Pretendard-Black.otf"


def qfont(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


def mute(im):
    """절제된 톤: 채도 크게 빼고, 검정을 띄워 바랜 필름처럼, 아주 약간 따뜻하게."""
    a = np.asarray(im, np.float32)
    g = a.mean(axis=2, keepdims=True)
    a = a * 0.62 + g * 0.38
    a = a * 0.86 + 20
    a = a * np.array([1.02, 1.0, 0.96])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def spaced(d, xy, text, fnt, fill, track):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += fnt.getlength(ch) + track


def quiet_lines(base, x, y, lines, reg, bold, lh, color, uline):
    """강조는 색 대신 굵기 + 아주 가는 밑줄로. 그림자는 옅게."""
    sh = Image.new("L", base.size, 0)
    sd = ImageDraw.Draw(sh)
    yy = y
    for ln in lines:
        xx = x
        for part, acc in rich_segments(ln):
            f = bold if acc else reg
            sd.text((xx, yy + 2), part, font=f, fill=120)
            xx += f.getlength(part)
        yy += lh
    base.paste(Image.new("RGB", base.size, (0, 0, 0)), (0, 0), sh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(base)
    for ln in lines:
        xx = x
        for part, acc in rich_segments(ln):
            f = bold if acc else reg
            d.text((xx, y), part, font=f, fill=color)
            w = f.getlength(part)
            if acc and uline:
                d.line([(xx + 2, y + lh * 0.86), (xx + w - 2, y + lh * 0.86)], fill=(232, 220, 196), width=2)
            xx += w
        y += lh
    return y


def quiet_card(s, cache, idx):
    m, top, bottom = 72, 72, 150
    pw, ph = W - 2 * m, H - top - bottom
    im = paper(s.get("seed", 3))
    photo = mute(phone_look(cover_crop(load_photo(s["photo"], cache), pw, ph, s.get("focus_y", 0.5)), s.get("seed", 3)))
    size = s.get("qsize", 84)
    reg, bold, tlh = qfont(Q_REG, size), qfont(Q_BOLD, size), int(size * 1.28)
    bf, blh = qfont("Pretendard-Medium.otf", 46), 70
    title = s["title"].split("\n")
    body = s.get("body", "").split("\n") if s.get("body") else []
    text_h = tlh * len(title) + (40 + blh * len(body) if body else 0)
    y0 = ph - 84 - text_h
    start = max(0, y0 - 340)
    g = Image.new("L", (1, ph), 0)
    for y in range(start, ph):
        v = min(1.0, (y - start) / max(1, ph - start) * 1.35)
        g.putpixel((0, y), int(255 * 0.8 * v ** 1.3))
    photo = Image.composite(Image.new("RGB", (pw, ph), (16, 15, 14)), photo, g.resize((pw, ph)))
    d = ImageDraw.Draw(photo)
    spaced(d, (60, 56), f"{idx:02d}", qfont("Pretendard-Medium.otf", 24), (235, 233, 228), 4)
    y = quiet_lines(photo, 60, y0, [t.replace("{", "").replace("}", "") if False else t for t in title], reg, bold, tlh, (250, 248, 244), True)
    if body:
        d = ImageDraw.Draw(photo)
        y += 40
        for ln in body:
            d.text((60, y), ln.replace("{", "").replace("}", ""), font=bf, fill=(222, 220, 214))
            y += blh
    im.paste(photo, (m, top))
    d = ImageDraw.Draw(im)
    spaced(d, (m, H - 98), "WITHGROW", qfont("Pretendard-Medium.otf", 22), (150, 146, 138), 6)
    d.text((W - m, H - 98), "어제보다 1% 더 나은 오늘", font=qfont("Pretendard-Medium.otf", 22), fill=(150, 146, 138), anchor="ra")
    return im



INK2, SOFT2 = (34, 32, 30), (98, 95, 90)


def ink_lines(d, x, y, lines, reg, bold, lh, color, anchor="la", uline_col=(60, 58, 54)):
    """종이 위 진한 글씨. 강조 = 굵기 + 가는 밑줄. anchor 'ma'면 가운데 정렬."""
    for ln in lines:
        segs = rich_segments(ln)
        total = sum((bold if a else reg).getlength(p) for p, a in segs)
        xx = x - total / 2 if anchor == "ma" else x
        for part, acc in segs:
            f = bold if acc else reg
            d.text((xx, y), part, font=f, fill=color)
            w = f.getlength(part)
            if acc:
                d.line([(xx + 2, y + lh * 0.86), (xx + w - 2, y + lh * 0.86)], fill=uline_col, width=2)
            xx += w
        y += lh
    return y


def quiet_footer(d, m=72):
    spaced(d, (m, H - 98), "WITHGROW", qfont("Pretendard-Medium.otf", 22), (150, 146, 138), 6)
    d.text((W - m, H - 98), "어제보다 1% 더 나은 오늘", font=qfont("Pretendard-Medium.otf", 22), fill=(150, 146, 138), anchor="ra")


def quiet_text_block(s, size=72):
    reg, bold = qfont(Q_REG, size), qfont(Q_BOLD, size)
    bf = qfont("Pretendard-Medium.otf", 46)
    title = s["title"].split("\n")
    body = [b.replace("{", "").replace("}", "") for b in s.get("body", "").split("\n")] if s.get("body") else []
    return reg, bold, int(size * 1.28), bf, 70, title, body


def quiet_layout(s, cache, idx):
    lay = s.get("layout", "photo")
    im = paper(s.get("seed", 3))
    d = ImageDraw.Draw(im)
    reg, bold, tlh, bf, blh, title, body = quiet_text_block(s, s.get("qsize", 84))
    num = qfont("Pretendard-Medium.otf", 24)
    src = lambda w, h: mute(phone_look(cover_crop(load_photo(s["photo"], cache), w, h, s.get("focus_y", 0.5)), s.get("seed", 3)))

    if lay == "veil":      # 사진 전체를 반투명하게 깔고 그 위에 진한 글씨 (가운데)
        ph = src(W, H)
        im = Image.blend(ph, im, s.get("veil", 0.74))
        d = ImageDraw.Draw(im)
        th = tlh * len(title) + (44 + blh * len(body) if body else 0)
        y = (H - th) // 2 - 20
        spaced(d, (W / 2 - 18, y - 110), f"{idx:02d}", num, (90, 86, 80), 4)
        y = ink_lines(d, W / 2, y, title, reg, bold, tlh, INK2, "ma")
        if body:
            ink_lines(d, W / 2, y + 44, body, bf, bf, blh, (70, 67, 62), "ma")
    elif lay == "small":   # 작은 사진 + 아래 글씨 (종이 여백 많이)
        pw, phh = s.get("pw", 560), s.get("ph", 640)
        x0 = (W - pw) // 2 if s.get("align", "center") == "center" else 120
        th = phh + 90 + tlh * len(title) + (36 + blh * len(body) if body else 0)
        y = (H - th) // 2 - 30
        im.paste(src(pw, phh), (x0, y))
        y += phh + 90
        anc, tx = ("ma", W / 2) if s.get("align", "center") == "center" else ("la", 120)
        y = ink_lines(d, tx, y, title, reg, bold, tlh, INK2, anc)
        if body:
            ink_lines(d, tx, y + 36, body, bf, bf, blh, SOFT2, anc)
        spaced(d, (72, 72), f"{idx:02d}", num, (130, 126, 118), 4)
    elif lay == "half":    # 위 절반 사진(가장자리까지) + 아래 종이에 글씨
        phh = s.get("ph", 700)
        im.paste(src(W, phh), (0, 0))
        y = phh + 96
        spaced(d, (96, y - 4), f"{idx:02d}", num, (130, 126, 118), 4)
        y = ink_lines(d, 96, y + 56, title, reg, bold, tlh, INK2)
        if body:
            ink_lines(d, 96, y + 32, body, bf, bf, blh, SOFT2)
    elif lay == "text":    # 사진 없이 글씨만, 가운데
        th = tlh * len(title) + (44 + blh * len(body) if body else 0)
        y = (H - th) // 2 - 20
        sprout(d, W / 2 - 18, y - 120, (120, 140, 118), 1.2)
        y = ink_lines(d, W / 2, y, title, reg, bold, tlh, INK2, "ma")
        if body:
            ink_lines(d, W / 2, y + 44, body, bf, bf, blh, SOFT2, "ma")
    else:
        return quiet_card(s, cache, idx)
    quiet_footer(d)
    return im


def quiet_cover(s, cache):
    im = mute(phone_look(cover_crop(load_photo(s["photo"], cache), W, H, s.get("focus_y", 0.5))))
    g = Image.new("L", (1, H))
    for y in range(H):
        v = max(0.0, (y / H - 0.35) / 0.65)
        g.putpixel((0, y), int(255 * min(0.82, v ** 1.25)))
    im = Image.composite(Image.new("RGB", (W, H), (16, 15, 14)), im, g.resize((W, H)))
    size = s.get("qsize", 104)
    reg, bold, lh = qfont(Q_REG, size), qfont(Q_BOLD, size), int(size * 1.24)
    lines = s["title"].split("\n")
    y0 = H - 150 - lh * len(lines)
    d = ImageDraw.Draw(im)
    spaced(d, (90, y0 - 110), s.get("sub", ""), qfont("Pretendard-Medium.otf", 32), (228, 226, 220), 3)
    d.line([(90, y0 - 52), (150, y0 - 52)], fill=(228, 226, 220), width=2)
    quiet_lines(im, 90, y0, lines, reg, bold, lh, (252, 250, 246), True)
    return im


def render(s, cache, idx=1):
    t = s["type"]
    if MOOD == "quiet" and t == "cover":
        return quiet_cover(s, cache)
    if MOOD == "quiet" and t == "photo":
        return quiet_layout(s, cache, idx)
    if t == "cover":
        im = phone_look(grade(cover_crop(load_photo(s["photo"], cache), W, H, s.get("focus_y", 0.5))))
        g = Image.new("L", (1, H))
        for y in range(H):
            v = max(0.0, (y / H - 0.28) / 0.72)
            g.putpixel((0, y), int(255 * min(0.86, v ** 1.1)))
        im = Image.composite(Image.new("RGB", (W, H), (10, 10, 10)), im, g.resize((W, H)))
        size = s.get("size", 112)
        tf, lh = font("ExtraBold", size), int(size * 1.18)
        lines = s["title"].split("\n")
        y0 = H - 140 - lh * len(lines)
        draw_lines(im, 84, y0 - 90, [s.get("sub", "")], font("Bold", 42), 60, (225, 225, 220), shadow=False)
        draw_lines(im, 84, y0, lines, tf, lh, (255, 255, 255))
        return im

    if t == "photo":
        return photo_card(s, cache)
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
    global MOOD
    MOOD = spec.get("mood", "default")
    cache = os.path.join(os.environ.get("TMPDIR", "/tmp"), "withgrow_photos")
    os.makedirs(cache, exist_ok=True)
    for i, s in enumerate(spec["slides"], 1):
        render(s, cache, i).save(os.path.join(folder, f"01_{i:02d}.jpg"), quality=93)
    print("done", len(spec["slides"]))


if __name__ == "__main__":
    main()
