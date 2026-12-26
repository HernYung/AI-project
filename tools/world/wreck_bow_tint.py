"""앞머리 짐과 천의 색 한 장(사용: python wreck_bow_tint.py 저장할곳/bow_tint_color.jpg, 1024): 4 x 2칸. 칠한 금속 넷, 천 둘, 주황 띠, 고무."""
import numpy as np
from PIL import Image, ImageFilter
r=np.random.default_rng(3); n=256; H=512
def noise(s,h=H,w=n):
    a=Image.fromarray((r.random((max(2,h//s),max(2,w//s)))*255).astype(np.uint8)).resize((w,h),Image.BICUBIC); return np.asarray(a)/255.
def fbm(): return noise(128)*.45+noise(48)*.3+noise(16)*.15+noise(5)*.10
y,x=np.mgrid[0:H,0:n]
def paint(c,p=.62):
    c=np.array(c,float); f=fbm(); a=c*(.72+.55*f)[...,None]; ed=np.minimum.reduce([x,n-1-x,y,H-1-y]); k=fbm()+.28*np.exp(-ed/9.); ch=np.clip((k-p)*14,0,1)[...,None]; a=a*(1-ch)+np.array([105,101,94])*(.6+.6*noise(4))[...,None]*ch; im=np.zeros((H,n))
    for _ in range(26):
        X,Y=r.integers(0,n),r.integers(0,H); an=r.uniform(-.5,.5); L=int(r.integers(12,70)); t=np.arange(L); u=(X+t*np.cos(an)).astype(int)%n; v=(Y+t*np.sin(an)).astype(int)%H; im[v,u]=r.uniform(.3,.8)
    a=a*(1-im[...,None])+np.array([140,134,122])*im[...,None]; dr=np.clip(noise(40)-.55,0,1)*1.3; return a*(1-.5*dr[...,None])
def cloth(c):
    c=np.array(c,float); w=.82+.18*((x//2+y//2)%2)+.06*np.sin(x*1.6); f=.7+.6*fbm(); a=c*(w*f)[...,None]; st=(np.abs(x-20)<1)|(np.abs(x-235)<1); a[st&(y%8<5)]=c*1.35; return a
stripe=paint((178,92,30)); k=((x+y)//42)%2==0; stripe[k]=(np.array([30,29,27])*(.7+.6*fbm())[...,None])[k]
C=[paint((158,108,38)),paint((62,88,104)),paint((142,52,34)),paint((168,162,144)),cloth((150,126,88)),cloth((70,100,98)),stripe,paint((190,98,34),.58)]
S=np.zeros((1024,1024,3))
for i,c in enumerate(C): S[(i//4)*H:(i//4+1)*H,(i%4)*n:(i%4+1)*n]=c
Image.fromarray(S.clip(0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.5)).save(__import__("sys").argv[1],quality=90)
