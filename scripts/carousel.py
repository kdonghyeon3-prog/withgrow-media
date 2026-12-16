"""캐러셀 렌더러 (1080x1350, CLAUDE.md 디자인 규칙).

사용: python3 -I scripts/carousel.py <폴더>
입력: <폴더>/carousel_spec.json, 사진은 photo 값(파일 경로 또는 images.pexels.com / images.unsplash.com URL)
출력: <폴더>/01_01.jpg ...

글자 표기: {강조색 글자}, [손글씨 밑줄], <형광펜>, 줄바꿈은 \n
옵션: source(우하단 출처), stamp(표지 도장 {text, sub}), circle(compare 손그림 동그라미)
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


FAMILY = "Pretendard"
CLASSIC = False  # plan-v6(저번 "계획만 세우고 끝나는 사람들") 모양 그대로
PAPERLOGY = {"Medium": "5Medium", "Bold": "7Bold", "ExtraBold": "8ExtraBold", "Black": "9Black"}


def font(weight, size):
    if FAMILY == "Paperlogy":
        return ImageFont.truetype(os.path.join(FONT_DIR, f"Paperlogy-{PAPERLOGY[weight]}.ttf"), size)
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
    """{..} 강조색 글자, [..] 손글씨 밑줄, <..> 형광펜 → [(텍스트, 종류)]"""
    out = []
    for tok in re.split(r"(\{[^}]*\}|\[[^\]]*\]|<[^>]*>)", line):
        if not tok:
            continue
        kind = {"{": "acc", "[": "ul", "<": "hl"}.get(tok[0])
        out.append((tok[1:-1], kind) if kind else (tok, None))
    return out


def _wobble(n, amp, seed, freq=(1.3, 3.1)):
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in freq]
    return [amp * sum(np.sin(f * k / max(n - 1, 1) * 6.28 + p) for f, p in zip(freq, ph)) / len(freq)
            for k in range(n)]


def hand_line(d, x0, x1, y, color, width=9, seed=0):
    """펜으로 그은 듯한 밑줄: 살짝 휘고, 끝이 가늘고, 두 번 겹쳐 그림."""
    n = max(int((x1 - x0) / 10), 4)
    for p, off in enumerate((0, 2)):
        wy = _wobble(n, 3.5, seed + p)
        pts = [(x0 - 4 + (x1 - x0 + 10) * k / (n - 1), y + wy[k] + off + 4 * k / n) for k in range(n)]
        for k in range(n - 1):
            t = k / (n - 1)
            w = max(2, int(width * (0.55 + 0.45 * np.sin(np.pi * min(1, t * 1.15)))))
            d.line([pts[k], pts[k + 1]], fill=color, width=w if p == 0 else max(2, w // 2))


def highlighter(d, x0, y0, x1, y1, color, seed=0):
    """형광펜: 살짝 기울고 가장자리가 고르지 않은 반투명 띠."""
    r = random.Random(seed)
    top = [(x0 - 6 + (x1 - x0 + 12) * k / 8, y0 + r.uniform(-3, 3) - 2 * k / 8) for k in range(9)]
    bot = [(x1 + 6 - (x1 - x0 + 12) * k / 8, y1 + r.uniform(-3, 3) - 2 * (8 - k) / 8) for k in range(9)]
    d.polygon(top + bot, fill=color[:3] + (95,))


def hand_circle(d, cx, cy, rx, ry, color, width=6, seed=0):
    r = random.Random(seed)
    start = r.uniform(0, 6.28)
    n = 70
    wob = _wobble(n, 0.06, seed, (2.0, 5.0))
    pts = []
    for k in range(n):
        a = start + 6.28 * 1.12 * k / (n - 1)
        f = 1 + wob[k] + 0.04 * k / n
        pts.append((cx + rx * f * np.cos(a), cy + ry * f * np.sin(a)))
    d.line(pts, fill=color, width=width, joint="curve")


def sprout(d, x, y, color, s=1.0):
    """WithGrow 새싹 마크 (작은 손그림)."""
    d.line([(x + 14 * s, y + 34 * s), (x + 14 * s, y + 14 * s)], fill=color, width=max(2, int(3 * s)))
    d.polygon([(x + 14 * s, y + 16 * s), (x + 2 * s, y + 4 * s), (x + 1 * s, y + 13 * s)], fill=color)
    d.polygon([(x + 14 * s, y + 14 * s), (x + 28 * s, y + 0 * s), (x + 29 * s, y + 11 * s)], fill=color)


def stamp(im, text, cx, cy, radius, color, angle=-14, sub=None):
    """고무도장: 이중 원 + 글자, 기울이고 잉크가 고르지 않게."""
    S = radius * 2 + 40
    lay = Image.new("RGBA", (S, S))
    ld = ImageDraw.Draw(lay)
    c = S / 2
    ld.ellipse([c - radius, c - radius, c + radius, c + radius], outline=color, width=10)
    ld.ellipse([c - radius + 20, c - radius + 20, c + radius - 20, c + radius - 20], outline=color, width=4)
    f = font("Black", int(radius * 0.62))
    tw = ld.textlength(text, font=f)
    ty = c - f.size * 0.62 - (14 if sub else 0)
    ld.text((c - tw / 2, ty), text, font=f, fill=color)
    if sub:
        sf = font("Bold", int(radius * 0.24))
        sw = ld.textlength(sub, font=sf)
        ld.text((c - sw / 2, ty + f.size * 1.12), sub, font=sf, fill=color)
    lay = lay.rotate(angle, resample=Image.BICUBIC)
    rng = np.random.default_rng(11)
    a = np.asarray(lay, np.float32)
    ink = np.clip(0.55 + rng.random(a.shape[:2]) * 0.6, 0, 1)
    blot = np.asarray(Image.fromarray((rng.random((12, 12)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), np.float32) / 255
    a[..., 3] *= np.clip(ink * (0.55 + blot * 0.6), 0, 0.92)
    im.alpha_composite(Image.fromarray(a.astype(np.uint8), "RGBA"), (int(cx - c), int(cy - c)))


def _track(fnt):
    """클래식: 큰 제목만 자간을 좁혀 꽉 찬 느낌."""
    return -round(fnt.size * 0.035) if CLASSIC and fnt.size >= 56 else 0


def tlen(d, t, fnt):
    tr = _track(fnt)
    return d.textlength(t, font=fnt) + tr * len(t) if tr else d.textlength(t, font=fnt)


def ttext(d, x, y, t, fnt, fill):
    tr = _track(fnt)
    if not tr:
        d.text((x, y), t, font=fnt, fill=fill)
        return
    for ch in t:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + tr


def draw_rich(d, x, y, text, fnt, line_h, color=WHITE, ul_h=10, max_w=W - 2 * M, accent=ORANGE, hl=None):
    seed = len(text)
    for line in text.split("\n"):
        cx = x
        width = sum(tlen(d, t, fnt) for t, _ in parse(line))
        if width > max_w:
            print(f"  ! 너무 김 ({int(width)}px > {max_w}px): {line}")
        toks = parse(line)
        for t, kind in toks:  # 형광펜은 글자 뒤에 먼저
            w = tlen(d, t, fnt)
            if kind == "hl":
                bb = d.textbbox((cx, y), t, font=fnt)
                mid = (bb[1] + bb[3]) / 2
                highlighter(d, cx, mid - fnt.size * 0.05, cx + w, bb[3] + fnt.size * 0.12, hl or accent, seed)
            cx += w
        cx = x
        for t, kind in toks:
            w = tlen(d, t, fnt)
            if kind == "ul" and CLASSIC:  # 반듯하고 두꺼운 막대 밑줄 (글자 아래쪽에 살짝 걸치게)
                bb = d.textbbox((cx, y), t, font=fnt)
                th = max(6, round(fnt.size * 0.085))
                d.rectangle([cx, bb[3] + 4, cx + w, bb[3] + 4 + th], fill=accent)
            ttext(d, cx, y, t, fnt, accent if kind == "acc" else color)
            if kind == "ul" and not CLASSIC:
                bb = d.textbbox((cx, y), t, font=fnt)
                hand_line(d, cx, cx + w, bb[3] + 10, accent, ul_h, seed)
            cx += w
            seed += 1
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
        return dict(fg=WHITE, sub=GRAY, body=(200, 200, 200) if CLASSIC else (225, 225, 225), accent=ORANGE, box=(62, 62, 64), hl=ORANGE_DARK)
    return dict(fg=INK, sub=INK2, body=(55, 54, 52), accent=ORANGE_DARK, box=(228, 222, 211), hl=ORANGE)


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


BODY = (font("Medium", 44), 72)


def rich(d, x, y, text, fnt, lh, c, color=None, **kw):
    return draw_rich(d, x, y, text, fnt, lh, color=color or c["fg"], accent=c["accent"], hl=c["hl"], **kw)


def body_block(d, y, slide, c):
    spaced(d, (M, y), slide["label"], font("Bold", 34), c["accent"], 4)
    tf = font("ExtraBold", slide.get("size", 92))
    y = rich(d, M, y + 70, slide["title"], tf, int(tf.size * 1.25), c)
    if slide.get("body"):
        y = rich(d, M, y + 54, slide["body"], *BODY, c, color=c["body"])
    if slide.get("cta"):  # 마지막 장 큰 주황 질문 (plan-v6)
        cf = font("ExtraBold", slide.get("cta_size", 56))
        y = rich(d, M, y + 60, slide["cta"], cf, int(cf.size * 1.32), c, color=c["accent"])
    return y


def content(d, y, slide, c):
    """본문 영역을 y부터 그리고 끝 y를 돌려줌 (측정과 실제 그리기에 같이 씀)."""
    t = slide["type"]
    if t == "number":
        spaced(d, (M, y), slide["label"], font("Bold", 34), c["accent"], 4)
        nf = font("Black", slide.get("num_size", 300))
        d.text((M - 10, y + 40), slide["number"], font=nf, fill=c["accent"])
        bb = d.textbbox((M - 10, y + 40), slide["number"], font=nf)
        tf = font("ExtraBold", slide.get("size", 80))
        y = rich(d, M, bb[3] + 60, slide["title"], tf, int(tf.size * 1.25), c)
        if slide.get("body"):
            y = rich(d, M, y + 44, slide["body"], font("Medium", 42), 68, c, color=c["body"])
        return y
    if t == "compare":
        y = body_block(d, y, {**slide, "body": None}, c) + 70
        gap, bh = 28, 380
        bw = (W - 2 * M - gap) // 2
        for k, side in enumerate(("left", "right")):
            x0 = M + k * (bw + gap)
            label, value = slide[side]
            win = k == 1
            d.rounded_rectangle([x0, y, x0 + bw, y + bh], 28, fill=c["accent"] if win else c["box"])
            tc = (255, 255, 255) if win else c["fg"]
            d.text((x0 + 40, y + 50), label, font=font("Bold", 40), fill=tc)
            vs = 130
            while d.textlength(value, font=font("Black", vs)) > bw - 72:
                vs -= 4
            vf = font("Black", vs)
            d.text((x0 + 36, y + 150), value, font=vf, fill=tc)
            if win and slide.get("circle"):
                vb = d.textbbox((x0 + 36, y + 150), value, font=vf)
                hand_circle(d, (vb[0] + vb[2]) / 2, (vb[1] + vb[3]) / 2, (vb[2] - vb[0]) / 2 + 18,
                            (vb[3] - vb[1]) / 2 + 26, (255, 255, 255), 5, 5)
        y += bh
        if slide.get("body"):
            y = rich(d, M, y + 64, slide["body"], font("Medium", 38), 60, c, color=c["body"])
        return y
    if t == "list":
        y = body_block(d, y, {**slide, "body": None}, c) + 70
        for k, item in enumerate(slide["items"], 1):
            d.ellipse([M, y + 2, M + 62, y + 64], fill=c["accent"])
            nf = font("Bold", 36)
            tw = d.textlength(str(k), font=nf)
            d.text((M + 31 - tw / 2, y + 10), str(k), font=nf, fill=(255, 255, 255))
            rich(d, M + 92, y + 4, item, font("Bold", 48), 60, c, max_w=W - 2 * M - 92)
            y += 124
        if slide.get("body"):
            y = rich(d, M, y + 30, slide["body"], *BODY, c, color=c["body"])
        return y
    return body_block(d, y, slide, c)


def render(slide, i, n, series, photo):
    theme = slide.get("theme", "dark")
    c = theme_colors(theme)
    im = base_image(slide, photo).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    small = font("Medium", 30)
    if CLASSIC:
        small = font("Medium", 26)
        spaced(d, (M, 80), "WITHGROW", small, (170, 170, 170), 6)
    else:
        sprout(d, M - 2, 74, c["accent"], 0.95)
        spaced(d, (M + 38, 78), "WITHGROW", small, c["sub"], 6)
    top_right = series if i == 1 else f"{i:02d} / {n:02d}"
    sub_col = (170, 170, 170) if CLASSIC else c["sub"]
    spaced(d, (W - M, 80 if CLASSIC else 78), top_right, small, sub_col, 5, anchor_right=True)
    d.text((M, 1250), "@withgrow__", font=small, fill=sub_col)
    br = "SWIPE →" if i == 1 else ("저장하고 공유하기" if i == n else "")
    if br:
        spaced(d, (W - M, 1250), br, small, sub_col, 3, anchor_right=True)
    if slide.get("source"):
        sf = font("Medium", 24)
        d.text((W - M - d.textlength(slide["source"], font=sf), 1196), slide["source"], font=sf, fill=c["sub"])

    if slide["type"] == "cover":
        tf = font("ExtraBold", slide.get("size", 112))
        lines = slide["title"].count("\n") + 1
        lh = int(tf.size * 1.18)
        y = 790 if theme == "split" else slide.get("y", 620 - (lines * lh) // 2 + 40)
        spaced(d, (M, y - 90), slide["sub"], font("Medium", 36), c["sub"], 3)
        rich(d, M, y, slide["title"], tf, lh, c, ul_h=13)
        if slide.get("stamp"):
            st = slide["stamp"]
            stamp(im, st["text"], st.get("x", W - M - 150), st.get("y", 1000), st.get("r", 150), c["accent"],
                  st.get("angle", -14), st.get("sub"))
    else:
        top, bottom = (700, 1180) if theme == "split" else (180, 1170)
        if "y" in slide:
            y0 = slide["y"]
        else:  # 세로 가운데 정렬: 빈 그림에 먼저 그려서 높이를 잼
            dummy = ImageDraw.Draw(Image.new("RGBA", (W, H)), "RGBA")
            h = content(dummy, 0, slide, c)
            y0 = max(top, int(top + (bottom - top - h) / 2 - (20 if theme != "split" else 0)))
        content(d, y0, slide, c)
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
    global ORANGE, ORANGE_DARK, FAMILY, BODY, CLASSIC
    if spec.get("style") == "classic":
        CLASSIC = True
        BODY = (font("Medium", 36), 62)
    if spec.get("font") == "Paperlogy":
        FAMILY = "Paperlogy"
        BODY = (font("Medium", 44), 72)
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
