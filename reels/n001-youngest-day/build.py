"""n001 오늘이 가장 젊은 날 (@makewhatuwant__). python3 -I build.py <소재 폴더> <결과.mp4> [still t1 t2 ...]
소재 폴더 = H님 원본(raw.wav, fgr.avi, alpha.avi: Robust Video Matting으로 사람만 딴 것), st/(Pexels 영상). 원본·얼굴이 보이는 파일은 저장소에 넣지 않음.
화면: 어둠 속 실루엣(얼굴은 빛이 안 닿음) → 성냥 불(오늘) → 작아지는 불(내일) → 꺼지는 불(모레) → 실루엣 → 화면 꺼짐 → 검은 화면."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import subprocess,sys,wave,importlib.util
from multiprocessing import Pool
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(0)
M,OUT=sys.argv[1],sys.argv[2]
HERE=os.path.dirname(os.path.abspath(__file__))
R=os.environ.get('WG','/home/user/withgrow-media');FO=R+'/assets/fonts/Paperlogy-%s.ttf'
BED=-21.5
W,H,FPS,SR=1080,1920,30,48000
# 원본에서 쓰는 말 구간 (시작, 끝, 뒤에 쉬는 시간)
G=[(.66,3.92,.50),(5.64,9.26,.75),(11.12,15.08,.70),(16.00,17.62,.42),(17.93,19.02,.95)]
Q=[];o=0.
for a,b,g in G: Q.append((a,b,o));o+=b-a+g
D=round(o*FPS)/FPS
def T(s):
    for a,b,o in Q:
        if s<=b: return o+max(s-a,0)
K=dict(today=T(5.72),hit=T(8.40),tom=T(11.2),out=T(14.42),fig2=T(16.02)-.12,off=T(17.62)-.02,go=T(18.38))
K['strike']=K['hit']-1.55
K['notes']=[(.02,146.83,.10),(T(2.94),110,.10),(K['today'],174.61,.09),(T(6.6),146.83,.08),(K['hit'],73.42,.22),(K['hit'],220,.07),(K['tom'],116.54,.12),(T(13.16),110,.12),(K['out'],58.27,.16),(K['fig2'],146.83,.12),(T(17.04),174.61,.10)]
C1,C2=T(5.66)-.10,K['tom']-.12;C3=T(13.12)-.06
CAP=[(0,[('지금 보시는 분이','8ExtraBold',128)]),(T(1.60),[('20대','9Black',250)]),(T(1.97),[('30대라면','9Black',220)]),(T(2.92),[('이것만','9Black',250)]),(T(3.32),[('기억하세요','8ExtraBold',160)]),(T(3.92)+.1,None),
 (T(5.70),[('오늘이','9Black',250)]),(T(6.26),[('여러분 인생에서','7Bold',104)]),(T(7.10),[('도전할 수 있는','7Bold',116)]),(T(7.86),[('가장','8ExtraBold',150)]),(K['hit'],[('젊은 날','9Black',290)]),(T(9.26)+.45,None),
 (T(11.18),[('내일은','8ExtraBold',190)]),(T(11.60),[('오늘보다','7Bold',120)]),(T(12.06),[('더 늙게 되고','8ExtraBold',160)]),(T(13.12),[('모레는','8ExtraBold',190)]),(T(13.66),[('내일보다','7Bold',120)]),(T(14.16),[('더 늙게 돼요','8ExtraBold',160)]),(T(15.08)+.25,None),
 (T(16.05),[('이 영상 보고','7Bold',120)]),(T(17.02),[('폰 끄고','9Black',240)]),(K['off'],None),(T(17.95),[('바로','9Black',250)]),(K['go'],[('바로','8ExtraBold',120),('도전하세요','9Black',208)])]
_t={}
def word(s,w,z):
    k=(s,w,z)
    if k not in _t:
        f=ImageFont.truetype(FO%w,z);n=int(f.getlength(s));im=Image.new('L',(n+120,int(z*1.3)+120),0)
        ImageDraw.Draw(im).text((60,60),s,font=f,fill=255);a=np.asarray(im).astype(np.float32)/255
        ys=np.where(a.max(1)>.3)[0];a=a[ys[0]-60:ys[-1]+60];_t[k]=a
    return _t[k]
def addtext(fr,lines,q,big,dark):
    """글씨: 살짝 크게 들어와 자리 잡음 + 옅은 빛 번짐"""
    p=1-(1-min(q/.13,1))**3;z=1+(.16 if big else .05)*(1-p)+.012*q;al=min(.35+.65*p,1)
    A=[word(*l) for l in lines];hs=[a.shape[0]-120 for a in A];gap=44;tot=sum(hs)+gap*(len(A)-1);y=930-tot/2
    L=np.zeros((H,W),np.float32)
    for a,h in zip(A,hs):
        s=min(z,(W-110)/(a.shape[1]-120)*1.0) if (a.shape[1]-120)*z>W-110 else z
        cx,cy=W/2,930+(y+h/2-930)*z
        L=np.maximum(L,cv2.warpAffine(a,np.float32([[s,0,cx-a.shape[1]/2*s],[0,s,cy-a.shape[0]/2*s]]),(W,H),flags=cv2.INTER_LINEAR));y+=h+gap
    s4=cv2.resize(L,(W//4,H//4),interpolation=cv2.INTER_AREA)
    sh=cv2.resize(cv2.GaussianBlur(s4,(0,0),9),(W,H));gl=cv2.resize(cv2.GaussianBlur(s4,(0,0),14),(W,H))
    fr*=(1-np.clip(sh*dark,0,.75)*al)[...,None];fr+=(gl*.10*al)[...,None]
    a=(L*al)[...,None];fr*=1-a;fr+=a*.97
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
def ss(x,a,b): x=np.clip((x-a)/(b-a),0,1);return x*x*(3-2*x)
N1=cv2.resize(cv2.GaussianBlur(np.random.default_rng(3).random((160,240)).astype(np.float32),(0,0),9),(W*2,H*2),interpolation=cv2.INTER_CUBIC);N1=(N1-N1.min())/np.ptp(N1)
def capmask(a,g):
    """모자만 골라냄: 세로줄마다 위에서 내려와 처음 밝은 살이 나오는 곳 = 챙 끝 (곡선으로 맞춤). 그 아래 얼굴은 빛 0"""
    top=int(np.argmax((a[:900]>.5).sum(1)>40));row=np.where(a[top+190]>.5)[0];x0,x1=row[0],row[-1];c,w=(x0+x1)/2,(x1-x0)/2
    X=np.arange(int(c-w*.62),int(c+w*.62),4);sub=(cv2.GaussianBlur(g,(0,0),2)[top+40:top+300][:,X]>.27)
    ok=sub.any(0);X,Y=X[ok],top+40+sub.argmax(0)[ok]
    if len(X)<20: return np.zeros_like(a)
    p=np.polyfit(X,Y,2)
    for _ in range(2):
        d=np.abs(np.polyval(p,X)-Y);k=d<max(np.median(d)*2.5,4);p=np.polyfit(X[k],Y[k],2)
    edge=np.minimum(np.polyval(p,np.arange(W)),top+272).astype(np.float32)[None]
    side=1-ss(np.abs(np.arange(W)-c)/w,.86,1.04).astype(np.float32)[None]
    return (1-ss(yy,edge-9,edge-2))*a*(1-ss(yy,top+150,top+262)*(1-side)).astype(np.float32),np.exp(-((yy-(edge-14))/10)**2)*(yy<edge-3)*a
def figure(cap,src,t,q,mood):
    """어두운 방의 실루엣. 얼굴 자리에는 빛을 0으로 해서 형체만 남김"""
    a=cap('alpha',src)[...,0].astype(np.float32)/255;f=cap('fgr',src).astype(np.float32)/255
    g=(f@np.float32([.3,.59,.11]))
    a=ss(a,.12,.92)
    lit=ss(yy,955,1110)*(1-ss(yy,1500,1720))                       # 턱 아래부터만 빛
    lit*=.45+.55*np.exp(-((xx-470)/430)**2)
    v=np.clip(g*1.25,0,1)**1.35*lit
    rim=np.clip(a-cv2.warpAffine(cv2.GaussianBlur(a,(0,0),5),np.float32([[1,0,-7],[0,1,9]]),(W,H)),0,1)*(1-ss(yy,1250,1600))
    col=v[...,None]*np.float32([.95,.90,.86])*mood[0]
    tilt=np.float32([.62,.78,1.0])
    col+=(rim*.55*mood[1])[...,None]*tilt
    cm=capmask(a,g)
    if isinstance(cm,tuple): col+=((np.clip(g*2.3,0,.5)*cm[0]*(.35+.65*np.exp(-((xx-480)/230)**2))*.62+cm[1]*.05)*mood[1])[...,None]*np.float32([.80,.90,1.0])
    dx,dy=int(60+14*t),int(80+22*t);haze=N1[dy:dy+H,dx:dx+W]
    glow=np.exp(-(((xx-600)/430)**2+((yy-640)/470)**2))*(.45+.75*haze)*.30*mood[1]
    bg=glow[...,None]*tilt
    a3=a[...,None]*(1-ss(yy,1560,1740))[...,None];im=bg*(1-a3)+col*a3
    z=mood[2]+.016*q;cx,cy=560,900
    return cv2.warpAffine(im,np.float32([[z,0,W/2-cx*z],[0,z,930-cy*z]]),(W,H),flags=cv2.INTER_LINEAR)
def band(im,z,fx,fy,px,py,hh,gain,sat,gam=1.,mc=930,lift=.045):
    """밤 장면: 원본의 (fx,fy)를 화면 (px,py)에 놓고, 위아래는 어둠으로 풀림"""
    h,w=im.shape[:2];s=z*hh*2/h
    f=cv2.warpAffine(im,np.float32([[s,0,px-fx*w*s],[0,s,py-fy*h*s]]),(W,H),flags=cv2.INTER_LINEAR).astype(np.float32)/255
    f=np.clip(f-lift,0,1)/(1-lift);f=f**gam;g=f@np.float32([.3,.59,.11]);hi=g[...,None]**7*max(1-gain,0);f=(g[...,None]+(f-g[...,None])*sat)*gain+hi
    return f*(ss(yy,mc-hh-60,mc-hh+230)*(1-ss(yy,mc+hh-230,mc+hh+60)))[...,None]
SEG=lambda t:next((a+(t-o),(a,b,o)) for a,b,o in reversed(Q) if o<=t+1e-6)
def scene(t,cap):
    if t>=K['off']: return np.zeros((H,W,3),np.float32)
    if t<C1:
        src=SEG(t)[0];q=t;fade=1-ss(t,C1-.28,C1-.02)*.9
        return figure(cap,min(src,3.98),t,q,(1.0,1.0,1.04+(.10 if t>=T(2.92) else 0)))*fade
    if t<C2:
        u=t-K['strike'];im=cap('match',2.62+u)
        k=(1.0 if t<K['hit'] else 1.05)+.02*(t-C1)
        w=ss(t,K['strike']-.03,K['strike']+.35);f=band(im,k,.43,.50,W*.5,820,520,.85*(1-w)+.60*w,.15*(1-w)+.92*w,1.12,820,.03)*(np.float32([.72,.88,1.05])*(1-w)+np.float32([1.0,.92,.80])*w)
        return f*(1-.55*ss(t,C2-.5,C2))
    if t<C3:
        q=t-C2;return band(cap('match',6.6+q),1.55+.03*q,.462,.47,W*.5,720,580,.66-.10*q,.85,1.25,850)*np.float32([1.0,.93,.84])
    if t<K['fig2']:
        q=t-C3;im=cap('candle',max(2.17+(t-K['out']),0));return band(im,1.0+.02*q,.47,.45,W*.5,930,600,1.05,.85,1.05,990)*(1-ss(t,K['fig2']-.35,K['fig2']))*ss(yy,392,790)[...,None]
    q=t-K['fig2'];return figure(cap,SEG(max(t,T(16.0)))[0],t,q,(.95,.85,1.17+(.12 if t>=T(17.02) else 0)))*ss(q,-.05,.22)
def frame(t,cap):
    f=scene(t,cap).copy() if t<K['off'] else np.zeros((H,W,3),np.float32)
    e=np.exp(-max(t-K['hit'],0)*9) if t>=K['hit'] else 0          # '젊은 날'에서 번쩍 + 흔들림
    if e>.02:
        f*=1+.9*e;f+=e*np.float32([.16,.10,.04]);r=np.random.default_rng(int(t*30));dx,dy=r.normal(0,11*e,2)
        f=cv2.warpAffine(f,np.float32([[1,0,dx],[0,1,dy]]),(W,H),borderMode=cv2.BORDER_REPLICATE)
    f*=(1-.35*ss(np.hypot((xx-540)/760,(yy-930)/1150),.6,1.15))[...,None]
    i,(at,l)=next((i,c) for i,c in reversed(list(enumerate(CAP))) if c[0]<=t+.034)
    if l: addtext(f,l,max(t-at+.034,0) if i else 1.,max(x[2] for x in l)>=200,.85)
    x=(t-K['off'])                                                 # 화면이 가로줄로 접히며 꺼짐
    if 0<=x<.14:
        p=x/.14;hh=max(2.,(1-p)**2*260);ww=W*(1-p**3*.9)/2
        f[:]=0;f+=(np.exp(-((yy-930)/hh*2)**2)*(np.abs(xx-540)<ww)*(1-p*.6))[...,None]*np.float32([.82,.92,1.])
    if t<K['off'] or 0<=x<.14:
        r=np.random.default_rng(int(t*30)+99);n=cv2.resize(r.normal(0,1,(H//2,W//2)).astype(np.float32),(W,H));f+=(n*.013)[...,None]
    return (np.clip(f,0,1)*255+.5).astype(np.uint8)
def caps():
    V=dict(alpha='alpha.avi',fgr='fgr.avi',match='st/5564526.mp4',candle='st/7034152.mp4');S={}
    def cap(k,t):
        c=S.get(k)
        if not c: v=cv2.VideoCapture(f'{M}/{V[k]}');c=S[k]=[v,-9,None,v.get(5),int(v.get(7))]
        n=min(max(int(round(t*c[3])),0),c[4]-2)
        if n!=c[1]:
            if not c[1]<n<=c[1]+4: c[0].set(1,n);c[1]=n-1
            while c[1]<n:
                ok,im=c[0].read();c[1]+=1
                if ok: c[2]=im[:,:,::-1].copy()
        return c[2]
    return cap
def chunk(a):
    f0,f1,out=a;cv2.setNumThreads(1);cap=caps()
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','fast','-crf','18','-threads','1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',out+'.part.mp4'],stdin=subprocess.PIPE)
    for i in range(f0,f1): p.stdin.write(frame(i/FPS,cap).tobytes())
    p.stdin.close();assert p.wait()==0;os.rename(out+'.part.mp4',out)
def audio():
    s=importlib.util.spec_from_file_location('music',HERE+'/music.py');mu=importlib.util.module_from_spec(s);s.loader.exec_module(mu)
    mu.make(D,K,f'{M}/bed.wav')
    f=wave.open(f'{M}/clean.wav');x=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)/32768;x=x.reshape(-1,f.getnchannels())[:,0]
    v=np.zeros(int(D*SR)+SR)
    lev=[np.sqrt((x[int(a*SR):int(b*SR)]**2).mean()) for a,b,_ in Q];ref=np.median(lev)
    for (a,b,o),l in zip(Q,lev):
        y=x[int(a*SR):int(b*SR)]*np.clip(ref/l,.75,1.35);n=int(.03*SR);y=y.copy();y[:n]*=np.linspace(0,1,n);y[-n*2:]*=np.linspace(1,0,n*2);i=int(o*SR);v[i:i+len(y)]+=y
    v=v[:int(D*SR)];r=np.random.default_rng(5);n=int(1.3*SR);u=np.arange(n)/SR
    from scipy.signal import fftconvolve
    ir=np.stack([mu.bp(r.standard_normal(n)*np.exp(-u*5.5),250,4200) for _ in (0,1)],1);ir/=np.sqrt((ir**2).sum(0))
    send=np.interp(np.arange(len(v))/SR,[0,K['off'],K['off']+.05,D],[.07,.07,.20,.20])*v     # 마지막 말만 울림을 크게
    st=np.stack([v+fftconvolve(send,ir[:,k])[:len(v)] for k in (0,1)],1);st*=.9/abs(st).max()
    w=wave.open(f'{M}/voice.wav','wb');w.setparams((2,2,SR,0,'NONE',''));w.writeframes((st*32767).astype('<i2').tobytes());w.close()
    def lufs(p):
        e=subprocess.run(['ffmpeg','-hide_banner','-i',p,'-af','ebur128','-f','null','-'],capture_output=True,text=True).stderr
        return float(e.rsplit('I:',1)[1].split()[0])
    gv,gb=-15.5-lufs(f'{M}/voice.wav'),BED-lufs(f'{M}/bed.wav')          # 크기만 맞추고 강약은 그대로 둠
    subprocess.run(['ffmpeg','-v','error','-y','-i',f'{M}/voice.wav','-i',f'{M}/bed.wav','-filter_complex',
     f'[0:a]volume={gv:.2f}dB,asplit[v][k];[1:a]volume={gb:.2f}dB[b];[b][k]sidechaincompress=threshold=0.09:ratio=1.8:attack=20:release=240[d];[v][d]amix=2:normalize=0:duration=first,alimiter=limit=0.82:attack=4:release=60:level=disabled,aresample=48000[a]','-map','[a]','-t',str(D),f'{M}/mix.wav'],check=True)
def main():
    if len(sys.argv)>3 and sys.argv[3]=='audio': return audio()
    if len(sys.argv)>3 and sys.argv[3]=='still':
        cap=caps();ims=[]
        for t in map(float,sys.argv[4:]): ims.append(cv2.resize(frame(t,cap),(360,640),interpolation=cv2.INTER_AREA))
        while len(ims)%6: ims.append(np.zeros_like(ims[0]))
        Image.fromarray(np.vstack([np.hstack(ims[i:i+6]) for i in range(0,len(ims),6)])).save(OUT);return
    n=int(round(D*FPS));k=16;c=[n*i//k for i in range(k+1)]
    with Pool(4) as P:
        au=P.apply_async(audio);P.map(chunk,[(c[i],c[i+1],f'{M}/m{i}.mp4') for i in range(k) if not os.path.exists(f'{M}/m{i}.mp4')],chunksize=1);au.get()
    open(f'{M}/m.txt','w').write(''.join(f"file '{M}/m{i}.mp4'\n" for i in range(k)))
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'{M}/m.txt','-i',f'{M}/mix.wav','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',OUT],check=True)
    print('완성',round(D,2),'초',{a:round(b,2) for a,b in K.items() if a!='notes'})
if __name__=='__main__': main()
