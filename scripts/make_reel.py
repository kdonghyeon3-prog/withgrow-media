"""Turn a carousel folder into a 9:16 Reel video (1080x1920, H.264, silent AAC track).

Usage: python3 -I scripts/make_reel.py <folder> [--sec 3.0] [--out <file>]
Each 4:5 slide sits centered on a blurred, darkened copy of itself.
Slides crossfade; the cover and last slide stay a little longer.
No music: add trending audio in the Instagram app (licensing).
"""
import glob, os, subprocess, sys

W, H, FPS, FADE = 1080, 1920, 30, 0.4

def main():
    args = sys.argv[1:]
    folder = args[0].rstrip("/")
    sec = float(args[args.index("--sec") + 1]) if "--sec" in args else 3.0
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(folder, "reel.mp4")
    imgs = sorted(glob.glob(os.path.join(folder, "*.jpg")))
    if len(imgs) < 2:
        sys.exit("need at least 2 slides")
    durs = [sec] * len(imgs)
    durs[0] += 0.5
    durs[-1] += 1.5

    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for img, d in zip(imgs, durs):
        cmd += ["-loop", "1", "-t", f"{d + FADE:.2f}", "-i", img]
    cmd += ["-f", "lavfi", "-t", "60", "-i", "anullsrc=r=44100:cl=stereo"]

    parts = []
    for i in range(len(imgs)):
        parts.append(
            f"[{i}:v]split[a{i}][b{i}];"
            f"[a{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"boxblur=30:2,eq=brightness=-0.25[bg{i}];"
            f"[b{i}]scale={W}:-2[fg{i}];"
            f"[bg{i}][fg{i}]overlay=0:(H-h)/2,fps={FPS},format=yuv420p,setsar=1[s{i}]"
        )
    prev, offset = "s0", 0.0
    for i in range(1, len(imgs)):
        offset += durs[i - 1]
        nxt = f"x{i}"
        parts.append(f"[{prev}][s{i}]xfade=transition=fade:duration={FADE}:offset={offset:.2f}[{nxt}]")
        prev = nxt
    total = sum(durs) + FADE

    cmd += ["-filter_complex", ";".join(parts), "-map", f"[{prev}]", "-map", f"{len(imgs)}:a",
            "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(f"wrote {out} ({total:.1f}s)")

if __name__ == "__main__":
    main()
