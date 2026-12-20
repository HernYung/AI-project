import numpy as np, sys
for f in sys.argv[1:]:
    d=np.load(f); P=d["P"]; nm=list(d["names"])
    th=P[:,nm.index("thorax")]
    for side in "rl":
        w=P[:,nm.index(side+"wrist")]
        reach=np.linalg.norm(w-th,axis=1); sp=np.r_[0,np.linalg.norm(np.diff(w,axis=0),axis=1)*30]
        pk=[i for i in range(2,len(reach)-2) if reach[i]==reach[i-2:i+3].max() and reach[i]>0.55]
        print(f.split('/')[-1][:20],side,"peaks",[(i,round(reach[i],2),round(sp[max(0,i-3):i].max(),1)) for i in pk][:14])
