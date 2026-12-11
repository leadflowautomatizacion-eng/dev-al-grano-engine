const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const FPS=60,OUT=process.argv[2]||'frames',ONLY=process.argv[3];
(async()=>{fs.mkdirSync(OUT,{recursive:true});
 const b=await chromium.launch();const url='file://'+path.resolve('index.html');
 const mk=async()=>{const p=await b.newPage({viewport:{width:1080,height:1920}});await p.goto(url);await p.waitForFunction('window.READY');return p};
 if(ONLY){const p=await mk();for(const t of ONLY.split(',')){await p.evaluate(t=>renderAt(t),+t);await p.screenshot({path:`${OUT}/t_${t}.png`})}await b.close();return}
 const dur=await (await mk()).evaluate('DUR');const N=Math.round(dur*FPS);const W=4;
 await Promise.all([...Array(W)].map(async(_,w)=>{const p=await mk();
  for(let f=w;f<N;f+=W){await p.evaluate(t=>renderAt(t),f/FPS);await p.screenshot({path:`${OUT}/${String(f).padStart(5,'0')}.jpg`,type:'jpeg',quality:94})}}));
 await b.close();console.log('frames',N);})();
