"""n001 두 번째 녹화: 옆 보는 부분만 자르고 자막만. 색 보정·효과·브금 없음. python3 -I cut.py <원본.mp4> <raw.wav> <결과.mp4>"""
import subprocess,sys,os
from PIL import Image,ImageDraw,ImageFont,ImageFilter
R=os.environ.get('WG','/home/user/withgrow-media');F,RAW,OUT=sys.argv[1:4]
S=[(4.2,7.0333),(8.1667,10.6667),(11.8333,14.9667),(15.7,17.1667),(18.2667,21.0333)]
Q=[];o=0
for a,b in S: Q.append((a,b,o));o+=b-a
D=o
T=lambda s:next(o+max(s-a,0) for a,b,o in Q if s<=b)
CAP=[(4.2,'지금 20대, 30대라면',0),(5.86,'이것만 기억하세요',0),(8.17,'다들 “나중에 해야지”',0),(9.52,'“나중에 해야지” 하잖아요',0),(11.85,'근데 그 나중엔',0),(13.0,'지금보다 더',0),(13.97,'나이 들어 있어요',0),(15.82,'오늘이 제일 젊어요',1),(18.32,'그러니까',0),(19.05,'폰 끄고',0),(19.7,'지금 바로 시작하세요',0)]
ts=[T(c[0]) for c in CAP]+[D+1];inp=[];fc='';n=len(S)
for i,(a,b) in enumerate(S): fc+=f'[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];[1:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={b-a-.04}:d=0.04[a{i}];'
fc+=''.join(f'[v{i}][a{i}]' for i in range(n))+f'concat=n={n}:v=1:a=1[v][a];[v]fps=30,scale=1080:1920:flags=lanczos[b0]'
for i,(_,t,big) in enumerate(CAP):
    f=ImageFont.truetype(f'{R}/assets/fonts/Paperlogy-{"8ExtraBold" if big else "7Bold"}.ttf',118 if big else 78)
    im=Image.new('L',(1080,300),0);ImageDraw.Draw(im).text((540,150),t,font=f,fill=255,anchor='mm')
    sh=im.filter(ImageFilter.GaussianBlur(9)).point(lambda v:min(255,int(v*.95)))
    p=Image.new('RGBA',(1080,300),(0,0,0,0));p.putalpha(sh);p.alpha_composite(Image.merge('RGBA',[Image.new('L',(1080,300),255)]*3+[im]));p.save(f'cap{i}.png')
    inp+=['-i',f'cap{i}.png'];fc+=f";[b{i}][{i+2}:v]overlay=0:1090:enable='gte(t,{ts[i]-.017:.3f})*lt(t,{ts[i+1]-.017:.3f})'[b{i+1}]"
subprocess.run(['ffmpeg','-v','error','-y','-i',RAW,'-af',f'highpass=f=60,arnndn=m={R}/assets/audio/rnnoise-cb.rnnn:mix=0.35','-ar','48000','nat.wav'],check=True)
subprocess.run(['ffmpeg','-v','error','-y','-i',F,'-i','nat.wav',*inp,'-filter_complex',fc,'-map',f'[b{len(CAP)}]','-map','[a]','-c:v','libx264','-preset','fast','-crf','16','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','pcm_s16le','c.mov'],check=True)
e=subprocess.run(['ffmpeg','-hide_banner','-i','c.mov','-vn','-af','ebur128','-f','null','-'],capture_output=True,text=True).stderr;g=-15.5-float(e.rsplit('I:',1)[1].split()[0])
subprocess.run(['ffmpeg','-v','error','-y','-i','c.mov','-c:v','copy','-af',f'volume={g}dB,alimiter=limit=0.84:attack=4:release=80:level=disabled,aresample=48000','-c:a','aac','-b:a','256k','-movflags','+faststart',OUT],check=True)
print(round(D,2),'gain',round(g,1),[round(t,2) for t in ts])
