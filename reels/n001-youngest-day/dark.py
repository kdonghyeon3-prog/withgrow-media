"""방만 어둡게: 사람은 원본 픽셀 그대로, 배경은 노출만 낮춤 (색 바꿈·얼굴 조명 없음)"""
import cv2,numpy as np
ST=[4,122,288,450,533]
xs=np.linspace(0,1,256,dtype=np.float32)
def curve(k):                       # 사진 노출을 낮춘 것처럼: 선형 빛에서 k배, 밝은 창문은 눌러 줌
    lin=xs**2.2*k;return (lin/(1+1.1*lin))**(1/2.2)
E=lambda n:cv2.getStructuringElement(2,(n,n))
def fill(im,w,sg,wide=True):                  # w가 1인 곳의 색을 옆으로 번지게 해서 빈 곳을 채움
    h=cv2.resize(im*w[...,None],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA);v=cv2.resize(w,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
    a=cv2.GaussianBlur(h,(0,0),sg);b=cv2.GaussianBlur(v,(0,0),sg)
    if not wide:
        t=np.clip(b*25-1.5,0,1)[...,None];o=(a/(b+1e-4)[...,None])*t+cv2.resize(im,(b.shape[1],b.shape[0]),interpolation=cv2.INTER_AREA)*(1-t)
        return cv2.resize(o,(im.shape[1],im.shape[0]),interpolation=cv2.INTER_LINEAR)
    a2=cv2.GaussianBlur(h,(0,0),sg*4);b2=cv2.GaussianBlur(v,(0,0),sg*4)
    t=np.clip(b*20,0,1)[...,None];o=(a/(b+1e-4)[...,None])*t+(a2/(b2+1e-4)[...,None])*(1-t)
    return cv2.resize(o,(im.shape[1],im.shape[0]),interpolation=cv2.INTER_LINEAR)
def dark(im,a,f,lut):
    """경계 픽셀은 안쪽 사람 색·바깥쪽 방 색을 따로 채운 뒤 합침 (검은 테두리·밝은 테두리 없음)"""
    I=im.astype(np.float32)/255;A=np.clip((a.astype(np.float32)/255-.06)/.90,0,1)
    core=cv2.erode((A>.97).astype(np.float32),E(9));core_s=cv2.GaussianBlur(core,(0,0),1.6)[...,None]
    out=1-cv2.dilate((A>.02).astype(np.float32),E(13));near=cv2.dilate(cv2.morphologyEx(core,cv2.MORPH_OPEN,E(31)),E(35));out_s=cv2.GaussianBlur(np.maximum(out,1-near),(0,0),2.5)[...,None]
    fg=I*core_s+np.minimum(fill(I,core,3,False),1)*(1-core_s)
    bg=I*out_s+fill(I,out,7)*(1-out_s)
    x=np.clip(bg,0,1)*255;lo=x.astype(np.uint8);fr=x-lo;bg=lut[lo]*(1-fr)+lut[np.minimum(lo+1,255)]*fr
    A=cv2.GaussianBlur(cv2.erode(A,E(3)),(0,0),1.1)[...,None]
    return fg*A+bg*(1-A)
