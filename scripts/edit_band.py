"""검은 배경 + 가운데 가로 띠 릴스 편집 (H님 B+C 스타일, 2026-12-22).

python3 -I scripts/edit_band.py <폴더> --raw <원본 폴더> --out <결과.mp4> 
폴더의 band_spec.json을 읽음. 원본 영상은 공개 저장소에 넣지 않음(--raw로 바깥 경로 지정).

spec: title(고정 제목), hook([큰 제목 줄]), clips{이름: 파일명}, crop_top, grade{이름: ffmpeg 필터}(선택), end{lines, small, sec},
 segs[{c, a, b, ko, en, gap, vmin, vmax}]  ko가 없으면 앞 자막이 이어짐. plain:true = 제목·그래픽 없이 목소리와 자막만. ko의 _말_ = 밑줄, *전체* = 굵게. gap = 뒤에 남길 쉬는 시간(초), vmin/vmax = 화면으로 쓸 원본 구간 한계
 voice(ffmpeg 필터) = 목소리 보정(선택). hook_small = 큰 제목 위 작은 줄.
 gfx[{type, from, to, ...}]    from/to = segs 번호(포함). type: list, bars, black, word, phone, flow, check, versus, same
"""
import json, os, re, subprocess, sys, tempfile
from multiprocessing import Pool
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
BY, BH = 610, 608            # 가로 띠 위치
ZW = 1296                    # 확대 여유를 둔 중간 영상 너비
F = {k: f"{ROOT}/assets/fonts/Paperlogy-{v}.ttf" for k, v in
     dict(r="4Regular", m="5Medium", s="6SemiBold", b="7Bold", x="8ExtraBold").items()}
RNN = f"{ROOT}/assets/audio/rnnoise-cb.rnnn"
CLEAN = (f"highpass=f=90,lowpass=f=12000,arnndn=m={RNN}:mix=0.85,afftdn=nf=-28:tn=1,"
         "agate=threshold=0.012:ratio=2:attack=5:release=120,equalizer=f=220:t=q:w=1.2:g=-3,"
         "equalizer=f=3200:t=q:w=1.0:g=3,equalizer=f=7500:t=q:w=1:g=-1.5,deesser=i=0.4,"
         "acompressor=threshold=-22dB:ratio=3:attack=8:release=90:makeup=4,aresample=48000")
GRADE = "colorbalance=gm=-0.05:gh=-0.07:rm=0.02:rh=0.02,eq=contrast=1.08:brightness=-0.05:saturation=0.88,unsharp=5:5:0.4"

_fonts, _txt = {}, {}


def font(w, s):
    return _fonts.setdefault((w, s), ImageFont.truetype(F[w], s))


def text(t, w, s, col=(255, 255, 255)):
    """마크업 글자를 RGBA 배열로 (캐시)."""
    k = (t, w, s, col)
    if k in _txt:
        return _txt[k]
    if t.startswith("*") and t.endswith("*"):
        t, w = t[1:-1], "b"
    f = font(w, s)
    t = t.replace("__", "\x00")                      # 아이디의 __ 는 밑줄 표시가 아님
    plain = t.replace("_", "").replace("\x00", "__")
    im = Image.new("RGBA", (int(f.getlength(plain)) + 12, int(s * 1.55)), (*col, 0))
    d, x = ImageDraw.Draw(im), 6
    for i, p in enumerate(t.split("_")):
        if not p:
            continue
        p = p.replace("\x00", "__")
        d.text((x, int(s * .1)), p, font=f, fill=(*col, 255))
        n = f.getlength(p)
        if i % 2:
            y = int(s * 1.32)
            d.rectangle([x, y, x + n, y + max(3, int(s * .06))], fill=(*col, 255))
        x += n
    _txt[k] = np.asarray(im)
    return _txt[k]


def put(fr, a, x, y, op=1.0):
    if op <= 0:
        return
    x, y = int(x), int(y)
    h, w = a.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    s = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = s[..., 3:4].astype(np.float32) / 255 * min(op, 1)
    r = fr[y0:y1, x0:x1]
    r[:] = (r * (1 - al) + s[..., :3] * al).astype(np.uint8)


def center(fr, t, w, s, y, op=1, col=(255, 255, 255)):
    a = text(t, w, s, col)
    put(fr, a, (W - a.shape[1]) / 2, y, op)


def brand(fr, op=1):
    """아래 고정 표시: withgrow 위드그로우 (H님, 2026-12-22)."""
    a, b = text("withgrow", "b", 44), text("위드그로우", "r", 32, (165, 165, 165))   # 아래 450px은 인스타 버튼 자리
    x = (W - a.shape[1] - b.shape[1] - 16) / 2
    put(fr, a, x, 1412, op)
    put(fr, b, x + a.shape[1] + 16, 1412 + 11, op)


def rect(fr, x0, y0, x1, y1, v, op=1.0):
    if x1 > x0 and op > 0:
        r = fr[int(y0):int(y1), int(x0):int(x1)]
        r[:] = (r * (1 - op) + v * op).astype(np.uint8)


def ease(p):
    p = min(max(p, 0), 1)
    return 1 - (1 - p) ** 3


def phone(off):
    w, h, k = 272, 540, 2
    im = Image.new("RGBA", (w * k, h * k), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], 40 * k, fill=(240, 240, 240, 255))
    d.rounded_rectangle([6 * k, 6 * k, (w - 6) * k, (h - 6) * k], 34 * k, fill=(16, 16, 16, 255))
    scr = Image.new("RGBA", im.size, (0, 0, 0, 0))
    e = ImageDraw.Draw(scr)
    for i in range(off // 250 - 1, off // 250 + 4):
        y = i * 250 - off + 34
        e.ellipse([24 * k, y * k, 50 * k, (y + 26) * k], fill=(150, 150, 150, 255))
        e.rounded_rectangle([60 * k, (y + 8) * k, (130 + i * 37 % 60) * k, (y + 18) * k], 5 * k, fill=(110, 110, 110, 255))
        v = 58 + i * 29 % 50
        e.rounded_rectangle([20 * k, (y + 38) * k, (w - 20) * k, (y + 226) * k], 12 * k, fill=(v, v, v, 255))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([6 * k, 6 * k, (w - 6) * k, (h - 6) * k], 34 * k, fill=255)
    m = Image.fromarray(np.minimum(np.asarray(m), np.asarray(scr)[..., 3]))
    im.paste(scr, (0, 0), m)
    d.rounded_rectangle([(w / 2 - 34) * k, 16 * k, (w / 2 + 34) * k, 32 * k], 8 * k, fill=(0, 0, 0, 255))
    return np.asarray(im.resize((w, h), Image.LANCZOS))


def plan(spec):
    t, out = 0.0, []
    for i, s in enumerate(spec["segs"]):
        pre, gap = .07, s.get("gap", .2)
        a, b = max(0, s["a"] - pre), s["b"] + gap - pre
        n = round((b - a) * FPS) / FPS
        out.append(dict(s, i=i, t0=t, on=t + pre, t1=t + n, src=a))
        t += n
    return out, t


def draw_gfx(fr, g, S, t):
    on = lambda i: S[i]["on"]
    t0, t1 = S[g["from"]]["t0"], S[g["to"]]["t1"]
    if not t0 <= t < t1:
        return False
    fade = min(ease((t - t0) / .25), ease((t1 - t) / .15) if g.get("fadeout", 1) else 1)
    k = g["type"]
    if k == "black":
        rect(fr, 0, 0, W, H, 0)
        L = g["lines"]
        y = H / 2 - 95 - 70 * (len(L) - 1)
        for n, l in enumerate(L):                    # 줄 = "글" 또는 ["글", 나타날 seg 번호]
            l, o = (l, fade) if isinstance(l, str) else (l[0], ease((t - on(l[1])) / .25))
            center(fr, l, "b", 98, y + n * 140, o)
        return True
    if k in ("list", "check", "versus", "flow", "word", "phone", "same"):
        rect(fr, 0, BY, W, BY + BH, 10, g.get("dim", .74) * fade)
    if k == "list":
        L = g["items"]
        lh = 118
        y = BY + BH / 2 - lh * len(L) / 2 + 12
        for n, (txt, i) in enumerate(L):
            p = ease((t - on(i)) / .3)
            put(fr, text(txt, "s", 62), g.get("x", 150), y + n * lh + (1 - p) * 16, p * fade)
    elif k == "same":                                # 열심히 한 것 ✓ / 정작 힘든 것 = 그대로
        x0, x1 = 120, W - 120
        for (lab, l, rr, i, y) in (("열심히 한 것", g["did"], None, g["show"], BY + 70), ("정작 힘든 것", g["hard"], "그대로", g["still"], BY + 330)):
            p = ease((t - on(i)) / .3) * fade
            put(fr, text(lab, "m", 40, (175, 175, 175)), x0, y, p)
            put(fr, text(l, "b", 84), x0, y + 62, p)
            if rr:
                a = text("_그대로_", "b", 84)
                put(fr, a, x1 - a.shape[1], y + 62, p)
            elif p > 0:
                q, cx, cy = int(255 * p), x1 - 80, y + 92
                cv2.polylines(fr, [np.int32([[cx, cy + 24], [cx + 26, cy + 50], [cx + 74, cy - 8]])], False, (q,) * 3, 10, cv2.LINE_AA)
    elif k == "word":                                # 띠 안에 큰 글자 한두 줄
        L = g["lines"]
        for n, l in enumerate(L):
            center(fr, l, "b", 92, BY + BH / 2 - 75 - 66 * (len(L) - 1) + n * 132, fade)
    elif k == "phone":                               # 휙휙 넘기는 휴대폰
        q = t - t0
        a = phone(int(((int(q / .55) + ease((q % .55) / .4)) * 250)))
        put(fr, a, (W - a.shape[1]) / 2, BY + (BH - a.shape[0]) / 2 + (1 - fade) * 24, fade)
    elif k == "bars":
        rect(fr, 0, BY, W, BY + BH, 18, fade)
        x0, x1 = 110, W - 110
        A, B = g["a"], g["b"]
        for (lab, y) in ((A["label"], BY + 105), (B["label"], BY + 335)):
            put(fr, text(lab, "m", 42, (205, 205, 205)), x0 - 6, y + 26, fade * (1 if lab == A["label"] else ease((t - on(B["steps"][0][1]) + .4) / .3)))
        v = text(A["value"], "b", 80)
        pa = ease((t - on(A["at"])) / 1.1)
        put(fr, v, x1 - v.shape[1] + 6, BY + 78, fade * ease((t - on(A["at"])) / .3))
        rect(fr, x0, BY + 208, x0 + (x1 - x0) * pa, BY + 238, 120, fade)
        cur, prev = None, 0
        for lab, i, frac in B["steps"]:
            if t >= on(i):
                cur = (lab, prev + (frac - prev) * ease((t - on(i)) / .3))
                prev = frac
        if t >= on(B["steps"][0][1]) - .4:
            rect(fr, x0, BY + 438, x1, BY + 468, 45, fade)
        if cur:
            v = text(cur[0], "b", 80)
            put(fr, v, x1 - v.shape[1] + 6, BY + 308, fade)
            rect(fr, x0, BY + 438, x0 + (x1 - x0) * cur[1], BY + 468, 255, fade)
    elif k == "flow":
        A = [text(x, "b", 58) for x, _ in g["items"]]
        gap = 84
        x = (W - sum(a.shape[1] for a in A) - gap * (len(A) - 1)) / 2
        for j, (a, (_, i)) in enumerate(zip(A, g["items"])):
            p = ease((t - on(i)) / .3)
            if j:
                q, cy, cx = int(255 * fade * (.28 + .72 * p)), BY + BH // 2, int(x - gap / 2)
                cv2.polylines(fr, [np.array([[cx - 8, cy - 16], [cx + 8, cy], [cx - 8, cy + 16]])], False, (q,) * 3, 5, cv2.LINE_AA)
            put(fr, a, x, BY + BH / 2 - 45, fade * (.28 + .72 * p))
            x += a.shape[1] + gap
    elif k == "check":
        y, x = BY + BH // 2 - 45, 200
        if t >= on(g["show"]):
            p = ease((t - on(g["show"])) / .3) * fade
            q = int(255 * p)
            cv2.rectangle(fr, (x, y), (x + 88, y + 88), (q,) * 3, 5, cv2.LINE_AA)
            put(fr, text(g["text"], "b", 72), x + 130, y - 10, p)
        d = ease((t - S[g["done"]]["on"] - g.get("delay", 0)) / .35)
        if d > 0:
            P = np.array([[x + 18, y + 46], [x + 39, y + 67], [x + 74, y + 23]], float)
            l1 = min(d * 2, 1)
            pts = [P[0], P[0] + (P[1] - P[0]) * l1]
            if d > .5:
                pts.append(P[1] + (P[2] - P[1]) * (d - .5) * 2)
            cv2.polylines(fr, [np.int32(pts)], False, (int(255 * fade),) * 3, 9, cv2.LINE_AA)
    elif k == "versus":
        x0, x1 = 130, W - 130
        a, b = g["bad"], g["good"]
        pb, pa = ease((t - on(b[1])) / .3), ease((t - on(a[1])) / .3)
        T, X = text(a[0], "s", 74), text("X", "s", 74)
        op = fade * pa * (1 - .5 * pb)
        put(fr, T, x0, BY + 140, op)
        put(fr, X, x1 - X.shape[1], BY + 140, op)
        rect(fr, x0 + 4, BY + 194, x0 + 4 + (T.shape[1] - 8) * pb, BY + 200, 255, op)
        rect(fr, x0, BY + 303, x1, BY + 305, 255, .3 * fade)
        T, X = text(b[0], "b", 90), text("O", "b", 90)
        put(fr, T, x0, BY + 355, fade * pb)
        put(fr, X, x1 - X.shape[1], BY + 355, fade * pb)
    return False


def frame(spec, S, total, t, caps, mid):
    fr = _frame(spec, S, total, t, caps)
    if spec.get("brand", True):
        brand(fr)
    return fr


def _frame(spec, S, total, t, caps):
    fr = np.zeros((H, W, 3), np.uint8)
    end = spec["end"]
    if t >= total:                                   # 끝 화면
        q = t - total
        L = end["lines"]
        for n, l in enumerate(L):
            center(fr, l, "b", 84, H / 2 - 70 * len(L) - 30 + n * 128, ease(q / .35))
        center(fr, end["small"], "m", 38, H / 2 + 70 * len(L) + 40, ease((q - .5) / .35), (165, 165, 165))
        return fr
    s = next(x for x in S if t < x["t1"])
    st = s["src"] + (t - s["t0"])
    st = min(max(st, s.get("vmin", 0)), s.get("vmax", 1e9))   # 녹화 버튼 누르는 손 등은 화면만 멈춰서 가림
    cap = caps[s["c"]]
    want = int(round(st * FPS))
    if cap[1] == want:
        ok, im = False, None
    elif cap[1] != want - 1:
        cap[0].set(cv2.CAP_PROP_POS_FRAMES, want)
    if cap[1] != want:
        ok, im = cap[0].read()
    cap[1] = want
    if ok:
        cap[2] = im
    im = cap[2]
    # 같은 화면이 이어질 때 천천히 확대. shot 표시가 있는 곳에서 처음 크기로
    shot0 = max((x["t0"] for x in S if x["t0"] <= t and (x["i"] == 0 or x.get("shot"))), default=0)
    z = min(1 + .011 * (t - shot0) + (S[0].get("z", 0)), 1.12)
    h, w = im.shape[:2]
    cw, ch = w / z, w / z * BH / W
    x0 = (w - cw) * .55
    y0 = h - ch
    M = np.float32([[W / cw, 0, -x0 * W / cw], [0, W / cw, -y0 * W / cw]])
    fr[BY:BY + BH] = cv2.warpAffine(im, M, (W, BH), flags=cv2.INTER_AREA)[:, :, ::-1]
    black = False
    for g in spec.get("gfx", []):
        black = draw_gfx(fr, g, S, t) or black
    if black:
        return fr
    if spec.get("plain"):                            # 자연스러운 편집: 제목·그래픽 없이 자막만 (H님, 2026-12-22)
        sub = next((x for x in reversed(S) if x["on"] - .04 <= t and "ko" in x), None)
        if sub:
            center(fr, sub["ko"], "s", 66, 1282, ease((t - sub["on"] + .04) / .12) if sub["i"] else 1)
        return fr
    hk = S[spec.get("hook_until", 0)]["t1"]          # 첫 화면 큰 제목 → 고정 제목
    p = ease((t - hk) / .35)
    if p < 1:
        for n, l in enumerate(spec["hook"]):
            if spec.get("hook_small"):
                center(fr, l, "x", 112, 306 + n * 144 - 30 * p, 1 - p)
            else:
                center(fr, l, "x", 124, 238 + n * 162 - 30 * p, 1 - p)
        if spec.get("hook_small"):
            center(fr, spec["hook_small"], "s", 56, 226 - 30 * p, 1 - p)
    center(fr, spec["title"], "b", 62, 425 + 20 * (1 - p), p)
    sub = None
    for x in S:
        if x["on"] - .04 <= t and "ko" in x:
            sub = x
    if sub and t >= hk - .04 and sub["i"] > spec.get("hook_until", 0):
        q = ease((t - sub["on"] + .04) / .12)
        center(fr, sub["ko"], "m", 56, 1268, q)
        center(fr, sub.get("en", ""), "r", 34, 1360, q, (155, 155, 155))
    return fr


def chunk(a):
    spec, S, total, f0, f1, mids, out = a
    cv2.setNumThreads(1)
    caps = {k: [cv2.VideoCapture(v), -9, None] for k, v in mids.items()}
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "1",
                          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(frame(spec, S, total, f / FPS + 1e-4, caps, None).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(out)
    return out


def main():
    a = sys.argv[1:]
    folder, raw, out = a[0], a[a.index("--raw") + 1], a[a.index("--out") + 1]
    spec = json.load(open(f"{folder}/band_spec.json"))
    S, total = plan(spec)
    tmp = tempfile.mkdtemp(prefix="band_")
    ct, mids, jobs, wavs = spec["crop_top"], {}, [], {}
    for k, fn in spec["clips"].items():
        src = f"{raw}/{fn}"
        mids[k], wavs[k] = f"{tmp}/{k}.mp4", f"{tmp}/{k}.wav"
        c = cv2.VideoCapture(src)                    # crop 값은 720p 기준, 원본 높이에 맞춰 키움
        q = min(c.get(3), c.get(4)) / 720
        c.release()
        ch = int((720 - ct) * q) // 2 * 2
        cw = int(ch * W / BH) // 2 * 2
        jobs.append(subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf",
            f"fps={FPS},crop={cw}:{ch}:{int(spec.get('crop_x', 134) * q)}:{int(ct * q)},scale={ZW}:-2:flags=lanczos,{spec.get('grade', {}).get(k, GRADE)}",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-g", "10", mids[k]]))
        jobs.append(subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:a:0", "-ac", "1", "-ar", "48000", "-af", spec.get("voice", CLEAN), wavs[k]]))
    if any(j.wait() for j in jobs):
        sys.exit("전처리 실패")
    import wave
    A = {}
    for k, v in wavs.items():
        w = wave.open(v)
        A[k] = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    end = total + spec["end"]["sec"]
    y = np.zeros(int(end * 48000) + 10, np.float32)
    fd = np.linspace(0, 1, 720)
    for s in S:
        n = int((s["t1"] - s["t0"]) * 48000)
        p = A[s["c"]][int(s["src"] * 48000):][:n].copy()
        p[:720] *= fd
        p[-720:] *= fd[::-1]
        o = int(s["t0"] * 48000)
        y[o:o + len(p)] += p
    w = wave.open(f"{tmp}/mix.wav", "wb")
    w.setparams((1, 2, 48000, 0, "NONE", ""))
    w.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes())
    w.close()
    N = int(end * FPS)
    k = os.cpu_count() or 4
    cuts = [N * i // k for i in range(k + 1)]
    with Pool(k) as P:
        parts = P.map(chunk, [(spec, S, total, cuts[i], cuts[i + 1], mids, f"{tmp}/p{i}.mp4") for i in range(k)])
    open(f"{tmp}/l.txt", "w").write("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/l.txt", "-i", f"{tmp}/mix.wav",
                    "-c:v", "copy", "-af", "loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    for s in S:
        print(f"{s['i']:2d} {s['on']:6.2f}", s.get("ko", "·"))
    print(f"완성 {out} {end:.1f}초")


if __name__ == "__main__":
    main()
