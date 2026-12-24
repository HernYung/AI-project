# 판근 나무 껍질(2m 한 장)과 이끼(1m 한 장). 모두 상하좌우로 이어진다. A = 높이
# 사용: python buttress_tex.py 폴더 → 폴더/trunk_{color,normal}.png, moss_{color,normal}.png (게임에는 _atlas/flora_trunk_*, flora_moss_*로 넣는다)
import sys,numpy as np
from flora_kit import *
from PIL import Image
O=sys.argv[1].replace('\\','/').rstrip('/')+'/'; n=2048; N=lambda s,b=2.,ax=1.,ay=1.,k=0: noise(n,n,s,b,ax,ay,700+k)
G=lambda a,s: nd.gaussian_filter(a,s,mode='wrap')
# --- 껍질: 잔 세로 틈(끊어짐), 가로 잔주름, 숨구멍, 얕게 들뜬 조각, 연한 지의류
big=N(700,2.4,k=1); mid=N(180,2.2,k=2); fine=N(7,1.2,k=3)
c1=N(46,1.9,1,6,4); c2=N(20,1.7,1,5,5); brk=sm(-.35,.75,N(230,2.,1,1.6,6)); brk2=sm(-.2,.9,N(120,2.,k=7))
ridge=N(38,1.9,1,5,20); crack=np.exp(-((c1+.12*mid)/.15)**2)*sm(-.9,.5,N(230,2.,1,1.6,6)); hair=np.exp(-(c2/.16)**2)*sm(-.9,.7,N(120,2.,k=7))
wr=N(26,1.8,4.5,1,8); crease=np.exp(-(N(60,2.,5,1,9)/.07)**2)*sm(.7,1.5,N(260,2.,k=10))
d,_,q=worley(n,n,5200,2.2,.8,.05,71); pore=sm(7,2.5,d)*(q>.45)*sm(-.6,.8,mid)
flake=sm(.30,.42,N(90,2.1,1,3.2,11)+.22*N(24,1.8,k=12)); edge=np.clip(flake-G(flake,5),0,1)
H=.55-.42*crack-.16*hair-.14*crease+.012*wr+.085*ridge+.10*pore+.10*flake+.05*mid+.025*fine
li=sm(.85,1.15,N(130,2.0,k=13)+.42*N(30,1.7,k=14)+.18*N(8,1.4,k=15))*sm(-.3,.7,N(520,2.4,k=16)); H=H+.035*li*(1+.5*N(9,1.4,k=17))
col=mix(C(92,78,64),C(126,110,92),np.clip(.5+.26*big+.16*mid,0,1)); col=mix(col,C(108,84,64),flake*.45); col=mix(col,C(84,86,70),sm(.2,1.7,N(420,2.4,1,2.2,18))*.5)
col=col*(1+.018*wr[...,None]+.09*ridge[...,None]+.05*fine[...,None]); col=mix(col,C(148,132,110),pore*.45); col=mix(col,mix(C(132,136,118),C(156,155,138),np.clip(.5+.4*N(12,1.5,k=19),0,1)),li*.6)
dark=np.clip(.80*crack+.42*hair+.35*crease,0,1); col=mix(col,C(48,38,32),dark*.8); ao=ao_of(H.astype('f4'),1.0); col=np.clip(col*(.72+.28*ao[...,None]),0,1)
nor=normal_of(G(H.astype('f4'),.7),17); h=(H-H.min())/(H.max()-H.min())
Image.fromarray(u8(np.dstack([col,h]))).save(O+'trunk_color.png'); Image.fromarray(u8(nor*.5+.5)).save(O+'trunk_normal.png')
# --- 이끼: 잔 덤불이 겹친 방석
n=1024; N=lambda s,b=2.,ax=1.,ay=1.,k=0: noise(n,n,s,b,ax,ay,900+k); d,_,q=worley(n,n,2600,1,1,.25,91); d2,_,q2=worley(n,n,12000,1,1,.1,92); tu=sm(15,1,d)*(.6+.4*q); ti=sm(6.5,.5,d2)*(.5+.5*q2)
H=.35*tu+.42*ti+.16*N(150,2.2,k=1)+.05*N(6,1.2,k=2); h=(H-H.min())/(H.max()-H.min()); a=np.clip((h-.25)/.55,0,1); col=mix(C(36,40,23),mix(C(78,86,42),C(108,110,60),q2),a); col=mix(col,C(108,92,50),sm(.6,1.6,N(180,2.2,k=3))*.4); col=np.clip(col*(1+.05*N(4,1.,k=4)[...,None]),0,1)
Image.fromarray(u8(np.dstack([col,h]))).save(O+'moss_color.png'); Image.fromarray(u8(normal_of(H.astype('f4'),9)*.5+.5)).save(O+'moss_normal.png')
o=Image.new('RGB',(1500,500)); o.paste(Image.open(O+'trunk_color.png').convert('RGB').resize((500,500)),(0,0)); o.paste(Image.open(O+'trunk_color.png').convert('RGB').crop((0,0,700,700)).resize((500,500)),(500,0)); o.paste(Image.open(O+'moss_color.png').convert('RGB').crop((0,0,600,600)).resize((500,500)),(1000,0)); o.save(O+'tex.jpg',quality=92); print('ok')
