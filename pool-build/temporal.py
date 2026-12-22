"""motion-compensated temporal filter: warp +-2 neighbours onto each frame, average where they agree"""
import cv2,numpy as np,os,sys,functools
a,b=int(sys.argv[1]),int(sys.argv[2]); S='/tmp/pool/fin';O='/tmp/pool/tf'; os.makedirs(O,exist_ok=True); cv2.setNumThreads(1)
@functools.lru_cache(8)
def L(i):
    p=f'{S}/{i:04d}.png'; im=cv2.imread(p) if os.path.exists(p) else None
    return None if im is None else (im,cv2.GaussianBlur(cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(540,960),interpolation=cv2.INTER_AREA),(0,0),1.2))
dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); yy,xx=np.mgrid[0:1920,0:1080].astype('f')
for i in range(a,b):
    if os.path.exists(f'{O}/{i:04d}.png'): continue
    im,g=L(i); cur=im.astype('f'); acc=cur.copy(); W=np.ones((1920,1080),'f'); cb=cv2.GaussianBlur(cur,(0,0),4)
    for d,wt in((-1,.9),(1,.9),(-2,.6),(2,.6)):
        r=L(i+d) if 0<=i+d<360 else None
        if r is None: continue
        f=dis.calc(g,r[1],None); f=cv2.GaussianBlur(f,(0,0),3); f=cv2.resize(f,(1080,1920))*2
        w=cv2.remap(r[0],xx+f[...,0],yy+f[...,1],cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype('f')
        e=np.abs(cv2.GaussianBlur(w,(0,0),4)-cb).max(2); k=wt*np.clip(1-(e-3)/9,0,1); acc+=w*k[...,None]; W+=k
    cv2.imwrite(f'{O}/{i:04d}.png',np.clip(acc/W[...,None]+.5,0,255).astype('u1'),[cv2.IMWRITE_PNG_COMPRESSION,2]); 
