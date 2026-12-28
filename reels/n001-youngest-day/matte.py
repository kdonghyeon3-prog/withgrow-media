import onnxruntime as o,cv2,numpy as np,sys
so=o.SessionOptions();so.intra_op_num_threads=1;cv2.setNumThreads(1)
s=o.InferenceSession('../n001/rvm/rvm.onnx',so);k,a,b=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
c=cv2.VideoCapture('cfr.mp4');st=max(a-12,0);c.set(1,st);r=[np.zeros((1,1,1,1),np.float32)]*4
vw=lambda n:cv2.VideoWriter(n,cv2.VideoWriter_fourcc(*'MJPG'),30,(1080,1920))
A,G=vw(f'a{k}.avi'),vw(f'f{k}.avi');[w.set(cv2.VIDEOWRITER_PROP_QUALITY,98) for w in (A,G)]
for n in range(st,b):
    im=c.read()[1];x=im[:,:,::-1].transpose(2,0,1)[None].astype(np.float32)/255
    f,p,*r=s.run(None,{'src':x,'r1i':r[0],'r2i':r[1],'r3i':r[2],'r4i':r[3],'downsample_ratio':np.array([.3],np.float32)})
    if n>=a: A.write(cv2.merge([(p[0,0]*255).astype(np.uint8)]*3));G.write((f[0].transpose(1,2,0)[:,:,::-1]*255).clip(0,255).astype(np.uint8))
print(k,'ok',flush=True)
