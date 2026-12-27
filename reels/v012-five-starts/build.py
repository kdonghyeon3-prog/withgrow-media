"""v012 5가지: 목소리 + 스톡 영상 + 큰 자막. 
python3 -I build.py <소재 폴더> <결과.mp4> [night|black|day] [--still 초,초]
소재 폴더 = st/<Pexels 번호>.mp4, voice/voice.wav, voice/voice_times.json (lines.py 순서의 [시작, 끝]). H님 녹음이 오면 voice만 바꾸면 됨."""
import json, os, subprocess, sys
from multiprocessing import Pool
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [R + "/scripts", HERE]
from edit_band import put, brand, ease, W, H, FPS, F
from lines import L
M, OUT = sys.argv[1], sys.argv[2]
LOOK = next((a for a in sys.argv[3:] if a in ("night", "black", "day")), "night")
TM = json.load(open(f"{M}/voice/voice_times.json")); HOLD = 3.2
END = TM[-1][1]; D = END + HOLD
ACC, WHITE, GREY = (255, 214, 102), (255, 255, 255), (150, 150, 150)
NAME = ["운동", "독서", "글쓰기", "하나의 기술", "취미"]; SHORT = ["운동", "독서", "글쓰기", "기술", "취미"]
KO = ["첫째", "둘째", "셋째", "넷째", "다섯째"]
START = [next(i for i, l in enumerate(L) if l[0] == str(n + 1)) for n in range(5)]
_f, _t = {}, {}


def txt(t, w, s, col=WHITE):                       # _말_ = 강조색
    k = (t, w, s, col)
    if k not in _t:
        f = _f.setdefault((w, s), ImageFont.truetype(F[w], s))
        im = Image.new("RGBA", (int(f.getlength(t.replace("_", ""))) + 24, int(s * 1.5)), (0, 0, 0, 0)); d, x = ImageDraw.Draw(im), 12
        for i, p in enumerate(t.split("_")):
            d.text((x, int(s * .12)), p, font=f, fill=(*(ACC if i % 2 else col), 255)); x += f.getlength(p)
        a = np.asarray(im); sh = a.copy(); sh[..., :3] = 0
        sh[..., 3] = np.clip(cv2.GaussianBlur(a[..., 3], (0, 0), s * .09).astype(int) * 1.1, 0, 200)
        _t[k] = (a, sh)
    return _t[k]


def mid(fr, t, w, s, y, op=1, col=WHITE):
    a, sh = txt(t, w, s, col); x = (W - a.shape[1]) / 2
    put(fr, sh, x, y, op); put(fr, a, x, y, op)


# (시작 줄, 영상, 영상 시작 초, 가로 위치, 밝기, 배속)
CL = {"night": [(0, "6943536", 1, .5, 1.45, 1), (1, "11349390", 13.5, .5, 1, 1), (4, "8401291", .3, .5, .62, .5), (6, "20540592", 0, .5, .85, 1), (8, "7055351", 1.5, .62, 1.05, 1), (11, "4769627", 3, .5, .45, 1),
                (13, "5708387", 1, .35, .55, 1), (18, "5281595", .5, .5, 1.15, 1), (20, "4351798", 1, .45, .55, 1), (23, "2106932", 2, .5, .95, 1), (25, "7722347", .5, .5, .66, 1), (27, "18089046", 3, .5, .85, 1)],
      "day": [(0, "18089046", 6, .5, .95, 1), (4, "8380720", 1, .5, .82, 1), (8, "4769627", 3, .5, .8, 1), (13, "5708387", 1, .35, .85, 1), (18, "4351798", 1, .45, .8, 1), (23, "7722347", .5, .5, .85, 1), (27, "18089046", 3, .5, .9, 1)]}
CL["black"] = CL["night"]
_y = np.linspace(0, 1, H)[:, None, None]
SHADE = (1 - .55 * np.clip((.24 - _y) / .14, 0, 1) - .42 * np.exp(-((_y - .52) / .13) ** 2) - .6 * np.clip((_y - .66) / .1, 0, 1)).astype(np.float32)
OPEN = (1 - .72 * np.exp(-((_y - .27) / .16) ** 2) - .6 * np.clip((_y - .68) / .08, 0, 1)).astype(np.float32)          # 첫 화면은 위가 제목, 아래가 사람
at = lambda i: 0 if i == 0 else TM[i][0] - .22


def bg(t, cap):
    if LOOK == "black": return np.full((H, W, 3), 12, np.uint8)
    n, (i, v, o, cx, dim, sp) = max((n, c) for n, c in enumerate(CL[LOOK]) if at(c[0]) <= t + 1e-3); q = t - at(i)
    im = cap(v, o + q * sp); h, w = im.shape[:2]; s = max(W / w, H / h) * (1.02 + .006 * q)
    f = cv2.warpAffine(im, np.float32([[s, 0, -(w * s - W) * cx], [0, s, -(h * s - H) * .5]]), (W, H), flags=cv2.INTER_LINEAR).astype(np.float32)
    g = f.mean(2, keepdims=True); k = .42 if LOOK == "night" else .9
    return np.clip((g + (f - g) * k) * dim * (OPEN if i == 0 else SHADE) * min(1, .35 + q / .25 if n else 1), 0, 255).astype(np.uint8)


def frame(t, cap):
    fr = bg(t, cap); i = max((n for n in range(len(L)) if at(n) <= t + 1e-3), default=0); a, b = TM[i]; sec, P, _ = L[i]
    if t > END + .5:
        p = ease((t - END - .5) / .35)
        mid(fr, "지금 제일", "b", 100, 640, p); mid(fr, "_막막한 건_ 뭐예요?", "b", 100, 776, p)
        mid(fr, "댓글에 한 줄만 적어 주세요", "b", 50, 936, ease((t - END - .9) / .35)); brand(fr); return fr
    if i >= START[0] and i < 27 or i >= 27:                       # 위: 다섯 칸이 하나씩 켜짐
        X = [txt(s, "b" if START[n] <= i else "m", 40, GREY)[0].shape[1] for n, s in enumerate(SHORT)]; gap = 26; x = (W - sum(X) - gap * 4) / 2
        for n, s in enumerate(SHORT):
            on = i >= START[n]; now = on and (n == 4 or i < START[n + 1]) and i < 27
            c = ACC if now or i >= 27 else WHITE if on else GREY
            A, sh = txt(s, "b" if on else "m", 40, c); put(fr, sh, x, 262); put(fr, A, x, 262, 1 if on else .75); x += X[n] + gap
    if i == 0:                                                   # 첫 화면: 제목이 0초부터 다 보임
        mid(fr, "뭘 해야 할지 모르겠는", "s", 66, 268); mid(fr, "_2030_이 꼭", "x", 146, 362); mid(fr, "시작해야 하는", "x", 146, 530); mid(fr, "_5가지_", "x", 190, 700)
    elif i in START:
        n = START.index(i); p = ease((t - a + .1) / .25); mid(fr, KO[n], "m", 58, 780 - 14 * (1 - p), p, (215, 215, 215))
        if n == 4: mid(fr, "나를 행복하게 하는", "s", 62, 866, p)
        mid(fr, NAME[n] + (" 하나" if n == 4 else ""), "x", 170 if n != 3 else 150, 870 + (n == 4) * 86, p, ACC)
    else:
        N = [len(s.replace("_", "")) for s in P]; y = 960 - 52 * len(P); acc = 0
        S = 80 if max(N) <= 13 else 74 if max(N) <= 15 else 64
        for s, m in zip(P, N):
            p = ease((t - (a + (b - a) * acc / sum(N)) + .06) / .16); mid(fr, s, "b", S, y + 10 * (1 - p), p); y += 104; acc += m
    brand(fr); return fr


def reader():
    S = {}
    def cap(k, t):
        c = S.get(k)
        if not c:
            v = cv2.VideoCapture(f"{M}/st/{k}.mp4"); c = S[k] = [v, -9, None, v.get(5), int(v.get(7))]
        n = int(t * c[3]); m = c[4] - 3; n = n if n <= m else max(0, m - (n - m))          # 짧으면 되감아 이어 감
        if n != c[1]:
            if not c[1] < n <= c[1] + 4: c[0].set(1, n); c[1] = n - 1
            while c[1] < n:
                ok, im = c[0].read(); c[1] += 1
                if ok: c[2] = im[:, :, ::-1].copy()
        return c[2]
    return cap


def chunk(a):
    f0, f1, out = a; cv2.setNumThreads(1); cap = reader()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], stdin=subprocess.PIPE)
    for f in range(f0, f1): p.stdin.write(frame(f / FPS, cap).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError(out)


if __name__ == "__main__":
    if "--still" in sys.argv:
        c = reader()
        for t in sys.argv[sys.argv.index("--still") + 1].split(","): Image.fromarray(frame(float(t), c)).save(f"{OUT}_{LOOK}_{t}.png")
        sys.exit()
    N, k = int(D * FPS), 16; c = [N * i // k for i in range(k + 1)]
    with Pool(4) as P: P.map(chunk, [(c[i], c[i + 1], f"{M}/m{i}.mp4") for i in range(k)], chunksize=1)
    open(f"{M}/m.txt", "w").write("".join(f"file '{M}/m{i}.mp4'\n" for i in range(k)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{M}/m.txt", "-i", f"{M}/voice/voice.wav", "-stream_loop", "-1", "-i", f"{R}/assets/music/solemn.wav", "-filter_complex",
                    f"[1:a]aresample=48000,loudnorm=I=-15:TP=-1.5:LRA=8,apad=whole_dur={D}[v];[2:a]atrim=0:{D},loudnorm=I=-36:TP=-9,afade=t=in:d=1,afade=t=out:st={D-2}:d=2[m];[v][m]amix=2:normalize=0:duration=first,alimiter=limit=0.84:level=disabled,aresample=48000[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(D), "-movflags", "+faststart", OUT], check=True)
    print("완성", round(D, 1), "초")
