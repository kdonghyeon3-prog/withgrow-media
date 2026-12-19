"""Text-only reel: black (or video) background, big title, lines appear one by one.

Usage: python3 -I scripts/text_reel.py <folder>
Reads <folder>/text_reel.json:
{
  "title": "의지력\n[키우지] 마세요",      # [red]  {yellow}
  "blocks": ["의지 강해 보이는 사람들\n유혹을 이긴 게 아니에요", ...],
  "bg": "black" | "path/to/video.mp4",     # optional, video gets darkened
  "per_block": 2.2, "hold": 3.0
}
Writes <folder>/reel.mp4 (1080x1920, 30fps, silent: music is added in the app)
and <folder>/text_sheet.jpg. Text stays inside y 300..1250 (Reels UI safe area).
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parent.parent
FB = str(ROOT / "assets/fonts/Pretendard-Bold.otf")
FM = str(ROOT / "assets/fonts/Pretendard-Medium.otf")
WHITE, GREY = (245, 245, 245), (190, 190, 190)
RED, YEL = (255, 77, 77), (255, 214, 10)
X0, TITLE_Y = 110, 330


def runs(line):
    """Split '[a] b {c}' into (text, color) runs."""
    out = []
    for m in re.finditer(r"\[([^\]]+)\]|\{([^}]+)\}|([^\[{]+)", line):
        if m.group(1):
            out.append((m.group(1), RED))
        elif m.group(2):
            out.append((m.group(2), YEL))
        else:
            out.append((m.group(3), None))
    return out


def draw_line(d, x, y, line, font, base, alpha=1.0):
    for text, col in runs(line):
        c = col or base
        c = tuple(int(v * alpha) for v in c)
        d.text((x, y), text, font=font, fill=c)
        x += d.textlength(text, font=font)


def layout(spec):
    ft = ImageFont.truetype(FB, spec.get("title_size", 104))
    fb = ImageFont.truetype(FM, spec.get("body_size", 54))
    fl = ImageFont.truetype(FB, spec.get("body_size", 54) + 4)
    items, y = [], TITLE_Y
    for ln in spec["title"].split("\n"):
        items.append(("t", ln, ft, y))
        y += int(ft.size * 1.22)
    y += 56
    blocks = []
    n = len(spec["blocks"])
    for bi, b in enumerate(spec["blocks"]):
        last = bi == n - 1 and spec.get("last_bold", True)
        lines = []
        for ln in b.split("\n"):
            lines.append((ln, fl if last else fb, y, last))
            y += int(fb.size * 1.45)
        y += 28
        blocks.append(lines)
    if y > 1300:
        raise SystemExit(f"text too long: ends at y={y} (max 1300). Cut lines or shrink body_size.")
    return items, blocks


def frame(bg, items, blocks, t, spec):
    im = bg.copy()
    d = ImageDraw.Draw(im)
    # title: quick fade + slight rise
    a = min(1, t / 0.35)
    for _, ln, f, y in items:
        draw_line(d, X0, y + int((1 - a) * 24), ln, f, WHITE, a)
    t0, step = spec.get("title_time", 1.2), spec.get("per_block", 2.2)
    for bi, lines in enumerate(blocks):
        bt = t - (t0 + bi * step)
        if bt <= 0:
            continue
        a = min(1, bt / 0.3)
        for ln, f, y, last in lines:
            draw_line(d, X0 + 4, y + int((1 - a) * 18), ln, f, WHITE if last else GREY, a)
    return im


def background(spec, folder, total):
    bg = spec.get("bg", "black")
    if bg == "black":
        return None
    src = folder / bg
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-stream_loop", "-1", "-i", str(src),
                    "-t", f"{total}", "-vf",
                    f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
                    "eq=brightness=-0.32:saturation=0.6",
                    str(tmp / "%05d.png")], check=True)
    return sorted(tmp.glob("*.png"))


def main():
    folder = Path(sys.argv[1])
    spec = json.loads((folder / "text_reel.json").read_text())
    items, blocks = layout(spec)
    total = spec.get("title_time", 1.2) + len(blocks) * spec.get("per_block", 2.2) + spec.get("hold", 3.0)
    nf = int(total * FPS)
    vids = background(spec, folder, total)
    black = Image.new("RGB", (W, H), (0, 0, 0))
    out = folder / "reel.mp4"
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                          "-c:a", "aac", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    shots = []
    for i in range(nf):
        t = i / FPS
        bg = Image.open(vids[min(i, len(vids) - 1)]).convert("RGB") if vids else black
        im = frame(bg, items, blocks, t, spec)
        p.stdin.write(im.tobytes())
        if i in (int(0.6 * FPS), int(nf * 0.5), nf - 1):
            shots.append(im.resize((360, 640)))
    p.stdin.close()
    p.wait()
    sheet = Image.new("RGB", (360 * len(shots), 640))
    for k, s in enumerate(shots):
        sheet.paste(s, (k * 360, 0))
    sheet.save(folder / "text_sheet.jpg", quality=85)
    print(f"{out} {total:.1f}s")


if __name__ == "__main__":
    main()
