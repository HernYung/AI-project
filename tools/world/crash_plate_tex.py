# 뜯긴 외판 그림을 그을리고 긁힌 철판으로 고친다. 원본(게임 폴더)을 읽어 plate/에 새로 쓴다
import numpy as np, scipy.ndimage as ni; from PIL import Image
G='C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/crash/site/export/'; N=2048; rd=lambda n: np.asarray(Image.open(G+n)).astype('f4')/255
C=rd('crash_plate_color.jpg')[...,:3]; Nn=rd('crash_plate_normal.jpg')[...,:3]; M=rd('crash_plate_mask.png'); ok=ni.binary_opening(C.sum(2)>.06,iterations=2); lin=lambda c: np.where(c<.04045,c/12.92,((c+.055)/1.055)**2.4); sm=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
r=np.random.default_rng(5)
def nz(s):
    a=ni.gaussian_filter(r.normal(size=(N,N)).astype('f4'),s,mode='wrap'); return a/a.std()
def fr(s): return (nz(s)+.6*nz(s/2)+.35*nz(s/4)+.2*nz(s/8))/1.23
col=lin(C); d=ni.distance_transform_edt(ok); big,mid,fine=fr(70),fr(22),nz(1.2); yy,xx=np.mgrid[0:N,0:N].astype('f4')
# 판 이음: 칸마다 어긋난 큰 판, 이음 따라 볼트
wx=xx+5*nz(60); wy=yy+5*nz(60); row=np.floor(wy/150); ox=wx+90*(row%2); lx=np.abs((ox%236)-118); ly=np.abs((wy%150)-75); seam=np.maximum(sm(2.6,.8,118-lx),sm(2.6,.8,75-ly)); near=np.minimum(118-lx,75-ly)
bolt=np.zeros((N,N),'f4'); a=(118-lx>8)&(118-lx<15); b=(75-ly>8)&(75-ly<15); bolt=np.maximum(a*sm(4.6,2.6,np.hypot(118-lx-11.5,(wy%25)-12.5)),b*sm(4.6,2.6,np.hypot(75-ly-11.5,(ox%25)-12.5)))
tone=1+.16*r.normal(size=4096)[(np.floor(ox/236)*37+row*101).astype(int)%4096]
streak=ni.gaussian_filter(r.normal(size=(N,N)).astype('f4'),(.7,26)); streak/=streak.std(); scr=sm(1.9,2.7,streak)*sm(-.2,.9,mid)
soot=np.clip(sm(-.85,.75,big+.35*mid+1.5*sm(90,8,d)),0,1); rim=sm(9,3,d)*sm(-1.1,.3,nz(4)); chip=sm(.75,1.0,mid+.35*nz(3)+.5*sm(30,4,d)+.25*sm(14,3,near))*(1-.3*soot)
lum=col.mean(2,keepdims=True); col=lum*.55+col*.45                                   # 본래 무늬(뚜껑, 배관)는 남긴다
base=np.clip(col*np.array([.62,.60,.56]),.010,.058)*tone[...,None]
rust=np.array([.085,.036,.016])*(1+.5*mid[...,None]*.6); steel=np.array([.20,.19,.18]); out=base*(1-.35*sm(16,2,near))[...,None]
out=out*(1-chip[...,None])+np.where((nz(9)>.1)[...,None],rust,np.array([.034,.032,.030]))*chip[...,None]
out=out*(1-.88*soot[...,None])+np.array([.0085,.0078,.0072])*.88*soot[...,None]
bare=np.clip(np.maximum(rim*.8,scr*.75),0,1)*(1-.35*soot); out=out*(1-bare[...,None])+steel*bare[...,None]
dust=sm(.5,1.6,fr(40))*.30*(1-bare); out=out*(1-dust[...,None])+np.array([.085,.054,.031])*dust[...,None]
out=out*(1-.75*seam[...,None])*(1-.25*(bolt[...,None]<0)); out=np.clip(out*(1+.10*fine[...,None]),0.004,.4); out[~ok]=0
idx=ni.distance_transform_edt(~ok,return_distances=False,return_indices=True); out=out[idx[0],idx[1]]; srgb=np.where(out<.0031308,out*12.92,1.055*out**(1/2.4)-.055)
h=-2.6*seam+1.5*bolt-1.1*ni.gaussian_filter(chip,1)+2.2*fr(26)*sm(-.6,.8,big)+.9*nz(7)-.8*scr+.10*fine; h=ni.gaussian_filter(h,.8); gy,gx=np.gradient(h); n0=Nn*2-1; n0[~ok]=(0,0,1); n0=n0+np.dstack([-gx*.55,gy*.55,0*gx]); n0/=np.linalg.norm(n0,axis=2,keepdims=True); n0=n0[idx[0],idx[1]]
sm_=np.clip(.26-.16*soot+.34*bare+.05*mid-.10*dust,.04,.62); met=np.clip(.12+.85*bare+.1*chip*(1-soot),0,1)
Image.fromarray((np.clip(srgb,0,1)*255).astype('u1')).save('plate/crash_plate_color.jpg',quality=93); Image.fromarray(((n0*.5+.5).clip(0,1)*255).astype('u1')).save('plate/crash_plate_normal.jpg',quality=93)
k=np.dstack([met,np.clip(1-.5*seam,0,1),0*met,sm_]); Image.fromarray((k*255).astype('u1')).save('plate/crash_plate_mask.png')
print('밝기 평균 전/후',lin(C)[ok].mean(0).round(3),out[ok].mean(0).round(3)); Image.fromarray((np.clip(srgb,0,1)*255).astype('u1')).resize((1000,1000)).save('fv/pc2.jpg')
