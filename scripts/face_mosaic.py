"""영상 속 얼굴을 모자이크(또는 흐림)로 가림. 소리는 그대로 복사.

사용: python3 -I scripts/face_mosaic.py <입력.mp4> <출력.mp4> [--blur] [--block 14 (최소 블록)] [--pad 0.45]
- 프레임마다 얼굴을 찾고(OpenCV Haar), 박스를 부드럽게 따라가며, 못 찾은 프레임은 직전 위치를 유지.
- 기본 = 모자이크(타원 모양, 가장자리 부드럽게). --blur 면 강한 흐림.
- 확인: 출력 후 프레임 몇 장을 직접 봐서 얼굴이 다 가려졌는지 꼭 볼 것.
필요: pip install opencv-python-headless
"""
import subprocess
import sys

import cv2
import numpy as np


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    src, dst = a[0], a[1]
    blur = "--blur" in a
    block = int(a[a.index("--block") + 1]) if "--block" in a else 14
    pad = float(a[a.index("--pad") + 1]) if "--pad" in a else 0.45

    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    det2 = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")

    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-i", src,
                           "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "16",
                           "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", dst],
                          stdin=subprocess.PIPE)
    box, miss, n = None, 0, 0
    yy, xx = np.mgrid[0:h, 0:w]
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        n += 1
        g = cv2.equalizeHist(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY))
        minf = int(min(w, h) * 0.12)
        f = det.detectMultiScale(g, 1.1, 5, minSize=(minf, minf))
        if len(f) == 0:
            f = det2.detectMultiScale(g, 1.1, 4, minSize=(minf, minf))
        if len(f):
            x, y, fw, fh = max(f, key=lambda r: r[2] * r[3])
            cur = np.array([x + fw / 2, y + fh / 2, fw, fh], float)
            box = cur if box is None else 0.6 * box + 0.4 * cur
            miss = 0
        else:
            miss += 1
        if box is not None:
            cx, cy, bw, bh = box
            rx, ry = bw * (0.5 + pad / 2), bh * (0.5 + pad / 2) * 1.35  # 위아래로 더 (머리·턱)
            cy = cy + bh * 0.02
            m = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) <= 1
            m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), max(2, bw * 0.04))[..., None]
            if blur:
                k = int(bw * 0.6) | 1
                cov = cv2.GaussianBlur(fr, (k, k), 0)
            else:
                b = max(block, int(bw / 6))  # 얼굴이 가까우면 블록도 크게 (얼굴 폭에 블록 6개 안팎)
                small = cv2.resize(fr, (max(1, w // b), max(1, h // b)), interpolation=cv2.INTER_AREA)
                cov = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
            fr = (fr * (1 - m) + cov * m).astype(np.uint8)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"done {n} frames, 얼굴 못 찾은 프레임 연속 최대 기준으로 직전 위치 유지")


if __name__ == "__main__":
    main()
