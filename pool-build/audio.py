import numpy as np,subprocess
from scipy.signal import butter,sosfiltfilt,fftconvolve
from scipy.io import wavfile
SR=48000; N=SR*15; rs=np.random.RandomState(5)
def load(n):
    b=subprocess.run(['ffmpeg','-v','error','-i',f'/tmp/pool/sfx/{n}.mp3','-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(b,'f').reshape(-1,2).astype(float)
def db(x): return 10**(x/20)
def filt(x,lo=None,hi=None):
    if lo: x=sosfiltfilt(butter(2,lo,'high',fs=SR,output='sos'),x,axis=0)
    if hi: x=sosfiltfilt(butter(2,hi,'low',fs=SR,output='sos'),x,axis=0)
    return x
def rms(x,v): return x*db(v)/(np.sqrt((x**2).mean())+1e-9)
def env(pts): t=np.arange(N)/SR; return np.interp(t,*zip(*pts))[:,None]
sf=np.zeros((N,2)); mu=np.zeros((N,2))
def bed(n,start,level,pts,lo=None,hi=None):
    x=load(n)[int(start*SR):]; x=np.vstack([x]*(1+N//len(x)))[:N]; global sf; sf+=rms(filt(x,lo,hi),level)*env(pts)
def hits(n,k=12,L=.45):
    """slice the strongest separate transients out of a recording"""
    x=filt(load(n),70); m=np.abs(x).max(1); w=int(.01*SR); e=m[:len(m)//w*w].reshape(-1,w).max(1); fl=np.r_[0,np.diff(e)]; out=[]
    fl=fl.copy()
    for _ in range(k):
        i=int(fl.argmax()); 
        if fl[i]<=0: break
        a=max(0,i*w-int(.012*SR)); s=x[a:a+int(L*SR)].copy(); fl[max(0,i-20):i+30]=0
        if len(s)<int(.2*SR): continue
        f=int(.004*SR); s[:f]*=np.linspace(0,1,f)[:,None]; s*=np.exp(-np.arange(len(s))/SR*4)[:,None]; g=int(.05*SR); s[-g:]*=np.linspace(1,0,g)[:,None]; out.append(s/np.abs(s).max())
    return out
def put(buf,s,t,v,pan=0):
    i=int(t*SR); 
    if i>=N or i<0: return
    s=s[:N-i]; buf[i:i+len(s)]+=s*db(v)*np.array([min(1,1-pan),min(1,1+pan)])
bed('birds1',8,-35,[(0,1),(1.8,1),(2.4,.25),(9.5,.25),(12,1),(15,1)],200)
bed('excavator0',4,-25,[(0,0),(1.55,0),(2.3,.9),(2.9,1),(4.9,1),(5.6,.5),(6.1,0),(15,0)],45,6500)
bed('spray0',11.3,-30,[(0,0),(6.2,0),(6.45,1),(7.4,1),(7.7,0),(15,0)],250,7000)
bed('waterfill1',5,-29,[(0,0),(10.35,0),(10.8,1),(11.7,.9),(12.2,0),(15,0)],150,9000)
bed('waterfall2',2,-29,[(0,0),(11.8,0),(12.6,1),(15,1)],120,11000)
bed('waterfall0',5,-33,[(0,0),(11.9,0),(12.8,1),(15,1)],200)
dig=hits('gravel1',8,.55)+hits('gravel0',5,.55); st=hits('stone2',3,.3)+hits('stone0',5,.3)+hits('tile0',4,.35); rb=hits('rebar1',5,.4); print(len(dig),len(st),len(rb))
for k in range(4): put(sf,dig[k%len(dig)],2.85+.62*k+.10,-13,-.25); put(sf,dig[(k+4)%len(dig)],2.85+.62*k+.42,-17,-.5)
for i,t in enumerate(np.arange(5.1,6.35,.115)): put(sf,rb[i%len(rb)],t+rs.uniform(-.02,.02),-21+rs.uniform(-3,1),rs.uniform(-.5,.5))
for i in range(16): put(sf,st[rs.randint(len(st))],7.72+i*.06+rs.uniform(-.015,.015),-16+rs.uniform(-3,2),rs.uniform(-.4,.6))
for i,t in enumerate(np.arange(8.85,10.35,.075)): put(sf,st[rs.randint(len(st))],t+rs.uniform(-.015,.015),-14+rs.uniform(-3,2),rs.uniform(-.6,.3))
for t in(11.85,12.0,12.12): put(sf,st[2],t,-25,-.5)
# ------------ score: soft felt piano, strings and pulse in D, lifting into the reveal
def tone(f,d,kind,a=.01):
    n=int(d*SR); t=np.arange(n)/SR
    if kind=='piano': x=sum(np.sin(2*np.pi*f*h*(1+.0004*h*h)*t+h)*np.exp(-t*(1.3+.9*h))/h**1.5 for h in range(1,8)); x*=1-np.exp(-t/.004)
    elif kind=='str': x=sum(sum(np.sin(2*np.pi*f*h*(1+c)*t+h*k+.12*np.sin(2*np.pi*(4.6+k*.3)*t))/h**1.55 for h in range(1,9)) for k,c in enumerate((-.0022,0,.0019)))/3; x*=np.clip(t/a,0,1)*np.clip((d-t)/.5,0,1)
    elif kind=='bass': x=np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t); x*=np.clip(t/a,0,1)*np.clip((d-t)/.3,0,1)
    x=x*np.clip((d-t)/.03,0,1); return np.c_[x,x]
m=lambda n:440*2**((n-69)/12)
bar=2.5  # 96 bpm, 4 beats
CH=[(50,[62,66,69,74]),(47,[62,66,71,74]),(43,[62,67,71,74]),(45,[61,64,69,73]),(43,[62,67,71,78]),(38,[62,66,69,74,78])]
for i,(b,c) in enumerate(CH):
    t=i*bar; up=i/5; 
    for n in c[:4]: put(mu,tone(m(n-(12 if i<2 else 0)),bar+.45,'str',.6 if i<5 else .15),max(0,t-.15),-31+7*up,rs.uniform(-.3,.3))
    put(mu,tone(m(b),bar+.1,'bass',.05),t,-22+4*up)
    pat=[0,2,1,3,2,1,3,2] if i<5 else [0,1,2,3,4,3,2,4]
    for k,p in enumerate(pat):
        if i==5 and k>5: break
        v=-22+4*up+(2 if k%4==0 else 0)+rs.uniform(-1,1); put(mu,tone(m(c[p%len(c)]+(12 if i>=2 and k%2 else 0)),1.8,'piano'),t+k*bar/8+rs.uniform(-.006,.006),v,(-.25,.25)[k%2])
    if 1<=i<5:
        for k in range(4): # soft low pulse
            x=np.arange(int(.35*SR))/SR; kck=np.sin(2*np.pi*(46*x+18*(1-np.exp(-x*28))/28*1.2))*np.exp(-x*11); put(mu,np.c_[kck,kck],t+k*bar/4,-17+3*up)
# gentle swell into the finished pool
n=int(1.4*SR); sw=filt(rs.randn(n,2),900,7000)*(np.linspace(0,1,n)**3)[:,None]; put(mu,sw/np.abs(sw).max(),12.5-1.4,-27)
ir=rs.randn(int(2.2*SR),2)*np.exp(-np.arange(int(2.2*SR))/SR*2.9)[:,None]; ir=filt(ir,250,6000); ir/=np.sqrt((ir**2).sum(0))
wet=np.c_[[fftconvolve(mu[:,j],ir[:,j])[:N] for j in(0,1)]].T; mu=mu+.32*wet; rv=np.c_[[fftconvolve(sf[:,j],ir[:,j])[:N] for j in(0,1)]].T; sf=sf+.05*rv
sf=sf*db(7.5); mix=mu*db(-1)+sf; t=np.arange(N)/SR; mix*=(np.clip(t/.15,0,1)*np.clip((15-t)/.7,0,1))[:,None]
for nme,x in(("mu",mu*db(-1)),('sf',sf)): print(nme,[round(20*np.log10(np.sqrt((x[int(a*SR):int((a+1)*SR)]**2).mean())+1e-9),1) for a in range(15)])
mix/=np.abs(mix).max()/.7; wavfile.write('mix_raw.wav',SR,(mix*32767).astype('i2'))
