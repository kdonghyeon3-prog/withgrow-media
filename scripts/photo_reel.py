"""캐러셀 내용으로 짧은 글자 릴스 만들기 (1080x1920, 30fps, 무음 트랙).

Usage: python3 -I scripts/photo_reel.py <folder>   (photo_reel_spec.json 읽음 → <folder>/reel.mp4)

reel_spec.json:
{"accent": "#F0894A", "top": "어제보다 1% 더 나은 오늘 · 기상 편",
 "scenes": [{"text": "문제는 아침이 아니라\\n[전날 밤]이었어요", "photo": "<url>", "sec": 2.4, "dark": 0.55}, ...]}
- [ ] 안 글자는 강조색. 사진은 천천히 확대. 글자는 살짝 떠오르며 나타남.
- 글자는 인스타 UI에 안 가리게 화면 위~가운데(세로 30~62%)에 둠.
- 음악 없음(인스타 음악은 앱에서만). 무음 트랙은 업로드 호환용.
"""
import json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carousel import load_photo  # noqa: E402

W, H, FPS = 1080, 1920, 30
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")


def F(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def hex2rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def segs(line):
    out = []
    for part in re.split(r"(\[[^\]]*\])", line):
        if part.startswith("["):
            out.append((part[1:-1], True))
        elif part:
            out.append((part, False))
    return out


def draw_text(base, text, accent, t, size):
    fnt = F("Pretendard-ExtraBold.otf", size)
    lines = text.split("\n")
    lh = round(size * 1.28)
    total = lh * len(lines)
    cy = round(H * 0.46)
    y0 = cy - total // 2
    # appear: 0~0.35s fade + rise 30px
    a = max(0.0, min(1.0, t / 0.35))
    rise = round((1 - a) ** 2 * 30)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(layer), ImageDraw.Draw(shadow)
    for i, line in enumerate(lines):
        parts = segs(line)
        widths = [d.textlength(p, font=fnt) for p, _ in parts]
        x = (W - sum(widths)) / 2
        y = y0 + i * lh + rise
        for (p, hi), w in zip(parts, widths):
            col = accent if hi else (255, 255, 255)
            ds.text((x + 2, y + 4), p, font=fnt, fill=(0, 0, 0, 170))
            d.text((x, y), p, font=fnt, fill=col + (255,))
            x += w
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    for lay in (shadow, layer):
        if a < 1:
            al = lay.getchannel("A").point(lambda v: int(v * a))
            lay.putalpha(al)
        base.alpha_composite(lay)


def main():
    folder = sys.argv[1].rstrip("/")
    spec = json.load(open(os.path.join(folder, "photo_reel_spec.json"), encoding="utf-8"))
    accent = hex2rgb(spec.get("accent", "#F0894A"))
    cache = os.path.join(os.environ.get("TMPDIR", "/tmp"), "withgrow_photos")
    os.makedirs(cache, exist_ok=True)
    top = spec.get("top", "")
    small = F("Pretendard-Bold.otf", 36)
    out = os.path.join(folder, "reel.mp4")
    total = sum(s.get("sec", 2.4) for s in spec["scenes"])
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=44100:cl=stereo",
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "19",
                          "-c:a", "aac", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for sc in spec["scenes"]:
        sec = sc.get("sec", 2.4)
        src = load_photo(sc["photo"], cache).convert("RGB")
        src = ImageEnhance.Color(src).enhance(0.85)
        big = cover(src, round(W * 1.1), round(H * 1.1))
        dark = sc.get("dark", 0.55)
        n = round(sec * FPS)
        size = sc.get("size", 92)
        for f in range(n):
            t = f / FPS
            z = 1.0 + 0.08 * (f / max(1, n - 1))
            cw, ch = round(W * 1.1 / z), round(H * 1.1 / z)
            x, y = (big.width - cw) // 2, (big.height - ch) // 2
            fr = big.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
            fr.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, round(255 * dark))))
            d = ImageDraw.Draw(fr)
            if top:
                tw = d.textlength(top, font=small)
                d.text(((W - tw) / 2, 330), top, font=small, fill=(225, 225, 225, 235))
            draw_text(fr, sc["text"], accent, t, size)
            p.stdin.write(fr.convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    print(out, f"{total:.1f}s")


if __name__ == "__main__":
    main()
