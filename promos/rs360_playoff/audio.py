import numpy as np, wave
from scipy.signal import butter, sosfilt
SR=48000; BEAT=0.6; I0=4.8; P0=9.6; PD=2.4; FIN=P0+6*PD; END=FIN+3*2.4
N=int(END*SR)+SR; L=np.zeros(N); R=np.zeros(N)
rng=np.random.default_rng(3)
def add(sig,t,g=1.0,pan=0.0):
    i=int(t*SR); j=min(N,i+len(sig)); s=sig[:j-i]*g
    L[i:j]+=s*(1-pan)**.5*1.0; R[i:j]+=s*(1+pan)**.5*1.0
def env(n,a,d): t=np.arange(n)/SR; return np.minimum(1,t/max(a,1e-4))*np.exp(-t/d)
def lp(x,f): return sosfilt(butter(2,f,'low',fs=SR,output='sos'),x)
def hp(x,f): return sosfilt(butter(2,f,'high',fs=SR,output='sos'),x)
def bp(x,a,b): return sosfilt(butter(2,[a,b],'band',fs=SR,output='sos'),x)
def kick(): n=int(.5*SR);t=np.arange(n)/SR;f=45+120*np.exp(-t*25);return np.sin(2*np.pi*np.cumsum(f)/SR)*env(n,.001,.18)*1.2
def snare(): n=int(.35*SR);x=bp(rng.standard_normal(n),900,7000)*env(n,.001,.09);t=np.arange(n)/SR;return x*0.8+np.sin(2*np.pi*190*t)*env(n,.001,.05)*.5
def hat(o=False): n=int((.25 if o else .06)*SR);return hp(rng.standard_normal(n),8000)*env(n,.001,.08 if o else .018)*.35
def braam(f0,dur=2.2):
    n=int(dur*SR);t=np.arange(n)/SR;x=sum(np.sign(np.sin(2*np.pi*f0*m*(1+d)*t))*a for m,a in [(1,1),(2,.5),(1.5,.4)] for d in [-.004,0,.005])
    x=lp(x,700)*env(n,.02,.9)*.25; sub=np.sin(2*np.pi*f0/2*t)*env(n,.01,1.2)*.6; return x+sub
def boom(): n=int(2.5*SR);t=np.arange(n)/SR;f=30+60*np.exp(-t*6);s=np.sin(2*np.pi*np.cumsum(f)/SR)*env(n,.002,.8);return s*1.3+lp(rng.standard_normal(n),400)*env(n,.001,.3)*.8
def thunder(): n=int(2*SR);x=lp(rng.standard_normal(n),900)*env(n,.005,.5);c=hp(rng.standard_normal(n),2500)*env(n,.001,.05);return x*1.4+c*.6
def whoosh(d=.5,up=True):
    n=int(d*SR);x=rng.standard_normal(n);out=np.zeros(n);seg=n//12
    for k in range(12):
        f=(400+k*600) if up else (7000-k*550);sl=slice(k*seg,(k+1)*seg if k<11 else n);out[sl]=bp(x,f*.7,min(f*1.4,20000))[sl]
    w=np.sin(np.linspace(0,np.pi,n))**2;return out*w*.5
def riser(d):
    n=int(d*SR);t=np.arange(n)/SR;f=200+1800*(t/d)**2;s=np.sin(2*np.pi*np.cumsum(f)/SR)*.15
    return (s+hp(rng.standard_normal(n),3000)*.15*(t/d))*(t/d)**1.5
def pad(freqs,dur):
    n=int(dur*SR);t=np.arange(n)/SR;x=sum(2*(t*f*(1+d)%1)-1 for f in freqs for d in [-.003,.003]);return lp(x,1400)*np.minimum(1,np.minimum(t/.3,(dur-t)/.3))*.05
def bass(f,d): n=int(d*SR);t=np.arange(n)/SR;x=2*(t*f%1)-1;return lp(x,300)*env(n,.005,d*.7)*.45
def pluck(f,d=.3): n=int(d*SR);t=np.arange(n)/SR;x=np.sign(np.sin(2*np.pi*f*t))*.5+np.sin(4*np.pi*f*t)*.3;return lp(x,2500)*env(n,.002,.12)*.18

# --- TRÁILER (0-4.8): braams + truenos + drone
add(pad([55,82.4,110],I0+.4),0,1.6)
for k,f in enumerate([55,55,49,43.65]):
    add(braam(f),k*1.2,1.0); add(thunder(),k*1.2,.7,(-.4,.3,-.2,.4)[k])
add(boom(),3.6,1.2); add(riser(1.2),3.6,1.0)
# --- BEAT desde I0
chords=[(110,130.8,164.8),(87.3,110,130.8),(130.8,164.8,196),(98,123.5,146.8)] # Am F C G
roots=[55,43.65,65.4,49]
t=I0; bar=0
while t<END-2.4+0.01:
    ch=chords[bar%4]; add(pad(ch,2.4),t,1.0)
    for b in range(4):
        tb=t+b*BEAT; add(kick(),tb,.9)
        if b in (1,3): add(snare(),tb,.55)
        for h in range(4): add(hat(h==2),tb+h*BEAT/4,.6 if h%2 else .35,.3)
        for e in range(2): add(bass(roots[bar%4],BEAT/2),tb+e*BEAT/2,1.0)
        arp=[ch[0]*2,ch[1]*2,ch[2]*2,ch[1]*2]
        for e in range(2): add(pluck(arp[(b*2+e)%4]),tb+e*BEAT/2,1.0,(-.5 if e else .5))
    t+=2.4; bar+=1
# outro: acorde final
add(pad([110,130.8,164.8,220],2.6),END-2.4,2.0); add(braam(55,2.6),END-2.4,.8); add(boom(),END-2.4,1.0)
# --- FX de impactos
add(boom(),I0,1.0); add(whoosh(.5),I0+2.4-.45,1.0); add(boom(),I0+3.6,.9)
for i in range(6):
    T=P0+i*PD; add(boom(),T,.8); add(whoosh(.4),T-.38,.8); add(whoosh(.3,False),T+.6-.12,.6,-.6); add(whoosh(.3,False),T+1.2-.12,.6,.6)
    # golpes de bola (peloteo)
    for k in range(3):
        tt=T+1.45+k*.42
        if tt<T+PD-.2:
            n=int(.12*SR);x=bp(rng.standard_normal(n),600,3000)*env(n,.0005,.02)+np.sin(2*np.pi*700*np.arange(n)/SR)*env(n,.0005,.03)*.6
            add(x,tt,.5,(-.6 if k%2==0 else .6))
add(boom(),FIN,1.0); add(whoosh(.5),FIN-.45,1.0); add(boom(),FIN+2.4,.9)
st=np.stack([L,R],1)[:int(END*SR)]
fade=int(.6*SR); st[-fade:]*=np.linspace(1,0,fade)[:,None]
st/=np.abs(st).max()*1.05
with wave.open('out/audio.wav','wb') as w:
    w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((st*32767).astype('<i2').tobytes())
print('audio',END)
