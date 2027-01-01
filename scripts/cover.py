"""릴스 표지: 영상이 시작하는 첫 장면(원래 색) + 글씨. 매 편 글씨 크기와 자리가 똑같음.
/usr/bin/python3 -I scripts/cover.py <글씨 없는 영상> <번호> "제목 1줄|제목 2줄" <결과.jpg> [--sec 0]
H님이 #2 표지로 통일하심 (2027-01-01). 글씨 크기는 옵션으로 두지 않음. 한 줄이 길면 줄이지 말고 나누거나 제목을 짧게.
글씨는 프로필 격자(3:4 가운데, y 240~1680) 안에 들어감. 얼굴이 나온 결과는 저장소에 넣지 않음."""
import argparse, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920
SERIES = ('Paperlogy-6SemiBold.ttf', 54, 318)   # 글꼴, 크기, 줄 가운데 높이
TITLE = ('Paperlogy-8ExtraBold.ttf', 124, 1130)  # 첫 줄 기준
LINE, MAX_W, MAX_LINES = 145, 940, 3
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fonts')
font = lambda n, s: ImageFont.truetype(os.path.join(FD, n), s)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('video'); p.add_argument('no', type=int); p.add_argument('title'); p.add_argument('out')
    p.add_argument('--sec', type=float, default=0, help='첫 장면에서 눈을 감았을 때만 조금 뒤로')
    a = p.parse_args()
    lines, f = [s.strip() for s in a.title.split('|')], font(*TITLE[:2])
    if len(lines) > MAX_LINES: sys.exit(f'제목은 {MAX_LINES}줄까지')
    for s in lines:
        if f.getlength(s) > MAX_W: sys.exit(f'"{s}" 줄이 너무 김 ({f.getlength(s):.0f} > {MAX_W}). 글씨를 줄이지 말고 | 로 나누기')
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(a.sec), '-i', a.video, '-frames:v', '1', '-vf',
                          f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos:in_color_matrix=bt709,crop={W}:{H},format=rgb24',
                          '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    im = Image.frombytes('RGB', (W, H), raw)
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    d.text((W / 2, SERIES[2]), f'성공할 2030 모으기 #{a.no}', font=font(*SERIES[:2]), fill=255, anchor='mm')
    for k, s in enumerate(lines):
        d.text((W / 2, TITLE[2] + LINE * k), s, font=f, fill=255, anchor='mm')
    im.paste((0, 0, 0), (0, 0), m.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(200, int(v * 1.4))))  # 부드러운 그림자
    im.paste((255, 255, 255), (0, 0), m)
    im.save(a.out, quality=95)

main()
