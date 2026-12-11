// ===== Muñecos animados (canvas, deterministas) =====
const SKINS=['#F2C9A0','#E0AC7E','#C68A5E','#F5D3B3','#D9A27A','#EBBE94'];
const HAIRS=['#2B1B12','#4A2E1C','#1C1C1C','#7A4A26','#3B2416','#C9A15A'];
function rr(x,y,w,h,r){g.beginPath();g.roundRect(x,y,w,h,r);}
// o: {shirt, shorts, skin, hair, girl, f(1/-1), swing(0..1), walk(phase), jump(px), arm(-1..1 raise), sil(bool), num}
function toon(x,y,s,o){
 const f=o.f||1;
 g.save();
 // sombra
 g.fillStyle='rgba(0,0,0,.35)';g.beginPath();g.ellipse(x,y,60*s*(1-Math.min(.5,(o.jump||0)/400)),12*s,0,0,6.283);g.fill();
 g.translate(x,y-(o.jump||0));g.scale(s*f,s);
 const sil=o.sil, ink=sil?'#020617':'#0F172A';
 const C=c=>sil?'#030712':c;
 g.lineJoin='round';g.lineCap='round';
 if(sil){g.shadowColor='#38BDF8';g.shadowBlur=30;}
 const w=o.walk||0, la=Math.sin(w)*.5, lb=-Math.sin(w)*.5;
 // piernas
 const leg=(hx,a)=>{g.save();g.translate(hx,-88);g.rotate(a);g.fillStyle=C(o.skin);rr(-9,0,18,74,9);g.fill();
  g.fillStyle=C('#F8FAFC');rr(-14,64,34,20,9);g.fill();g.fillStyle=C(o.shirt);g.fillRect(-14,70,34,5);g.restore()};
 leg(-14,la);leg(14,lb);
 // brazo trasero
 g.save();g.translate(-26,-160);g.rotate(.5+Math.sin(w)*.4);g.fillStyle=C(o.skin);rr(-8,0,16,58,8);g.fill();g.restore();
 // shorts / falda
 g.fillStyle=C(o.shorts||'#0F172A');rr(-32,-112,64,34,10);g.fill();
 // camiseta
 g.fillStyle=C(o.shirt);rr(-36,-182,72,80,22);g.fill();
 if(!sil){g.fillStyle='rgba(255,255,255,.25)';rr(-36,-182,72,14,10);g.fill();
  if(o.num){g.save();g.scale(f,1);g.fillStyle='#fff';g.font='900 30px "Inter Display"';g.textAlign='center';g.fillText(o.num,0,-128);g.restore();}}
 // cabeza
 const hy=-232;
 if(o.girl){g.fillStyle=C(o.hair);g.save();g.translate(-40,hy-14);g.rotate(.5+Math.sin((o.walk||0)*2+(o.swing||0)*3)*.25);rr(-12,0,26,70,13);g.fill();g.restore();}
 g.fillStyle=C(o.skin);g.beginPath();g.arc(0,hy,48,0,6.283);g.fill();
 g.fillStyle=C(o.hair);g.beginPath();g.arc(0,hy-6,49,Math.PI*1.02,Math.PI*1.98);g.fill();
 if(!o.girl){g.beginPath();g.moveTo(-48,hy-10);g.lineTo(-30,hy-38);g.lineTo(-12,hy-30);g.lineTo(6,hy-46);g.lineTo(22,hy-32);g.lineTo(48,hy-14);g.lineTo(46,hy-30);g.arc(0,hy-6,49,-0.3,Math.PI*1.1,true);g.fill();}
 // cinta
 g.fillStyle=C(o.band||'#FFFFFF');rr(-49,hy-26,98,12,6);g.fill();
 if(!sil){
  // ojos
  g.fillStyle='#fff';g.beginPath();g.ellipse(14,hy+2,11,13,0,0,6.283);g.ellipse(36,hy+2,9,12,0,0,6.283);g.fill();
  g.fillStyle=ink;g.beginPath();g.arc(18,hy+4,6,0,6.283);g.arc(39,hy+4,5,0,6.283);g.fill();
  g.fillStyle='#fff';g.beginPath();g.arc(20,hy+1,2,0,6.283);g.arc(41,hy+1,1.8,0,6.283);g.fill();
  // cejas decididas
  g.strokeStyle=ink;g.lineWidth=5;g.beginPath();g.moveTo(3,hy-16);g.lineTo(24,hy-10);g.moveTo(29,hy-11);g.lineTo(46,hy-16);g.stroke();
  // boca
  g.lineWidth=4;g.beginPath();g.arc(28,hy+24,9,.2,Math.PI-.4);g.stroke();
  // mejilla
  g.fillStyle='rgba(244,114,182,.35)';g.beginPath();g.arc(4,hy+18,7,0,6.283);g.fill();
 }
 // brazo con pala
 const sw=o.swing||0; // 0 reposo atrás, 1 golpe adelante
 const ang=(o.arm!==undefined)? -2.6*o.arm+(1-o.arm)*(-0.9) : (-0.9+ -2.2*Math.sin(sw*Math.PI)*(sw<.5?1:1) + sw*1.6);
 g.save();g.translate(26,-160);g.rotate(ang);
 g.fillStyle=C(o.skin);rr(-8,0,16,58,8);g.fill();
 g.translate(0,58);
 g.fillStyle=C('#1E293B');rr(-5,0,10,30,4);g.fill();
 g.fillStyle=C(o.racket||'#2563EB');g.beginPath();g.ellipse(0,64,30,38,0,0,6.283);g.fill();
 if(!sil){g.strokeStyle='#fff';g.lineWidth=4;g.beginPath();g.ellipse(0,64,30,38,0,0,6.283);g.stroke();
  g.fillStyle='rgba(15,23,42,.55)';for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){g.beginPath();g.arc(i*11,64+j*13,3,0,6.283);g.fill();}}
 g.restore();
 g.restore();
}
function fireball(x,y,r,trail,t){
 // trail: array of [x,y] older->newer
 g.save();g.globalCompositeOperation='lighter';
 trail.forEach(([tx,ty],i)=>{const k=(i+1)/trail.length;
  const gr=g.createRadialGradient(tx,ty,0,tx,ty,r*2.2*k);gr.addColorStop(0,`rgba(255,220,120,${.5*k})`);gr.addColorStop(.5,`rgba(249,115,22,${.35*k})`);gr.addColorStop(1,'rgba(239,68,68,0)');
  g.fillStyle=gr;g.beginPath();g.arc(tx+Math.sin(t*40+i)*4,ty+Math.cos(t*37+i)*4,r*2.2*k,0,6.283);g.fill();});
 g.restore();
 g.fillStyle='#D9F99D';g.shadowColor='#FDE047';g.shadowBlur=40;g.beginPath();g.arc(x,y,r,0,6.283);g.fill();g.shadowBlur=0;
 g.strokeStyle='rgba(255,255,255,.8)';g.lineWidth=3;g.beginPath();g.arc(x,y,r*.7,-.8,1.2);g.stroke();
}
function lightning(x0,y0,x1,y1,sd,al){
 let sx=sd;const rn=()=>{sx=(sx*16807)%2147483647;return sx/2147483647-.5};
 const pts=[[x0,y0]];const N=14;for(let i=1;i<N;i++){const k=i/N;pts.push([x0+(x1-x0)*k+rn()*120,y0+(y1-y0)*k+rn()*30])}pts.push([x1,y1]);
 g.save();g.globalAlpha=al;g.strokeStyle='#E0F2FE';g.shadowColor='#38BDF8';g.shadowBlur=50;
 for(const lw of [14,5]){g.lineWidth=lw;g.globalAlpha=al*(lw>10?.35:1);g.beginPath();pts.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p));g.stroke();}
 // rama
 const b=pts[6];g.lineWidth=3;g.beginPath();g.moveTo(...b);let bx=b[0],by=b[1];for(let i=0;i<5;i++){bx+=rn()*90+40;by+=60;g.lineTo(bx,by)}g.stroke();
 g.restore();
}
const LOOK=i=>({skin:SKINS[i%6],hair:HAIRS[(i*5+2)%6]});
// ======= escenas con muñecos =======
function drawToons(T){
 // --- TRÁILER 0..4.8
 if(T<I0+.3){
  const fade=1-pr(T,I0-.1,.3);g.save();g.globalAlpha=fade;
  // rayos en cada golpe
  [[0,11],[1.2,23],[2.4,37],[3.6,51]].forEach(([tt,sd],k)=>{const u=T-tt;if(u>=0&&u<.45){const al=(1-u/.45)*(u<.05||(u>.1&&u<.16)?1:.6);
    if(k<3)lightning(200+k*330,-20,540+(k-1)*120,1150,sd,al);}});
  if(T<2.4){ // héroe silueta caminando hacia cámara
   const k=T/2.4, sc=1.6+k*.9;toon(540,1820,sc,{shirt:'#2563EB',skin:SKINS[0],hair:HAIRS[0],walk:T*5.5,sil:true,f:1});
   // humo
   for(let i=0;i<14;i++){const x=(i*97+T*60*(i%2?1:-1))%1300-110,y=1650+Math.sin(i*2.1+T)*90;
    const gr=g.createRadialGradient(x,y,0,x,y,260);gr.addColorStop(0,'rgba(148,163,184,.18)');gr.addColorStop(1,'rgba(148,163,184,0)');g.fillStyle=gr;g.beginPath();g.arc(x,y,260,0,6.283);g.fill();}
  } else if(T<3.6){ // 12 jugadores
   const u=T-2.4;
   for(let i=0;i<12;i++){const row=i<6?0:1,col=i%6;const ap=eOutBack(pr(u,i*.05,.35));
    const x=90+col*165+(row?82:0),y=row?1840:1580, sc=row?.95:.75;
    const pair=PAIRS[Math.floor(i/2)],girl=pair[0][0]==='F'||(pair[0][0]==='X'&&i%2==1);
    const jump=Math.max(0,Math.sin(u*9+i))*40*ap;
    g.save();g.globalAlpha*=cl(ap);toon(x,y+(1-ap)*400,sc,{...LOOK(i),girl,shirt:i%2?'#16A34A':'#2563EB',racket:i%2?'#22C55E':'#3B82F6',f:col<3?1:-1,jump,swing:(Math.sin(u*6+i)+1)/2*.3,num:pair[0]});g.restore();}
  } else { // misión: héroe levanta la pala, rayo a la pala, bola de fuego
   const u=T-3.6;const raise=eOutBack(pr(u,0,.35));
   toon(540,1800,2.2,{...LOOK(0),shirt:'#2563EB',racket:'#3B82F6',arm:raise,num:'RS',f:1});
   const tipx=540+2.2*(26+Math.sin(-(-2.6*raise+(1-raise)*-0.9))*0),tipy=1800-2.2*(160+120*raise);
   if(u<.5)lightning(560,-20,600,1800-2.2*300,91,(1-u/.5));
   const fb=pr(u,.25,.6);if(fb>0){const r=40+30*eOutBack(fb);fireball(600,1800-2.2*330,r,[...Array(8)].map((_,i)=>[600+Math.sin(T*8+i)*20,1800-2.2*330+i*6]),T);}
  }
  g.restore();
 }
 // --- PAREJAS
 PAIRS.forEach((p,i)=>{const t0=P0+i*PD,u=T-t0;if(u<.4||u>PD+.05)return;
  const out=pr(u,PD-.22,.22);g.save();g.globalAlpha=1-out;
  const girlL=p[0][0]==='F',girlR=p[0][0]==='F'||p[0][0]==='X';
  const kL=p[0][0]==='F'?'#DB2777':p[0][0]==='X'?'#D97706':'#2563EB';
  const a=eOutExpo(pr(u,.6,.45)),b=eOutExpo(pr(u,1.2,.45));
  const xL=230-(1-a)*500,xR=850+(1-b)*500,yG=1830;
  // peloteo: bola entre palas desde u=1.45
  const R0=1.45,per=.42;let swL=0,swR=0,ball=null,trail=[];
  const bpos=v=>{const q=(v-R0)/per;const n=Math.floor(q),fr=q-n;const dir=n%2?-1:1;
   const xa=dir>0?xL+110:xR-110,xb=dir>0?xR-110:xL+110;return [xa+(xb-xa)*fr,1640-Math.sin(fr*Math.PI)*300,n,fr]};
  if(u>R0){const [bx,by,n,fr]=bpos(u);ball=[bx,by];for(let k=8;k>=1;k--){const v=u-k*.012;if(v>R0)trail.push(bpos(v).slice(0,2))}
   // golpe cuando llega
   const near=1-fr; // sale del que golpea
   if(n%2===0){swL=fr<.25?1-fr*4:0;swR=fr>.75?(fr-.75)*4*.5:0}else{swR=fr<.25?1-fr*4:0;swL=fr>.75?(fr-.75)*4*.5:0}
   swL=swL>0?.5+swL*.5:0;swR=swR>0?.5+swR*.5:0;}
  if(u>.6)toon(xL,yG,1.35,{...LOOK(i*2),girl:girlL,shirt:kL,racket:'#3B82F6',f:1,swing:swL,jump:Math.max(0,Math.sin(pr(u,.6,.45)*Math.PI))*120,walk:u<1.05?u*14:0,num:p[0]});
  if(u>1.2)toon(xR,yG,1.35,{...LOOK(i*2+1),girl:girlR,shirt:'#16A34A',racket:'#22C55E',f:-1,swing:swR,jump:Math.max(0,Math.sin(pr(u,1.2,.45)*Math.PI))*120,walk:u<1.65?u*14:0,num:p[0]});
  if(ball)fireball(ball[0],ball[1],26,trail,T);
  g.restore();});
 // --- FINAL: los 12 celebrando
 if(T>FIN+2.2){const u=T-FIN-2.2;
  for(let i=0;i<12;i++){const ap=eOutBack(pr(u,i*.04,.4));const x=60+i*87,pair=PAIRS[Math.floor(i/2)];
   const girl=pair[0][0]==='F'||(pair[0][0]==='X'&&i%2==1);
   g.save();g.globalAlpha=cl(ap);toon(x,1905+(1-ap)*300,.62,{...LOOK(i),girl,shirt:i%2?'#16A34A':'#2563EB',racket:i%2?'#22C55E':'#3B82F6',f:i<6?1:-1,arm:.8+.2*Math.sin(u*8+i),jump:Math.max(0,Math.sin(u*7+i*.8))*70});g.restore();}}
}
