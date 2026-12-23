"""v010 섞는 편집: H님 목소리 위에 H님 모습·사진·영상·그래픽. python3 -I build.py <소재 폴더> <결과.mp4>
소재 폴더 = 잘라 이은 영상(base.mp4)과 st/(Pexels 사진·영상). 원본은 저장소에 넣지 않음."""
import os, subprocess, sys, wave
from multiprocessing import Pool
import cv2, numpy as np
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, R + "/scripts")
from edit_band import text, put, center, brand, rect, ease, W, H, FPS, BY, BH
from PIL import Image, ImageDraw

M, OUT = sys.argv[1], sys.argv[2]
G = [(.22, 4.05), (4.64, 6.16), (6.55, 9.04), (9.22, 12.78), (13.34, 17.70), (18.15, 18.97), (19.30, 22.44), (23.14, 25.38), (26.36, 29.30),
     (30.92, 33.20), (34.47, 35.22), (35.58, 36.62), (37.31, 39.52), (39.88, 42.62), (43.44, 44.535), (46.88, 47.98), (48.55, 49.50), (49.88, 51.44),
     (51.73, 52.76), (53.05, 54.96), (55.36, 58.44), (59.91, 61.46), (61.94, 62.44), (63.03, 65.17)]
Q, o = [], 0
for a, b in G:
    a, b = round(a * 30) / 30, round(b * 30) / 30
    Q.append((a, b, o)); o += b - a
SPEECH, HOLD = o, 2.0


def T(s):                                            # 원본 시각 → 완성본 시각
    for a, b, o in Q:
        if s < a: return o
        if s <= b: return o + s - a
    return SPEECH


CAP = [(T(a), t) for a, t in [(4.66, "당연한 소리 아니냐고 하실 텐데"), (6.56, "막상 보면"), (7.38, "다들 _다른 걸_ 하고 있어요"), (9.24, "다들 열심히는 살아요"),
       (10.44, "근데 _엉뚱한 걸_ 열심히 합니다"), (13.36, "돈이 없어서 힘든데"), (14.54, "새벽 5시에 일어나고"), (15.93, "일찍 일어나도"), (16.80, "통장은 _그대로_죠"),
       (18.16, "회사가 힘든데"), (19.32, "막 자기계발할 수 있는"), (20.86, "책들 막 찾아보고 한단 말이에요"), (23.16, "다 읽어도 내일 그 회사로"), (24.53, "또 _출근_합니다"),
       (26.38, "사람 때문에 힘든데"), (27.54, "혼자 뭐 명상하고 글 쓰고"), (30.93, "눈 뜨면 그 사람한테"), (32.12, "_또_ 연락이 와 있어요"), (34.48, ""),
       (37.33, "이직 알아보는 것보다"), (38.36, "책 읽는 게 더 쉽고"), (39.90, "싫다고 말하는 것보다"), (41.12, "혼자 참는 게 더 쉽다"),
       (43.46, "그래도 뭐라도 했으니까"), (46.89, "_열심히 산 것_ 같고"), (48.57, "돈이 힘들면"), (49.90, "돈을 벌려고 노력해야 되고"), (51.75, "회사가 힘들면"),
       (53.07, "옮길 곳을 알아보는 것부터 해야 돼요"), (55.37, "사람 자체가 너무 힘들다"), (56.52, "그러면 그 사람과"), (57.30, "천천히 멀어지면서"),
       (59.92, "_이미_ 열심히 잘하고 계십니다"), (61.95, "그 힘을"), (63.04, "_제일 필요한 데_ 한번 사용해 보세요")]]
SC = [(T(a), k) for a, k in [(.22, "me"), (9.22, "walk"), (13.34, "me"), (14.50, "clock"), (16.62, "bank"), (18.15, "me"), (19.30, "books"), (23.14, "metro"),
      (26.36, "me"), (27.45, "tea"), (30.92, "msg"), (34.47, "black"), (37.31, "me"), (48.55, "me"), (51.73, "walk"), (55.36, "me"), (61.94, "move")]] + [(SPEECH + .12, "end")]
ROW = [("새벽 5시", "통장", "그대로", T(14.9), T(17.15)), ("자기계발서", "회사", "그대로", T(21.0), T(24.75)), ("명상·글쓰기", "그 사람", "또 연락 옴", T(28.1), T(32.3))]
TB = [(T(14.5), T(34.47)), (T(43.44), T(48.55))]
TODO = [("돈", "돈 버는 일부터", T(48.57), T(49.9)), ("회사", "옮길 곳 알아보기", T(51.75), T(53.07)), ("사람", "천천히 멀어지기", T(55.37), T(57.3))]
TICK = [r[3] for r in ROW] + [r[3] for r in TODO] + [T(63.3), T(63.5), T(63.7)]


def cover(im, z, cx=.5, cy=.5, dim=.52):
    h, w = im.shape[:2]
    s = max(W / w, H / h) * z
    x, y = (w * s - W) * cx, (h * s - H) * cy
    f = cv2.warpAffine(im, np.float32([[s, 0, -x], [0, s, -y]]), (W, H), flags=cv2.INTER_LINEAR).astype(np.float32)
    g = f.mean(2, keepdims=True)
    return np.clip((g + (f - g) * .55) * dim * SHADE, 0, 255).astype(np.uint8)


_y = np.linspace(0, 1, H)[:, None, None]
SHADE = (1 - .55 * np.clip((.36 - _y) / .16, 0, 1) - .6 * np.clip((_y - .60) / .07, 0, 1)).astype(np.float32)


def tick(fr, x, y, s, p, op=1, col=255, th=8):
    if p <= 0: return
    p = min(p, 1)
    P = np.array([[x, y + s * .5], [x + s * .35, y + s * .85], [x + s, y + s * .08]])
    a = min(p * 2, 1); L = [P[0], P[0] + (P[1] - P[0]) * a]
    if p > .5: L.append(P[1] + (P[2] - P[1]) * (p - .5) * 2)
    cv2.polylines(fr, [np.int32(L)], False, (int(col * op),) * 3, th, cv2.LINE_AA)


def card(w, h, r, col):
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], r * 2, fill=col)
    return np.asarray(im.resize((w, h), Image.LANCZOS))


C1, C2 = card(840, 420, 44, (26, 26, 26, 255)), card(860, 158, 40, (44, 44, 44, 255))


def table(fr, t):
    for a, b in TB:
        if a <= t < b:
            f = min(ease((t - a) / .25), 1)
            for n, (l, h, s, t1, t2) in enumerate(ROW):
                y = 238 + n * 112
                p, q = ease((t - t1) / .25) * f, ease((t - t2) / .2) * f
                A = text(l, "b", 56); put(fr, A, 96, y + (1 - p) * 12, p)
                tick(fr, 96 + A.shape[1] + 14, y + 20, 42, (t - t1 - .1) / .3, p)
                A = text(s, "b", 56); put(fr, A, W - 126 - A.shape[1], y, q)
                B = text(h, "m", 44, (170, 170, 170)); put(fr, B, W - 126 - A.shape[1] - B.shape[1] - 10, y + 9, q)


def todo(fr, t):                                     # 앞의 표와 같은 자리, 오른쪽이 '그대로'에서 '할 일'로 바뀜
    if not T(48.55) <= t < T(59.91): return
    for n, (l, d, a, b) in enumerate(TODO):
        y = 238 + n * 112
        put(fr, text(l, "b", 56, (170, 170, 170)), 110, y, ease((t - a) / .25))
        q = ease((t - b) / .25); A = text(d, "b", 66)
        put(fr, A, W - 126 - A.shape[1], y - 5 + (1 - q) * 14, q)


def frame(t, cap, media):
    k, t0 = next((k, a) for a, k in reversed(SC) if a <= t + 1e-3)
    t1 = next((a for a, _ in SC if a > t + 1e-3), SPEECH + HOLD)
    q, fr = t - t0, np.zeros((H, W, 3), np.uint8)
    f = ease(q / .2)
    if k == "me":
        im = cap("base", t)
        z = 1.0 + .012 * q + (.05 if int(T(38.36) <= t) and t < T(48) else 0)
        h, w = im.shape[:2]; cw = w / z
        MM = np.float32([[W / cw, 0, -(w - cw) * .55 * W / cw], [0, W / cw, -(h - BH * cw / W) * W / cw]])
        fr[BY:BY + BH] = cv2.warpAffine(im, MM, (W, BH), flags=cv2.INTER_AREA)
    elif k in ("walk", "metro"):
        fr[:] = cover(cap(k, q), 1.0 + .01 * q, .06 if k == "walk" else .5, .5, .62 if k == "walk" else .85)
    elif k in ("books", "tea"):
        fr[:] = cover(media[k], 1.04 + .03 * q, .5, .55, .72 if k == "books" else .68)
    elif k == "clock":
        s = 9 * np.sin(q * 60) * np.exp(-q * 1.6) if t >= T(14.8) else 0
        put(fr, C1, 120 + s, 700, f)
        A = text("알람", "m", 46, (170, 170, 170)); put(fr, A, (W - A.shape[1]) / 2 + s, 742, f)
        A = text("04:59" if t < T(14.8) else "05:00", "b", 220); put(fr, A, (W - A.shape[1]) / 2 + s, 790, f)
    elif k == "bank":
        put(fr, C1, 120, 700, f)
        put(fr, text("통장 잔액", "m", 46, (170, 170, 170)), 172, 738, f)
        for n, (d, a) in enumerate((("어제", 0), ("오늘", T(17.0) - t0))):
            p = ease((q - a) / .25) * f
            put(fr, text(d, "m", 52, (170, 170, 170)), 172, 840 + n * 122, p)
            A = text("128,400원", "b", 84); put(fr, A, 908 - A.shape[1], 818 + n * 122, p)
    elif k == "msg":
        A = text("06:00", "b", 130, (120, 120, 120)); put(fr, A, (W - A.shape[1]) / 2, 610, f)
        for n, (m, a) in enumerate((("일어났어?", .2), ("지금 통화 돼?", 1.0), ("보면 바로 답장 줘", 1.55))):
            p = ease((q - a) / .25)
            y = 800 + n * 0 + sum(172 * ease((q - b) / .25) for b in (.2, 1.0, 1.55)[n + 1:]) - (1 - p) * 40
            if y > 1150: continue
            put(fr, C2, 110, y, p)
            put(fr, text("그 사람", "s", 38, (175, 175, 175)), 152, y + 22, p)
            put(fr, text(m, "b", 52), 152, y + 68, p)
    elif k == "black":
        center(fr, "왜 그러냐?", "b", 100, 780, f)
        center(fr, "그게 더 _쉬우니까_", "b", 100, 930, ease((t - T(35.62)) / .2))
    elif k in ("move", "end"):
        u = t - T(61.94) if k == "move" else 9
        if k == "end":
            f = ease(q / .3)
            center(fr, "지금 제일 힘든 건", "b", 100, 770, f); center(fr, "뭐예요?", "b", 100, 910, f)
            center(fr, "매일 1% 성장  ·  @withgrow__", "m", 38, 1090, ease((q - .4) / .3), (165, 165, 165))
        else:
            tt = [T(63.3), T(63.5), T(63.7)]
            got = 0
            for n, (l, *_r) in enumerate(ROW):
                y = 420 + n * 120
                m = (t - tt[n]) / .45; e = 1 - (1 - min(max(m, 0), 1)) ** 3
                A = text(l, "b", 72); put(fr, A, 170, y, f * (1 - .65 * e))
                x0, y0, x1, y1 = 800, y + 22, 390 + n * 110, 1080
                tick(fr, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, 62, 1, f, th=11)
                got += e / 3
            center(fr, "제일 힘든 것", "x", 124, 880, f * (.4 + .6 * got))
    if k == "me" and t0 == 0:
        e = ease((t - T(4.2)) / .3)
        center(fr, "인생이 나아지려면", "s", 58, 232, 1 - e)
        center(fr, "제일 힘든 것부터", "x", 116, 306, 1 - e); center(fr, "_해결_해야 됩니다", "x", 116, 446, 1 - e)
        center(fr, "_제일 힘든 것부터_ 해결하기", "b", 60, 440, e)
    elif k in ("me", "walk") and not any(a <= t < b for a, b in TB) and not T(48.55) <= t < T(59.91):
        center(fr, "_제일 힘든 것부터_ 해결하기", "b", 60, 440)
    table(fr, t); todo(fr, t)
    c = next(((a, s) for a, s in reversed(CAP) if a - .03 <= t), None)
    if c and c[1] and k != "end":
        center(fr, c[1], "b", 62, 1268, .35 + .65 * ease((t - c[0] + .03) / .1))
    brand(fr)
    return fr


def chunk(a):
    f0, f1, out = a
    cv2.setNumThreads(1)
    V = {"base": f"{M}/base.mp4", "walk": f"{M}/st/v855749.mp4", "metro": f"{M}/st/v10532846.mp4"}
    OFF = {"base": 0, "walk": 1.0, "metro": 2.2}
    S = {}

    def cap(k, t):
        c = S.get(k)
        if not c:
            v = cv2.VideoCapture(V[k]); c = S[k] = [v, -9, None, v.get(cv2.CAP_PROP_FPS)]
        n = int(round((t + OFF[k]) * c[3]))
        if n != c[1]:
            if not c[1] < n <= c[1] + 3: c[0].set(cv2.CAP_PROP_POS_FRAMES, n); c[1] = n - 1
            while c[1] < n:
                ok, im = c[0].read(); c[1] += 1
                if ok: c[2] = im[:, :, ::-1].copy()
        return c[2]
    media = {k: np.asarray(Image.open(f"{M}/st/{p}").convert("RGB")) for k, p in (("books", "p38173017.jpg"), ("tea", "p7014297.jpg"))}
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-threads", "1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], stdin=subprocess.PIPE)
    for f in range(f0, f1): p.stdin.write(frame(f / FPS, cap, media).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError(out)


def main():
    N = int(round((SPEECH + HOLD) * FPS)); k = 12
    c = [N * i // k for i in range(k + 1)]
    with Pool(4) as P: P.map(chunk, [(c[i], c[i + 1], f"{M}/m{i}.mp4") for i in range(k)], chunksize=1)
    open(f"{M}/m.txt", "w").write("".join(f"file '{M}/m{i}.mp4'\n" for i in range(k)))
    y = np.zeros(int((SPEECH + HOLD) * 48000)); n = np.arange(2400) / 48000   # 체크될 때 작은 '톡'
    s = (np.sin(2 * np.pi * 900 * n) + .5 * np.sin(2 * np.pi * 1700 * n)) * np.exp(-n * 130) * .10
    for a in TICK: i = int((a + .1) * 48000); y[i:i + 2400] += s
    w = wave.open(f"{M}/tick.wav", "wb"); w.setparams((1, 2, 48000, 0, "NONE", "")); w.writeframes((y * 32767).astype("<i2").tobytes()); w.close()
    D = SPEECH + HOLD
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{M}/m.txt", "-i", f"{M}/base.mp4", "-i", f"{M}/tick.wav", "-stream_loop", "-1", "-i", f"{R}/assets/music/solemn.wav",
                    "-filter_complex", f"[1:a]apad=whole_dur={D}[v];[3:a]atrim=0:{D},loudnorm=I=-38:TP=-9,afade=t=in:d=1,afade=t=out:st={D - 1.5}:d=1.5[m];[v][2:a][m]amix=3:normalize=0:duration=first,alimiter=limit=0.84:level=disabled,aresample=48000[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(D), "-movflags", "+faststart", OUT], check=True)
    print("완성", round(D, 1), "초")


if __name__ == "__main__": main()
