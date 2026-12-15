"""캐러셀 렌더러 (1080x1350, CLAUDE.md 디자인 규칙).

사용: python3 -I scripts/carousel.py <폴더>
입력: <폴더>/carousel_spec.json, 사진은 photo 값(파일 경로 또는 images.pexels.com / images.unsplash.com URL)
출력: <폴더>/01_01.jpg ...

글자 표기: {주황 글자}, [주황 밑줄] (제목에서), 줄바꿈은 \n
"""
import json
import os
import re
import sys
import urllib.request
from io import BytesIO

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


def draw_rich(d, x, y, text, fnt, line_h, color=WHITE, ul_h=10, max_w=W - 2 * M):
    for line in text.split("\n"):
        cx = x
        width = sum(d.textlength(t, font=fnt) for t, _, _ in parse(line))
        if width > max_w:
            print(f"  ! 너무 김 ({int(width)}px > {max_w}px): {line}")
        for t, orange, ul in parse(line):
            w = d.textlength(t, font=fnt)
            d.text((cx, y), t, font=fnt, fill=ORANGE if orange else color)
            if ul:
                bb = d.textbbox((cx, y), t, font=fnt)
                d.rectangle([cx, bb[3] + 6, cx + w, bb[3] + 6 + ul_h], fill=ORANGE)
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


def render(slide, i, n, series, photo):
    im = background(photo, slide.get("dark", 0.62), slide.get("focus_y", 0.5))
    d = ImageDraw.Draw(im)
    small = font("Medium", 30)
    spaced(d, (M, 78), "WITHGROW", small, GRAY, 6)
    top_right = series if i == 1 else f"{i:02d} / {n:02d}"
    spaced(d, (W - M, 78), top_right, small, GRAY, 5, anchor_right=True)
    d.text((M, 1250), "@withgrow__", font=small, fill=GRAY)
    br = "SWIPE →" if i == 1 else ("저장하고 공유하기" if i == n else "")
    if br:
        spaced(d, (W - M, 1250), br, small, GRAY, 3, anchor_right=True)

    if slide["type"] == "cover":
        tf = font("ExtraBold", slide.get("size", 112))
        lines = slide["title"].count("\n") + 1
        lh = int(tf.size * 1.18)
        y = 620 - (lines * lh) // 2 + 40
        spaced(d, (M, y - 90), slide["sub"], font("Medium", 36), GRAY, 3)
        draw_rich(d, M, y, slide["title"], tf, lh, ul_h=12)
    else:
        y = slide.get("y", 330)
        spaced(d, (M, y), slide["label"], font("Bold", 34), ORANGE, 4)
        tf = font("ExtraBold", slide.get("size", 92))
        y = draw_rich(d, M, y + 70, slide["title"], tf, int(tf.size * 1.25))
        y += 50
        draw_rich(d, M, y, slide["body"], font("Medium", 40), 66, color=(225, 225, 225))
    return im


def main():
    folder = sys.argv[1]
    spec = json.load(open(os.path.join(folder, "carousel_spec.json"), encoding="utf-8"))
    cache = os.path.join(os.environ.get("TMPDIR", "/tmp"), "withgrow_photos")
    os.makedirs(cache, exist_ok=True)
    slides = spec["slides"]
    for i, s in enumerate(slides, 1):
        print(f"{i:02d} {s.get('label', 'cover')}")
        im = render(s, i, len(slides), spec["series"], load_photo(s["photo"], cache))
        im.save(os.path.join(folder, f"01_{i:02d}.jpg"), quality=92)
    print("done", len(slides))


if __name__ == "__main__":
    main()
