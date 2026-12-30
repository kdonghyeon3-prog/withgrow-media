"""릴스 표지: 영상 속 한 장면 + '성공할 2030 모으기 #N' + 주제.
python3 -I scripts/cover.py <영상> <초> <번호> "주제 1줄|주제 2줄" <결과.jpg> [--look calm|bw|raw] [--y 1130] [--zoom 1.0]
글씨는 프로필 격자(3:4 가운데, y 240~1680) 안에만 둠. 얼굴이 나온 결과는 저장소에 넣지 않음."""
import argparse, subprocess, io, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
W, H = 1080, 1920
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fonts')
font = lambda n, s: ImageFont.truetype(os.path.join(FD, n), s)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('video'); p.add_argument('sec', type=float); p.add_argument('no', type=int)
    p.add_argument('topic'); p.add_argument('out')
    p.add_argument('--look', default='calm', choices=['raw', 'calm', 'bw'])
    p.add_argument('--y', type=int, default=1262); p.add_argument('--zoom', type=float, default=1.0)
    p.add_argument('--size', type=int, default=114)
    p.add_argument('--x', type=int, default=570)
    a = p.parse_args()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(a.sec), '-i', a.video, '-frames:v', '1',
                          '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True, check=True).stdout
    im = Image.open(io.BytesIO(raw)).convert('RGB')
    s = max(W / im.width, H / im.height) * a.zoom
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = (im.width - W) // 2
    im = im.crop((x, 0, x + W, H)).filter(ImageFilter.UnsharpMask(2, 60, 2))
    v = np.asarray(im, np.float32) / 255
    # 색은 화면 전체를 똑같이만 만짐 (사람·배경을 나누지 않음)
    if a.look == 'bw':
        g = v @ np.array([.2, .3, .5], np.float32)
        g = np.clip((g - .03) / .82, 0, 1) ** 1.4
        v = np.repeat(g[..., None], 3, 2)
    elif a.look == 'calm':
        v = v * np.array([.93, .97, 1.12], np.float32)
        g = v.mean(2, keepdims=True); v = g + (v - g) * .85
        v = np.clip(v, 0, 1) ** 1.35
    im = Image.fromarray((np.clip(v, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    y = a.y
    d.text((a.x, y), f'성공할 2030 모으기  #{a.no}', font=font('Paperlogy-6SemiBold.ttf', 54), fill=(235, 235, 235), anchor='mt')
    y += 98
    for line in a.topic.split('|'):
        sz = a.size
        while font('Paperlogy-8ExtraBold.ttf', sz).getlength(line) > 860: sz -= 2
        d.text((a.x, y), line, font=font('Paperlogy-8ExtraBold.ttf', sz), fill='white', anchor='mt')
        y += round(sz * 1.24)
    if y > 1680: print('주의: 글씨가 격자 밖으로 나감', y)
    im.save(a.out, quality=95)

main()
