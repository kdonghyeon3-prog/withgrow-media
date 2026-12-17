"""WithGrow motion-graphic explainer pieces for reels (1080x1920, 30fps).

Stock photos/video are not needed: each scene draws simple flat icons, bars,
counters and cards that animate in with the voice, so viewers get the point at
a glance. Scenes are full-screen cut-ins between H's own footage (H's voice
runs underneath). Footage lines appear here as grey placeholder cards.

Usage: python3 -I scripts/motion_gfx.py <folder>
Writes <folder>/gfx_preview.mp4 and <folder>/gfx_sheet.jpg (one frame per scene).
Scenes are defined in SCENES at the bottom (Python, so each scene can draw
anything). Keep graphics inside y 300..1000 and subtitles at y ~1150 (Reels UI
covers the top 14% and bottom 35%, and the right edge of the lower half).
"""
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, S = 1080, 1920, 30, 2          # S = supersampling factor
ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"

BG = (243, 239, 231)
INK = (28, 28, 30)
GREY = (160, 155, 146)
LIGHT = (222, 216, 205)
ACC = (232, 116, 59)
GREEN = (63, 160, 110)

_fc = {}


def font(size, weight="Bold"):
    k = (size, weight)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(str(FONTS / f"Pretendard-{weight}.otf"), max(1, int(size * S)))
    return _fc[k]


def mix(c, a):
    a = max(0.0, min(1.0, a))
    return tuple(int(BG[i] * (1 - a) + c[i] * a) for i in range(3))


def clamp(x):
    return max(0.0, min(1.0, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def pop(x):
    """Back-out ease: overshoots a little, then settles at 1."""
    x = clamp(x)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def p(*v):
    return [int(round(x * S)) for x in v]


class G:
    """Drawing helpers in 1080-space."""

    def __init__(self, img):
        self.d = ImageDraw.Draw(img)

    def text(self, x, y, s, size, col, a=1.0, weight="Bold", anchor="mm"):
        if a <= 0 or size < 2 or not s:
            return
        self.d.text(p(x, y), s, font=font(size, weight), fill=mix(col, a), anchor=anchor)

    def text_w(self, s, size, weight="Bold"):
        return self.d.textlength(s, font=font(size, weight)) / S

    def rrect(self, x0, y0, x1, y1, r, fill=None, outline=None, w=0, a=1.0):
        self.d.rounded_rectangle(p(x0, y0, x1, y1), radius=int(r * S),
                                 fill=mix(fill, a) if fill else None,
                                 outline=mix(outline, a) if outline else None, width=int(w * S))

    def line(self, pts, col, w, a=1.0):
        self.d.line([tuple(p(*q)) for q in pts], fill=mix(col, a), width=int(w * S), joint="curve")

    def circle(self, x, y, r, fill=None, outline=None, w=0, a=1.0):
        self.d.ellipse(p(x - r, y - r, x + r, y + r), fill=mix(fill, a) if fill else None,
                       outline=mix(outline, a) if outline else None, width=int(w * S))

    def arc(self, x, y, r, start, end, col, w, a=1.0):
        self.d.arc(p(x - r, y - r, x + r, y + r), start, end, fill=mix(col, a), width=int(w * S))

    def poly(self, pts, fill=None, outline=None, w=0, a=1.0):
        self.d.polygon([tuple(p(*q)) for q in pts], fill=mix(fill, a) if fill else None,
                       outline=mix(outline, a) if outline else None, width=int(w * S))

    # ---- icons (centre x,y, size s) ----
    def play(self, x, y, s, col=INK, a=1.0, tri=None):
        self.rrect(x - s / 2, y - s * .36, x + s / 2, y + s * .36, s * .14, fill=col, a=a)
        t = s * .16
        self.poly([(x - t * .8, y - t), (x - t * .8, y + t), (x + t * 1.1, y)], fill=tri or BG, a=a)

    def check(self, x, y, s, col=GREEN, w=10, a=1.0):
        self.line([(x - s * .3, y), (x - s * .08, y + s * .22), (x + s * .32, y - s * .22)], col, w, a)

    def checkbox(self, x, y, s, done=0.0, a=1.0):
        self.rrect(x - s / 2, y - s / 2, x + s / 2, y + s / 2, s * .18, outline=INK, w=7, a=a)
        if done > 0:
            self.check(x, y, s, GREEN, 11, a * done)

    def eye(self, x, y, s, col=INK, a=1.0):
        pts = []
        for i in range(41):
            u = -1 + i / 20
            pts.append((x + u * s / 2, y - s * .3 * (1 - u * u)))
        for i in range(41):
            u = 1 - i / 20
            pts.append((x + u * s / 2, y + s * .3 * (1 - u * u)))
        self.poly(pts, outline=col, w=8, a=a)
        self.circle(x, y, s * .14, fill=col, a=a)

    def battery(self, x, y, s, level, col, a=1.0):
        w, h = s * .55, s
        self.rrect(x - w * .2, y - h / 2 - s * .07, x + w * .2, y - h / 2 + 4, 6, fill=INK, a=a)
        self.rrect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, s * .09, outline=INK, w=8, a=a)
        pad = 16
        top = y + h / 2 - pad - (h - 2 * pad) * clamp(level)
        if level > 0.01:
            self.rrect(x - w / 2 + pad, top, x + w / 2 - pad, y + h / 2 - pad, 8, fill=col, a=a)

    def book(self, x, y, s, a=1.0):
        h = s * .62
        self.poly([(x, y - h / 2 + 10), (x - s / 2, y - h / 2), (x - s / 2, y + h / 2), (x, y + h / 2 + 10)],
                  outline=INK, w=7, a=a)
        self.poly([(x, y - h / 2 + 10), (x + s / 2, y - h / 2), (x + s / 2, y + h / 2), (x, y + h / 2 + 10)],
                  outline=INK, w=7, a=a)
        for k in (0, 1, 2):
            yy = y - h * .22 + k * h * .2
            self.line([(x - s * .38, yy), (x - s * .1, yy + 3)], GREY, 5, a)
            self.line([(x + s * .1, yy + 3), (x + s * .38, yy)], GREY, 5, a)

    def laptop(self, x, y, s, a=1.0):
        self.rrect(x - s * .38, y - s * .36, x + s * .38, y + s * .14, 10, outline=INK, w=7, a=a)
        self.poly([(x - s * .5, y + s * .22), (x + s * .5, y + s * .22),
                   (x + s * .42, y + s * .3), (x - s * .42, y + s * .3)], fill=INK, a=a)
        self.line([(x - s * .5, y + s * .22), (x + s * .5, y + s * .22)], INK, 7, a)

    def cup(self, x, y, s, a=1.0):
        self.rrect(x - s * .3, y - s * .2, x + s * .22, y + s * .36, s * .1, outline=INK, w=7, a=a)
        self.arc(x + s * .26, y + s * .07, s * .13, -90, 90, INK, 7, a)
        for k in (-1, 0, 1):
            bx = x - s * .04 + k * s * .14
            self.line([(bx, y - s * .26), (bx, y - s * .4)], GREY, 5, a)

    def window(self, x, y, s, a=1.0):
        self.rrect(x - s * .38, y - s * .42, x + s * .38, y + s * .42, 8, outline=INK, w=7, a=a)
        self.line([(x, y - s * .42), (x, y + s * .42)], INK, 6, a)
        self.line([(x - s * .38, y), (x + s * .38, y)], INK, 6, a)

    def arrow(self, x0, y0, x1, y1, col=GREY, w=7, a=1.0):
        ang = math.atan2(y1 - y0, x1 - x0)
        hx, hy = x1 - 26 * math.cos(ang), y1 - 26 * math.sin(ang)
        self.line([(x0, y0), (hx, hy)], col, w, a)
        self.poly([(x1, y1), (hx + 16 * math.sin(ang), hy - 16 * math.cos(ang)),
                   (hx - 16 * math.sin(ang), hy + 16 * math.cos(ang))], fill=col, a=a)

    def card(self, x, y, wd, ht, label, col=INK, txt=BG, size=50, a=1.0, sc=1.0):
        wd, ht = wd * sc, ht * sc
        self.rrect(x - wd / 2, y - ht / 2, x + wd / 2, y + ht / 2, 26 * sc, fill=col, a=a)
        self.text(x, y, label, size * sc, txt if a >= 1 else mix(txt, 1), a=a)

    def tag(self, y, s, a=1.0):
        wd = self.text_w(s, 40) + 56
        self.rrect(540 - wd / 2, y - 34, 540 + wd / 2, y + 34, 34, fill=ACC, a=a)
        self.text(540, y, s, 40, BG, a=1.0 if a >= 1 else a)

    def subtitle(self, s, a=1.0):
        size, maxw = 54, 900
        words, lines, cur = s.split(" "), [], ""
        for w_ in words:
            t = (cur + " " + w_).strip()
            if self.text_w(t, size) > maxw and cur:
                lines.append(cur)
                cur = w_
            else:
                cur = t
        lines.append(cur)
        y0 = 1160 - (len(lines) - 1) * 36
        for i, ln in enumerate(lines):
            self.text(540, y0 + i * 72, ln, size, INK, a)


# ------------------------------------------------------------------ scenes
# each scene: (duration, subtitle, draw(g, t, dur))

def footage(label):
    def f(g, t, dur):
        g.rrect(90, 300, 990, 1010, 40, fill=(58, 58, 62))
        cx, cy = 540, 610
        g.rrect(cx - 90, cy - 55, cx + 70, cy + 55, 18, fill=(120, 120, 126))
        g.poly([(cx + 70, cy - 25), (cx + 120, cy - 50), (cx + 120, cy + 50), (cx + 70, cy + 25)],
               fill=(120, 120, 126))
        g.text(540, 760, "H님 촬영 컷", 46, (200, 200, 205))
        g.text(540, 830, label, 40, (170, 170, 176), weight="Medium")
    return f


def s_hook(g, t, dur):
    g.text(300, 360, "본 영상", 48, GREY)
    g.text(780, 360, "한 일", 48, GREY)
    n = int(min(12, t / 0.17)) if t > 0.2 else 0
    for i in range(12):
        if i < n:
            r, c = divmod(i, 3)
            k = pop((t - 0.2 - i * 0.17) / 0.25)
            g.play(180 + c * 120, 460 + r * 110, 90 * k)
    g.text(300, 930, f"{n}개", 80, INK, weight="Black")
    g.checkbox(780, 600, 170)
    g.text(780, 930, "0개", 80, ACC, weight="Black", a=ease((t - 2.2) / 0.4))


def s_cook(g, t, dur):
    g.tag(350, "요리 영상 100개를 보면?")
    g.text(150, 530, "본 요리 영상", 44, INK, anchor="lm")
    g.rrect(150, 570, 930, 640, 35, fill=LIGHT)
    v = ease((t - 0.3) / 1.6)
    g.rrect(150, 570, 150 + 780 * max(v, 0.06), 640, 35, fill=INK)
    g.text(920, 530, f"{int(v * 100)}개", 44, INK, anchor="rm")
    g.text(150, 740, "요리 실력", 44, INK, anchor="lm", a=ease((t - 1.6) / .3))
    g.rrect(150, 780, 930, 850, 35, fill=LIGHT, a=ease((t - 1.6) / .3))
    g.rrect(150, 780, 200, 850, 35, fill=ACC, a=ease((t - 1.6) / .3))
    g.text(920, 740, "그대로", 44, ACC, anchor="rm", a=ease((t - 2.2) / .3))
    k = pop((t - 3.0) / .35)
    if k > 0:
        g.card(540, 945, 360, 90, "배만 고파짐", col=ACC, size=44, sc=k)


def s_watch(g, t, dur):
    a1 = ease((t - .1) / .4)
    g.eye(320, 600, 260 * pop((t - .1) / .4), INK, a1)
    g.text(320, 800, "구경", 70, INK, a=a1, weight="Black")
    g.text(540, 610, "≠", 90, GREY, a=ease((t - .6) / .3), weight="Black")
    a2 = ease((t - .9) / .4)
    g.circle(760, 600, 120 * pop((t - .9) / .4), outline=GREEN, w=9, a=a2)
    g.check(760, 600, 160, GREEN, 13, a2)
    g.text(760, 800, "하기", 70, GREEN, a=a2, weight="Black")


def s_study(g, t, dur):
    g.tag(350, "2011 · 뉴욕대 연구팀", a=ease(t / .3))
    lvl = 1 - 0.55 * ease((t - 1.2) / 2.2)
    g.battery(330, 590, 300, lvl, ACC if lvl < .7 else GREEN, a=ease((t - .3) / .4))
    g.battery(750, 590, 300, 1.0, GREEN, a=ease((t - .6) / .4))
    g.text(330, 800, "멋진 미래 상상", 44, INK, a=ease((t - .3) / .4))
    g.text(750, 800, "다른 상상", 44, INK, a=ease((t - .6) / .4))
    g.text(330, 870, "에너지 ↓", 50, ACC, weight="Black", a=ease((t - 2.6) / .4))
    g.text(540, 950, "※ 그림은 이해를 돕는 예시", 30, GREY, weight="Medium", a=ease((t - 1) / .4))


def s_reward(g, t, dur):
    items = [("상상", INK), ("이미 이룬 기분", INK), ("움직일 이유 ↓", ACC)]
    for i, (lab, col) in enumerate(items):
        k = pop((t - i * .7) / .35)
        if k > 0:
            g.card(540, 420 + i * 250, 600, 130, lab, col=col, size=54, sc=k)
        if i and t > i * .7 - .2:
            g.arrow(540, 420 + (i - 1) * 250 + 72, 540, 420 + i * 250 - 72, GREY, 7,
                    ease((t - i * .7 + .2) / .3))


def s_swap(g, t, dur):
    s = ease((t - 1.6) / .8)
    g.text(540, 380, "전" if s < .5 else "후", 56, GREY if s < .5 else ACC, weight="Black")
    xa = 300 + 480 * s
    xb = 780 - 480 * s
    lift = math.sin(s * math.pi) * 120
    g.card(xb, 640 + lift, 360, 200, "할 일" if s < .5 else "먼저 5분", col=ACC if s >= .5 else LIGHT,
           txt=BG if s >= .5 else INK, size=54)
    g.card(xa, 640 - lift, 360, 200, "", col=INK)
    g.play(xa, 640 - lift, 110, BG, tri=INK)
    g.arrow(495, 640, 585, 640, GREY, 8, 1 - abs(math.sin(s * math.pi)))
    if s >= 1:
        g.text(780, 790, "보상", 46, INK, a=ease((t - 2.5) / .3))


def s_list(g, t, dur):
    g.tag(350, "5분짜리 예시", a=ease(t / .3))
    acts = [("책 펴기", "book"), ("노트북 열기", "laptop"), ("물 한 잔", "cup"), ("창문 열기", "window")]
    for i, (lab, ic) in enumerate(acts):
        st = .4 + i * .55
        k = pop((t - st) / .35)
        a = ease((t - st) / .25)
        if a <= 0:
            continue
        x = 300 if i % 2 == 0 else 780
        y = 560 if i < 2 else 860
        getattr(g, ic)(x, y - 30, 150 * k, a=a)
        g.text(x, y + 90, lab, 48, INK, a=a)
        g.text(x - 130, y - 110, str(i + 1), 40, ACC, a=a, weight="Black")


def s_timer(g, t, dur):
    pr = ease((t - .3) / 2.4)
    g.arc(540, 640, 230, 0, 360, LIGHT, 34)
    if pr > 0.003:
        g.arc(540, 640, 230, -90, -90 + 360 * pr, ACC, 34)
    sec = int(pr * 300)
    g.text(540, 620, f"{sec // 60}:{sec % 60:02d}", 110, INK, weight="Black")
    g.text(540, 720, "먼저 하기", 44, GREY)
    if pr >= 1:
        k = pop((t - 2.8) / .35)
        g.card(540, 960, 440, 110, "", col=INK, sc=k)
        g.play(400, 960, 70 * k, BG, tri=INK)
        g.text(570, 960, "그다음 영상", 44, BG, a=1.0 if k > .5 else 0)


def s_ask(g, t, dur):
    g.text(540, 520, "오늘 먼저 할 5분,", 74, INK, weight="Black", a=ease(t / .4))
    g.text(540, 620, "뭐로 할 거예요?", 74, INK, weight="Black", a=ease((t - .3) / .4))
    g.line([(300, 800), (780, 800)], INK, 6, ease((t - .8) / .4))
    if int(t * 2) % 2 == 0 and t > 1.0:
        g.line([(310, 730), (310, 790)], ACC, 6)
    g.text(540, 870, "댓글에 한 단어로", 42, GREY, a=ease((t - 1.2) / .4))


SCENES = [
    (3.8, "동기부여 영상 많이 본 날일수록, 한 게 없었어요.", s_hook),
    (4.2, "저 한때 아침마다 그런 영상부터 틀었거든요.", footage("침대에서 폰으로 영상 넘기는 손")),
    (4.4, "요리 영상 백 개 본다고 요리 실력 안 늘잖아요. 배만 고파지지.", s_cook),
    (3.4, "동기부여 영상도 똑같아요. 하는 게 아니라, 하는 사람 구경이에요.", s_watch),
    (4.8, "2011년 뉴욕대 연구에서, 멋진 미래를 상상한 사람들이 오히려 에너지가 떨어졌대요.", s_study),
    (3.6, "머리가 상상만으로 이미 이룬 기분을 받아 버리는 거예요.", s_reward),
    (3.6, "그래서 순서를 바꿨어요. 영상 먼저 말고, 먼저 5분.", s_swap),
    (3.4, "책 펴기든, 노트북 열기든. 5분 하고 나서 보상으로 영상 봐요.", s_list),
    (3.8, "이러면 영상이 시동이 아니라 마무리가 돼요.", s_timer),
    (3.6, "오늘 먼저 할 5분짜리, 뭐로 할 거예요?", s_ask),
]


def make_bg():
    img = Image.new("RGB", (W * S, H * S), BG)
    return img


def grain(seed):
    rnd = random.Random(seed)
    g = Image.effect_noise((W // 2, H // 2), 18).resize((W, H))
    return g


def frame(base, scene, t):
    dur, sub, fn = scene
    img = base.copy()
    g = G(img)
    fn(g, t, dur)
    g.text(80, 220, "WITHGROW", 30, GREY, anchor="lm")
    g.subtitle(sub, ease(t / .2))
    img = img.resize((W, H), Image.LANCZOS)
    return img


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    base = make_bg()
    noise = [Image.merge("RGB", [grain(i)] * 3) for i in range(4)]
    out = folder / "gfx_preview.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-crf", "20", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    thumbs = []
    n = 0
    for sc in SCENES:
        frames = int(sc[0] * FPS)
        for i in range(frames):
            t = i / FPS
            img = frame(base, sc, t)
            img = Image.blend(img, noise[n % 4], 0.035)
            proc.stdin.write(img.tobytes())
            if i == int(frames * 0.85):
                thumbs.append(img.resize((360, 640)))
            n += 1
    proc.stdin.close()
    proc.wait()
    cols = 5
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 360, rows * 640), (255, 255, 255))
    for i, th in enumerate(thumbs):
        sheet.paste(th, ((i % cols) * 360, (i // cols) * 640))
    sheet.save(folder / "gfx_sheet.jpg", quality=88)
    print(out, f"{n / FPS:.1f}s")


if __name__ == "__main__":
    main()
