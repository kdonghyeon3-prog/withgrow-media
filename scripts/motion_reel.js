// 움직이는 그래픽 릴스 (H님, 2026-12-22). node scripts/motion_reel.js <폴더>
// <폴더>/motion.html 안에서 window.DUR(초), window.TICKS([[초, 세기],...]), window.R(t) 를 정의 → <폴더>/reel.mp4 (1080x1920, 30fps, 음악+틱 소리)
// 목소리: <폴더>/voice.json 이 있으면 scripts/voice.py 로 읽고, window.V=[[시작,끝],...] 를 motion.html 에서 쓸 수 있음(화면을 말에 맞춤)
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), { spawn, execFileSync } = require('child_process');
const dir = path.resolve(process.argv[2]), root = path.join(__dirname, '..'), FPS = 30;
const ff = [[400, '4Regular'], [500, '5Medium'], [600, '6SemiBold'], [700, '7Bold'], [800, '8ExtraBold']]
  .map(([w, n]) => `@font-face{font-family:P;font-weight:${w};src:url(file://${root}/assets/fonts/Paperlogy-${n}.ttf)}`).join('');
const css = `${ff}*{box-sizing:border-box;margin:0}body{width:1080px;height:1920px;background:#000;color:#fff;font-family:P;letter-spacing:-.02em;word-break:keep-all;position:relative;overflow:hidden}
u{text-decoration-thickness:.065em;text-underline-offset:.17em}.a{position:absolute}.T{position:absolute;left:60px;right:60px;text-align:center;font-weight:800;line-height:1.32}
.brand{position:absolute;left:0;right:0;top:1500px;text-align:center;font-size:54px;font-weight:700}.brand span{font-size:39px;font-weight:400;color:#a5a5a5;margin-left:14px}`;
const lib = `const $=q=>document.querySelector(q),cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),ease=x=>1-Math.pow(1-cl(x),3),show=(q,v)=>{$(q).style.opacity=v};`;
(async () => {
  const voiced = fs.existsSync(`${dir}/voice.json`);
  if (voiced) execFileSync('python3', ['-I', `${__dirname}/voice.py`, dir], { stdio: 'inherit' });
  const V = voiced ? fs.readFileSync(`${dir}/voice_times.json`) : '[]';
  const f = `${dir}/.tmp.html`;
  fs.writeFileSync(f, `<meta charset=utf8><style>${css}</style><script>${lib}window.V=${V}</script>${fs.readFileSync(dir + '/motion.html')}<div class=brand>withgrow<span>위드그로우</span></div>`);
  const b = await chromium.launch(), W = 4, pages = await Promise.all([...Array(W)].map(async () => {
    const q = await b.newPage({ viewport: { width: 1080, height: 1920 } });
    await q.goto('file://' + f); await q.evaluate(() => document.fonts.ready); return q;
  })), p = pages[0];
  const [D, K] = await p.evaluate(() => [window.DUR, window.TICKS || []]);
  const ff1 = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', FPS, '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p', `${dir}/.v.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let i = 0; i < D * FPS; i += W) { // 4장씩 동시에 (R(t)는 t만으로 화면이 정해져야 함)
    const bufs = await Promise.all(pages.map(async (q, j) => {
      if (i + j >= D * FPS) return null;
      await q.evaluate(t => window.R(t), (i + j) / FPS);
      return q.screenshot({ type: 'jpeg', quality: 93 });
    }));
    for (const x of bufs) if (x && !ff1.stdin.write(x)) await new Promise(r => ff1.stdin.once('drain', r));
  }
  ff1.stdin.end(); await new Promise(r => ff1.on('close', r)); await b.close();
  // 짧은 '틱' 소리: 44.1kHz mono
  const n = Math.ceil(D * 44100), a = new Float32Array(n);
  for (const [t, v] of K) for (let j = 0, s = Math.floor(t * 44100); j < 3000 && s + j < n; j++)
    a[s + j] += v * Math.exp(-j / 420) * Math.sin(2 * Math.PI * (v > .5 ? 170 : 900) * j / 44100);
  fs.writeFileSync(`${dir}/.t.raw`, Buffer.from(a.map(x => Math.max(-1, Math.min(1, x))).buffer));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', `${dir}/.v.mp4`, '-ss', '4', '-i', `${root}/assets/music/solemn.wav`, '-f', 'f32le', '-ar', '44100', '-ac', '1', '-i', `${dir}/.t.raw`,
    ...(voiced ? ['-i', `${dir}/voice.wav`] : []),
    '-filter_complex', `[1:a]volume=${voiced ? 0.24 : 0.75},afade=t=in:d=0.3,afade=t=out:st=${D - 1.2}:d=1.2[m];[2:a]volume=${voiced ? 0.45 : 0.8}[k];${voiced ? '[3:a]volume=1.3,apad[v];[m][k][v]amix=3' : '[m][k]amix=2'}:normalize=0,alimiter=limit=0.8:level=disabled[o]`, '-map', '0:v', '-map', '[o]', '-t', String(D), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', `${dir}/reel.mp4`]);
  for (const x of ['.v.mp4', '.t.raw', '.tmp.html']) fs.unlinkSync(`${dir}/${x}`);
  console.log(dir.split('/').pop(), D + '초');
})();
