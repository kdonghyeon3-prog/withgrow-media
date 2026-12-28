"""얼굴 릴스 자르기 + 자막 (H님 확정 틀, 2026-12-28): 원래 색 그대로, 위아래만 검게 자름, 흰 자막, 목소리는 잡음만 줄임.
python3 -I scripts/cut_reel.py <spec.json> <원본 영상> <결과.mp4>
spec: {"crop": 위에서 자를 픽셀(1080x1920 기준), "S": [[시작 프레임, 끝 프레임], ...] (30fps), "CAP": [[원본 초, "자막", 크게 0/1], ...]}
원본·결과 영상은 저장소에 넣지 않음."""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

R = os.environ.get('WG', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC, F, OUT = sys.argv[1:4]
SPEC = json.load(open(SPEC, encoding='utf-8'))
CH, TOP = 1350, 270                                  # 남기는 높이, 화면에서 놓는 자리
S = [(a / 30, b / 30) for a, b in SPEC['S']]
Q, o = [], 0
for a, b in S:
    Q.append((a, b, o)); o += b - a
D = o


def T(s):
    return next(o + max(s - a, 0) for a, b, o in Q if s <= b)


def run(*a):
    return subprocess.run(['ffmpeg', '-hide_banner', *a], check=True, capture_output=True, text=True).stderr


CAP = SPEC['CAP']
ts = [T(c[0]) for c in CAP] + [D + 1]
n = len(S)
with tempfile.TemporaryDirectory() as d:
    fc = f'[0:v]fps=30,scale=1080:1920:flags=lanczos,crop=1080:{CH}:0:{SPEC["crop"]},pad=1080:1920:0:{TOP}:black,split={n}' + ''.join(f'[s{i}]' for i in range(n)) + ';'
    fc += f'[0:a:0]aresample=48000,aformat=channel_layouts=mono,highpass=f=60,arnndn=m={R}/assets/audio/rnnoise-cb.rnnn:mix=0.35,asplit={n}' + ''.join(f'[t{i}]' for i in range(n)) + ';'
    for i, (a, b) in enumerate(S):
        fc += f'[s{i}]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];[t{i}]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={b - a - .04}:d=0.04[a{i}];'
    fc += ''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[b0][a]'
    inp = []
    for i, (_, t, big) in enumerate(CAP):
        f = ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-{"8ExtraBold" if big else "7Bold"}.ttf', 108 if big else 78)
        assert f.getlength(t) <= 1000, ('자막이 너무 김', t)
        im = Image.new('L', (1080, 300), 0)
        ImageDraw.Draw(im).text((540, 150), t, font=f, fill=255, anchor='mm')
        sh = im.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, int(v * .95)))
        p = Image.new('RGBA', (1080, 300), (0, 0, 0, 0)); p.putalpha(sh)
        p.alpha_composite(Image.merge('RGBA', [Image.new('L', (1080, 300), 255)] * 3 + [im]))
        p.save(f'{d}/{i}.png'); inp += ['-i', f'{d}/{i}.png']
        fc += f";[b{i}][{i + 1}:v]overlay=0:1090:enable='gte(t,{ts[i] - .017:.3f})*lt(t,{ts[i + 1] - .017:.3f})'[b{i + 1}]"
    run('-y', '-i', F, *inp, '-filter_complex', fc, '-map', f'[b{len(CAP)}]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'fast', '-crf', '16',
        '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'pcm_s16le', f'{d}/c.mov')
    g = -15.5 - float(run('-i', f'{d}/c.mov', '-vn', '-af', 'ebur128', '-f', 'null', '-').rsplit('I:', 1)[1].split()[0])
    run('-y', '-i', f'{d}/c.mov', '-c:v', 'copy', '-af', f'volume={g}dB,alimiter=limit=0.84:attack=4:release=80:level=disabled,aresample=48000',
        '-ac', '2', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', OUT)
print(round(D, 2), '초, 소리', round(g, 1), 'dB')
