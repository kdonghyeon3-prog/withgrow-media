"""릴스 표지: 영상 속 한 장면 + '성공할 2030 모으기 #N' + 주제.
python3 -I scripts/cover.py <영상> <초> <번호> "주제 1줄|주제 2줄" <결과.jpg> [--look bw|calm] [--op 0.6] [--zoom 1.0 --ox 0 --oy 0]
H님이 고른 틀(2026-12-30): 흑백, 사진은 은은하게, 글씨 정중앙. 글씨는 프로필 격자(3:4 가운데, y 240~1680) 안에만 둠. 얼굴이 나온 결과는 저장소에 넣지 않음."""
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
    p.add_argument('--look', default='bw', choices=['bw', 'calm'])
    p.add_argument('--op', type=float, default=.6, help='사진이 비치는 정도 (작을수록 어두움)')
    p.add_argument('--gamma', type=float, default=1.4); p.add_argument('--zoom', type=float, default=1.0)
    p.add_argument('--ox', type=int, default=0); p.add_argument('--oy', type=int, default=0)
    p.add_argument('--size', type=int, default=130)
    p.add_argument('--top', action='store_true')
    a = p.parse_args()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(a.sec), '-i', a.video, '-frames:v', '1',
                          '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True, check=True).stdout
    im = Image.open(io.BytesIO(raw)).convert('RGB')
    s = max(W / im.width, H / im.height) * a.zoom
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = min(a.ox, im.width - W), min(a.oy, im.height - H)
    im = im.crop((x, y, x + W, y + H)).filter(ImageFilter.UnsharpMask(2, 60, 2))
    v = np.asarray(im, np.float32) / 255
    # 색은 화면 전체를 똑같이만 만짐 (사람·배경을 나누지 않음)
    if a.look == 'bw':
        g = np.clip((v @ np.array([.2, .3, .5], np.float32) - .03) / .82, 0, 1) ** a.gamma
        v = np.repeat(g[..., None], 3, 2)
    else:
        v = v * np.array([.93, .97, 1.12], np.float32)
        g = v.mean(2, keepdims=True)
        v = np.clip(g + (v - g) * .85, 0, 1) ** a.gamma
    im = Image.fromarray((v * a.op * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    if a.top:  # 시리즈 문구를 위에 크게
        d.text((W / 2, 350), f'성공할 2030 모으기 #{a.no}', font=font('Paperlogy-8ExtraBold.ttf', 84), fill='white', anchor='ms')
    else:
        d.text((W / 2, 900), f'성공할 2030 모으기 #{a.no}', font=font('Paperlogy-6SemiBold.ttf', 56), fill=(225, 225, 225), anchor='ms')
    y = 1050
    for line in a.topic.split('|'):
        sz = a.size
        while font('Paperlogy-8ExtraBold.ttf', sz).getlength(line) > 900: sz -= 2
        d.text((W / 2, y), line, font=font('Paperlogy-8ExtraBold.ttf', sz), fill='white', anchor='ms')
        y += round(a.size * 1.23)
    im.save(a.out, quality=95)

main()
