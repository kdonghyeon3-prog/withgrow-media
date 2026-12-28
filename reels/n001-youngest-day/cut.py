"""n001 자르기 + 자막. 원래 색 그대로, 위아래만 검게 자름 (H님, 2026-12-28).
python3 -I cut.py <3|4> <원본 영상> <결과.mp4>   (3 = 세 번째 녹화 13초, 4 = 네 번째 녹화 17초)
옆 보는 부분만 자름. 목소리는 잡음만 줄이고 크기만 맞춤. 색 보정·효과·브금 없음. 원본은 저장소에 넣지 않음."""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

R = os.environ.get('WG', '/home/user/withgrow-media')
KEY, F, OUT = sys.argv[1:4]
CH, TOP = 1350, 270                                  # 남기는 높이, 화면에서 놓는 자리
SPEC = {
    '3': dict(crop=300, S=[(6, 84), (123, 195), (290, 380), (453, 503), (534, 628)],
              CAP=[(.2, '20대, 30대라면', 0), (1.5, '이것만 꼭 기억하세요', 0), (4.1, '다들 “나중에 해야지”', 0), (5.44, '“나중에 해야지” 하잖아요', 0),
                   (9.67, '근데 그 나중엔', 0), (10.76, '지금보다 훨씬 더', 0), (11.82, '나이 들어 있어요', 0), (15.1, '오늘이 제일 젊습니다', 1),
                   (17.85, '그러니까', 0), (18.52, '폰 끄고', 0), (19.52, '지금 당장 시작하세요', 0)]),
    '4': dict(crop=150, S=[(36, 126), (280, 405), (810, 870), (938, 1037), (1107, 1249)],
              CAP=[(1.2, '성공하고 싶은', 0), (1.86, '20대, 30대라면', 0), (3.08, '이것만 기억하세요', 0), (9.33, '오늘이', 0), (10.26, '여러분 인생에서', 0),
                   (11.16, '도전할 수 있는', 0), (12.18, '가장 젊은 날입니다', 1), (27.0, '다들 “나중에 해야지”', 0), (28.34, '하잖아요', 0),
                   (31.27, '근데 그 나중은', 0), (32.4, '지금보다 무조건', 0), (33.55, '더 나이 들어 있습니다', 0), (36.9, '오늘이 제일 젊어요', 1),
                   (38.72, '그러니까', 0), (39.72, '당장 폰 끄고', 0), (40.92, '시작하세요', 0)]),
}[KEY]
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
print(KEY, round(D, 2), '초, 소리', round(g, 1), 'dB')
