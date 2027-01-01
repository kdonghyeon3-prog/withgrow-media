// 릴스와 같은 검은 카드 캐러셀 (H님, 2026-12-22). node scripts/dark_cards.js <폴더>
// <폴더>/cards.json = {"cards":["<html>", ...]} → 01_01.jpg ... (1080x1350). 글씨 = Paperlogy, 아래 이름 = cards.json의 "brand"(HTML, 없으면 withgrow).
// 도우미 class: n(번호) t(큰 문장) s(작은 설명) g(그래픽 자리) / u = 밑줄 강조
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
const dir = path.resolve(process.argv[2]), F = path.join(__dirname, '../assets/fonts');
const { cards, brand = 'withgrow<span>위드그로우</span>' } = JSON.parse(fs.readFileSync(dir + '/cards.json'));
const ff = [[400, '4Regular'], [500, '5Medium'], [600, '6SemiBold'], [700, '7Bold'], [800, '8ExtraBold']]
  .map(([w, n]) => `@font-face{font-family:P;font-weight:${w};src:url(file://${F}/Paperlogy-${n}.ttf)}`).join('');
const css = `${ff}*{box-sizing:border-box;margin:0}body{width:1080px;height:1350px;background:#000;color:#fff;font-family:P;letter-spacing:-.02em;word-break:keep-all;position:relative;overflow:hidden}
u{text-decoration-thickness:.065em;text-underline-offset:.17em}
.n{position:absolute;left:96px;top:96px;font-size:40px;font-weight:600;color:#8d8d8d}.n b{color:#fff;font-weight:700}
.t{position:absolute;left:96px;right:80px;top:172px;font-size:78px;font-weight:700;line-height:1.32}
.g{position:absolute;left:96px;right:96px;top:500px;height:510px;display:flex;flex-direction:column;justify-content:center}
.s{position:absolute;left:96px;right:96px;top:1050px;font-size:44px;font-weight:500;line-height:1.5;color:#c9c9c9}
.brand{position:absolute;left:0;right:0;bottom:62px;text-align:center;font-size:46px;font-weight:700}.brand span{font-size:33px;font-weight:400;color:#a5a5a5;margin-left:14px}
.bub{max-width:760px;padding:28px 38px;font-size:48px;font-weight:500;border-radius:36px;background:#262626}.me{align-self:flex-end;background:#fff;color:#000;font-weight:600}
.row{display:flex;justify-content:space-between;align-items:center}.bar{height:34px;background:#fff}
.ck{display:flex;align-items:center;gap:30px;font-size:54px;font-weight:600;padding:19px 0}.bx{width:62px;height:62px;border:5px solid #fff;position:relative;flex:none}
.on{color:#8a8a8a}.on .bx{border-color:#8a8a8a}.on .bx:after{content:"";position:absolute;left:17px;top:3px;width:17px;height:34px;border:solid #8a8a8a;border-width:0 7px 7px 0;transform:rotate(42deg)}`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1080, height: 1350 } });
  for (let i = 0; i < cards.length; i++) {
    const f = `${dir}/.tmp.html`;
    fs.writeFileSync(f, `<meta charset=utf8><style>${css}</style>${cards[i]}<div class=brand>${brand}</div>`);
    await p.goto('file://' + f); await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: `${dir}/01_${String(i + 1).padStart(2, '0')}.jpg`, quality: 95, type: 'jpeg' }); fs.unlinkSync(f);
  }
  await b.close(); console.log(cards.length + '장');
})();
