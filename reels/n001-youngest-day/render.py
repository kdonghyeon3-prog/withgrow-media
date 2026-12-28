import sys,subprocess;sys.path.insert(0,'.')
from multiprocessing import Pool
from dark import *
cv2.setNumThreads(0);L=curve(.082)
SEG=[(6,84),(123,195),(290,380),(453,503),(534,628)]
def job(x):
    i,f0,f1,s=x;S=[cv2.VideoCapture(p) for p in ('cfr.mp4',f'a{s}.avi',f'f{s}.avi')];S[0].set(1,f0);S[1].set(1,f0-ST[s]);S[2].set(1,f0-ST[s])
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','12','-threads','1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',f'g{i:02d}.mp4'],stdin=subprocess.PIPE)
    for n in range(f0,f1):
        im,a,f=[c.read()[1] for c in S];o=dark(im,a[...,0],f,L)*255+np.random.default_rng(n).random((1920,1080,1),dtype=np.float32)
        p.stdin.write(np.clip(o,0,255).astype(np.uint8).tobytes())
    p.stdin.close();assert p.wait()==0
if __name__=='__main__':
    J=[]
    for s,(a,b) in enumerate(SEG):
        m=max(1,round((b-a)/26))
        for j in range(m): J.append((len(J),a+(b-a)*j//m,a+(b-a)*(j+1)//m,s))
    with Pool(4) as P: P.map(job,J,chunksize=1)
    open('g.txt','w').write(''.join(f"file 'g{j[0]:02d}.mp4'\n" for j in J));subprocess.run('ffmpeg -v error -y -f concat -i g.txt -c copy dark.mp4',shell=True,check=True);print('ok')
