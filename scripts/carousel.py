"""캐러셀 렌더러 (1080x1350, CLAUDE.md 디자인 규칙).

사용: python3 -I scripts/carousel.py <폴더>
입력: <폴더>/carousel_spec.json, 사진은 photo 값(파일 경로 또는 images.pexels.com / images.unsplash.com URL)
출력: <폴더>/01_01.jpg ...

글자 표기: {주황 글자}, [주황 밑줄] (제목에서), 줄바꿈은 \n
theme: dark(사진+어둡게, 기본) / light(크림 배경) / split(위 사진 + 아래 크림)
type: cover / body / number(큰 숫자) / compare(좌우 비교, right 강조) / list(번호 목록)
"""
import json
import os
import re
import sys
import urllib.request
from io import BytesIO

import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
M = 88
ORANGE = (240, 137, 74)
WHITE = (245, 245, 245)
GRAY = (200, 200, 200)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Pretendard-{weight}.otf"), size)


def load_photo(src, cache_dir):
    if src.startswith("http"):
        host = src.split("/")[2]
        if host not in ("images.pexels.com", "images.unsplash.com"):
            sys.exit(f"허용되지 않은 사진 주소: {host}")
        name = re.sub(r"[^A-Za-z0-9]", "_", src.split("?")[0])[-60:] + ".jpg"
        path = os.path.join(cache_dir, name)
        if not os.path.exists(path):
            req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                open(path, "wb").write(r.read())
        src = path
    return Image.open(src).convert("RGB")


def cover_crop(im, focus_y=0.5):
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = (im.width - W) // 2
    y = int((im.height - H) * focus_y)
    return im.crop((x, y, x + W, y + H))


def background(im, dark, focus_y):
    im = cover_crop(im, focus_y)
    # 채도 낮추고 어둡게
    gray = im.convert("L").convert("RGB")
    im = Image.blend(im, gray, 0.45)
    overlay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(overlay)
    for y in range(H):
        t = y / H
        a = int(255 * (dark + (1 - dark) * 0.55 * max(0, t - 0.35) / 0.65))
        d.line([(0, y), (W, y)], fill=(18, 18, 20, min(a, 245)))
    im = Image.alpha_composite(im.convert("RGBA"), overlay)
    return im.convert("RGB")


def parse(line):
    """{..} 주황 글자, [..] 주황 밑줄 → [(텍스트, 주황?, 밑줄?)]"""
    out = []
    for tok in re.split(r"(\{[^}]*\}|\[[^\]]*\])", line):
        if not tok:
            continue
        if tok[0] == "{":
            out.append((tok[1:-1], True, False))
        elif tok[0] == "[":
            out.append((tok[1:-1], False, True))
        else:
            out.append((tok, False, False))
    return out


def draw_rich(d, x, y, text, fnt, line_h, color=WHITE, ul_h=10, max_w=W - 2 * M, accent=ORANGE):
    for line in text.split("\n"):
        cx = x
        width = sum(d.textlength(t, font=fnt) for t, _, _ in parse(line))
        if width > max_w:
            print(f"  ! 너무 김 ({int(width)}px > {max_w}px): {line}")
        for t, orange, ul in parse(line):
            w = d.textlength(t, font=fnt)
            d.text((cx, y), t, font=fnt, fill=accent if orange else color)
            if ul:
                bb = d.textbbox((cx, y), t, font=fnt)
                d.rectangle([cx, bb[3] + 6, cx + w, bb[3] + 6 + ul_h], fill=accent)
            cx += w
        y += line_h
    return y


def spaced(d, xy, text, fnt, fill, spacing, anchor_right=False):
    widths = [d.textlength(c, font=fnt) for c in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x, y = xy
    if anchor_right:
        x -= total
    for c, w in zip(text, widths):
        d.text((x, y), c, font=fnt, fill=fill)
        x += w + spacing


CREAM = (244, 239, 230)
INK = (28, 28, 30)
INK2 = (90, 88, 84)
ORANGE_DARK = (214, 98, 40)  # 밝은 배경 위 주황 글자(가독성)


def theme_colors(theme):
    if theme == "dark":
        return dict(fg=WHITE, sub=GRAY, body=(225, 225, 225), accent=ORANGE, box=(255, 255, 255, 28))
    return dict(fg=INK, sub=INK2, body=(55, 54, 52), accent=ORANGE_DARK, box=(28, 28, 30, 14))


_PAPER = {}


def paper(seed=7):
    """크림 종이 질감: 얼룩(저주파) + 섬유 + 미세 입자 + 가장자리 살짝 어둡게."""
    if seed in _PAPER:
        return _PAPER[seed].copy()
    rng = np.random.default_rng(seed)
    base = np.array(CREAM, dtype=np.float32)[None, None, :].repeat(H, 0).repeat(W, 1)
    # 얼룩: 작은 노이즈를 크게 키워 부드럽게
    blot = np.zeros((H, W), np.float32)
    for size, amp in ((8, 10.0), (24, 6.0), (90, 3.5)):
        small = Image.fromarray((rng.random((size * 5 // 4, size)) * 255).astype(np.uint8))
        blot += (np.asarray(small.resize((W, H), Image.BICUBIC), np.float32) / 255 - 0.5) * amp
    # 섬유: 가늘고 긴 선
    fib = Image.new("L", (W, H), 128)
    fd = ImageDraw.Draw(fib)
    r = random.Random(seed)
    for _ in range(1600):
        x, y = r.uniform(0, W), r.uniform(0, H)
        a, ln = r.uniform(0, 6.283), r.uniform(6, 40)
        x2, y2 = x + ln * np.cos(a), y + ln * np.sin(a)
        fd.line([(x, y), (x2, y2)], fill=r.choice((110, 118, 140, 146)), width=1)
    fib = np.asarray(fib.filter(ImageFilter.GaussianBlur(0.6)), np.float32) - 128
    grain = rng.normal(0, 3.2, (H, W)).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    vign = -((((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.5) * 7
    delta = blot + fib * 0.6 + grain + vign
    _PAPER['delta'] = delta
    out = np.clip(base + delta[..., None] * np.array([1.0, 0.97, 0.9]), 0, 255).astype(np.uint8)
    _PAPER[seed] = Image.fromarray(out, "RGB")
    return _PAPER[seed].copy()


def photo_grain(im, amount=6, seed=3):
    a = np.asarray(im, np.float32)
    a += np.random.default_rng(seed).normal(0, amount, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def base_image(slide, photo):
    theme = slide.get("theme", "dark")
    if theme == "dark":
        return photo_grain(background(photo, slide.get("dark", 0.62), slide.get("focus_y", 0.5)))
    im = paper()
    if theme == "split" and photo is not None:
        box = (M, 160, W - M, 640)
        bw, bh = box[2] - box[0], box[3] - box[1]
        s = max(bw / photo.width, bh / photo.height)
        ph = photo.resize((round(photo.width * s), round(photo.height * s)), Image.LANCZOS)
        x = (ph.width - bw) // 2
        y = int((ph.height - bh) * slide.get("focus_y", 0.5))
        ph = photo_grain(ph.crop((x, y, x + bw, y + bh)), 5)
        sh = Image.new("RGBA", (W, H))
        ImageDraw.Draw(sh).rectangle([box[0] + 6, box[1] + 10, box[2] + 6, box[3] + 10], fill=(60, 45, 30, 60))
        im = Image.alpha_composite(im.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(10))).convert("RGB")
        im.paste(ph, box[:2])
    return im


def body_block(d, y, slide, c):
    spaced(d, (M, y), slide["label"], font("Bold", 34), c["accent"], 4)
    tf = font("ExtraBold", slide.get("size", 92))
    y = draw_rich(d, M, y + 70, slide["title"], tf, int(tf.size * 1.25), color=c["fg"], accent=c["accent"])
    if slide.get("body"):
        y += 50
        y = draw_rich(d, M, y, slide["body"], font("Medium", 40), 66, color=c["body"], accent=c["accent"])
    return y


def render(slide, i, n, series, photo):
    theme = slide.get("theme", "dark")
    c = theme_colors(theme)
    im = base_image(slide, photo).convert("RGBA")
    d = ImageDraw.Draw(im)
    small = font("Medium", 30)
    spaced(d, (M, 78), "WITHGROW", small, c["sub"], 6)
    top_right = series if i == 1 else f"{i:02d} / {n:02d}"
    spaced(d, (W - M, 78), top_right, small, c["sub"], 5, anchor_right=True)
    d.text((M, 1250), "@withgrow__", font=small, fill=c["sub"])
    br = "SWIPE →" if i == 1 else ("저장하고 공유하기" if i == n else "")
    if br:
        spaced(d, (W - M, 1250), br, small, c["sub"], 3, anchor_right=True)

    t = slide["type"]
    if t == "cover":
        tf = font("ExtraBold", slide.get("size", 112))
        lines = slide["title"].count("\n") + 1
        lh = int(tf.size * 1.18)
        if theme == "split":
            y = 790
        else:
            y = slide.get("y", 620 - (lines * lh) // 2 + 40)
        spaced(d, (M, y - 90), slide["sub"], font("Medium", 36), c["sub"], 3)
        draw_rich(d, M, y, slide["title"], tf, lh, ul_h=12, color=c["fg"], accent=c["accent"])
    elif t == "number":
        y = slide.get("y", 250)
        spaced(d, (M, y), slide["label"], font("Bold", 34), c["accent"], 4)
        nf = font("Black", slide.get("num_size", 300))
        d.text((M - 10, y + 40), slide["number"], font=nf, fill=c["accent"])
        bb = d.textbbox((M - 10, y + 40), slide["number"], font=nf)
        y = bb[3] + 60
        tf = font("ExtraBold", slide.get("size", 80))
        y = draw_rich(d, M, y, slide["title"], tf, int(tf.size * 1.25), color=c["fg"], accent=c["accent"])
        if slide.get("body"):
            draw_rich(d, M, y + 40, slide["body"], font("Medium", 38), 62, color=c["body"], accent=c["accent"])
    elif t == "compare":
        y = body_block(d, slide.get("y", 250), {**slide, "body": None}, c) + 70
        gap = 28
        bw = (W - 2 * M - gap) // 2
        bh = 380
        for k, side in enumerate(("left", "right")):
            x0 = M + k * (bw + gap)
            label, value = slide[side]
            win = k == 1
            fill = c["accent"] if win else c["box"]
            ov = Image.new("RGBA", im.size)
            ImageDraw.Draw(ov).rounded_rectangle([x0, y, x0 + bw, y + bh], 28, fill=fill)
            im.alpha_composite(ov)
            d = ImageDraw.Draw(im)
            tc = (255, 255, 255) if win else c["fg"]
            d.text((x0 + 40, y + 50), label, font=font("Bold", 40), fill=tc)
            vs = 130
            while d.textlength(value, font=font("Black", vs)) > bw - 72:
                vs -= 4
            d.text((x0 + 36, y + 150), value, font=font("Black", vs), fill=tc)
        if slide.get("body"):
            draw_rich(d, M, y + bh + 60, slide["body"], font("Medium", 36), 58, color=c["body"], accent=c["accent"])
    elif t == "list":
        y = body_block(d, slide.get("y", 250), {**slide, "body": None}, c) + 70
        for k, item in enumerate(slide["items"], 1):
            d.ellipse([M, y + 2, M + 62, y + 64], fill=c["accent"])
            num = str(k)
            nf = font("Bold", 36)
            tw = d.textlength(num, font=nf)
            d.text((M + 31 - tw / 2, y + 10), num, font=nf, fill=(255, 255, 255))
            draw_rich(d, M + 92, y + 6, item, font("Bold", 46), 60, color=c["fg"], accent=c["accent"], max_w=W - 2 * M - 92)
            y += 120
        if slide.get("body"):
            draw_rich(d, M, y + 30, slide["body"], font("Medium", 40), 64, color=c["body"], accent=c["accent"])
    else:
        body_block(d, slide.get("y", 330 if theme != "split" else 730), slide, c)
    im = im.convert("RGB")
    if theme != "dark":  # 글자까지 종이 결이 묻게 (인쇄 느낌)
        a = np.asarray(im, np.float32) + _PAPER["delta"][..., None] * 0.5
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    return im


def main():
    folder = sys.argv[1]
    spec = json.load(open(os.path.join(folder, "carousel_spec.json"), encoding="utf-8"))
    cache = os.path.join(os.environ.get("TMPDIR", "/tmp"), "withgrow_photos")
    os.makedirs(cache, exist_ok=True)
    global ORANGE, ORANGE_DARK
    if "accent" in spec:  # {"dark": "#hex", "light": "#hex"}
        hx = lambda h: tuple(int(h.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4))
        ORANGE, ORANGE_DARK = hx(spec["accent"]["dark"]), hx(spec["accent"]["light"])
    slides = spec["slides"]
    for i, s in enumerate(slides, 1):
        print(f"{i:02d} {s.get('label', 'cover')}")
        photo = load_photo(s["photo"], cache) if s.get("photo") else None
        im = render(s, i, len(slides), spec["series"], photo)
        im.save(os.path.join(folder, f"01_{i:02d}.jpg"), quality=92)
    print("done", len(slides))


if __name__ == "__main__":
    main()
