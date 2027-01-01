"""얼굴 릴스 자르기 + 자막 (H님 확정 틀, 2026-12-28): 원래 색 그대로, 위아래만 검게 자름, 흰 자막, 목소리는 잡음만 줄임.
python3 -I scripts/cut_reel.py <spec.json> <원본 영상> <결과.mp4>
spec: {"crop": 위에서 자를 픽셀(1080x1920 기준), "S": [[시작 프레임, 끝 프레임], ...] (30fps), "CAP": [[원본 초, "자막", 크게 0/1], ...]}
선택 "eq": 목소리가 먹먹할 때 쓰는 ffmpeg 소리 필터 (없으면 잡음만 줄임)
선택 "title": 위쪽 검은 부분에 처음부터 끝까지 떠 있는 제목 한 줄 (있으면 화면을 80px 내려 인스타 위쪽 버튼에 안 가리게 함)
선택 "no": 시리즈 번호 (H님 확정 틀, 2026-12-30) = 화면을 자르지 않고 글씨만 띄움. 위에 작게 "성공할 2030 모으기 #N", 밑에 크게 제목, 가운데 자막
선택 "nr": 잡음 줄이는 세기 0~1 (기본 0.35)
선택 "dry": 0~1 = 방 울림을 줄이는 세기 (scripts/dry_voice.py). 울릴 때만 씀
선택 "wb": {"mid": [x,y,w,h], "win": [x,y,w,h]} = 회색 벽·밝은 창 자리(1080x1920 기준). 장면마다 휴대폰이 바꾼 색을 똑같이 맞추고 뿌연 느낌만 걷음.
  화면 전체에 똑같이 적용함. 사람과 배경을 나눠 만지지 않음.
선택 "look": "bw" = 흑백 (화면 전체 똑같이. 노란 벽은 자연히 어두워짐), "calm" = 원래 색에서 노란 기운만 덜어 냄
선택 "zoom": [장면마다 확대 배율] (1 = 그대로, 1.1 = 살짝 확대), "face": [x,y] = 확대할 때 가운데가 될 곳(1080x1920 기준)
선택 "push": [[원본 초, 배율], ...] = 그 단어에서 뚝 확대 (다음 push 나 장면이 끝날 때까지 유지, "face" 자리를 가운데로. 1 = 원래대로)
선택 "img": [["그림 이름", 시작 원본 초, 끝 원본 초, 가운데 x, 가운데 y, 너비], ...] = assets/pics 의 그림을 그 말에 맞춰 띄움
선택 "full": true = 화면을 자르지 않고 꽉 채움 (시리즈 글씨 없이)
선택 "cap": {"size": 60, "y": 1125, "slant": true} = 자막을 작은 한 줄로 (글자 크기, 글자 가운데 높이, 기울이기. 1080x1920 기준)
선택 "lead": "topic" = "no" 와 함께. 시리즈 이름은 작게, 제목(주제)은 크게
선택 "photo": [["사진 파일", 시작 원본 초, 끝 원본 초], ...] = 그동안 사진을 화면에 꽉 채움 (자막은 사진 위에 그대로 보임).
  뒤에 가운데 x, 가운데 y, 너비를 더 쓰면 작은 사진으로 툭 띄움. 파일은 spec 이 있는 폴더 기준 또는 전체 경로. 저장소에 사진을 넣지 않음.
선택 "add": [[["사진 1", "사진 2", "사진 3"], [각 사진이 나오는 원본 초], 끝 원본 초], ...] = 자막 바로 아래에 작은 사진 1~3장을 하나씩 더함 (먼저 나온 것은 남음)
선택 "speed": 1.1 = 다 만든 영상과 목소리를 함께 빠르게 (목소리 높이는 그대로. 다른 시간 값은 원본 초 그대로 적음)
자막에서 *단어* 처럼 별표로 감싸면 그 단어만 크게
원본·결과 영상은 저장소에 넣지 않음."""
import json, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter, ImageOps

R = os.environ.get('WG', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC, F, OUT = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(SPEC))
SPEC = json.load(open(SPEC, encoding='utf-8'))
CH, TOP, CY = 1350, 350 if SPEC.get('title') else 270, 820                            # 남기는 높이, 화면에서 놓는 자리, 자막 자리
if SPEC.get('no') or SPEC.get('full'): CH, TOP, CY, SPEC['crop'] = 1920, 0, 870, 0                          # 시리즈 틀: 자르지 않고 글씨만 띄움
SIZE = SPEC.get('cap', {}).get('size')
if SPEC.get('cap', {}).get('y'): CY = SPEC['cap']['y'] - TOP - 150
S = [(a / 30, b / 30) for a, b in SPEC['S']]
Q, o = [], 0
for a, b in S:
    Q.append((a, b, o)); o += b - a
D = o


def T(s):
    return next(o + max(s - a, 0) for a, b, o in Q if s <= b)


def run(*a):
    return subprocess.run(['ffmpeg', '-hide_banner', *a], check=True, capture_output=True, text=True).stderr


BASE = 'fps=30,scale=1080:1920:flags=lanczos'
RGB = 'scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp'
TONE = SPEC.get('tone', [[0, 0], [10, 2], [50, 43], [115, 119], [170, 176], [242, 232], [255, 244]])
MID, WIN = SPEC.get('mid_to', [133, 129, 123]), SPEC.get('win_to', [241, 242, 237])


def curve(x, y, q):
    """부드럽게 이어지는 곡선 (꺾이거나 넘치지 않음)."""
    x, y = np.array(x, float), np.array(y, float)
    h = np.diff(x); d = np.diff(y) / h; m = np.zeros(len(x)); m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    k = np.clip(np.searchsorted(x, q, side='right') - 1, 0, len(h) - 1); t = (q - x[k]) / h[k]
    return (2 * t**3 - 3 * t**2 + 1) * y[k] + (t**3 - 2 * t**2 + t) * h[k] * m[k] + (3 * t**2 - 2 * t**3) * y[k + 1] + (t**3 - t**2) * h[k] * m[k + 1]


def grade(i, a, b, d):
    """장면 i의 벽·창 색을 재서 색표(cube)를 만듦."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str((a + b) / 2), '-i', F, '-frames:v', '1', '-vf', f'{BASE},{RGB},format=rgb24',
                          '-f', 'rawvideo', '-'], check=True, capture_output=True).stdout
    im = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3)
    med = lambda r: np.median(im[r[1]:r[1] + r[3], r[0]:r[0] + r[2]].reshape(-1, 3), 0)
    g, w = med(SPEC['wb']['mid']), med(SPEC['wb']['win']); print('장면', i, '벽', g, '창', w)
    q = np.arange(256.)
    L = [np.clip(curve(*zip(*TONE), np.clip(curve([0, g[c], w[c], 255], [0, MID[c], WIN[c], 255], q), 0, 255)), 0, 255) / 255 for c in range(3)]
    open(f'{d}/{i}.cube', 'w').write('LUT_1D_SIZE 256\n' + ''.join('%.6f %.6f %.6f\n' % v for v in zip(*L)))
    return f',{RGB},lut1d={d}/{i}.cube,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p'


LOOK = {None: '',
        'bw': f',{RGB},colorchannelmixer=.2:.3:.5:0:.2:.3:.5:0:.2:.3:.5:0,curves=all=\'0/0 .055/.014 .235/.15 .47/.42 .667/.66 .843/.84 1/.94\',scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
        'calm': f',{RGB},curves=r=\'0/0 .235/.2 .82/.76 1/.95\':g=\'0/0 .235/.2 .7/.67 1/.95\':b=\'0/0 .235/.2 .53/.565 1/.95\',eq=saturation=.8,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p'}[SPEC.get('look')]
ZOOM, FACE = SPEC.get('zoom') or [1] * len(S), SPEC.get('face', [540, 900])


def zoom(z):
    if z == 1: return ''
    w, h = round(1080 / z / 2) * 2, round(CH / z / 2) * 2
    x = min(max(FACE[0] - w // 2, 0), 1080 - w); y = min(max(FACE[1] - SPEC['crop'] - round(h * (FACE[1] - SPEC['crop']) / CH), 0), CH - h)
    return f'crop={w}:{h}:{x}:{y},scale=1080:{CH}:flags=lanczos,setsar=1,'


def push():
    """중요한 말마다 뚝 확대."""
    z = '1'
    for a, m in SPEC['push']:
        z = f'if(between(on/30,{T(a) - .017:.3f},{next(o + y - x for x, y, o in Q if a <= y) - .017:.3f}),{m},{z})'
    x, y = FACE; c = []
    for px, py in ((0, 0), (1, 0), (0, 1), (1, 1)):
        c += [f"'st(0,{z});{x}*(1-1/ld(0))+{px}*W/ld(0)'", f"'st(0,{z});{y}*(1-1/ld(0))+{py}*H/ld(0)'"]
    return 'perspective=' + ':'.join(c) + ':interpolation=cubic:sense=source:eval=frame'


def photo(name, w, h=None):
    """사진을 w x h 로 가운데를 맞춰 자름. h 가 없으면 비율 그대로."""
    im = ImageOps.exif_transpose(Image.open(os.path.join(HERE, name))).convert('RGBA')
    return ImageOps.fit(im, (w, h), Image.LANCZOS) if h else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)


def draw(t, big):
    """자막 한 줄. *단어* 는 크게."""
    fs = [ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-{w}.ttf', z) for w, z in ((('7Bold', SIZE), ('8ExtraBold', round(SIZE * 1.3))) if SIZE else (('8ExtraBold', 108) if big else ('7Bold', 78), ('8ExtraBold', 116)))]
    P = [(p, fs[i % 2]) for i, p in enumerate(t.split('*')) if p]
    W = sum(f.getlength(p) for p, f in P); assert W <= 1000, ('자막이 너무 김', t)
    im = Image.new('L', (1080, 300), 0); g = ImageDraw.Draw(im); x = 540 - W / 2
    if len(P) == 1: g.text((540, 150), P[0][0], font=P[0][1], fill=255, anchor='mm')
    else:
        for p, f in P: g.text((x, 184), p, font=f, fill=255, anchor='ls'); x += f.getlength(p)
    return im.transform(im.size, Image.AFFINE, (1, .2, -30, 0, 1, 0), Image.BICUBIC) if SPEC.get('cap', {}).get('slant') else im


def card(name, w, h):
    """모서리가 둥근 작은 사진."""
    im = photo(name, w, h); m = Image.new('L', (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 28, fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel('A'), m.resize((w, h), Image.LANCZOS))); return im


CAP = SPEC['CAP']
ts = [T(c[0]) for c in CAP] + [D + 1]
n = len(S)
with tempfile.TemporaryDirectory() as d:
    pad = lambda z: f'crop=1080:{CH}:0:{SPEC["crop"]},{zoom(z)}pad=1080:1920:0:{TOP}:black'
    fc = f'[0:v]{BASE},split={n}' + ''.join(f'[s{i}]' for i in range(n)) + ';'
    au, pre, vin = '[0:a:0]', f'aresample=48000,aformat=channel_layouts=mono,highpass=f=60,arnndn=m={R}/assets/audio/rnnoise-cb.rnnn:mix={SPEC.get("nr", .35)}', []
    if SPEC.get('dry'):
        run('-y', '-i', F, '-map', '0:a:0', '-vn', '-af', pre.replace('arnndn', 'volume=18dB,arnndn'), f'{d}/a.wav')
        subprocess.run([sys.executable, '-I', f'{R}/scripts/dry_voice.py', f'{d}/a.wav', f'{d}/b.wav', str(SPEC['dry'])], check=True)
        au, pre, vin = f'[{len(CAP) + 1}:a]', 'anull', ['-i', f'{d}/b.wav']
    fc += f"{au}{pre}{',' + SPEC['eq'] if SPEC.get('eq') else ''},asplit={n}" + ''.join(f'[t{i}]' for i in range(n)) + ';'
    for i, (a, b) in enumerate(S):
        fc += f'[s{i}]trim={a}:{b},setpts=PTS-STARTPTS{grade(i, a, b, d) if SPEC.get("wb") else ""}{LOOK},{pad(ZOOM[i])}[v{i}];[t{i}]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={b - a - .04}:d=0.04[a{i}];'
    fc += ''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[{"p0" if SPEC.get("push") else "f0"}][a]' + (f';[p0]{push()}[f0]' if SPEC.get('push') else '')
    last, small = 'f0', []
    for i, (name, a, b, *at) in enumerate(SPEC.get('photo', [])):
        if at: small.append((i, name, a, b, *at)); continue
        photo(name, 1080, 1920).save(f'{d}/ph{i}.png'); vin += ['-i', f'{d}/ph{i}.png']
        fc += f";[{last}][{len(CAP) + len(vin) // 2}:v]overlay=0:0:enable='gte(t,{T(a) - .017:.3f})*lt(t,{T(b) - .017:.3f})'[ph{i}]"; last = f'ph{i}'
    fc += f';[{last}]null[b0]'
    inp = []
    for i, (_, t, big) in enumerate(CAP):
        im = draw(t, big)
        sh = im.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, int(v * .95)))
        p = Image.new('RGBA', (1080, 300), (0, 0, 0, 0)); p.putalpha(sh)
        p.alpha_composite(Image.merge('RGBA', [Image.new('L', (1080, 300), 255)] * 3 + [im]))
        p.save(f'{d}/{i}.png'); inp += ['-i', f'{d}/{i}.png']
        fc += f";[b{i}][{i + 1}:v]overlay=0:{TOP + CY}:enable='gte(t,{ts[i] - .017:.3f})*lt(t,{ts[i + 1] - .017:.3f})'[b{i + 1}]"
    last = f'b{len(CAP)}'
    if SPEC.get('title'):
        f = ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-7Bold.ttf', 56)
        assert SPEC.get('no') or f.getlength(SPEC['title']) <= 920, '제목이 너무 김'
        im = Image.new('RGBA', (1080, 100), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((540, 50), SPEC['title'], font=f, fill=(255, 255, 255, 255), anchor='mm')
        if SPEC.get('no'):
            tf = lambda z: ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-8ExtraBold.ttf', z)
            f = tf(min(50, int(50 * 900 / tf(50).getlength(SPEC['title']))))
            im = Image.new('RGBA', (1080, 220), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
            g.text((540, 80), f"성공할 2030 모으기 #{SPEC['no']}", font=ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-8ExtraBold.ttf', 68), fill=(255, 255, 255, 255), anchor='ms')
            g.text((540, 160), SPEC['title'], font=f, fill=(255, 255, 255, 255), anchor='ms')
            if SPEC.get('lead') == 'topic':
                im = Image.new('RGBA', im.size, (0, 0, 0, 0)); g = ImageDraw.Draw(im)
                g.text((540, 52), f"성공할 2030 모으기 #{SPEC['no']}", font=ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-6SemiBold.ttf', 46), fill=(255, 255, 255, 255), anchor='mm')
                g.text((540, 130), SPEC['title'], font=tf(min(80, int(80 * 960 / tf(80).getlength(SPEC['title'])))), fill=(255, 255, 255, 255), anchor='mm')
            sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(10)).point(lambda v: min(255, int(v * 1.5)))); sh.alpha_composite(im); im = sh
        im.save(f'{d}/title.png'); vin += ['-i', f'{d}/title.png']
        fc += f";[{last}][{len(CAP) + len(vin) // 2}:v]overlay=0:{130 if SPEC.get('no') else TOP - 112}[tt]"; last = 'tt'
    for i, (name, a, b, x, y, w) in enumerate(SPEC.get('img', [])):
        p = Image.open(f'{R}/assets/pics/{name}.png').convert('RGBA').resize((w, w), Image.LANCZOS)
        im = Image.new('RGBA', (w + 80, w + 80), (0, 0, 0, 0)); im.paste(p, (40, 40))
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * .7))); sh.alpha_composite(im)
        sh.save(f'{d}/img{i}.png'); vin += ['-i', f'{d}/img{i}.png']
        fc += f";[{last}][{len(CAP) + len(vin) // 2}:v]overlay={x - w // 2 - 40}:{y - w // 2 - 40}:enable='gte(t,{T(a) - .017:.3f})*lt(t,{T(b) - .017:.3f})'[g{i}]"; last = f'g{i}'
    for i, name, a, b, x, y, w in small:
        im = photo(name, w); im.save(f'{d}/ph{i}.png'); vin += ['-i', f'{d}/ph{i}.png']
        fc += f";[{last}][{len(CAP) + len(vin) // 2}:v]overlay={x - w // 2}:{y - im.height // 2}:enable='gte(t,{T(a) - .017:.3f})*lt(t,{T(b) - .017:.3f})'[ph{i}]"; last = f'ph{i}'
    for i, (names, at, b) in enumerate(SPEC.get('add', [])):
        assert len(names) == len(at) <= 3, ('사진은 한 번에 세 장까지, 나오는 때도 같은 수로', names)
        w, h = {1: (380, 252), 2: (340, 226), 3: (276, 184)}[len(names)]; x = (1080 - len(names) * w - (len(names) - 1) * 16) // 2
        y = SPEC.get('cap', {}).get('y', TOP + CY + 150) + 65
        for k, (name, a) in enumerate(zip(names, at)):
            card(name, w, h).save(f'{d}/ad{i}_{k}.png'); vin += ['-i', f'{d}/ad{i}_{k}.png']
            fc += f";[{last}][{len(CAP) + len(vin) // 2}:v]overlay={x + k * (w + 16)}:{y}:enable='gte(t,{T(a) - .017:.3f})*lt(t,{T(b) - .017:.3f})'[ad{i}_{k}]"; last = f'ad{i}_{k}'
    sp, aud = SPEC.get('speed', 1), 'a'
    if sp != 1: fc += f';[{last}]setpts=PTS/{sp},fps=30[vs];[a]atempo={sp}[as]'; last, aud = 'vs', 'as'
    run('-y', '-i', F, *inp, *vin, '-filter_complex', fc, '-map', f'[{last}]', '-map', f'[{aud}]', '-c:v', 'libx264', '-preset', 'fast', '-crf', '16',
        '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'pcm_s16le', f'{d}/c.mov')
    g = -14.3 - float(run('-i', f'{d}/c.mov', '-vn', '-af', 'ebur128', '-f', 'null', '-').rsplit('I:', 1)[1].split()[0])
    run('-y', '-i', f'{d}/c.mov', '-c:v', 'copy', '-af', f'volume={g}dB,alimiter=limit=0.85:attack=4:release=80:level=disabled,aresample=48000,pan=stereo|c0=c0|c1=c0',
        '-ac', '2', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', OUT)
print(round(D / SPEC.get('speed', 1), 2), '초, 소리', round(g, 1), 'dB')
