"""어두운 사진 위에 글을 얹는 캐러셀 (H님, 2026-12-22: 다크한 이미지, 투명도 낮추기).

python3 -I scripts/photo_deck.py <폴더> [<폴더> ...]
<폴더>/deck.json = {"slides":[{"photo":"<Pexels 번호>","pos":"50% 50%","dark":0.5,"gray":false,
  "top":480,"big":"큰 문장<br><u>강조</u>","size":96,"small":"작은 설명","blur":[x,y,w,h]}, {"html":"<직접 쓴 카드>"}]}
- fit = "auto 78%" 처럼 주면 사진을 작게 아래에 두고 위쪽은 검게(글자리). 한 장짜리 게시물은 slides 1개.
- photo 없으면 검은 배경. dark = 검은 막 진하기(표지 0.35~0.5, 안쪽 0.6~0.75). blur = 번호판·얼굴을 가릴 자리(사진 크기 대비 0~1).
- 사진은 images.pexels.com 에서 받음. caption.txt / first_comment.txt 는 따로 씀.
"""
import io, json, os, subprocess, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))


def photo(d, s):
    f = f"src_{s['photo']}.jpg"
    if not os.path.exists(f"{d}/{f}"):
        u = f"https://images.pexels.com/photos/{s['photo']}/pexels-photo-{s['photo']}.jpeg?auto=compress&w=1600"
        r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(r, timeout=60).read())).convert("RGB")
        if s.get("blur"):
            x, y, w, h = s["blur"]; W, H = im.size
            b = (int(x * W), int(y * H), int((x + w) * W), int((y + h) * H))
            im.paste(im.crop(b).filter(ImageFilter.GaussianBlur(W // 60)), b)
        im.save(f"{d}/{f}", quality=88)
    return f


def card(d, s):
    if "html" in s:
        return s["html"]
    h = ""
    if s.get("photo"):
        k = s.get("dark", .5); g = "filter:grayscale(1);" if s.get("gray") else ""
        m = "-webkit-mask:linear-gradient(transparent 22%,#000 42%)" if s.get("fit") else ""
        h = (f'<div style="position:absolute;inset:0;{g}background:url({photo(d, s)}) {s.get("pos", "50% 50%")}/{s.get("fit", "cover")} no-repeat;{m}"></div>'
             f'<div style="position:absolute;inset:0;background:linear-gradient(rgba(0,0,0,{k}),rgba(0,0,0,{k}) 62%,rgba(0,0,0,{max(k, .88)}))"></div>')
    sm = f'<div style="font-size:48px;font-weight:500;line-height:1.5;margin-top:38px;color:#dedede">{s["small"]}</div>' if s.get("small") else ""
    return h + (f'<div style="position:absolute;left:70px;right:70px;top:{s.get("top", 440)}px;text-align:center;text-shadow:0 2px 26px rgba(0,0,0,.55)">'
                f'<div style="font-size:{s.get("size", 96)}px;font-weight:800;line-height:1.32">{s["big"]}</div>{sm}</div>')


def build(d):
    deck = json.load(open(f"{d}/deck.json", encoding="utf-8"))
    json.dump({**({"brand": deck["brand"]} if "brand" in deck else {}), "cards": [card(d, s) for s in deck["slides"]]}, open(f"{d}/cards.json", "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(["node", f"{HERE}/dark_cards.js", d], capture_output=True, text=True)
    return d, r.stdout.strip() + r.stderr[-400:]


with ThreadPoolExecutor(4) as ex:
    for d, o in ex.map(build, sys.argv[1:]):
        print(d, o)
