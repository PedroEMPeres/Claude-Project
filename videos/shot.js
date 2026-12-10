// node shot.js arquivo.html t1,t2,... saida.png  -> quadros em tempos específicos lado a lado
const { chromium } = require('playwright'); const path=require('path'); const {execSync}=require('child_process');
(async()=>{const [f,ts,out]=process.argv.slice(2);const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+path.resolve(f));await p.evaluate(()=>document.fonts.ready);const tmp='/tmp/claude-0/s/100817568201/scratchpad/shot';execSync(`rm -rf ${tmp};mkdir -p ${tmp}`);
const T=ts.split(',').map(Number);for(let i=0;i<T.length;i++){await p.evaluate(t=>VIDEO.seek(t),T[i]);await p.screenshot({path:`${tmp}/${String(i).padStart(2,'0')}.png`});}
await b.close();execSync(`ffmpeg -y -loglevel error -pattern_type glob -i '${tmp}/*.png' -vf "scale=360:-1,tile=${T.length}x1:padding=8:color=white" -frames:v 1 ${out}`);})();
