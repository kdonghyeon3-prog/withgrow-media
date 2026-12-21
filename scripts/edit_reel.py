"""H님이 찍은 영상 -> 안 지루한 릴스 (1080x1920, 30fps).

사용: python3 -I scripts/edit_reel.py <폴더>
입력: <폴더>/edit_spec.json + 영상 파일
출력: <폴더>/reel.mp4, <폴더>/subtitles.srt

하는 일:
  1. 영상 여러 개를 이어 붙이고 세로 1080x1920으로 맞춤
  2. 말 없는 틈(숨, 멈칫)을 자동으로 잘라 냄 (점프컷)
  3. 대본 줄마다 화면을 번갈아 확대 -> 2~3초마다 화면이 바뀜
  4. 대본 줄을 말 타이밍에 맞춰 큰 자막으로 (팝 효과, {강조색})
  5. 지정한 줄에는 사진(B롤)을 깔고 목소리는 그대로
  6. 위쪽에 제목 박스 고정, 소리 크기 맞춤(-14 LUFS)

edit_spec.json 예:
{
  "clips": ["raw1.mp4", "raw2.mp4"],
  "accent": "#7A9BFF",
  "title": "미루는 사람이\\n{꼭 알아야 할 것}",
  "lines": ["미루는 건 {게을러서가} 아닙니다", "..."],
  "broll": {"2": "https://images.pexels.com/photos/.../...jpeg?w=1400"},
  "drop": [],            # 지울 말 덩어리 번호 (틀린 테이크). 처음엔 비워 두고 보고서를 보고 채움
  "silence_db": -35,     # 이보다 작은 소리는 '말 없음'
  "min_silence": 0.35,   # 이 길이 이상 조용하면 자름
  "hook": "책 많이 읽으면\\n{인생이 정말 바뀔까?}",  # (선택) 첫 hook_sec초 동안 화면 가운데 큰 글자 (그동안 위 제목 박스는 숨김)
  "hook_sec": 1.8,
  "progress": true       # (선택) 맨 아래 얇은 진행 바 (강조색)
}
자막 타이밍: 말 덩어리 수 == 대본 줄 수면 1:1로 맞추고, 아니면 글자 수 비율로 나눔.

목소리 따로 + 작업 영상 모드 (H님 기본 흐름):
  "voice": "voice.m4a",                 # 녹음 파일 (말 없는 틈 자동 컷)
  "footage": ["a.mp4", "b.mp4", ...],   # 얼굴 가린 작업 영상들 (소리는 안 씀)
  "shots": {"0": "a.mp4@12.5"}          # (선택) 줄 번호 -> 영상@시작초. 없으면 영상을 돌아가며 자동 배치
  clips 대신 voice+footage 를 쓰면 이 모드.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carousel import hand_line, load_photo, sprout  # noqa: E402

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")
PAPERLOGY = {"Medium": "5Medium", "Bold": "7Bold", "ExtraBold": "8ExtraBold", "Black": "9Black"}
WHITE = (245, 245, 245)
SUB_Y = 1110          # 자막 세로 중심 (인스타 하단 UI 위)
TITLE_Y = 300         # 제목 박스 위쪽 (인스타 상단 UI 아래)
ZOOMS = (1.0, 1.13)   # 줄마다 번갈아 쓰는 확대 비율


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Paperlogy-{PAPERLOGY[weight]}.ttf"), size)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit("ffmpeg 오류:\n" + r.stderr[-1500:])
    return r


# ---------- 1. 준비: 이어 붙이고 세로 맞춤 ----------
def normalize(clips, tmp):
    parts = []
    for i, c in enumerate(clips):
        out = os.path.join(tmp, f"n{i}.mp4")
        has_audio = "audio" in run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
                                    "-of", "csv=p=0", c]).stdout
        cmd = ["ffmpeg", "-y", "-i", c]
        if not has_audio:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-shortest"]
        cmd += ["-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1",
                "-ar", "48000", "-ac", "1", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "192k", out]
        run(cmd)
        parts.append(out)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    full = os.path.join(tmp, "full.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", full])
    return full


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", path]).stdout.strip())


# ---------- 2. 말 덩어리 찾기 ----------
def speech_segments(path, db, min_sil, pad=0.12):
    err = run(["ffmpeg", "-i", path, "-af", f"silencedetect=noise={db}dB:d={min_sil}",
               "-f", "null", "-"]).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    total = duration(path)
    sil = list(zip(starts, ends + [total] * (len(starts) - len(ends))))
    segs, t = [], 0.0
    for s, e in sil:
        if s > t:
            segs.append([t, s])
        t = e
    if total > t:
        segs.append([t, total])
    out = []
    for s, e in segs:
        s, e = max(0, s - pad), min(total, e + pad)
        if e - s < 0.25:
            continue
        if out and s <= out[-1][1]:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out


def cut(full, segs, tmp):
    f, labels = [], ""
    for i, (s, e) in enumerate(segs):
        d = e - s
        f.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}]")
        f.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:d=0.02,afade=t=out:st={max(0, d - 0.03):.3f}:d=0.03[a{i}]")
        labels += f"[v{i}][a{i}]"
    f.append(f"{labels}concat=n={len(segs)}:v=1:a=1[v][a]")
    out = os.path.join(tmp, "cut.mp4")
    run(["ffmpeg", "-y", "-i", full, "-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", out])
    return out


def voiceover(folder, spec, lines, tmp):
    wav = os.path.join(tmp, "voice.wav")
    run(["ffmpeg", "-y", "-i", os.path.join(folder, spec["voice"]), "-vn", "-ac", "1", "-ar", "48000", wav])
    segs = speech_segments(wav, spec.get("silence_db", -35), spec.get("min_silence", 0.35))
    print(f"녹음 {duration(wav):.1f}초 -> 말 덩어리 {len(segs)}개")
    for i, (a, b) in enumerate(segs):
        print(f"  [{i}] {a:6.2f} ~ {b:6.2f}  ({b - a:.1f}초)" + ("  <- 지움" if i in spec.get("drop", []) else ""))
    segs = [x for i, x in enumerate(segs) if i not in spec.get("drop", [])]
    if not segs:
        sys.exit("말소리를 못 찾았습니다. silence_db를 낮춰 보세요(예: -40).")
    f, labels = [], ""
    for i, (a, b) in enumerate(segs):
        d = b - a
        f.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:d=0.02,afade=t=out:st={max(0, d - 0.03):.3f}:d=0.03[a{i}]")
        labels += f"[a{i}]"
    f.append(f"{labels}concat=n={len(segs)}:v=0:a=1[a]")
    cut_wav = os.path.join(tmp, "cut.wav")
    run(["ffmpeg", "-y", "-i", wav, "-filter_complex", ";".join(f), "-map", "[a]", cut_wav])
    times, how = timings(lines, segs)
    clips = [os.path.join(folder, c) for c in spec["footage"]]
    lens = [duration(c) for c in clips]
    cursor = [min(2.0, l * 0.1) for l in lens]   # 시작 흔들림 건너뛰기
    shots = {int(k): v for k, v in spec.get("shots", {}).items()}
    parts = []
    for i, (a, b) in enumerate(times):
        d = b - a
        if i in shots:
            name, _, at = shots[i].partition("@")
            k, start = spec["footage"].index(name), float(at or 0)
        else:
            k = i % len(clips)
            start = cursor[k] if cursor[k] + d <= lens[k] else 0.0
            cursor[k] = start + d + 0.5
        out = os.path.join(tmp, f"p{i}.mp4")
        run(["ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", clips[k], "-t", f"{d:.3f}", "-an",
             "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1",
             "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", out])
        parts.append(out)
    lst = os.path.join(tmp, "vlist.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    base = os.path.join(tmp, "base.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    cut_path = os.path.join(tmp, "cut.mp4")
    run(["ffmpeg", "-y", "-i", base, "-i", cut_wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-shortest", cut_path])
    return cut_path, times, how


# ---------- 3. 자막 타이밍 ----------
def plain(s):
    return re.sub(r"[{}\[\]<>]", "", s).replace("\n", "")


def timings(lines, segs):
    durs = [e - s for s, e in segs]
    bounds = np.cumsum([0] + durs)
    total = bounds[-1]
    if len(segs) == len(lines):
        return [(bounds[i], bounds[i + 1]) for i in range(len(lines))], "1:1"
    w = np.array([max(len(plain(x)), 1) for x in lines], float)
    cuts = np.cumsum(w) / w.sum() * total
    edges = [0.0]
    n = len(lines)
    for k, c in enumerate(cuts[:-1]):
        lo, hi = edges[-1] + 0.6, total - 0.6 * (n - 1 - k)   # 줄마다 최소 0.6초
        near = bounds[np.argmin(abs(bounds - c))]   # 가까운 점프컷에 붙이기
        c = near if abs(near - c) < 0.5 else c
        edges.append(min(max(c, lo), hi))
    edges.append(total)
    return list(zip(edges[:-1], edges[1:])), "글자 수 비율"


# ---------- 4. 그림 요소 ----------
def parse(line):
    out = []
    for m in re.finditer(r"\{([^}]*)\}|([^{]+)", line):
        out.append((m.group(1), True) if m.group(1) is not None else (m.group(2), False))
    return out


def _balanced(para, fnt, max_w):
    """한 단어만 아랫줄로 떨어지지 않게, 줄 길이를 비슷하게 나눔."""
    words = para.split(" ")
    if fnt.getlength(plain(para)) <= max_w or len(words) < 2:
        return [para]
    best = None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        wa, wb = fnt.getlength(plain(a)), fnt.getlength(plain(b))
        if wa <= max_w:
            score = max(wa, wb)
            if best is None or score < best[0]:
                best = (score, a, b)
    if best is None:
        return [para]
    return [best[1]] + _balanced(best[2], fnt, max_w)


def wrap(text, fnt, max_w):
    lines = []
    for para in text.split("\n"):
        lines += _balanced(para, fnt, max_w)
    # { } 가 줄을 넘어가면 줄마다 다시 열고 닫기
    fixed, open_ = [], False
    for ln in lines:
        s = ("{" if open_ else "") + ln
        open_ = s.count("{") > s.count("}")
        fixed.append(s + ("}" if open_ else ""))
    return fixed


def text_image(text, fnt, accent, line_h, stroke=7, max_w=920):
    lines = wrap(text, fnt, max_w)
    width = max(int(fnt.getlength(plain(l))) for l in lines) + stroke * 4
    im = Image.new("RGBA", (width, line_h * len(lines) + stroke * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k, ln in enumerate(lines):
        x = (width - fnt.getlength(plain(ln))) / 2
        y = stroke * 2 + k * line_h
        for part, acc in parse(ln):
            d.text((x, y), part, font=fnt, fill=accent if acc else WHITE,
                   stroke_width=stroke, stroke_fill=(12, 12, 14))
            x += fnt.getlength(part)
    return im


def title_image(text, accent):
    fnt = font("Black", 62)
    lines = text.split("\n")
    lh = 80
    tw = max(int(fnt.getlength(plain(l))) for l in lines)
    bw, bh = tw + 96, lh * len(lines) + 120
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], 28, fill=(14, 14, 16, 215))
    sprout(d, 40, 22, accent, 0.62)
    d.text((66, 28), "W I T H G R O W", font=font("Bold", 20), fill=(190, 190, 190))
    for k, ln in enumerate(lines):
        x, y = (bw - fnt.getlength(plain(ln))) / 2, 70 + k * lh
        for part, acc in parse(ln):
            d.text((x, y), part, font=fnt, fill=accent if acc else WHITE)
            if acc:
                hand_line(d, x, x + fnt.getlength(part), y + 74, accent, width=6, seed=k)
            x += fnt.getlength(part)
    return im


def broll_frame(photo, t, dur):
    z = 1.0 + 0.06 * min(t / max(dur, 0.1), 1)   # 천천히 다가가기
    w, h = int(W / z), int(H / z)
    x, y = (photo.width - w) // 2, (photo.height - h) // 2
    return photo.crop((x, y, x + w, y + h)).resize((W, H), Image.BILINEAR)


def cover(im):
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H))
    dark = Image.new("RGB", (W, H), (14, 14, 16))
    return Image.blend(im, dark, 0.35)


# ---------- 5. 렌더 ----------
def render(folder, spec):
    accent = hexrgb(spec.get("accent", "#5CC98E"))
    lines = spec["lines"]
    tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
    if "voice" in spec:
        cut_path, times, how = voiceover(folder, spec, lines, tmp)
        total = duration(cut_path)
        print(f"편집 후 {total:.1f}초, 자막 {len(lines)}줄 ({how})")
    else:
        cut_path, times, how = None, None, None
    clips = [os.path.join(folder, c) for c in spec.get("clips", [])]
    full = normalize(clips, tmp) if cut_path is None else None
    if cut_path is None:
        segs = speech_segments(full, spec.get("silence_db", -35), spec.get("min_silence", 0.35))
        print(f"원본 {duration(full):.1f}초 -> 말 덩어리 {len(segs)}개")
        for i, (s, e) in enumerate(segs):
            print(f"  [{i}] {s:6.2f} ~ {e:6.2f}  ({e - s:.1f}초)" + ("  <- 지움" if i in spec.get("drop", []) else ""))
        segs = [s for i, s in enumerate(segs) if i not in spec.get("drop", [])]
        if not segs:
            sys.exit("말소리를 못 찾았습니다. silence_db를 낮춰 보세요(예: -40).")
        cut_path = cut(full, segs, tmp)
        total = duration(cut_path)
        times, how = timings(lines, segs)
        print(f"편집 후 {total:.1f}초, 자막 {len(lines)}줄 ({how})")

    cache = os.path.join(os.environ.get("TMPDIR", "/tmp"), "withgrow_photos")
    os.makedirs(cache, exist_ok=True)
    brolls = {int(k): cover(load_photo(v, cache)) for k, v in spec.get("broll", {}).items()}
    sub_font = font("Black", 76)
    subs = [text_image(l, sub_font, accent, 100) for l in lines]
    title = title_image(spec["title"], accent) if spec.get("title") else None
    hook = text_image(spec["hook"], font("Black", 112), accent, 140, stroke=9) if spec.get("hook") else None
    hook_sec = spec.get("hook_sec", 1.8)
    progress = spec.get("progress", False)

    srt = []
    for i, ((a, b), l) in enumerate(zip(times, lines)):
        f = lambda t: f"{int(t // 3600):02}:{int(t % 3600 // 60):02}:{int(t % 60):02},{int(t * 1000 % 1000):03}"
        srt.append(f"{i + 1}\n{f(a)} --> {f(b)}\n{plain(l)}\n")
    open(os.path.join(folder, "subtitles.srt"), "w").write("\n".join(srt))

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", cut_path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    out_path = os.path.join(folder, "reel.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", cut_path,
                            "-map", "0:v", "-map", "1:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                            "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                            "-movflags", "+faststart", out_path], stdin=subprocess.PIPE)
    n = 0
    while True:
        buf = dec.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        t = n / FPS
        idx = next((i for i, (a, b) in enumerate(times) if a <= t < b), len(times) - 1)
        a, b = times[idx]
        if idx in brolls:
            frame = broll_frame(brolls[idx], t - a, b - a)
        else:
            frame = Image.frombuffer("RGB", (W, H), buf)
            z = ZOOMS[idx % 2]
            if z != 1.0:
                w, h = int(W / z), int(H / z)
                x, y = (W - w) // 2, int((H - h) * 0.42)
                frame = frame.crop((x, y, x + w, y + h)).resize((W, H), Image.BILINEAR)
        frame = frame.convert("RGBA")
        in_hook = hook is not None and t < hook_sec
        if in_hook:
            # 가운데 큰 훅: 화면을 살짝 어둡게, 끝 0.25초 동안 사라짐
            fade = min(1.0, (hook_sec - t) / 0.25)
            frame.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(110 * fade))))
            hk = hook if fade >= 0.999 else Image.blend(Image.new("RGBA", hook.size, (0, 0, 0, 0)), hook, fade)
            frame.alpha_composite(hk, ((W - hook.width) // 2, 760 - hook.height // 2))
        elif title:
            frame.alpha_composite(title, ((W - title.width) // 2, TITLE_Y))
        if progress and total:
            bar = Image.new("RGBA", (max(1, int(W * min(1.0, t / total))), 8), accent + (230,))
            frame.alpha_composite(bar, (0, H - 8))
        if in_hook:
            enc.stdin.write(frame.convert("RGB").tobytes())
            n += 1
            continue
        # 자막 팝: 0.13초 동안 0.82 -> 1.0
        p = min((t - a) / 0.13, 1.0)
        sc = 0.82 + 0.18 * (1 - (1 - p) ** 3)
        s = subs[idx]
        if sc < 0.999:
            s = s.resize((max(1, int(s.width * sc)), max(1, int(s.height * sc))), Image.BILINEAR)
        frame.alpha_composite(s, ((W - s.width) // 2, SUB_Y - s.height // 2))
        enc.stdin.write(frame.convert("RGB").tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    if enc.returncode:
        sys.exit("인코딩 실패")
    print(f"완료: {out_path} ({n} 프레임, {n / FPS:.1f}초)")


if __name__ == "__main__":
    folder = sys.argv[1]
    render(folder, json.load(open(os.path.join(folder, "edit_spec.json"))))
