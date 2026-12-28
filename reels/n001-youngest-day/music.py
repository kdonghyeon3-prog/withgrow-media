"""n001 배경 소리: 낮은 음 + 시계 + 성냥 + 한 방 + 불 꺼짐 + 잠금 딸깍. 직접 만든 소리라 저작권 없음."""
import numpy as np, wave
from scipy.signal import butter, sosfilt, fftconvolve
SR=48000; rng=np.random.default_rng(7)
def bp(x,lo,hi,o=2): return sosfilt(butter(o,[lo,hi],'band',fs=SR,output='sos'),x)
def lp(x,f,o=2): return sosfilt(butter(o,f,'low',fs=SR,output='sos'),x)
def make(D,K,path):
    n=int(D*SR);t=np.arange(n)/SR;L=np.zeros(n);Rr=np.zeros(n)
    def add(at,x,g=1,pan=0):
        i=int(at*SR)
        if i<0: x=x[-i:];i=0
        m=min(len(x),n-i)
        if m>0: L[i:i+m]+=x[:m]*g*(1-max(pan,0));Rr[i:i+m]+=x[:m]*g*(1+min(pan,0))
    # 낮게 깔리는 음 (레 단조). 휴대폰 스피커에서도 들리게 배음을 넣음
    def pad(fs,g):
        o=[]
        for s in (-1,1):
            y=sum(a*np.tanh(1.6*np.sin(2*np.pi*f*(1+s*.0018)*t+k*1.3+s)) for k,(f,a) in enumerate(fs))
            o.append(lp(y,1500)*(.8+.2*np.sin(2*np.pi*.17*t+s)))
        return o[0]*g,o[1]*g
    a=pad([(36.71,.8),(73.42,1),(110,.55),(146.83,.5),(220,.55),(293.66,.45),(349.23,.32)],.06)
    b=pad([(29.14,.8),(58.27,1),(116.54,.6),(146.83,.5),(233.08,.55),(293.66,.45),(349.23,.36)],.06)
    x=np.interp(t,[0,K['tom']-.4,K['tom']+.4,K['fig2']-.2,K['fig2']+.3,D],[0,0,1,1,0,0])
    env=np.interp(t,[0,.25,K['today'],K['hit']-.05,K['hit']+.1,K['tom'],K['out'],K['out']+.3,K['fig2'],K['off'],K['off']+.03,D],[.55,.8,.85,1.25,1.6,1.1,1.1,.45,.75,1.15,0,0])
    L+=(a[0]*(1-x)+b[0]*x)*env;Rr+=(a[1]*(1-x)+b[1]*x)*env
    def note(f,d=3.2):
        u=np.arange(int(d*SR))/SR
        return sum((1/h**1.5)*np.sin(2*np.pi*f*h*(1+.0004*h*h)*u)*np.exp(-u*(1.1+.6*h)) for h in range(1,9))*(1-np.exp(-u*250))
    for at,f,g in K['notes']: add(at,note(f)+.55*note(f*2)+.25*note(f*3),g*1.25,.2 if f>200 else -.1)
    def tick(f): 
        u=np.arange(int(.06*SR))/SR;return (np.sin(2*np.pi*f*u)+.6*bp(rng.standard_normal(len(u)),1800,6000))*np.exp(-u*110)
    for i,at in enumerate(np.arange(.15,K['hit']-.2,.5)): add(at,tick(1500 if i%2 else 1900),.045+.02*at/K['hit'],.35 if i%2 else -.35)
    def heart():
        u=np.arange(int(.3*SR))/SR;h=np.sin(2*np.pi*(52*u+18*(1-np.exp(-u*30))/30*2))*np.exp(-u*16);h=np.tanh(2.2*h)*.8+.35*np.sin(2*np.pi*130*u)*np.exp(-u*24)
        y=np.zeros(int(.6*SR));y[:len(h)]+=h;y[int(.22*SR):int(.22*SR)+len(h)]+=.7*h;return y
    for at in np.arange(K['tom']+.05,K['out']-.3,.95): add(at,heart(),.22)
    for at in (K['fig2']+.05,K['fig2']+.8): add(at,heart(),.26)
    def boom(d=2.6,g=1):
        u=np.arange(int(d*SR))/SR;f=42+75*np.exp(-u*14)
        s=np.tanh(3*np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-u*2.2));c=lp(rng.standard_normal(len(u)),900)*np.exp(-u*9)*1.2
        return (s*.62+c*1.5+.55*np.tanh(2*np.sin(2*np.pi*np.cumsum(150+160*np.exp(-u*22))/SR))*np.exp(-u*5.5))*g
    def riser(d):
        u=np.arange(int(d*SR))/SR;p=u/d;return bp(rng.standard_normal(len(u)),300,3800)*p**3*.8+np.sin(2*np.pi*np.cumsum(90+200*p**2)/SR)*p**3*.35
    d=K['hit']-K['strike'];add(K['strike'],riser(d),.26);add(K['hit'],boom(),.42)
    # 성냥: 긋는 소리 → 확 붙는 소리
    u=np.arange(int(.30*SR))/SR;add(K['strike']-.25,bp(rng.standard_normal(len(u)),2200,9000)*np.interp(u,[0,.05,.2,.3],[0,1,.7,0])*(.6+.4*rng.random(len(u))),.16)
    u=np.arange(int(1.3*SR))/SR;add(K['strike'],bp(rng.standard_normal(len(u)),500,5200)*(1-np.exp(-u*60))*np.exp(-u*3.4),.30)
    # 불 꺼짐: 훅
    u=np.arange(int(.9*SR))/SR;add(K['out']-.06,bp(rng.standard_normal(len(u)),180,1500)*(1-np.exp(-u*50))*np.exp(-u*6),.45);add(K['out'],boom(1.4),.16)
    # 화면 꺼짐: 휴대폰 잠금 딸깍
    for dt,g in ((0,.55),(.055,.38)):
        u=np.arange(int(.05*SR))/SR;add(K['off']+dt,(np.sin(2*np.pi*2300*u)*.5+bp(rng.standard_normal(len(u)),1200,7500))*np.exp(-u*170),g)
    y=np.stack([L,Rr],1)
    ir=rng.standard_normal((int(1.8*SR),2))*np.exp(-np.arange(int(1.8*SR))/SR*3.6)[:,None];ir=np.stack([lp(ir[:,k],2600) for k in (0,1)],1);ir/=np.sqrt((ir**2).sum(0))
    w=np.stack([fftconvolve(y[:,k],ir[:,k])[:n] for k in (0,1)],1)
    w*=np.interp(t,[0,K['off'],K['off']+.12,D],[1,1,0,0])[:,None]
    y=y+.28*w
    last=np.zeros(n);bb=boom(1.6);i=int(K['go']*SR);m=min(len(bb),n-i);last[i:i+m]=bb[:m];y+=last[:,None]*.40
    y*=np.interp(t,[0,.03,D-.06,D],[0,1,1,0])[:,None]
    y=np.stack([sosfilt(butter(2,32,'high',fs=SR,output='sos'),y[:,k]) for k in (0,1)],1)
    y=np.tanh(y*1.1)
    w=wave.open(path,'wb');w.setparams((2,2,SR,0,'NONE',''));w.writeframes((y*.9*32767).astype('<i2').tobytes());w.close();return y
