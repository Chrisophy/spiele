# -*- coding: utf-8 -*-
# SNES-Konsole
# IT('s) Possible
# 2026.11.30
"""SNES-Konsole: spielt Super-Nintendo-Spiele (.sfc, .smc oder .zip) im Gerät - mit Fernbedienung, Tastatur, Gamepad und Touch-Tasten.

Der Emulator ist der Kern „snes9x2005“ (Snes9x, nur für nichtkommerzielle Nutzung, https://github.com/libretro/snes9x2005), als WebAssembly unten in dieser
Datei mitgeliefert. Er ist für schwache Geräte gebaut. Spiele (ROMs) gehören nicht dazu: Du brauchst eigene, rechtmäßig erworbene Sicherungskopien deiner Module.

Öffnen: Erweiterungsliste -> SNES-Konsole -> „SNES-Konsole“. Spiel suchen: Ordner auf dem Gerät durchsuchen (Pfeiltasten + OK, Zurück = eine Ebene
höher) oder „ROM hochladen“ (Handy/PC) - hochgeladene Spiele liegen im Ordner „Meine ROMs“. Zuletzt gespielte Spiele stehen oben.

Steuerung (Fernbedienung/Tastatur):  Pfeile = Steuerkreuz · OK/Enter/X = A · ⏯/Z/Y = B · ⏩/S = Start · ⏪/A = Select · C = X · V = Y · Q = L · W = R ·
Zurück oder Menü-Taste (≡) = Menü (Weiter, Stand speichern/laden, Start/Select/L/R drücken, Zurück zur Liste) · Zurück im Menü verlässt das Gadget
(der Stand wird beim Öffnen des Menüs und alle 20 s automatisch gesichert; „Stand laden“ holt ihn zurück). Spielstände im Spiel selbst (Batteriespeicher) bleiben erhalten.
Fernbedienung ohne X/Y/L/R: im Menü „Fernbedienung: OK/⏯ = X/Y“ schaltet OK und ⏯ von A/B auf X/Y um; L und R gibt es im Menü als „L drücken“ / „R drücken“.
Tempo: im Menü einstellbar (100/90/83/75 %), je Spiel gemerkt - hilft auf schwachen Fernsehern. „Zwei Tasten“: Richtung + OK/B gleichzeitig auch mit Fernbedienungen, die nur eine Taste auf einmal senden.
Touch: Knöpfe auf dem Bildschirm (A, B, X, Y, L, R, Start, Select). Controller am Fernseher funktionieren über ihre Tasten.
Mitspieler: Im Menü „Handy-Controller (Mitspieler)“ zeigt zwei QR-Codes. Handy im selben WLAN, Code scannen, Handy quer halten: Das Handy ist Spieler 2 (oder Spieler 1).
Braucht „Teilen im WLAN“ (oben in MovieScout einschalten) und MovieScout ab 2.38.0.
Quelltext des Kerns und Bauanleitung: Ordner „snes-kern“ im Gadget-Repo (glue.c, kleine C-Bibliothek, build.sh).
"""
import base64
import hashlib
import json
import threading
import time
import zipfile
import zlib
from pathlib import Path

EXT_ID = 'snes'
EXT_NAME = 'SNES-Konsole'
EXT_DESCRIPTION = 'SNES-Spiele (.sfc/.smc/.zip) abspielen - Fernbedienung, Gamepad und Touch. Eigene Spiele nötig (nicht enthalten).'
EXT_GUEST = True
EXT_LINKS = [('SNES-Konsole', 'index')]
EXT_SETTINGS = [
    {'key': 'ok', 'label': 'OK-Taste der Fernbedienung', 'type': 'select', 'default': 'A',
     'options': [['A', 'A (Standard)'], ['B', 'B'], ['AB', 'A und B zusammen (für Fernbedienungen ohne weitere Tasten)']]},
    {'key': 'gamepad', 'label': 'Gamepad-Schnittstelle des Browsers nutzen (nur PC/Handy mit Controller; am Fernseher AUS lassen: sie nimmt die Pfeiltasten weg)', 'type': 'bool', 'default': False},
]
MAX_ROM = 8 * 1024 * 1024
MAX_STATE = 2 * 1024 * 1024
MAX_SRAM = 512 * 1024
ROM_EXT = ('.sfc', '.smc', '.swc', '.fig')
_api = None
_core = None
_PADS = {}
_PL = threading.Lock()

# --- Oberfläche (HTML/JS) ---
_PAGE = r'''<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no"><title>SNES-Konsole</title>
<style>
:root{--bg:#0d1017;--pn:#161b26;--ink:#eef1f7;--mut:#8b94a7;--ac:#e5484d;--ln:#262d3d}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;height:100%;background:var(--bg);color:var(--ink);font:18px/1.35 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;overflow:hidden}
#lst{position:fixed;inset:0;display:flex;flex-direction:column;padding:18px 22px 12px;max-width:900px;margin:0 auto}
h1{margin:0 0 2px;font-size:26px} .sub{color:var(--mut);font-size:15px;margin-bottom:10px;word-break:break-all}
#rows{flex:1;overflow:auto;padding:2px 2px 8px}
.it{display:flex;align-items:center;gap:12px;width:100%;text-align:left;background:var(--pn);color:var(--ink);border:2px solid transparent;border-radius:12px;padding:11px 14px;margin:0 0 7px;font:inherit;cursor:pointer}
.it.on{border-color:var(--ac);background:#202738}
.it .i{font-size:22px;width:30px;text-align:center;flex:none} .it .t{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .it .m{color:var(--mut);font-size:14px;flex:none}
#hint{color:var(--mut);font-size:14px;padding-top:6px;border-top:1px solid var(--ln);display:flex;gap:14px;align-items:center;flex-wrap:wrap}
#hint label{background:var(--pn);border:1px solid var(--ln);border-radius:10px;padding:6px 12px;cursor:pointer;color:var(--ink)}
#hint input{display:none} #msg{color:#ffb4b4;min-height:1.3em;font-size:15px}
#game{position:fixed;inset:0;background:#000;display:none;align-items:center;justify-content:center}
#cv{height:100%;max-width:100%;aspect-ratio:4/3;image-rendering:pixelated;image-rendering:crisp-edges;background:#000}
#menu{position:fixed;inset:0;background:rgba(5,8,14,.82);display:none;align-items:center;justify-content:center;z-index:5}
#menu .box{background:var(--pn);border:1px solid var(--ln);border-radius:16px;padding:16px;min-width:min(380px,88vw)}
#menu h2{margin:0 0 10px;font-size:20px} #menu .it{justify-content:center}
#pair{position:fixed;inset:0;background:rgba(5,8,14,.94);display:none;align-items:center;justify-content:center;z-index:6;text-align:center}#pair .box{padding:10px 20px;max-width:96vw}#pair h2{margin:0 0 8px;font-size:22px}#pq{display:flex;gap:28px;justify-content:center;flex-wrap:wrap}#pq .c{background:#161b26;border:1px solid var(--ln);border-radius:14px;padding:12px}#pq .c b{display:block;margin-bottom:6px}#pq .c small{display:block;color:var(--mut);font-size:12px;margin-top:6px;word-break:break-all;max-width:230px}#ps{margin:10px 0 4px;font-size:18px}#ph{color:var(--mut);font-size:14px}
#tc{position:fixed;inset:0;pointer-events:none;display:none;z-index:3}
.tb{position:absolute;pointer-events:auto;touch-action:none;user-select:none;-webkit-user-select:none;border-radius:50%;background:rgba(255,255,255,.14);border:2px solid rgba(255,255,255,.35);color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:20px}
#hud{position:fixed;left:8px;top:8px;z-index:4;display:none;background:rgba(0,0,0,.72);color:#9aa3b5;border-radius:10px;padding:6px 10px;font:14px/1.3 ui-monospace,Menlo,monospace;pointer-events:none}#hud b{color:#555;font-weight:400;margin-right:6px}#hud b.on{color:#6ee7a0;font-weight:700}#hud i{font-style:normal;color:#e8c96a;display:block;margin-top:2px}
.tb.d{background:rgba(255,255,255,.3)} .tb.sq{border-radius:12px;font-size:14px}
</style></head><body>
<div id="lst"><h1>🎮 SNES-Konsole</h1><div class="sub" id="where"></div><div id="rows"></div><div id="msg"></div>
<div id="hint"><span>↑ ↓ wählen · OK öffnet · Zurück: eine Ebene höher</span><label>ROM hochladen<input id="up" type="file" accept=".sfc,.smc,.swc,.fig,.zip"></label></div></div>
<div id="game"><canvas id="cv" width="256" height="224"></canvas><button id="fz" aria-label="Spiel" style="position:absolute;inset:0;opacity:0;border:0;background:none;outline:0"></button>
<div id="tc"><div class="tb" id="b_u" style="left:70px;bottom:150px;width:58px;height:58px">▲</div><div class="tb" id="b_d" style="left:70px;bottom:28px;width:58px;height:58px">▼</div><div class="tb" id="b_l" style="left:10px;bottom:89px;width:58px;height:58px">◀</div><div class="tb" id="b_r" style="left:130px;bottom:89px;width:58px;height:58px">▶</div>
<div class="tb" id="b_b" style="right:92px;bottom:20px;width:60px;height:60px">B</div><div class="tb" id="b_a" style="right:16px;bottom:78px;width:60px;height:60px">A</div><div class="tb" id="b_y" style="right:168px;bottom:78px;width:60px;height:60px">Y</div><div class="tb" id="b_x" style="right:92px;bottom:136px;width:60px;height:60px">X</div><div class="tb sq" id="b_lb" style="left:10px;top:12px;width:84px;height:40px">L</div><div class="tb sq" id="b_rb" style="right:100px;top:12px;width:84px;height:40px">R</div>
<div class="tb sq" id="b_sel" style="left:calc(50% - 90px);bottom:14px;width:80px;height:34px">Select</div><div class="tb sq" id="b_sta" style="left:calc(50% + 10px);bottom:14px;width:80px;height:34px">Start</div><div class="tb sq" id="b_m" style="right:14px;top:12px;width:70px;height:34px">Menü</div></div>
<div id="hud"></div>
<div id="pair"><div class="box"><h2>📱 Handy als Controller</h2><div id="pq"></div><div id="ps"></div><div id="ph"></div></div></div>
<div id="menu"><div class="box"><h2 id="mt">Menü</h2><div id="mi"></div></div></div></div>
<script>window.__errs=[];addEventListener('error',function(e){window.__errs.push(String(e.message||'Fehler').slice(0,70)+' @'+(e.lineno||'?')+':'+(e.colno||'?'));});addEventListener('unhandledrejection',function(e){window.__errs.push('Zusage: '+String(e.reason&&e.reason.message||e.reason).slice(0,70))});</script>
<script>function qrMatrix(text){
  const data=Array.from(new TextEncoder().encode(text));
  const CAP=[0,19,34,55,80,108,136],ECN=[0,7,10,15,20,26,18],BLK=[0,1,1,1,1,1,2],AL=[0,0,18,22,26,30,34];
  let v=1;while(v<=6&&data.length>CAP[v]-2)v++;if(v>6)return null;
  const bits=[];const put=(x,n)=>{for(let i=n-1;i>=0;i--)bits.push((x>>i)&1)};
  put(4,4);put(data.length,8);data.forEach(b=>put(b,8));const total=CAP[v]*8;
  for(let i=0;i<4&&bits.length<total;i++)bits.push(0);while(bits.length%8)bits.push(0);
  for(let p=0;bits.length<total;p^=1)put(p?0x11:0xEC,8);
  const cw=[];for(let i=0;i<bits.length;i+=8){let b=0;for(let j=0;j<8;j++)b=(b<<1)|bits[i+j];cw.push(b)}
  const EXP=new Array(512),LOG=new Array(256);for(let i=0,x=1;i<255;i++){EXP[i]=x;LOG[x]=i;x<<=1;if(x&256)x^=0x11d}for(let i=255;i<512;i++)EXP[i]=EXP[i-255];
  const mul=(a,b)=>a&&b?EXP[LOG[a]+LOG[b]]:0;
  const gen=n=>{let g=[1];for(let i=0;i<n;i++){const h=new Array(g.length+1).fill(0);for(let j=0;j<g.length;j++){h[j]^=g[j];h[j+1]^=mul(g[j],EXP[i])}g=h}return g};
  const rs=(d,n)=>{const g=gen(n),r=new Array(n).fill(0);for(const b of d){const f=b^r[0];r.shift();r.push(0);for(let i=0;i<n;i++)r[i]^=mul(g[i+1],f)}return r};
  const nb=BLK[v],per=CAP[v]/nb,blocks=[],ecs=[];
  for(let i=0;i<nb;i++){const d=cw.slice(i*per,(i+1)*per);blocks.push(d);ecs.push(rs(d,ECN[v]))}
  const out=[];for(let i=0;i<per;i++)blocks.forEach(b=>out.push(b[i]));for(let i=0;i<ECN[v];i++)ecs.forEach(e=>out.push(e[i]));
  const n=17+4*v,M=[],F=[];for(let i=0;i<n;i++){M.push(new Array(n).fill(0));F.push(new Array(n).fill(0))}
  const setF=(r,c,val)=>{if(r<0||c<0||r>=n||c>=n)return;M[r][c]=val;F[r][c]=1};
  const finder=(r,c)=>{for(let i=-1;i<=7;i++)for(let j=-1;j<=7;j++){const on=i>=0&&i<=6&&j>=0&&j<=6&&(i===0||i===6||j===0||j===6||(i>=2&&i<=4&&j>=2&&j<=4));setF(r+i,c+j,on?1:0)}};
  finder(0,0);finder(0,n-7);finder(n-7,0);
  for(let i=8;i<n-8;i++){setF(6,i,i%2?0:1);setF(i,6,i%2?0:1)}
  if(v>1){const a=AL[v];for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++)setF(a+i,a+j,(Math.max(Math.abs(i),Math.abs(j))!==1)?1:0)}
  setF(n-8,8,1);for(let i=0;i<9;i++){if(!F[8][i])setF(8,i,0);if(!F[i][8])setF(i,8,0)}for(let i=0;i<8;i++){if(!F[8][n-1-i])setF(8,n-1-i,0);if(!F[n-1-i][8])setF(n-1-i,8,0)}
  const dbits=[];out.forEach(b=>put2(b));function put2(b){for(let i=7;i>=0;i--)dbits.push((b>>i)&1)}
  const MASKS=[(r,c)=>(r+c)%2===0,(r,c)=>r%2===0,(r,c)=>c%3===0,(r,c)=>(r+c)%3===0,(r,c)=>(((r/2)|0)+((c/3)|0))%2===0,(r,c)=>(r*c)%2+(r*c)%3===0,(r,c)=>((r*c)%2+(r*c)%3)%2===0,(r,c)=>(((r+c)%2)+(r*c)%3)%2===0];
  const place=m=>{const R=M.map(x=>x.slice());let k=0,up=true;for(let c=n-1;c>0;c-=2){if(c===6)c=5;for(let t=0;t<n;t++){const r=up?n-1-t:t;for(let d=0;d<2;d++){const cc=c-d;if(F[r][cc])continue;let bit=k<dbits.length?dbits[k]:0;k++;if(MASKS[m](r,cc))bit^=1;R[r][cc]=bit}}up=!up}return R};
  const fmt=(m)=>{let d=(1<<3|m)<<10,g=0x537;for(let i=14;i>=10;i--)if((d>>i)&1)d^=g<<(i-10);return(((1<<3|m)<<10)|d)^0x5412};
  const withFmt=(R,m)=>{const f=fmt(m),bit=i=>(f>>i)&1;
    for(let i=0;i<=5;i++)R[i][8]=bit(i);R[7][8]=bit(6);R[8][8]=bit(7);R[8][7]=bit(8);for(let i=9;i<15;i++)R[8][14-i]=bit(i);
    for(let i=0;i<8;i++)R[8][n-1-i]=bit(i);for(let i=8;i<15;i++)R[n-15+i][8]=bit(i);R[n-8][8]=1;return R};
  const pen=R=>{let p=0;for(let r=0;r<n;r++){let run=1;for(let c=1;c<n;c++){if(R[r][c]===R[r][c-1])run++;else{if(run>=5)p+=run-2;run=1}}if(run>=5)p+=run-2}
    for(let c=0;c<n;c++){let run=1;for(let r=1;r<n;r++){if(R[r][c]===R[r-1][c])run++;else{if(run>=5)p+=run-2;run=1}}if(run>=5)p+=run-2}
    for(let r=0;r<n-1;r++)for(let c=0;c<n-1;c++){const s=R[r][c]+R[r][c+1]+R[r+1][c]+R[r+1][c+1];if(s===0||s===4)p+=3}
    const P1=[1,0,1,1,1,0,1,0,0,0,0],P2=[0,0,0,0,1,0,1,1,1,0,1];
    for(let r=0;r<n;r++)for(let c=0;c<=n-11;c++){let a=true,b=true,a2=true,b2=true;for(let k=0;k<11;k++){if(R[r][c+k]!==P1[k])a=false;if(R[r][c+k]!==P2[k])b=false;if(R[c+k][r]!==P1[k])a2=false;if(R[c+k][r]!==P2[k])b2=false}if(a||b)p+=40;if(a2||b2)p+=40}
    let dk=0;R.forEach(x=>x.forEach(y=>dk+=y));p+=Math.floor(Math.abs(dk*100/(n*n)-50)/5)*10;return p};
  let best=null,bp=1e9;for(let m=0;m<8;m++){const R=withFmt(place(m),m),pp=pen(R);if(pp<bp){bp=pp;best=R}}return best}
function qrSvg(text,px){const m=qrMatrix(text);if(!m)return '';const n=m.length,q=4,s=n+2*q;px=Math.max(1,Math.floor((px||200)/s))*s;let d='';
  for(let r=0;r<n;r++)for(let c=0;c<n;c++)if(m[r][c])d+='M'+(c+q)+' '+(r+q)+'h1v1h-1z';
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+s+' '+s+'" width="'+px+'" height="'+px+'" shape-rendering="crispEdges"><rect width="'+s+'" height="'+s+'" fill="#fff"/><path d="'+d+'" fill="#000"/></svg>'}
</script>
<script>
(function(){'use strict';
const $=s=>document.querySelector(s),QS=new URLSearchParams(location.search),GTOK=QS.get('share')||QS.get('token')||'',GH=GTOK?{'X-Share':GTOK}:{};
const J=async(u,o)=>{const r=await fetch(u,Object.assign({headers:GH},o||{}));let d=null;try{d=await r.clone().json()}catch(e){}if(!r.ok)throw new Error((d&&d.error)||('Fehler '+r.status));return d!==null?d:r};
function closeGame(){try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
let mode='browse',cfg={ok:'A'},cur={path:'',parent:'',entries:[]},sel=0,stack=[];
const rows=$('#rows'),msg=$('#msg');
const say=t=>{msg.textContent=t||''};
function icon(e){return e.dir?'📁':e.zuletzt?'🕹':'🎮'}
function size(n){return n>1048576?(n/1048576).toFixed(1)+' MB':n>1024?Math.round(n/1024)+' KB':''}
function paint(){
  $('#where').textContent=cur.path||'Zuletzt gespielt · Ordner auf diesem Gerät';
  const list=[];if(cur.path)list.push({up:1,name:'⬆ eine Ebene höher'});
  list.push(...cur.entries);cur.list=list;
  rows.replaceChildren(...list.map((e,i)=>{const b=document.createElement('button');b.className='it'+(i===sel?' on':'');
    b.innerHTML='<span class="i"></span><span class="t"></span><span class="m"></span>';
    b.children[0].textContent=e.up?'':icon(e);b.children[1].textContent=e.name;b.children[2].textContent=e.dir||e.up?'':size(e.size||0);
    b.onclick=()=>{sel=i;open(e)};b.onfocus=()=>{sel=i;rows.querySelectorAll('.it').forEach((x,k)=>x.classList.toggle('on',k===i))};return b}));
  if(!list.length)rows.innerHTML='<p class="sub">Hier liegen keine SNES-Spiele (.sfc, .smc oder .zip). Mit „ROM hochladen“ lässt sich eine Datei hinzufügen.</p>';
  const on=rows.children[sel];if(on){on.scrollIntoView({block:'nearest'});try{on.focus({preventScroll:true})}catch(e){}}
}
async function browse(path,keep){say('');try{const d=await J('browse?path='+encodeURIComponent(path||''));cur={path:d.path||'',parent:d.parent||'',entries:d.entries||[]};sel=keep||0;paint()}catch(e){say(e.message)}}
function open(e){if(e.up){up();return}if(e.dir){stack.push(cur.path);browse(e.path)}else play(e.path,e.name.replace(/\.(sfc|smc|swc|fig|zip)$/i,''))}
function up(){if(!cur.path){closeGame();return}browse(cur.parent&&cur.parent!==cur.path?cur.parent:'')}
/* ---------- Emulator ---------- */
const cv=$('#cv'),cx=cv.getContext('2d');let img=null,b32=null,iw=0,ih=0;
let speed=1,nes=null,raf=0,lastT=0,acc=0,paused=false,romPath='',romName='',actx=null,proc=null,layer=false,fps=59.92;
const LUT=new Uint32Array(65536);for(let i=0;i<65536;i++){const r=(i>>11)&31,g=(i>>5)&63,b=i&31;LUT[i]=0xff000000|(((b<<3)|(b>>2))<<16)|(((g<<2)|(g>>4))<<8)|((r<<3)|(r>>2))}
let coreMod=null;async function core(){if(coreMod)return coreMod;if(!window.WebAssembly)throw new Error('Dieser Browser kann den SNES-Kern nicht ausführen (WebAssembly fehlt).');const r=await J('core');coreMod=await WebAssembly.compile(await r.arrayBuffer());return coreMod}
const RING=16384,MASK=RING-1,AL=new Float32Array(RING),AR=new Float32Array(RING);let aw=0,ar=0;
const fill=()=>(aw-ar)&MASK;
function audioStart(){
  try{const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;if(!actx)actx=new AC();if(actx.state==='suspended')actx.resume();
    if(!proc){proc=actx.createScriptProcessor(2048,0,2);proc.onaudioprocess=e=>{const o0=e.outputBuffer.getChannelData(0),o1=e.outputBuffer.getChannelData(1);
      for(let i=0;i<o0.length;i++){if(ar!==aw){o0[i]=AL[ar];o1[i]=AR[ar];ar=(ar+1)&MASK}else{o0[i]=0;o1[i]=0}}};proc.connect(actx.destination)}}catch(e){actx=null;proc=null}}
function wake(){try{if(actx&&actx.state==='suspended')actx.resume()}catch(e){}}
function audioStop(){try{if(proc){proc.disconnect();proc.onaudioprocess=null}if(actx)actx.close()}catch(e){}proc=null;actx=null;aw=ar=0}
let rpos=0,srate=32040;
function pushAudio(){if(!proc||!actx||actx.state!=='running'||!nes)return;const n=nes.e.ms_audio_frames();if(!n)return;const a=new Int16Array(nes.e.memory.buffer,nes.e.ms_audio(),n*2),step=srate/actx.sampleRate;
  while(rpos<n-1){const i=rpos|0,f=rpos-i,l=(a[i*2]*(1-f)+a[i*2+2]*f)/32768,r=(a[i*2+1]*(1-f)+a[i*2+3]*f)/32768,nx=(aw+1)&MASK;if(nx===ar)break;AL[aw]=l*.8;AR[aw]=r*.8;aw=nx;rpos+=step}
  rpos=Math.max(0,rpos-(n-1))}
async function boot(data,sr){const mod=await core();const inst=await WebAssembly.instantiate(mod,{});const e=inst.exports;
  if(!e.ms_init())throw new Error('Der SNES-Kern startet nicht.');
  const p=e.ms_alloc(data.length);new Uint8Array(e.memory.buffer,p,data.length).set(data);
  if(!e.ms_load(p,data.length))throw new Error('Das ist kein lesbares SNES-Spiel (oder es braucht einen Sonderchip, den der Kern nicht kennt).');
  srate=e.ms_rate()||32040;fps=(e.ms_fps100()||5992)/100;
  if(sr&&e.ms_sram_size())new Uint8Array(e.memory.buffer,e.ms_sram(),e.ms_sram_size()).set(sr.subarray(0,e.ms_sram_size()));
  const o={e,held:0,
    frame(){e.ms_run();pushAudio()},
    r1:0,r2:0,sync(){e.ms_input(0,this.held|this.r1);e.ms_input(1,this.r2)},
    remote(a,b){if(a!==this.r1||b!==this.r2){this.r1=a;this.r2=b;this.sync()}},
    btn(id,on){this.held=on?(this.held|(1<<id)):(this.held&~(1<<id));this.sync()},
    draw(){const w=e.ms_width(),h=e.ms_height();if(w!==iw||h!==ih){iw=w;ih=h;cv.width=w;cv.height=h;img=cx.createImageData(w,h);b32=new Uint32Array(img.data.buffer)}
      const v=new Uint16Array(e.memory.buffer,e.ms_video(),w*h);for(let i=0,n=w*h;i<n;i++)b32[i]=LUT[v[i]];cx.putImageData(img,0,0)},
    buf(n){if(!this.bp||this.bn<n){this.bp=e.ms_alloc(n);this.bn=n}return this.bp},
    state(){const n=e.ms_state_size(),p=this.buf(n);if(!e.ms_save(p,n))throw new Error('Speichern nicht möglich.');return new Uint8Array(e.memory.buffer.slice(p,p+n))},
    restore(u8){const p=this.buf(Math.max(u8.length,e.ms_state_size()));new Uint8Array(e.memory.buffer,p,u8.length).set(u8);return !!e.ms_restore(p,u8.length)},
    sram(){const n=e.ms_sram_size();if(!n)return null;return new Uint8Array(e.memory.buffer.slice(e.ms_sram(),e.ms_sram()+n))},
    setSram(u8){const n=e.ms_sram_size();if(!n||!u8)return;new Uint8Array(e.memory.buffer,e.ms_sram(),n).set(u8.subarray(0,n))}};
  e.ms_run();iw=0;sramSum=sr&&o.sram()?sum(o.sram()):0;return o}
/* Batteriespeicher (Spielstände im Spiel selbst) */
let sramSum=0;const sum=u=>{let s=0;for(let i=0;i<u.length;i+=7)s=(s*31+u[i])|0;return s+u.length};
async function fetchSram(){try{const r=await J('sram?path='+encodeURIComponent(romPath));const u=new Uint8Array(await r.arrayBuffer());return u.length?u:null}catch(e){return null}}
function saveSram(force){if(!nes||!romPath)return;const u=nes.sram();if(!u)return;const s=sum(u);if(!force&&s===sramSum)return;sramSum=s;fetch('sram?path='+encodeURIComponent(romPath),{method:'POST',body:u,headers:GH}).catch(()=>{})}
async function play(path,name){
  say('Lade …');
  try{const r=await J('rom?path='+encodeURIComponent(path));const data=new Uint8Array(await r.arrayBuffer());
    stopRun();audioStart();
    romPath=path;romName=name;nes=await boot(data,await fetchSram());rpos=0;initSpeed();
    mode='game';$('#lst').style.display='none';$('#game').style.display='flex';paused=false;lastT=0;acc=0;say('');
    if(matchMedia('(pointer:coarse)').matches)$('#tc').style.display='block';
    raf=requestAnimationFrame(loop);pushTrap();try{window.focus();$('#fz').focus()}catch(x){}}
  catch(e){stopRun();mode='browse';$('#game').style.display='none';$('#lst').style.display='flex';
    say(e.message)}}
function loop(t){raf=requestAnimationFrame(loop);if(paused||!nes){lastT=0;return}
  if(!lastT){lastT=t;return}acc+=Math.min(t-lastT,100);lastT=t;let n=0;
  if(proc&&actx&&actx.state==='running'){const f=fill();if(f>6144){acc=0}else if(f<1200&&acc<16.6/speed)acc=16.7/speed}
  const stp=1000/fps/speed;while(acc>=stp&&n<3){try{nes.frame()}catch(e){stopRun();say('Fehler im Spiel: '+e.message);back2list();return}acc-=stp;n++}
  if(n)nes.draw()}
function stopRun(){if(raf)cancelAnimationFrame(raf);raf=0;saveSram(true);nes=null;audioStop();$('#tc').style.display='none'}
function back2list(){stopRun();menuHide();mode='browse';$('#game').style.display='none';$('#lst').style.display='flex';paint()}
/* ---------- Zurück-Taste des Geräts ----------
   Im Spiel liegt ein eigener Verlaufseintrag bereit: Zurück (Android: Schritt im Verlauf) öffnet das Menü. Zurück im Menü verlässt das Gadget (zurück zu
   MovieScout, der Stand wird beim Öffnen des Menüs gesichert). Wer im Menü „Weiter“ wählt, bekommt den Eintrag wieder. */
let trap=0;
function pushTrap(){if(trap)return;try{history.pushState({snes:1},'');trap=1}catch(e){}}
addEventListener('popstate',()=>{if(!trap)return;trap=0;
  if(mode==='game')menuShow();else if(mode==='pair')pairHide();else if(mode==='menu')closeGame();else if(mode==='browse')up()});

/* ---------- Handy als Controller (Mitspieler) ----------  Handys öffnen eine Seite dieses Gadgets (über „Teilen im WLAN“) und melden ihre Tasten; dieses Gerät fragt sie ab. */
let pads={1:0,2:0,on:[]},padBusy=false,padT=0;
function padPoll(){if(padBusy)return;padBusy=true;fetch('pads',{headers:GH}).then(r=>r.json()).then(d=>{pads=d;if(nes&&(mode==='game'||mode==='menu'||mode==='pair'))nes.remote(d[1]|0,d[2]|0);if(mode==='pair')pairStatus()}).catch(()=>{}).then(()=>{padBusy=false})}
function padLoop(){padPoll();setTimeout(padLoop,(pads.on&&pads.on.length)||mode==='pair'?40:500)}padLoop();
function pairStatus(){const on=pads.on||[];$('#ps').innerHTML=[1,2].map(n=>'Spieler '+n+': '+(on.includes(n)?'<b style="color:#6fdc8c">verbunden ✓</b>':'<span style="color:#8b94a7">wartet …</span>')).join(' &nbsp;·&nbsp; ')}
async function pairShow(){mode='pair';$('#menu').style.display='none';$('#pair').style.display='flex';$('#pq').textContent='';$('#ph').textContent='';pairStatus();
  let base='',pw='',why='';
  try{const l=await J('/api/lan'),sh=await J('/api/share/status');
    if(l&&l.ip&&l.port&&sh.role==='host'){base='http://'+l.ip+':'+l.port+'/api/x/snes/pad';if(sh.enabled&&sh.password)pw=sh.password;else why='share'}else why='lan'}catch(e){why='lan'}
  if(why==='share'){$('#ph').textContent='Zuerst oben in MovieScout „Teilen im WLAN“ einschalten und ein Passwort vergeben. Danach diese Seite noch einmal öffnen.';return}
  if(why){$('#ph').textContent='Die Adresse dieses Geräts ist nicht zu ermitteln. Läuft MovieScout direkt auf diesem Gerät und ist es im WLAN?';return}
  const card=(n,t)=>{const u=base+'?share='+encodeURIComponent(pw)+'&p='+n,c=document.createElement('div');c.className='c';c.innerHTML='<b>'+t+'</b>'+qrSvg(u,200)+'<small>'+base+'?p='+n+'</small>';return c};
  $('#pq').append(card(2,'Spieler 2'),card(1,'Spieler 1 (Handy statt Fernbedienung)'));
  $('#ph').textContent='Handy im selben WLAN, Kamera auf den Code richten, Link öffnen, Handy quer halten. Zurück oder OK schließt dieses Fenster.'}
function pairHide(){$('#pair').style.display='none';mode='menu';$('#menu').style.display='flex';menuPaint()}
/* ---------- Tempo ----------  (PAL-Spiele laufen mit 50 statt 60 Bildern: auf 60 Hz sind sie ein Fünftel zu schnell, die Musik fällt auf) */
const SPEEDS=[1,.9,.83,.75];
function applySpeed(){}
function initSpeed(){let v=0;try{v=parseFloat(localStorage.getItem('snes_sp:'+romName))||0}catch(e){}
  if(!v){v=1}speed=v;applySpeed()}
function cycleSpeed(){const i=SPEEDS.findIndex(x=>Math.abs(x-speed)<.015);speed=SPEEDS[(i+1)%SPEEDS.length];applySpeed();try{localStorage.setItem('snes_sp:'+romName,String(speed))}catch(e){}}
/* ---------- Zwei Tasten auf der Fernbedienung ----------
   Fernbedienungen senden meist nur eine Taste auf einmal: Wird die Richtung losgelassen, kurz bevor OK/B kommt, bleibt sie gedrückt, bis OK/B losgelassen wird. */
let combo=false;try{combo=localStorage.getItem('snes_combo')==='1'}catch(e){}
const DIRS=['U','D','L','R'],relT={},latched={};
function dirUp(b){if(!combo){press(b,false);return}clearTimeout(relT[b]);relT[b]=setTimeout(()=>{delete relT[b];if(!latched[b])press(b,false)},110)}
function otherDown(){for(const b of DIRS)if(relT[b]){clearTimeout(relT[b]);delete relT[b];latched[b]=true;setTimeout(()=>{if(latched[b]){delete latched[b];press(b,false)}},700)}}
function releaseLatch(){for(const b of DIRS){clearTimeout(relT[b]);delete relT[b];if(latched[b]){delete latched[b];press(b,false)}}}
function dirDown(b){for(const d of DIRS){clearTimeout(relT[d]);delete relT[d];if(latched[d]){delete latched[d];if(d!==b)press(d,false)}}press(b,true)}
function keyDown(b){if(DIRS.includes(b)){dirDown(b);return}otherDown();if(b==='OK')okPress(true);else press(b,true)}
function keyUp(b){if(DIRS.includes(b)){dirUp(b);return}if(b==='OK')okPress(false);else press(b,false);releaseLatch()}
/* ---------- Tasten ---------- */
const BT={B:0,Y:1,SEL:2,STA:3,U:4,D:5,L:6,R:7,A:8,X:9,LB:10,RB:11};
const held={};
let hudOn=false,hudRaw='',keyN=0;
const CHR=((navigator.userAgent.match(/Chrome\/(\d+)/)||[])[1])||'?';
const HG=[['U','▲'],['D','▼'],['L','◀'],['R','▶'],['A','A'],['B','B'],['X','X'],['Y','Y'],['LB','L'],['RB','R'],['SEL','Sel'],['STA','Sta']];
function hud(){const h=$('#hud');h.style.display=hudOn?'block':'none';if(!hudOn)return;const ae=document.activeElement,er=(window.__errs||[]).slice(-2);
  h.innerHTML=HG.map(([b,g])=>'<b'+(held[b]?' class="on"':'')+'>'+g+'</b>').join('')+'<i>'+(hudRaw||'Taste drücken …')+'</i><i>Chrome '+CHR+' · '+mode+' · Fokus '+(ae?(ae.id||ae.tagName):'-')+' · Tasten '+keyN+'</i>'+(er.length?'<i style="color:#ff8a8a">'+er.join(' | ')+'</i>':'')}

function press(b,on){if(!nes)return;let k=BT[b];if(held[b]===on)return;held[b]=on;setTimeout(hud,0);
  if(b==='A'){k=cfg.ok==='B'?BT.B:BT.A;if(layer)k=cfg.ok==='B'?BT.Y:BT.X}else if(b==='B'&&layer)k=BT.Y;
  nes.btn(k,on)}
function okPress(on){press('A',on);if(cfg.ok==='AB')press('B',on)}
function release(){for(const b in kt)delete kt[b];Object.keys(relT).forEach(b=>{clearTimeout(relT[b]);delete relT[b]});Object.keys(latched).forEach(b=>delete latched[b]);Object.keys(held).forEach(b=>press(b,false))}
const KMAP=(e)=>{const k=e.key,c=e.keyCode,cd=e.code,blank=(k==='Unidentified'||k==='');
  if(k==='ArrowUp'||cd==='ArrowUp'||blank&&c===38)return'U';if(k==='ArrowDown'||cd==='ArrowDown'||blank&&c===40)return'D';if(k==='ArrowLeft'||cd==='ArrowLeft'||blank&&c===37)return'L';if(k==='ArrowRight'||cd==='ArrowRight'||blank&&c===39)return'R';
  if(k==='Enter'||k==='Select'||c===23||c===66||k==='x'||k==='X')return'OK';
  if(k==='c'||k==='C')return'X';if(k==='v'||k==='V')return'Y';if(k==='q'||k==='Q')return'LB';if(k==='w'||k==='W')return'RB';
  if(k==='z'||k==='Z'||k==='y'||k==='Y'||k==='MediaPlayPause'||c===85||c===179||k==='MediaPlay'||k==='MediaPause')return'B';
  if(k==='s'||k==='S'||k==='Tab'||k==='MediaFastForward'||c===90&&k!=='z'&&k!=='Z')return'STA';
  if(k==='a'||k==='A'||k==='Shift'||c===109||k==='MediaRewind'||c===89&&k!=='y'&&k!=='Y')return'SEL';if(c===96||c===100)return'OK';if(c===97||c===99)return'B';if(c===108)return'STA';return''};
const isMenuKey=e=>e.key==='Home'||e.key==='BrowserHome'||e.key==='ContextMenu'||e.keyCode===3||e.keyCode===82||e.key==='m'||e.key==='M';
const isBack=e=>e.key==='Escape'||e.key==='Backspace'||e.key==='GoBack'||e.key==='BrowserBack'||e.keyCode===4;
addEventListener('blur',()=>{release()});document.addEventListener('visibilitychange',()=>{if(document.hidden)release()});document.addEventListener('focusout',e=>{if(!e.relatedTarget&&mode==='game')setTimeout(()=>{if(!document.hasFocus())release()},50)});
addEventListener('keydown',e=>{
  if(mode==='pair'){e.preventDefault();pairHide();return}
  if(mode==='browse'){const n=(cur.list||[]).length;
    if(e.key==='ArrowDown'){e.preventDefault();if(n){sel=(sel+1)%n;paint()}}else if(e.key==='ArrowUp'){e.preventDefault();if(n){sel=(sel+n-1)%n;paint()}}
    else if(e.key==='Enter'||e.key==='Select'||e.keyCode===23||e.keyCode===66){e.preventDefault();if(cur.list&&cur.list[sel])open(cur.list[sel])}
    else if(isBack(e)){e.preventDefault();up()}return}
  if(mode==='menu'){e.preventDefault();const n=mitems.length;
    if(e.key==='ArrowDown'){msel=(msel+1)%n;menuPaint()}else if(e.key==='ArrowUp'){msel=(msel+n-1)%n;menuPaint()}
    else if(e.key==='Enter'||e.key==='Select'||e.keyCode===23||e.keyCode===66){mitems[msel].go()}else if(isMenuKey(e)||isBack(e)){menuHide()}return}
  if(mode==='game'){wake();
    if(isMenuKey(e)||isBack(e)){e.preventDefault();menuShow();return}
    const b=KMAP(e);if(!b)return;e.preventDefault();kt[b]=performance.now();if(e.repeat)rep[b]=1;keyDown(b)}});
document.addEventListener('keyup',e=>{if(mode!=='game')return;const b=KMAP(e);if(!b)return;e.preventDefault();delete kt[b];keyUp(b)});
/* Sicherung gegen verlorene „Taste losgelassen“-Meldungen (Figur rennt dann endlos): Sendet eine Fernbedienung beim Gedrückthalten Wiederholungen, gilt eine Taste
   als losgelassen, wenn länger als 0,7 s keine mehr kommt. Fernbedienungen ohne Wiederholungen bleiben unberührt. */
const kt={},rep={};setInterval(()=>{const now=performance.now();for(const b in kt)if(rep[b]&&now-kt[b]>700){delete kt[b];keyUp(b)}},150);
/* Gamepad-Schnittstelle: nur auf Wunsch (Einstellung). Wer navigator.getGamepads() abfragt, nimmt dem Android-WebView am Fernseher die Pfeiltasten weg:
   sie landen dann im Gamepad-Zweig statt als Tastenereignis. Controller am TV melden sich ohnehin als Tasten (siehe KMAP). */
let gpPrev={};function gpStart(){setInterval(()=>{if(mode==='browse'||!navigator.getGamepads)return;const g=[...navigator.getGamepads()].find(x=>x&&x.connected&&x.mapping==='standard');if(!g)return;
  const bt=i=>!!(g.buttons[i]&&g.buttons[i].pressed),ax=(i,s)=>g.axes[i]*s>.5;
  const st={A:bt(1),B:bt(0),X:bt(3),Y:bt(2),LB:bt(4),RB:bt(5),SEL:bt(8),STA:bt(9),U:bt(12)||ax(1,-1),D:bt(13)||ax(1,1),L:bt(14)||ax(0,-1),R:bt(15)||ax(0,1)},home=bt(16);
  if(mode==='game'){for(const k in st)if(st[k]!==!!gpPrev[k]){if(k==='A')okPress(st[k]);else press(k,st[k])}if(home&&!gpPrev.home)menuShow()}
  gpPrev=Object.assign({},st,{home})},16)}
/* Touch */
[['b_u','U'],['b_d','D'],['b_l','L'],['b_r','R'],['b_a','A'],['b_b','B'],['b_x','X'],['b_y','Y'],['b_lb','LB'],['b_rb','RB'],['b_sel','SEL'],['b_sta','STA']].forEach(([id,b])=>{const el=$('#'+id);
  const on=v=>e=>{e.preventDefault();if(v){try{el.setPointerCapture(e.pointerId)}catch(x){}el.classList.add('d')}else el.classList.remove('d');press(b,v)};
  el.addEventListener('pointerdown',on(true));el.addEventListener('pointerup',on(false));el.addEventListener('pointercancel',on(false))});
$('#b_m').addEventListener('pointerdown',e=>{e.preventDefault();menuShow()});
addEventListener('touchstart',()=>{wake();if(mode==='game')$('#tc').style.display='block'},{passive:true});addEventListener('pointerdown',wake);
/* ---------- Menü ---------- */
let mitems=[],msel=0;
async function saveState(){try{saveSram(true);await J('state?path='+encodeURIComponent(romPath),{method:'POST',body:nes.state()});return 'Stand gespeichert.'}catch(e){return 'Speichern nicht möglich: '+e.message}}
async function getState(slot){try{const r=await J('state?'+(slot?'slot=auto&':'')+'path='+encodeURIComponent(romPath));const u=new Uint8Array(await r.arrayBuffer());return u.length?u:null}catch(e){return null}}
async function loadState(){let u=await getState(false),was='Stand geladen.';if(!u){u=await getState(true);was='Letzten Stand geladen (automatisch gesichert).'}if(!u)return 'Es gibt noch keinen gespeicherten Stand.';return nes.restore(u)?was:'Dieser Stand passt nicht zum Spiel.'}
function menuShow(){if(!nes)return;autosave();release();paused=true;mode='menu';msel=0;$('#mt').textContent=romName;
  const act=(f)=>async()=>{const r=await f();menuHide(r)};
  mitems=[{t:'▶ Weiter',go:()=>menuHide()},{t:'💾 Stand speichern',go:act(saveState)},{t:'📂 Stand laden',go:act(loadState)},
    {t:'Start drücken',go:()=>{menuHide();press('STA',true);setTimeout(()=>press('STA',false),120)}},{t:'Select drücken',go:()=>{menuHide();press('SEL',true);setTimeout(()=>press('SEL',false),120)}},
    {t:'L drücken',go:()=>{menuHide();press('LB',true);setTimeout(()=>press('LB',false),120)}},{t:'R drücken',go:()=>{menuHide();press('RB',true);setTimeout(()=>press('RB',false),120)}},
    {t:'📱 Handy-Controller (Mitspieler)',go:()=>pairShow()},
    {t:'',layerItem:1,go:()=>{layer=!layer;release();tempoLabel();menuPaint()}},
    {t:'',tempoItem:1,go:()=>{cycleSpeed();tempoLabel();menuPaint()}},
    {t:'',comboItem:1,go:()=>{combo=!combo;try{localStorage.setItem('snes_combo',combo?'1':'0')}catch(e){}if(!combo)releaseLatch();tempoLabel();menuPaint()}},
    {t:'↩ Zurück zur Liste',go:()=>back2list()}];
  tempoLabel();$('#menu').style.display='flex';menuPaint()}
function tempoLabel(){const a=mitems.find(x=>x.tempoItem),c=mitems.find(x=>x.comboItem),l=mitems.find(x=>x.layerItem);if(l)l.t='🎚 Fernbedienung: OK/⏯ = '+(layer?'X/Y':'A/B');if(a)a.t='🐢 Tempo: '+Math.round(speed*100)+' %';if(c)c.t='🎛 Zwei Tasten (Fernbedienung): '+(combo?'an':'aus')}
function menuPaint(){const m=$('#mi');m.replaceChildren(...mitems.map((x,i)=>{const b=document.createElement('button');b.className='it'+(i===msel?' on':'');b.textContent=x.t;b.onclick=()=>{msel=i;x.go()};b.onfocus=()=>{msel=i;m.querySelectorAll('.it').forEach((y,k)=>y.classList.toggle('on',k===i))};return b}));const f=m.children[msel];if(f)try{f.focus({preventScroll:true})}catch(e){}}
function menuHide(note){$('#menu').style.display='none';setTimeout(hud,0);if(mode==='menu'){mode='game';paused=false;lastT=0;pushTrap();try{$('#fz').focus()}catch(e){}}if(typeof note==='string'&&note){const t=document.createElement('div');t.textContent=note;t.style.cssText='position:fixed;top:14px;left:50%;transform:translateX(-50%);background:#161b26;color:#fff;padding:8px 16px;border-radius:10px;z-index:9;font-size:16px';document.body.appendChild(t);setTimeout(()=>t.remove(),1800)}}
/* Auto-Sicherung: Zurück beendet das Spiel sofort, dafür sichert die Seite alle 20 s im Hintergrund (beim Verlassen reicht die Zeit nicht für größere Daten). */
let asBusy=false;function autosave(){if(!nes||!romPath||asBusy)return;saveSram(false);asBusy=true;let body;try{body=nes.state()}catch(e){asBusy=false;return}
  fetch('state?slot=auto&path='+encodeURIComponent(romPath),{method:'POST',body,headers:GH}).catch(()=>{}).then(()=>{asBusy=false})}
setInterval(()=>{if(mode==='game'&&!document.hidden)autosave()},20000);document.addEventListener('visibilitychange',()=>{if(document.hidden)autosave()});
/* Upload */
$('#up').onchange=async e=>{const f=e.target.files[0];if(!f)return;say('Lade hoch …');
  try{if(f.size>8388608)throw new Error('Datei zu groß (höchstens 8 MB).');await J('upload?name='+encodeURIComponent(f.name),{method:'POST',body:await f.arrayBuffer()});say('Hinzugefügt: '+f.name);browse(cur.path||'')}catch(x){say(x.message)}e.target.value=''};
(async()=>{try{cfg=await J('config')}catch(e){}if(cfg.gamepad)gpStart();browse('')})();
window.__snes={get nes(){return nes},get mode(){return mode},play,browse,get layer(){return layer}};window.__snes_pads=()=>pads.on||[];
})();
</script></body></html>

'''

_PAD = r'''<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"><title>SNES – Handy-Controller</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;-webkit-touch-callout:none}
html,body{margin:0;height:100%;background:#0d1017;color:#eef1f7;font:16px/1.3 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;overflow:hidden;touch-action:none;user-select:none;-webkit-user-select:none}
#top{position:fixed;left:0;right:0;top:0;height:46px;display:flex;align-items:center;justify-content:center;gap:10px;z-index:3}
#st{font-size:15px;color:#9aa3b5} #st.ok{color:#6fdc8c} #st.bad{color:#ff8a8a}
.pl{border:2px solid #39425a;background:#161b26;color:#eef1f7;border-radius:10px;padding:6px 14px;font:inherit;font-weight:700}
.pl.on{border-color:#e5484d;background:#2a1a1d}
.b{position:absolute;touch-action:none;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:24px;border-radius:50%;background:#1d2434;border:3px solid #39425a;color:#fff}
.b.sq{border-radius:14px;font-size:15px} .b.d{background:#e5484d;border-color:#ff9aa0}
#dp{position:absolute;left:3vw;bottom:5vh;width:min(42vw,62vh);height:min(42vw,62vh);border-radius:50%;background:#161b26;border:3px solid #39425a;touch-action:none}
#dp i{position:absolute;color:#6b758c;font-style:normal;font-size:30px;line-height:1}
#dp i.on{color:#fff}
#fs{position:fixed;right:10px;top:8px;z-index:4;width:auto}
#msg{position:fixed;inset:0;display:none;align-items:center;justify-content:center;text-align:center;padding:30px;background:#0d1017;z-index:9;font-size:18px}
</style></head><body>
<div id="top"><button class="pl" id="p1">Spieler 1</button><span id="st">verbinde …</span><button class="pl" id="p2">Spieler 2</button></div>
<div id="dp"><i style="left:50%;top:8%;transform:translateX(-50%)" id="i_u">▲</i><i style="left:50%;bottom:8%;transform:translateX(-50%)" id="i_d">▼</i><i style="left:8%;top:50%;transform:translateY(-50%)" id="i_l">◀</i><i style="right:8%;top:50%;transform:translateY(-50%)" id="i_r">▶</i></div>
<div id="fb" style="position:absolute;right:3vw;bottom:5vh;width:min(40vw,60vh);height:min(40vw,60vh)"><div class="b" data-k="X" style="left:33%;top:0;width:34%;height:34%">X</div><div class="b" data-k="B" style="left:33%;bottom:0;width:34%;height:34%">B</div><div class="b" data-k="Y" style="left:0;top:33%;width:34%;height:34%">Y</div><div class="b" data-k="A" style="right:0;top:33%;width:34%;height:34%">A</div></div><div class="b sq" data-k="LB" style="left:3vw;top:52px;width:24vw;height:14vh">L</div><div class="b sq" data-k="RB" style="right:3vw;top:52px;width:24vw;height:14vh">R</div><div class="b sq" data-k="SEL" style="left:calc(50% - 92px);bottom:6vh;width:84px;height:38px">Select</div><div class="b sq" data-k="STA" style="left:calc(50% + 8px);bottom:6vh;width:84px;height:38px">Start</div>
<div id="msg"></div>
<script>
(function(){'use strict';
const $=s=>document.querySelector(s),QS=new URLSearchParams(location.search),GTOK=QS.get('share')||QS.get('token')||'',GH=GTOK?{'X-Share':GTOK,'Content-Type':'application/json'}:{'Content-Type':'application/json'};
const BIT={B:0,Y:1,SEL:2,STA:3,U:4,D:5,L:6,R:7,A:8,X:9,LB:10,RB:11};
let P=parseInt(QS.get('p')||localStorage.getItem('pad_p')||'2',10);if(P!==1)P=2;let mask=0,last=-1,busy=false,okT=0,pend=false;
function setP(n){P=n;try{localStorage.setItem('pad_p',String(n))}catch(e){}$('#p1').classList.toggle('on',n===1);$('#p2').classList.toggle('on',n===2);send(true)}
$('#p1').onclick=()=>setP(1);$('#p2').onclick=()=>setP(2);
async function send(force){if(busy){pend=true;return}if(!force&&mask===last&&performance.now()-okT<450)return;busy=true;const m=mask;
  try{const r=await fetch('padset',{method:'POST',headers:GH,body:JSON.stringify({p:P,m})});if(r.status===401||r.status===403){bad('Kein Zugriff: Handy braucht das Teilen-Passwort (Adresse neu scannen).');return}
    const d=await r.json();if(d&&d.ok){last=m;okT=performance.now();$('#st').textContent='Spieler '+P+' · verbunden';$('#st').className='ok'}else bad((d&&d.error)||'Fehler')}
  catch(e){$('#st').textContent='keine Verbindung …';$('#st').className='bad'}
  busy=false;if(pend){pend=false;send(false)}}
function bad(t){$('#st').textContent=t;$('#st').className='bad';busy=false}
function set(id,on){const b=BIT[id];if(b===undefined)return;const n=on?(mask|(1<<b)):(mask&~(1<<b));if(n===mask)return;mask=n;if(on&&navigator.vibrate)try{navigator.vibrate(12)}catch(e){}send(false)}
document.querySelectorAll('.b').forEach(el=>{const id=el.dataset.k;const dn=e=>{e.preventDefault();try{el.setPointerCapture(e.pointerId)}catch(x){}el.classList.add('d');set(id,true)},up=e=>{e.preventDefault();el.classList.remove('d');set(id,false)};
  el.addEventListener('pointerdown',dn);el.addEventListener('pointerup',up);el.addEventListener('pointercancel',up);el.addEventListener('lostpointercapture',up)});
/* Steuerkreuz als eine Fläche: Richtung aus der Fingerlage, auch schräg, und der Finger darf weiterrutschen */
const dp=$('#dp');let dpid=-1;
function dir(e){const r=dp.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5,t=.12;
  const st={U:y<-t,D:y>t,L:x<-t,R:x>t};if(Math.abs(x)>Math.abs(y)*2.2){st.U=st.D=false}else if(Math.abs(y)>Math.abs(x)*2.2){st.L=st.R=false}
  for(const k in st){set(k,st[k]);const i=$('#i_'+k.toLowerCase());if(i)i.classList.toggle('on',st[k])}}
function dpOff(){for(const k of ['U','D','L','R']){set(k,false);const i=$('#i_'+k.toLowerCase());if(i)i.classList.remove('on')}}
dp.addEventListener('pointerdown',e=>{e.preventDefault();dpid=e.pointerId;try{dp.setPointerCapture(dpid)}catch(x){}dir(e)});
dp.addEventListener('pointermove',e=>{if(e.pointerId===dpid){e.preventDefault();dir(e)}});
const dpEnd=e=>{if(e.pointerId===dpid){dpid=-1;dpOff()}};dp.addEventListener('pointerup',dpEnd);dp.addEventListener('pointercancel',dpEnd);
function release(){mask=0;dpOff();document.querySelectorAll('.b.d').forEach(x=>x.classList.remove('d'));send(true)}
addEventListener('blur',release);addEventListener('pagehide',release);document.addEventListener('visibilitychange',()=>{if(document.hidden)release()});
document.addEventListener('contextmenu',e=>e.preventDefault());document.addEventListener('touchmove',e=>e.preventDefault(),{passive:false});
setInterval(()=>send(false),400);setP(P);
try{if(navigator.wakeLock)navigator.wakeLock.request('screen').catch(()=>{})}catch(e){}
function orient(){const m=$('#msg');if(innerHeight>innerWidth*1.05){m.style.display='flex';m.textContent='Bitte das Handy quer halten.'}else m.style.display='none'}
addEventListener('resize',orient);orient();
window.__pad={get mask(){return mask},set};
})();
</script></body></html>
'''

_B64 = (
    'eNrsvQlgXEWSKPgy31n13qv3JNtYtgy8qmV3PfNxQ8/vcfcapqHoMWdv9/zd/X//7v5dYBp3Q0kcktWanj89uHwfGLC5DwPmtrkPA+a2jbkvA+a+7xvMZQ'
    'wYeyMi31mqkqqkklTCFlh6L18ekRGRkZGRkZHSkdOPZZIksSMyR0jSEWwGm3EEnzFDOkKbQT/SEYr4A4nwSY6S4E2CfwzeZfGqzvDTzRnRj+QnS/KCpnlN'
    'hiSllJTBVAnb5PAvlTbT+KJSkvhJpaSdPz/tnxTQGPgO/rdsSY59UOAfZ8AbnOmcUuBNSuH/jO3E286f+v8wZDaWMiTiM0nhCoefFP1wA5k0pelpI2UAzx'
    'ogpzSWpjKGxFQ1lWIpKiZFQosEqpRiyLkSVSQeU6F4g+JQAXzkO9H/E//hwC9IbfzP1gK+AsrLyGQ8paVShrpzwmMg52GMwBhLaT7eFFVWZEXT6J8Mz5oW'
    'vMX/4Q9Lqel0msEvNa0yljYUpsO7oSpclXRQLQz84TB68a+isxPYPZl7MiqQpqgUPc0AxSdfLLqmfqW2p3bstGOP7/xXLo3pnNbVefzh06d1HT7tuO5jOo'
    '8/7thpx3VJV6fGRh+6jzlq2vGHd077Y+e06UdL16R2iT4d+eejjoGnI489oX2adG1qQvkvh//zkV1/OFq6LjU6+n7McSf8uevwE45vb5euT40pTZ/edWTX'
    'NOmGlBd9+MPxx8Fje/u0TijV2XX4UdO6j/nDNOnGVJPIc+QJxxzePa1z+jHHHyfdlEqLxGOOO6ZLujllibejptH7qlRKvHf++Tjp1pQrXv4EbXRO+xMWvz'
    'sACNOm/+v0rmnHQk1/PF66J9XS48OR3eLbvSnTr3UagCutiTrbecyR7cf892mHT4df0tqUU5IurQu68OfjosT7gsQ/HD3tyC6/0vVBYZGISfcHSe3HH3nU'
    '4X868thp0gMB8cKkw6efMO0PULH0YNRUlP+heHcFYxx+1JFdR0oPl/lAnXgkZRw7/fAj29uP/4P0mavDMyH2c3rEiqXNrgaPiOBvXcwr4N9Cz8RP0nf0/C'
    '/HHNV1tPS9m4Lno6cd86eju6Qf6APxj7TVdYLnw//YCcBOl36kz8Qm0jbXhmdiFgHYdoJg+pHd06RiU1q023V85zRpZhN+6ESumtWEjf3xhOk/33tvaTal'
    'T4eqpTlNlv8o6prblFo5gUl5Zt6dGd/6t/9hz0k/22vvn//df/zF30/+5a/+lyn77PsPv95v//wBv/nHqQcedPAhhx722//1d7//p//0v/3v/8d//i//53'
    '/9v/7v/+e//b//3+FHHPnPfzhq2h//dPQxhbb2Y487/oSOzuldf+7+l7/863//t7/++4kzimwmm8VmszlsLpvH5rMFbCFbxE5ii9nJ7BR2KlvClrLT2Ons'
    'DHYmO4udzc5h57Lz2PlsGbuAXcguYsvZxewSdim7jF3OrmBXshVsJbuKXc2uYdey69j17AZ2I7uJ3cxWsVvYrew2tprdzu5gd7K72N3sHnYvW8PWsnXsPr'
    'ae3c8eYA+yh9jD7BH2KHuMPc6eYE+yDewp9jR7hm1kz7Ln2PPsBfYie4m9zF5hr7LX2OvsDfYme4u9zd5h77L32PvsA/Yh+4h9zD5hn7LP2OdsE/uCfcm+'
    'Yl+zb9hm9i3bwr5j37Mf2Fb2I9vGtrMin8ln8dl8Dp/L5/H5fAFfyBfxk/hifjI/hZ/Kl/Cl/DR+Oj+Dn8nP4mfzc/i5/Dx+Pl/GL+AX8ov4cn4xv4Rfyi'
    '/jl/Mr+JV8BV/Jr+JX82v4tfw6fj2/gd/Ib+I381X8Fn4rv42v5rfzO/id/C5+N7+H38vX8LV8Hb+Pr+f38wf4g/wh/jB/hD/KH+OP8yf4k3wDf4o/zZ/h'
    'G/mz/Dn+PH+Bv8hf4i/zV/ir/DX+On+Dv8nf4m/zd/i7/D3+Pv+Af8g/4h/zT/in/DP+Od/Ev+Bf8q/41/wbvpl/y7fw7/j3/Ae+lf/It/HtvCjPlGfJs+'
    'U58lx5njxfXiAvlBfJJ8mL5ZPlU+RT5SXyUvk0+XT5DPlM+Sz5bPkc+Vz5PPl8eZl8gXyhfJG8XL5YvkS+VL5Mvly+Qr5SXiFfJV8tXyNfK18nXy/fIN8o'
    '3yTfLK+Sb5FvlW+TV8u3y3fId8p3yXfL98j3ymvktfI6+T55vXy//ID8oPyQ/LD8iPyo/Jj8uPyE/KS8QX5Kflp+Rt4oPys/Jz8vvyC/KL8kvyy/Ir8qvy'
    'a/Lr8hvym/Jb8tvyO/K78nvy9/IH8ofyR/LH8ifyp/Jn8ub5K/kL+Uv5K/lr+Rv5W3yN/J38s/yFvlH+Vt8na5qMxUZimzlTnKXGWeMl9ZoFyhXKncq6xR'
    '1irrlPuU9cr9ygPKg8pDysPKI8qjymPK48oTypPKBuUp5WnlGWWj8qzynPK88oLyovKS8rLyivKq8pryuvKG8qbylvK28o7yrvKe8r7ygfKh8pHysfKJ8q'
    'nymfK5skn5QvlS+Ur5WvlG2ax8q2xRvlO+V35Qtio/KtuU7UpRnanOUmerc9S56jx1vrpAXaguUk9SF6snq6eop6pL1KXqaerp6hnqmepZ6tnqOeq56nnq'
    '+eoy9QL1QvUidbl6sXqJeql6mXq5eoV6pbpCXalepV6tXqNeq16nXq/eoN6o3qTerK5Sb1FvVW9TV6u3q3eod6p3qXer96j3qmvUteo69T51vXq/+oD6oP'
    'qQ+rD6iPqo+pj6uPqE+qS6QX1KfVp9Rt2oPqs+pz6vvqC+qL6kvqy+or6qvqa+rr6hvqm+pb6tvqO+q76nvq9+oH6ofqR+rH6ifqp+pn6ublK/UL9Uv1K/'
    'Vr9RN6vfqlvU79Tv1R/UreqP6jZ1u1rUZmqztNnaHG2uNk+bry3QFmqLtJO0xdrJ2inaqdoSbal2mna6doZ2pnaWdrZ2jnaudp52vrZMu0C7ULtIW65drF'
    '2iXapdpl2uXaFdqa3QVmpXaVdr12jXatdp12s3aDdqN2k3a6u0W7Rbtdu01drt2h3andpd2t3aPdq92hptrbZOu09br92vPaA9qD2kPaw9oj2qPaY9rj2h'
    'Palt0J7Sntae0TZqz2rPac9rL2gvai9pL2uvaK9qr2mva29ob2pvaW9r72jvau9p72sfaB9qH2kfa59on2qfaZ9rm7QvtC+1r7SvtW+0zdq32hbtO+177Q'
    'dtq/ajtk3brhX1mfosfbY+R5+rz9Pn6wv0hfoi/SR9sX6yfop+qr5EX6qfpp+un6GfqZ+ln62fo5+rn6efry/TL9Av1C/Sl+sX65fol+qX6ZfrV+hX6iv0'
    'lfpV+tX6Nfq1+nX69foN+o36TfrN+ir9Fv1W/TZ9tX67fod+p36Xfrd+j36vvkZfq6/T79PX6/frD+gP6g/pD+uP6I/qj+mP60/oT+ob9Kf0p/Vn9I36s/'
    'pz+vP6C/qL+kv6y/or+qv6a/rr+hv6m/pb+tv6O/q7+nv6+/oH+of6R/rH+if6p/pn+uf6Jv0L/Uv9K/1r/Rt9s/6tvkX/Tv9e/0Hfqv+ob9O360VjpjHL'
    'mG3MMeYa84z5xgJjobHIOMlYbJxsnGKcaiwxlhqnGacbZxhnGmcZZxvnGOca5xnnG8uMC4wLjYuM5cbFxiXGpcZlxuXGFcaVxgpjpXGVcbVxjXGtcZ1xvX'
    'GDcaNxk3Gzscq4xbjVuM1Ybdxu3GHcadxl3G3cY9xrrDHWGuuM+4z1xv3GA8aDxkPGw8YjxqPGY8bjxhPGk8YG4ynjaeMZY6PxrPGc8bzxgvGi8ZLxsvGK'
    '8arxmvG68YbxpvGW8bbxjvGu8Z7xvvGB8aHxkfGx8YnxqfGZ8bmxyfjC+NL4yvja+MbYbHxrbDG+M743fjC2Gj8a24ztRjE1MzUrNTs1JzU3NS81P7UgtT'
    'C1KHVSanHq5NQpqVNTS1JLU6elTk+dkbrWvd69w73TvdG9wd3o3u3e5d7nPumucR9zn3Wfcx9017uPus+4D7kb3Ofd291b3Fvdm9zVqWuUq5VblFXKVvsH'
    '+3v7O/v09BnpM9Nnpc9On5M+N31e+vz0svQF6QvTF6WXpy9OX5K+NH1Z+vL0Fekr0yvSK9NXpa9OX5O+Nn1d+vr0Dekb0zelb06vSt+SvjV9W3p1+vb0He'
    'k703el707fk743vSa9Nr0ufV96ffr+9APpB9MPpR9OP5J+NP1Y+vH0E+kn0xvST6WfTj+T3ph+Nv1c+vn0C+kX0y+lX06/kn41/Vr69fQb6TfTb6XfTr+T'
    'fjf9Xvr99AfpD9MfpT9Of5L+NP1Z+vP0pvQX6S/TX6W/Tn+T3pz+Nr0l/V36+/QP6a3pH9Pb0tvTRXOmOcucbc4x55rzzPnmAnOhucg8yVxsnmyeYp5qLj'
    'GXmqeZp5tnmGeaZ5lnm+eY55rnmeeby8wLzAvNi8zl5sXmJeal5mXm5eYV5pXmCnOleZV5tXmNea15nXm9eYN5o3mTebO5yrzFvNW8zVxt3m7eYd5p3mXe'
    'bd5j3muuMdea68z7zPXm/eYD5oPmQ+bD5iPmo+Zj5uPmE+aT5gbzKfNp8xlzo/ms+Zz5vPmC+aL5kvmy+Yr5qvma+br5hvmm+Zb5tvmO+a75nvm++YH5of'
    'mR+bH5ifmp+Zn5ubnJ/ML80vzK/Nr8xtxsfmtuMb8zvzd/MLeaP5rbzO1m0ZppzbJmW3OsudY8a761wFpoLbJOshZbJ1unWKdaS6yl1mnW6dYZ1pnWWdbZ'
    '1jnWudZ51vnWMusC60LrImu5dbF1iXWpdZl1uXWFdaW1wlppXWVdbV1jXWtdZ11v3WDdaN1k3Wytsm6xbrVus1Zbt1t3WHdad1l3W/dY91prrLXWOus+a7'
    '11v/WA9aD1kPWw9Yj1qPWY9bj1hPWktcF6ynraesbaaD1rPWc9b71gvWi9ZL1svWK9ar1mvW69Yb1pvWW9bb1jvWu9Z71vfWB9aH1kfWx9Yn1qfWZ9bm2y'
    'vrC+tL6yvra+sTZb31pbrO+s760frK3Wj9Y2a7tVtGfas+zZ9hx7rj3Pnm8vsBfai+yT7MX2yfYp9qn2Enupfbp9hn2mfZZ9tn2Ofa59nn2+vcy+wL7Qvs'
    'hebl9sX2Jfal9mX25fYV9pr7BX2lfZV9vX2Nfa19nX2zfYN9o32Tfbq+xb7Fvt2+zV9u32Hfad9l323fY99r32Gnutvc6+z15v328/YD9oP2Q/bD9iP2o/'
    'Zj9uP2E/aW+wn7Kftp+xN9rP2s/Zz9sv2C/aL9kv26/Yr9qv2W/Yb9pv2W/b79jv2u/Z79sf2B/aH9kf25/Yn9qf2Z/bm+wv7HMz52WuydyVeSzzeOaJzJ'
    'OZDZmnMi9k3si8mXkn80nms8wXmfMzqzLrM09nnslszDybeS7zfObHzFuZtzPXO0ucs5xznGWZazN3Z853ljkXOBc6FznLnRczVzornHczVzvfZb7MXJC5'
    'JXN/5mLnEudS5zLncucKZ3tmpXOVc62z1LkqszVzYeY6WOPf7tzh3Onc5dzt3OO8lLnfecB5L/Np5urMt5mLMrdmHsjc66xx1jrrnPuc9c62zIPOQ86jzu'
    'nO2c65zvLM9Zl7M3Ocuc48Z76zwFnovJx50tngvJ95xnnW2ZK5OHNb5sHMIuckZ7FzsnOKc6pTdJ5ynnYeds5wnnO+z1ySuSGzJvO884LzovOS87LzivNK'
    '5hbnVudt54PMO85XmUszqzMPZV51XnNed95w3nTecmY6tzmrncedd533nG+dyzI3ZtZm3nc+cD50PnI+dj5xXs3c6NzknOl8mPnK+Tpzeeb2zMOZT53PnM'
    '+dTc4XzpfOLOdmZ5XzhPO1842z2bkic1NmXWaL853zvfODc5qz1Xkt86OzzdnufJQput9krszckXkkM9Od5c5257hz3XnubGe+e4PziHONs8A9z1mRuTlz'
    'X2ahu8g9yV3snuye4r6eOdVd4v6Q+TjzeWZzZmXmzsyjmaXuae7p7hnume5Z7tnuOe51zmPORmdTZpP7hful+5X7tfuNm77m7InzmnZjbEZ+1QtnFSUwtS'
    'juC0uKRSknTeaWJ+Wlg8yJ8JnvLzJM5FZOmmpLnuS+iNn8YpjZNM/TmDIjD2vPKdLXb50VfIQikFbk7stYYHyU6BXy21ne65H+hlThw3JWqUTJhyLPSnIM'
    'YuZJBY8hDK9QBg/hKeSouwfZkpnf+ByCqxcAUCVRe6zXk7kL5dZslwv5DWuWwqc1kl+dX/wk1vOLqEQrQEvFLSdOZgHC+BRJCXA3Rfrb4HEfNtF/TBfwLc'
    'jOJvM9xOMB0i/5BL9BhpWIR6jkBRY87wOr36DGSYIUU6TRsa7ki1D0C5YHMnqQYxv0Cf9u3y7nja7CZO6XRbKKKv2KJ/PHgkZeZAigFHzaiK+TefC6gfng'
    'F2cQJSgViIA4gh5I8Jw3gACI+wSefwHAsa7J/Ff54olZBiWX3AcI9Vghx5Fk+SVr/VcZXydhRe1T4DfPz+QFT8bf8cRZlDgrmTibEmfHE1leKeRYxAmAL8'
    '1/fB+ghtegZ/NZ4vVb+LqGRe/PB7mZe8YpOD4kdzb+NVc6TIexkWV8/+C/kCCTpC9Zjq+BPkkH21KUoff/PJ4pMgO2aUdbdmY0/PCm0aPi7/Lo5LviJN9V'
    'lnzX3eS7VlJeKnnfpRneTQBEWpOfcahdAUMl+HteKsUfsMLuHTDoOzFVcuf5aCP0WWNM+Ox1TPWTlyy+Gfkov99hUyQrv4k4Z/m9SykNKuFdhYlcysFoKa'
    'YBv+L7BEzLMxjnwO/MPYnIEX5dzaLPTKRNhNKl2TbyKBuvnG2THGWTK2dbrEbZlMrZVmhRNrVytvV6lE3rkc3P9IYRZBqd10szWaMDxn9IEqPiQHsUSoc8'
    '63BPJcwzfOmO3jm889i7DO9y7F2BdyX2rsK7GnvX4F2LvevwrneLF2tUAM7YAJpmZDKR9j8X9pQkdyZlbDbDRD9jU1hyT0xY42dsCjL+MsjoRjU+KFGVsy'
    'ina0apflYnLOvXKXI6ZsTiWSXi/qwa8XpWy7Msx3Ev+4PWkzpw/uQizyRJy+mQ4ItVT4cPM6bn5A4UQCS+l955GqRjgnjSPA3BwgRk5wUECjOhXJCZKkRm'
    'j1VGH/IxYQ4NexyGnOYpnhJVqHpqvPZziIWgGtaV3yZ3ZDlIShC+LG/Eps33cQxDfgfG6lTbjSFFjiFFjyMiQAM9ydBihy3Fu0twa73DrXs6gqrFQQVEiG'
    'qWiGogIz1V6gLwBX5SuoGqAUkKeYvYoUgVWv738GM6YALx3Sz9biHXwDSaL26TOjypMy93uadQ1nTQVPg1VikUimVN+bj1OEJqBoxoiApY3hYp8ETNuXOK'
    'WMooX0oPSlFe+JsWX/xSevlSmg8s5E/Fy/mltID6vwoKwAh35xP0avDthXAIgTgQE6GlmIi8OfQso3R3Oty59MZDUriLEsQUTBBQtTPgCpqmBaGBrWBKn/'
    'FbW8Za4K3aklHfoeceTuSmOZNLYqiKaQ0Fn3s2AgTD1EPedDoI0LzeAY3ujr9AshnuYszj4ITI1tBMjiIvVjJPExBMbdtPLhaJeu7JogikesCZWBJ0R5IP'
    'IA1BRvLWeMvAuPnt+AcoUJQ7RT3UIBdFUsncM/JBZiXMjNwX5JJKcgVVmuaPMlNn4MwOAjrHptrh4AMlczvrCOd60PEeY5FiyRGvPwayjE+Svmekt0E/UC'
    'clXSHPO3JyWCPqkThe4pU+weK6b1jvNhbpmlj3D7G6Q1n0EkgaTs0oHTmFBG1p9Rt6VK9i9duD6p+D6kEIbmWQDtWrseqRQV5gILIUmPsiJQb6ADzAMIWa'
    'dkn+RouffaSv/b57Pb5sZmaAWwUhj9Qp4DEEO0Jvb2sPXAqIWQDKRNiVwmVGWD5aq4R1mGEWlONfMPM8Tku+Mmoq8F8HqOh/KWQ6wTEg8TME76HOI5SLZa'
    'wdF3EtqNng/JH1JQosIPdisILNGyBMOrMoWUqL5X9BmqJESo50aCs8bcfH7dLBrVmSPOGShSRiVsKKAbfmv/qogVdSelH04ELyxAOBVFRf21p3PsrItrWg'
    'IRTfXELtFrfLHaDwoIiFhcvPmCSqw1mpWIQsmNSed/7sMXjAXm3fjvXCbwAICMvWmsczTmMSG8WqgR0hGcrk+HSPt0FeuSPHcUlHifJ0T/YTZZxlD2mFeQ'
    'cf8N9hrceFzc/B5hFhvA0+QavTQXq1rjW/0pmLy3n472fsHBKcqa42XAgvwxeBhLXQIcIDYCDLCWLoaLHICR2ADJTFM4sn+ohgESLkABEy/mJlsdGWY2tJ'
    'OJ0IWAAqAiBnYdugbsHjGfQo4+Np9KgSPAL7Wc0LnnQCNQanUQucUkiwKuE0zABpy6tBWqoWYFIBMKkqgUmZcZykQ5yYpTixBhUnVoiTS6rBiV0LMHYAjF'
    '0lMHYCJ5kQJ04pTtig4gSVFM/2DJhNPj4RyreDSiuDaIKxa3jpdi/lqeIt1Y5Dth1GttbehgmSl6EHxOdlpPLL7fkzWbtneUa7Z0I5+rqEtec3XAnKrnrs'
    'PmKEQIMyjnCs3KHKRTnMQKPJfFVjmUYd9HI06JWRMOhZHGlsbU6KD3pWAgxrgzkmBoxUadBLFYCR1op5SAx6VmbQj69pDJq14MsMQDSrxJeZGINWSDZ7GM'
    'agCWNQxtGn0JBIjD0Jx57SDstuWYw92bNKxp7SDq3GRpgCI4xGq+2PMPoqhtcVnMyAeWkvf3DBA5UDUoQ1YCJxEZADHqkkTM452a8FECR78tqcgvCo0z21'
    'LacRjmjuB7U1mP1zkj///94Wmg4r7OMTH8BEdUA+NqpT9RUaWJvKPiyoZQD44RuRhlri9OdAqldL1KtivQKeAClQTElUfkai8uhN8qsxx4EW98k5Rf/3RD'
    '46X1zDwDLdYu6NmxVkR4X+vLaNIQh+phZU14prTiSFDXUmUtiWNPH0DHZilImJTGSz8E2pLH/7zBMLGXAHFz+gaob5/abuwyWExyZJj/+a2CpzEL6SFWyK'
    'VNzPMfuw1kqZRXB6wnVd7oof2XUV11VdzQ1+dNc1XDflv6XdHj9mzyTX8v/abg0/Gajq1GKw9ixquPFRbPZ3PtwlRX9diZjZS5q9X85Xr+Efx1UGJM7cDz'
    'dPPOm4dmAyt5tmAaMb1WRYH02Bz4gbgRgUbj+T5u2H/HtdNAv9jCrGuQgei/uB5srbC+5SbPvYnOzLJdqigMntbRi670A6MMgKPx2nxPxbfjpw0RVkCaBW'
    'F+8noFhIUABcU6STKYkeF+2HvfZ7xpGk0Bk0yfAOfCnu1wkyA2eqDwOpAV3c/c9TpAWiurFQx3zx6MDjvP0QFCGLgtxOd7CWC5ZyxeJfO0F2yHntzzmlLY'
    'tKuJQf0w1CH+VLm8Crn5aTIVWGqU/0hnohA5KnSCcNsBcI+oIIdL8XuugF69kP/LIwyr8oQsBJIWGBdJKPfZGA8Phkojo5ykIpoG2OuALpug+7JiAZ9Whm'
    'VVX6aEXxgib7LNkQ8+xgnC6EhZGkDNuHXYXZce0Hr7L/SnnIsITIdhcUyZZ9LFoY9vIb1LsRh7hQgyb8YrR52EEMHpMLPn3m+9w2jygCtqY4HU7dDxagZF'
    '35C9iFxV8Nx9UkYMlYvsWCXjyiF1lJkHPe9NdneRfldVYTpgSc1sKsvv0H0+K5+bFZ1RQsgr8X7geMly+6tLEWdgORqODIxmllLRmuUIoDK9DcobcDUG43'
    'TDbIwjC5cVwdetJeSCWjDR9gaKcK+HD6fgUcxjhVdwDD5NKta7NokcgqUHcaJlWw2rbndKzOFNWZnk7VGW2FHBh0qWTr2pwBaDk4p/tGkN8CRNsE3Tx9qp'
    '9Iv1BB9Iws2hRBrHsK2mQSch62+jjah8E8A+bowPT7ZhPafg0zHEBIgbn7Aco68b1I77PovV3wKzEpjsBZ+/XgVxSG0ewPr3P28+c08TofXs8KXicBFfYJ'
    '5n58XQSvy6PXk/aLZlIouwReSctwFxGrBp0TmgG1uQ+BFyoK+0B3EC7UlrNc3p8UftzshkmxQCqA/8CDB5keUCThLihQz0XjPsqcfUh+I5J+Dn08YO95+F'
    'Dc74CJ8+bg06z9DvjVvDkHTJyfszzrxJy1L2HSsw6YuGBfIWasAzx4nC8eW+Bxnnh04XGueDTgcQ5C/E8JtkTq7Y2b9jcsQIYGCEtp+3P8emOlr3+HX2+q'
    '9PU/4tebY1/DHWCwIOGUqApK52+dxwQSYphHMj3waxq7v6axe/+vOwtIrDW/xrd1v0a+cc9bGKfXXtJ9v3ZfFdY2c/4oNmpGqYIQNSChjpGxJV2Hk5a6rO'
    'i6qunI4dKe0hVWTmi1sNXpG4x9S/OPcgERCAlvMNGhv0KHPH4YbtREg93Ejf7l1lSw78OAvdQCssPfiy0QAcUZ+A1baINFFUNponXAigrr4t0wmBTcxdlb'
    'tJI14iAzrDOXwrGp+hZIKLQcCqRpuwfWs2DfBND37kC1Kb2XBFNNGywx4EnC6c/CDLB461wDa394VLMZFBl7STq+pSKMYlNSzhENQP3Ms9FknnWp6/9eyD'
    'bBnxNxjybbDDW4aAs9If8XrwnNwF5Hq9fclm1GCdrsWYVcc94tiNXFckQUrjuoKE4qttBYE4WlNsKgZ+JSIyi6iWFRjlMBTnfN5GWAnADL9MIU6CkXFaxh'
    'HZ49fYok+1tXsGeqIbJyUhdsd3V4zfmxXaBn4FZrV0dnrlmYk/22scM6ZIFmunCn3ER1HbYaadCCENShLtjE0Dpy2lQgk+k5eX6wzQMkOZjZEcSxcVJEZc'
    'NGWLiXETCaAnwLwS8BECYmh0CESj3W5Vk4a7V20oZh71CkEArmpQFZsA5NYeZUAAXAYORPQOgMG7ehQGi5pwnVM09+KbNjkhJe58UkpSTk6CXR6+JAUuLs'
    '6CtDOQcfYZ5q7hQTZJpw4TUXcDpwQNwgyf8F+ADYMCbC8/9WyDVRUijGAXJKIEHuLkQwgRpQ+2m+WjFdDLq/FELBDIkFmigkrykUz/kNYN1tDgYoVCEyME'
    'SQIBOgmvUctMDk+0gno5HubNiomSwtsPy0uVFa0aKe74I9Z9TzXXIO9BwXpA51Wc3P2iXrwMTQjH2PyzQJcuSI15Qu6CmLYcOLktUYRqBTrKTIOeWLENHc'
    'k4pi16sZZ+CZFuGJ6JdrCpFQtApYLf47rFUkzbIKsakOU+aKlDOCFGBK5G1AZSHbTAwJS2BEIWxEmrjL4TNVsK4B4wCoZWgPmgQzT5YJVoMaJNQ8oQoJVy'
    'tZ2J4h26zPXTlXMF2Ot8NWj79UQvmCqqFntXnN7ahcgTrSBjDCEtjpXNsOxkUOojqL3hDQN0R7sFuXQUUz0wEKVSZvdrfj8MgAHnI26MvgNQDWSFgCoKgF'
    'dujINpGoh88w1GAxD2ZDF/+oHizdtu93GCm/0HW9AzRU0LQY+la8sX377h0FNIR5zZOICXlXN6KGNojC6VAH641n0j4tCRayBPDSPEjrntmUHtnckmxoDu'
    'iRqQkoJBwN/EygCCD7N3tNSEKOfYZxcBDJiIwHdM2A7ICklIe6CYkvQTQ7f+82MAECujTg6DUz5awOf0+IWrNh3toFZXoOBD9DtOZx4LIumHMAucg9QsPY'
    'C7ddcNB7agdOHWJu/Z2NucFmQco/aqCUvkWsPsJWgG1hgL0xCmWEB9vCzSC+E6Wga3pnlGJ6TaiXAqN7vixgYvhzHP4bJFLA1PxWnF54NzxpXZ0gZe08Oj'
    'rCbGeDqhx81PEjKNU0FwEGqCzOTjBZI0KsqhGCc6heH4S4hJBNAiFWeYRYdUWIFX60CCFWKUK8QlaYqsBYRhquad6rM2dGTPEi1V8KVH+hcKD5J8wySTpT'
    'FYst0jVkmRZyYn1DiglObajhKKSkiWcZXSDFrCQyHCgWa2SmUshhAXuLMuLfEEZ0x8kpIp9pxtomsMi+1ikaCECklQNHjbQkcyd+kAPVSQViZEnvA/N4XP'
    'wrk6KFRp4AmBebeuF1fnzqBeUNFmgg4eBXd2c0I8AHBTddu2h91BktenRM00UayXEPIAEXXfyjoKqJe9+GaGlBMKv7Cx7fnqgmagxM/woZH8ncGFUebRKo'
    'ZPOM4DkjXq8/paCoJVNovgjbxoB2ozusx59jEFcEhcgiUZag0xqsUiJU6fQWm++Ad8JpDiSvhxNTK5poyWARQqpFfdIBrbwDZh4D5X4alSXkY5y8iYtATz'
    '8ReP5uUjrRfirU/+33skMTllCYVEDjbIf8Oujum8g6LKacTlxeayCnC7huI/eIExEF6NCSs/6cszsSyyUjPxMyZwqwKWWgyBafYbqxunER4KUT0j2s1DOE'
    'aE8lPmdKPwMGiedhWoAREEzeh5LkB78asWhXURaAkefQLLmGoaYp0QBeoDDZ91P5HeLToWUSYAxwdlh+N1CD2nJS6N/COml7nB/c2oa+tvj4u/yELhQ23Z'
    '248C0Wvc4cGiclzMLITin9Lj++CxuHLDJmMTALE1k4KTuQpaWLPED8LByz8KgWjll2iWdZI5WrZXQ8i1uukuZ4DqVcHW48BytXRyaWwytXhRXLYJSrIR3L'
    'wMvVYEQZRE9La9CiDG68AlFcCb7C6gW+/g4UF59I+BstUF5QJaZ3/q7TPEdjzTFRzvYEY1SOvGEQGJAwp4GBbTuZjWYcilYjyLEETNKxHKf6OWTKISes94'
    'F5NacI42pO7YRpZNy/ZBSIiCQraG9BG5pqKWRabCOVBNa4lCqDUUFkwC8IvdxG5hmVrJP4BmY1UYSyw/SokGFQJaOgHln1QG+S29G9AwcLaIqBqQ2kqO7b'
    'AyEXfKA8HNdvckdkK8RvfnkCyfBoQw1nTbJM5bfAak8rCIMkvaRi2i7gISXWUaBwp0n4AWGkAizkgZM8dS2MbdiW0gttMUKg8bYd9DTIwNfmMp6yNucU2s'
    'SOQHvWRYOsFLqFali9Bn1zYdzbaL4i666Feq+GCq+Mz01e6vfoOxq1Aooj7I17KqipaKgQjo48n+4GDTVUeUHlwAULrU160XUZ6bo9syk9srkl2Xrquqyn'
    'rktmFrHsR14GXB6SU1txCgcNBdgfnoEFQXuiPQIdZZ2CUlEhkZj2yIB5fAdYThkasdwOzO+CYM26sCoANdrGmQOldUooOY+oICP/hyLNei4Ivj3oETCJh3'
    'byt124BCdSlKHua3SiB/1iI23lwAKNkG9ouqGFe/7eGYXM/xREaKr04383RU2sbjXxutUk160mpW41qXWrSatbTXodasL9anA/hgNCwPDPL8Rde9n9lNiN'
    'iX1UWRxMMroxD9nSUCooqAS4BZ9lFXOBDD5wPi9vgD1zVXzJf09crMW4mLZn1fxasnCr7ttiuQ665mS+N/nskdPngfm5l1BJkdUHTQUtLg5dWE0hz8OasP'
    'hv0F8+vy/0yyMREa/CS1QB0noi31cYzERleuXKXNiRYSXVuWWrA8NskBPdfytXKSWrK1cXz8tZohQTBkwgvZ3/+YGCEBoKNzBd+ZTQzKd1OOvnU8IrkSpu'
    '/tvLSqUKCiMaK/lJO+XLTqkQq8moi3zJjwbXZmRu9y0xACiF47BQgjEh58eLYezngcGj4gYZ5ATVIafhqY/38AsoIFqwDaCI067vUjpM3+efTKwN9fxTwZ'
    '/GdzkMjIDb52+BxUI3qRrMw+NNvCu/ZQVqXXjw6qbTY5tNKk7Qaj5NlgmZRBwOUQI5IR3H45b8RO6il7MwkaIRuws904trdFzRZdC7ad+OTlrjwgJVhkf4'
    '2kIpGuo+RY2erW7YqKCPTkcnntT0pasXSddfw7LuiQtwITuRkwozmc+50PHTfJ3GmswXl6aNnswXXOiYDzKm4UFh+gaHy17jdFRYvJOpSehzYJxERAgrCl'
    'gf5fBFFa7W0XaYx9BLW0FFbiuYeQr5PchtW803H0LWT4UWx8KVB7VmUqw8xT17IZ1bksVRwwgg8k+BIytiOYmb1dIhZGTx+z0ZM5kv+R2hk7OTpKPCTsQ6'
    'hR0SHQuU1LBTHED03RL83tGWtQpgumciYKQr4o4JGYBivZUqdlTyO6r4HSXzD9QXdpT17CjHjgbHnfyOmqf/B3kCeEOFs+hyXCH7s+jqj8+H319PAPT4z4'
    't3hRr85xt2Q5UUhlMnrGRE0rLdcEtBPF+2Gx52E89n7IrGR/G8Faoz/OdrIE8qKLsrriHE8xx4NmHSQ5O7TRt5KxjafBn49oMd3M5ftw78+EG/zV+DD015'
    'Ff0EMaNng12Rd+VGFXKj6QByYtXWnFcPitTx0ZOkGw7IjoF0SywI4GkMDWHYQmSAHgHNATMBGe4v+dcTPBVPW0sRLoJPMAHSF0+PUozoMSU+pqMUM3yEfS'
    '7asTwENmDH4JYgPB+Y3QXXjQqo7mNghzQ3Zip93PsgO6DDNbtHbftJG71CHLr1PXO8kszxWM8cq3omvZMstLFnjrtiSXh4DMz2od1xNGxfuLT4ssGUj+f6'
    '0DTL8MMYkIo27EUBiXdBm+eYvIv9Rlec7C74hZnVnnzOv/Ls+UXaSLLzt47xh51IhP3rMUhi2r9dR9/omNMYGNkwELJjvTDjlWPy6FE4h1miZYAo/JJrOU'
    'wcxPbG0Fgf67WQMReG0QHsl3KR0UETrHUOHewKa28hsy2dQoHdP28sHOnrzI2Btfxkrnhj4DMjST8W7XljyfR7AI69ooeV4hAYi+xxlwCcebtMhTN/Y1FP'
    'AxEAA5sBfuHvHJYbcxhs69k22guQa4r8EFuGrZJR4hg+7HHCE8On0fQHDh9iN+DfuLD+qTYcn/W7vCLC2kMJrB0BMI2PkLZSIO2oHjhb2QNn45M4OyJE2V'
    'ECY6LmGMLAuOqNr4Cw8Yiw8UmEHYH4Gm96Y6faOnYsMfTt/A3UjzybjjYamSuobhAqSftMIvMQsmrsXYhB4Z+NgqPRmOmIbAuUGh8Ub8G0o3JjqZwn/Q0Q'
    '75fy3pA3aN1rOSTXSvt0kAfkNey7wF/4M+b3+Ap48Mbiv8NaJ/NfoKswfGqF572pvbBG8XjEL+VfwVFnajPbGm9iHDXRipYR+NiOlJrIjwbOYmYyoRwArf'
    'jvsNZcDIRxrbkWACLCIoDvNzKe+jFWVDM2Vs14/AfVAGX3pWrGYjU2xHAgKLADR+cmQBe8CeANdGV2jDfhSjiCQfUjVLmxUD/AhfWDRjaOegYCkPqlYQ2t'
    'AtgAVy3YBuFqlBmHs6U3OAUa945DHMHb0orQNifz+TT4ld+FX8r7W+QAPT7GQ0cIFjoqwUG47e8G7CPINgcGdgiq4L3xAWLH+tRbzLKt+HcBy7b49IsnAd'
    'TUpfE9WSi3a0DB8Yj6sUkKApuMF2xSiRMDRggpCI2VUHABq0RCxDShfmyChGMFCXf1SbgrNLFrRMKx2EgpCVsEK1QENDYoQpgjiMcmaFgyeoJOCCJ6Unz8'
    'H5EbAxWMOYR6vLf4hjJBELYFhdBhhNRfiG8L/G9Hi2+HEN5+5fk0zJFoaM+14oA+jIbTvn7/xgQioSXE0xjsI8o5YAJyYsSBOhYbDCg6xhcLTX2Kr0gMNV'
    'clspDNAf0RIx0SEwS2gEHUlUih/BFqokI+Svx8vwryteds6iaSCoIr9D6AQriaIyK1iOaDxkWXqW0kWpwssZwRPah1kRPbL6X9eBw1ybrHCoh2Bazsmmyg'
    'VXQylEZRK7uJrrZ4uwmU7BtyNXXMp7mgNxP0ZjF6Y5F/9Olti7r3tzJigLWiSEMhuGvINuNxiMjwZ7ff09QJre6K/4JqWjGH6Nb+Fpx22wVmwewuEQcJFI'
    'ju9jL1xahFyCK8JAUdaThBVKWxABpoLE0YlkPKtohpHt2Lx2C7HdldBQC4/Y3FwHadHYdfUYfBAuSPYRdyY2Fp5FcPb61/I5M6PRYMiB6cYS347y24CwE8'
    'gJ5nYzxUa8Aeb5PNG9rZVRxvH4OOkn5dLdBmUHgMFh5j+jlyLQXBecEXcQrJ77rty2NogSoDFkCVhE6bWPTePpkKKgiPLaptwbykxggw5EJuPMR6QcVZcj'
    '8kk5hEPR/nBwbxIRkLfcCVH1QE9cETQiCgFQtcwPw47AjwZ8vkAN4WsOKNLfiLIiyPMz7w6fjfI7eJHFgfTCc2uknhpNcK2cjDAHhnLGpb41DHGodMigwH'
    'XGNb2CRQFPKMwx1Wh/RHsdACiUT6pmeH+qZPbZtWVYehQEPvzJb2AnzMteCazkdIC6zrUBME7ZRcOLA6TVTn5wjrQwjwRTArfsr4bwvwDVVAYPDRBAWqh6'
    'OxamJvofxCo2HRiP1GEwP7dcDbGpFrMVUJtY0VLUOBXab6Sm15qRWovDapvIEmznrTxLW+8CbXhDelPN6C1uQIfUcFzQQYPFpUEaKPReg7IoG9owTyxieR'
    'd3QCd+1+TeN9qozDcCSykAgKeOIhBx1sq7gVykUqx2cmnhnSbjw+o1wch9JifJ5OA+LLgWIRBjuO4/IndrShUgQwQE84CY0WxNMY4nsxIpag5BDDRyS0FI'
    'jvw/cVlMEKElqwthaSIFBpK3AJnMcdSyFuQO60IYeNR6tejCxUJ41Gm0ajnax7IlcEmcYJvqQ1pAAaJR2OfX/cY8EA2N8Lm4TXcmAgZElmeTZKLRnQi8sh'
    'IY3ECtIMhjOoEmjmGYMw42RP/iXi4SCfRYFGe+cEn47zKNSaXcqsRI0eDKsKKgmm9ddjEZ/5NYWMOy7CUMS4ggI+RhDQcT5v+p008rMiwVgKLQo+mkRG+3'
    'QTICCrEgjY6pig1bE+A/8iYPaxARP/yi83hsQctQy2LGh8BsIKaM62yv6UjTIXxSPUtp1M0rFujY91azw2hrIikJ3BnI8+OQhn1qbjclHpsUm28dnEh1Ek'
    'MzRr0DfJhzgQzKBF+N6PKMlwJIKQ9xkMGmkJGrFjINoBlgTvjDN9njTROHYg8jQZZ5C7xwm7ZjAh0YexU5O9p6ppFmmBGQgnmjHg5GDLwXIDRmF+04lku2'
    'xBTUGMyt/7+IQVPCn2Y4RiTygeT5rQrkKfE7qjUGBoGrRp2dPqcwu2SiQFko2lqasUNNFV6rSQ5YLbvNFQ2SG+5+hoEqH5EHTAK8nZV04shNALhLUXQqHi'
    'Ny1GWVCdiVicgenNZMnPr+biHA3+Rcsr/mXEhmhypPneAvMIQ/9VDGcpDK+m0K+Etbut5O1/lNwLaGz8QAdKAtN8/lk8VWb4nhnm2wpsx0Um698gKR9Cy4'
    'x75xyKAheeo8ViYSxOP9XIi8ifgZtHUM3BUI27fAlVsOFZP6CM4T/uUkCPS/csci2kgDoiPeUH+KM3tCV6/ocx8Q/5UYm3DEbI3OpMDmtJo5vDKo7VzsFI'
    'LGRyXDMWg1+Kd6h4dPRoiUc8QGwEj6DTRI8T/UfqGfQYA2oSNkWy3DHZf8LjMQvvKJIrzkS+lR7lqKGDgyqnSPuKRzS+gy4LcYhwazlIMuh9TzDRn090E7'
    '0CK/0E/7H43ZIigUivwnsUXNAYeNeN99NgiwLeWsI3ipc3RWoNE2ZMFzH5pkjj3JVCdAakOwhJ9zVFc3JPQRZwhYRdMSeR7VDMtok2EdzZixKfDsRPi4k/'
    '3bPoTyZgxR+pwH/Ck9gBw2VjJacK27rknwRyl/v+9xcH54qjT5f4ny6lBi7DTeWQAYTbrAg/NEkaTdJpoghICrxBiJ7IPXAV9M9xUKhQzEIlchj4iU62BU'
    'FMizefVvTjQYlAkU00+srW+luxjCBrc8AkOW5LQQYrK8zGHpFsavAh+HwwSigQQAd7jE5TgiPaiQGHQY1zRMAnPSoH7KQnq7BI+Fumu7Loj3v6kOV+q67Y'
    'wQiy/xYPr9VYdZQd/a4C6rnidA5t0IPTk83dFSUQCK816NPxEG/I7xXO0YL3md/332Lfg1oicPCLGUMj1ON22FHpycGwpo2ryeHIDigTPOyJXheCV2AWpf'
    'GTJCv0bsvH1KMW5LQvaSz0qGYPOJ7kXlYU4ebMULR5ISu4bVEYXgzK67NXGBUr9tnnVCW/LxyZwshboSjz8bBvh0gCkDqDp3FTQXyEb+ORncK3VvRkp2Ng'
    'Qd0Tw/hh5PhIzZjB5z2lv6GT+sF37n8PCv+tcGrEdfnB5EtHg5CZYQHw1aSj5pDeSovmjk4qj8Q+PuDfnaN05ygdllF6+c5RWsMoPXXnKN05Sus1SndOmz'
    'sH5M4B2fADcucMWcuAnJ0BNz+MIJQkwgSizISEw5HPSakcowM/5Ewi3KHQ95gF/EVBENBe6lc1UXjH7MU+cg+1fT86jPo8h5wA0ebtzsJFtw/ADDRKlDCE'
    'b69QIP7b5IDaUfWMmHFiPhrmGAg2pODoVl88kNflap6fx4OBMLr14GgQTQ4gxfH0gBuNLdUnvc+JEwk1E+OGE7czMJyELmAUIOXeA0RMhHsPcBfPKcZgzq'
    'JkCbyGzhsT89w6f4w/OFmAtkfwnK4PDUQE+228+zCu8xQIPg5NMQKnV1khlVQWFxtR8x+BI37hILRSLIzcI5FwPrKiHu8pFQ8Q1hsKmfWFS2KMQimJrH6N'
    'H7gYx2o9GIsgoFEHGm/C3q9zW0XMsCDhQWi9I8LOGuHyiTEQTR8Uhk77whcOzk6vUcyIiA+66OgKwK2/eymWRtgwGD64qyGwc/wAi3OC4NFqEhv7g3RP4J'
    'UFeDUjqTwxF8eUTJiauagHrXGAx70w41ARRPGGopnEvWhh2aoOjjMIjishlBE57vKF/sUYYTBw3zcwjPyNzInBsTDYzz4iRCQekAsjf1MY5EOiGN17gO0v'
    'jBMOx5MhlpVwGadwUujHDe7UeIQZxl0uCI34ezQGw7EKCiouZJIcXuCD2B4dAeQxCi/uc+tE4T4e9ADjrUfg0++9MOA6I+gfYwnw94II64eUi8wuWkxI+z'
    '2I2/eI35AEY/ZHJvqDMdzNRHz28IIKDM4e4BD9pxGHPI7DjYTDQ+x428iJJbNLJRC2hSBsQx0kEg1CH0iIjVIhi9IimGrLigtWf3ERzgwYSTSaA0ScTNaR'
    'URjeoB58MgoiQJ0pfMRZ1CPqYMDXP2PLxuT4b6Mu7gEHlavuP5zjCa3cHj8UjxbybKiCQK9SkTayh/mjPfyT4M7pb+f0t3P62zn97Zz+dk5/Qzz9dfYiX+'
    'nAfgWE9WWMqIwy8x+kHu1gbD2MM6oFW6PiNqxQKkRrVnO+Rhv90L6YmkxxyAFLiASXVuk4kFEuhNvycM4SJt2z40LFikwDeHaQDpRBucqZghwkb4DnRU4v'
    'bO7fo+ZqNRbMKDEW5Li4qxGbxHiOsfYCT4TQQiKcEkRraChYRbvjyE5fwSSj+IaH2N50NHNhRLd/DK9c2ks65R/BXcPCgL2L7giMQbHX/GeBwwNZyCojMk'
    'aLAWCU+xjVsnGvCGEN6h9WZRELl2bSKrEqHBMCrKJFq0+ssjhWmY9V7MQW4ViBqPMf89sijMKU7TtLJJVAkhZe5JnRisYxc+7OgVD3geAF42BxH+Pgo53j'
    'oOpx4AXDYHEvw+D7/g6Dt2U6q1zvYUCRS6sYCaAHwtFyPAvtc8Z722UKYFQFT/RWcRapzeJSIiv7x7uTPFWeY5S6DkFVnNmno+W1DEElGoJKxC2eT+leiM'
    'xKiDyTQ9iTfIQnCubtVx4oNkK9oIZLF/Ml2wqYOfC6wyCP/kuzeKGg79ChG0R3wIHN9/CjIK2rgtRgTbxHIcpc0ij8IvrBpbSJ7vjua/5heL91CMaMI6wT'
    '1aDA/w0ex4kQ+1LD8fk7g8LnX+/YfH4L6x+fl+O0iOfDRku43y3H8P3hzdsGAezYmC0/aHsBOxcBTppAhw9rJ7ZI+f24ERexQZUrA8cshBRhDYZZNHC10F'
    '0bOYmsWEmcRp2I98d8cQgxHYjsrL+IFP3gBb8LLCbFMYAcDPwB0egC6lqpEJbiQnjA+pp/o0Es5km1k43ZjtAlV+K5GlAd4cATOiDhoRKZCz0a62saxKoD'
    'jZ14KqqcCV6r0NRfcGSIKhyaC8up2gGTUPjBSrMIiPrQzb4KhF7PIJ5ggpX3kuLqAAvZECMj81pG5N5iRAbjgZOHBFl3V8XYk9Uo5c7uF8A9YasetCpHzr'
    '2Ng8n+SbXl5TpAUdRIrMTh56WI3TMCNTlBBzDL9UDxSzI6XZUZ/gichTeq9CYA0AHIE3IyBBJicQW36vrdS26PKQl7IF69ILV5Mu58EXR7Apiw90DbXmEC'
    '7JREFkpPFsD1Qm6PE6b8RScTtlMfvhb/vF+0UTEBNuzg/CZG2tmL+YbMJrxYOjRVtiQxsAdWHnmm8UjlmxButNFlPWUc06TyjmlSNY5p4MMUHjTCkzKOGb'
    'lVhS+03QHv5pDOqdUshPzio0Xk/AHNqY81WNcG1ptv+q8f03Irbw1Yra+VfBhCXB+g8nrHSFgW0HiaXirvzeeGYiUG+hzCG+qIqIvgxUK92ScGSJOP+7mg'
    '6In+qKtw+s8qUe3q2rV+T8/vNfKio47S8u+laIZqqVqPvdZXXgIBkERTgZQuiPheItaHTVmchoxbacaufpWBqk8vC5hpkRQNS0K/a1gf9LDQTQ1NdE0FCl'
    'Npmjc18hKigkSskV2ah5ldnq0juA204ri51xVHqSUbp/AGWIR8z0KzQABylsUwlZMqnwTY25e9LBoeCXM7LEiAWzEUUd87bpgzBKPQ+6abbxSAxxviLnAQ'
    '1fz8mswvO87WRUcl8p/PwzVoRP4EO4aMVh1zltraZN/WJrYlYRwkJlPcAZF7ZYSKOyD9YBh/IvbHcg7jSmzVO2Koo1t0jSAuQoOb/CvS9Mq66ZG1a/ExiE'
    'pDQiTmM5zNGsbEXxGTzw/7KikAOBsOGLjbO0SomKcYzVQg4UnG7iAm/4o0u5SXt3P3WK2XE1ekgZZsDYjw5hGDh2AlA6JIiYAoZbg/FhCFXOncmPZZNvyM'
    'KeKwULh2JjaPYZlG9jSITigcx8mBI1/8Yglas2YuxYbAqxD3fotL0fZVXBikmQEgENel7hsPHb3p7X9BtaimSQy5XIr7twdUB3ebkOcxBE1Xrzse17DyLV'
    'fNCixihQwG5GcxVkD32mROL5kBb+7i8LkzxlH+7ewRz5B7rnSQLw2HeCugRnE93HsVFYf8k8O2ZAsArbN4bpi9i46RtXfx25K9C9zM2Ll3sePtXXT8pPYu'
    'OnbMvYuK3X5tEBxvBtX+X+M8O8L3NyrS7Ye6Db7B3N8YpBXXT2y/o6PP/Q428vc7OgZ7v2NGr/sd/xx5UVmFuBDO1bLnUWHhIdYctzTIxkGNErIx9zsqss'
    'u7DbbfMUirlkbe/6hImx9lps7oY+2fLl37k89n6AmZMAOxhBmIhbwcsxXIkTmAxa1CYWCkHMUHqmBpkOlsdCID3RFOlgb8SOGHuPDAF/aiqDCPmuYlZi0j'
    'MoJ34RTgUZXiwm+85nnvzrAsEAIPyko+EP62S7i5mhYor8bAVa1tZtAMYTvOFtD0SiNgUyuOgMpLeew2r7ymJV4piRY3VOvanFSyso2FNzPzscW7m5Pbcn'
    'CPfX7TdrnTpwRLmBmS/0HOEyACf3fGkVIsxVOyoqa0lJ4yUmZvNgmwShxqp0ucKdNJZ8pUsN6WPZYwSPRN3cguYSTsEkYtdglPioKVEDkjwqUb0iDh9I3y'
    'VIkNKJW0ARn1QLmeQLleJ5SnRirKjegQhIhwh1eqBEm2Xg+MawmMa3XCuDFSMa4nMA4I1yOEA7LqgXE1gXG1ThjXGxTjdUCYkkCYUieEaSOVRdVwPREIBT'
    'Xk0Ra4c6sOGJcTGJfrhHF1pGJcSWAcEK5ECAdk1QPjPIFxXieMKyMV43J4MtDHuGxGZwVtXg+MswTGWZ0wLo9UjPMExqfG9vggKdrgGwjGB7DP1wvGG3WD'
    'r7H92iouVE/nlb1WqtjZKu+pmCqEIWmkEoNZYKJxu+hCJrLD5aQwngCkh+t7cmjtjPcGzXyBsTqHRotC5JEoTL90bFgcPKaXhHU4dkwZnYV6xDm3ILgCRe'
    'xqFB+6ilS7r/GOyZOFDlvtzkk7ir9cRfr812iXodIJeUuc0R7mw+3TB/Nwe3fycHvCla+kqf/cJ8ImkQ9xf7FV1g2/Jif8EobAkCZS3FI77J5cFZnxzsY5'
    'fFO7kGgYr62K6H2x0by2YuYjHjMf7XTa2gGdtqb/pJy2pu+YTls7hvLO4so767/yPsI9vSoS+/2ReZK99in/J+bVVZGgv4l03iiQ3w+IL2mE+3gNZF00ul'
    '/rophbVyZxkL1+bl3F6OBLbDWxIdQ+MVas0f/jnXSQk/b96Vin1Bnn0fMb+ER6RWI/1egn0msXTY3sjVWRDisI6N69sXapy0kssShmhfi6uJSAcnu+uQwN'
    'aRS/iDFffzKOQ5HTcyyMbZqCZBgxLy4/FAU4xkBrSnch3GqCV6cDL/SD3zkKCJ5PHZaDtZuS1wpgxVfwVW3NK13khaPhPRJAJLm1Mwu+ZZ40Hees6RTaAs'
    'tulw4TvlvxZjlkw3AC3JOihguU3OFf75IV0cgPy6pmxFyBG6kau64+do995HhnFfCNjBBVh0TobbDv3UMrZwh6GF83J4wy4ajrLUoCVO7n6v2Mu3lyP/my'
    'frb9nbwU46U/RZ7i/TGCVrFYFRFgvuWDKo52ErgSgV9v8BABvuLgofrSibHqO4QOUbVX943ykHJWP7c+auJJXpEnOfEk64Mnmc+TjHiSBTzJ++BJ5vMkS/'
    'IkS/Ikq4YnWczhPMGTFMPqzz2ETn8jIPQIfhBnjahV0t0eIhFUwcITU0+8xBS4U6b0lClFVteICUIEMIQ7KQQqb6c9N7h6eM+cob2ur0MJEtUQKO6dFSM+'
    'lWV2c1HZhXEfG2vlVnnl1my42DkrbkT0colFot+7YBPu8x5Tdv034aKTPlUMK7nisJKTYhFu6FNxWKlwIQO8chpWakwsKiQWVTGs5DqKRV5mWPFqxeLzDR'
    'omYsBT9JZynDRYG487WSrGUo26oZrcT526c0O19g3VodR7+7+hulNviulNlzUYyXZSqRyVHu+/hapBNsB3kjNGzgtZtSauody1jixjK4fCIFoKLTkN9Cvo'
    'CJ0+ZTum3WI2H/kBYgaszN/TyPa2OighP3UmPqCcqwRdOli1h8BcnwWG3lNi5+Ju2Myoo30zarmoP5n6uoc8U2IFmxQE/e6LbUIvc18owpBFNkyEU+jbTB'
    'ZtwLNCoIZFm6D9DeZe46Bp3jloBmXQfDqiYh0NeLY+Se7N9Db4XjY7eS/GewvkCj7GZaxxNe6/lrXQsYSXDWUi35DoznUynkm9Gc+kQTCeSWQ8k0qNZ6y8'
    '8Yz1YjyTajOeSYHx7BQ+qFcQVOMdNeAwSsljbyWDS8S2qnZuMs/oc8YdsGcRTsWdCf+iUl2/dGo15w/O0r2Kk79J3Jodg+olU8ZZd0haHPo+NidaXDGU94'
    'BE467HOrLMGdUS3AwsnuboKuNp/peBUaBSMMr/FinsMSr07ixRteSowgs91S8v9GMG77xpyVAbzJasIWspObS6y7gRDOTWpPB2pN472IDbjS09z2+27Nxu'
    'rH27ceXwCOuqzmuWcOGyYQa1d+ju73+8ibpvL9VynrKkGysaclulnHxvZEgbEKejy0OanF9uaSDVrQbJ0EMVGl1HVWh2dWuommZ534BZfQ973kHbPAh30N'
    'akUo6uEY+HD4qWFKFo0OnUXAWd/nWIYYhaXsgGSzcsZ03sFQlHVBZ3Md7xOauqxU/Jiuo7NuxmnkGLnt2Ht3vfuG0eGG6vHYpbbmoI0tYHPs5ujEtHe+6n'
    'NRxgDYux5kJ4GHrEBTvrA9c9JlSrjhNq36LAGpgoqAn65trVqqHc5k754EXnOiA+i3nq8N592VNqNAxAVqMBFEiJc4Yv2lkfqGpUK1nSSLbTKb8fVrKnhm'
    'VdPLAoZ31w6/oG61L/evFpA1nd6hHVrI/uPjGir6DsOd39VPrTwPQZ3Z/+BJPtayM9zlgf9Pr72J1RrVWrrpc3SESxWhcfbh3V95pMrrVWfnkjXg/ZU3o1'
    'OJhW/8AcanYNZM3VDRU4rA+cdtTBpyO5q9VWvkX0bTsUHBHNefynZ/MssR4T4vvCw9u8R5CKUrMHnoMi90Jh/eDgBJqTYjEja5ltY3CS22oUoD1IHE+J45'
    'OJ48B0zjs6I8YJzkRDP9aA66nWjZdzBvdK0vxNSyv4vLcIF2diCNdq7rIUd1Qyyu7fu4nXU4qEntdTstYsK72eEtMCB1iG11Pe0SBG4P4wyGVDbt8s2Z5u'
    'bChrwuW6IbhEI2YaqC7gFLnbVe8q/9oIMiv3h0b1cmJkvTox1nHCs6qb8AbWr+YqnTMfjoIuoiFIL42YjQagEsf6Xi1Y0nB5xpvoHzVEptqEwGPVsemQQ2'
    'fVAt0dQxyjJyH0Sg/V1CjgLh96i3h/UNyA5vFxPczj43aax/thHn9tBJnH+zPFPtXYtvL+dOn7n4jhvD99f6JRHInrFHv55ZFiRe8Psd4bmjs94hNyfeJ0'
    '1DiLfzxSTe39IWrZez2+re1ej5uG2azZHx2oimNVzf06VrVVrxAEN6Zc8cpqBsU4BT2lr3XMYKgaOalE2Qg7gEapmD7l5uQ2CkwFwxeOb2MQKamjc02h3K'
    'FoUP6ydI885ML66VEVZ4Z23q08JHcrV0b3zouV66x/Pz2I4YWD4MJhmOey84URu/gMaVbxhp6qQybfNMyba/0R7xvqGYQkktL1jEdSo1ayuiE25fpDizoa'
    'LJurM1iu/2lezcOqDa6GESfbKJoahZhsi1wO8coZjKwG07eI6KLml8+ACGv59CE5BdXqdAGtLa0gLiCgGp47md4hdqmSoSVZWyyOi0KsjPnhA+aH+qRDs0'
    'qwkaVUvEo5lFV6dxjtJdzZfbe3CyPL7i9KnXHH4mBXsLPHniDdo4V7gi099wS1bvGplXbteEdCARtn1r5gK91aDEFvkB3GLbxh7gvawRh82HYem2tZIb41'
    'HBcL7WCc0Ji7u6wmBWXZyLomaAfjsHrt4fa+N31zXW4A2sFI87fVG5cK0aU84rddyAX3X8fD4sWCFOU4DUO6iae8Ua/8qm/Id4mba1lTvDSUV+fsYPzYWD'
    'vwtU1Cbw/LRTg7GIM0qv9ARfvlTv+Bau2Xy0bWnTc72MA7teGvt9nBCLL6p3OTzQ5GufPZYARBqpMbyRkj6sYa3tuNNXT5ESeWYXSJUf9ZhgUswHvGF+dl'
    'WIYFLMZrZRlelmVGrv9LbTr0yhF8/8wOJsXKXjVj1HTVzCY+7FfN7GBEG9pbZYJDnfNpNy0IPBgGxAu7WwPPhL2jyzNipMuV2+jyYxo2zIm6+3iD3X2T2A'
    '6GtTAckgzBK/SmT5QvALn7UjAiSdvfu3ZqlBrNO6XGQKXGSPBoqU3P2Mwb5OacHYyTrmbRTFDJ9zV0rMjv2xFC1Bm5YoLiGr6NzxdndHRGt09raGgliS9k'
    'UZwJgtmgakEzj0UqjkO0KScJAwWTtrX7kH39g2MlD22e9QnqWop/2cd/GOw1sXE/STI8uVexL+YJry7TQ9K9ECf04la9I34FhtsdehqGE7zvV2jew3rEBa'
    'hNwWERDBm8sJbFtBz45CVzJj5nS7UOjkvyLo9Dgc6k5pS8Fw+r8C/H+2PfruGJKLv95Kg/9NkMEn1gbVTRldF16MrDfRhTBnKrkZTYKiY61dXYUhJ5e4iD'
    'YQaYTkroD1i0z1tpZOxS68hgPUYGC0dGz7LhDJLsghEL20lHFfDiVVGMcnbW6Fs8rOgOogf9sdYrdvo3SpYOZ1/LR1195ad1/q5kLP+x1jM+/VQNGtiU3E'
    'jSLYwuvXMBXoKfAS/HT+/NVbrvLafyumnKj1kdDYYQn9ERE5AieYH0XCA4SLrEHMdwgvEXiOHiNQx5ghajQhJDND5h5mfhS+TMlBzEaAbqEQbEyv87wmj+'
    'tJDC4khh/UfKXyKZOKaP5dToqpZT1bLoNXVcFYyuQvdJZqh1DTA091HuhWC75wzh7ZDxFk+oQ7giwRxVInVwbxyMd21w7wGMt9TYt3Q1HKQV776KQ/rPkY'
    'wanehirpZrlirwo2DF+twOFN5OPT5aUfj38PbUlAa35ea+W75g6I+b4Aor8E6pLCKGDbzmGsArx5RWfZky1kTzIDVx5tB5deNYqBa5QwhWcw1gbRwx4Vxq'
    'GWgbR0po9P6Oz3DwuIM/PkfXt4mrh/usfS2j9urhjvtSy1j+68BUwg099CrWlittic6mlJt6rx++SLhCsTrLP1RTLcD1WhuwatcGJ9ThfFpNi5Erhz5GJ3'
    'FNzaSIrdhH9bFib67rir2OI6Z55IyY5mEZMc21j5grh/6AXv8YuJ6Wn+ZBt/ws5oMa/W14ovtb6M7h104mxGqxsaafsfDqHn6+3z14fhB6UHq0vsqrNwPi'
    'xld2zIfTj9GEuw3hbgALbcBlnKrMq4YwTOFAifBRD1k17ERwAFaKAwP72PlttIUE8IOfVzn0b6vk08Zj5679vr4zkqLc95uic1j97FhiD4ORFO8sZ8SqCM'
    'XsClNLb7LQLgisxxBAbssMWYHHm0XnuZaEK9348IDItgiIJ4f4vHSZi3LqK1kuGTrNQlDe5z+pBv57q3GQPmiS5OphCCffb4IMpdgbcOTxIdcmhir+eL87'
    'VuT9VpMaKwp5vzHw0ghRFOm0/vSOmiT6m0OhxtfFkN1v8p3C+6di1ng6s153mA765PHFiI1i3m8WWD3c9uh+T54DMx5ZtRuPnm5wnbU/Qm71cO+d9Jv8W+'
    'p5tmtEqbj3NEZU435Tbv4OYS3s6Ht77c6GNRRWAfy1Q77ZUEK8CKBMN52qbk1GMRbiMWC6yxvA8lcFVrc0mkKNFp7oMKM4THQYCjY07uRYYk7pfa6JQi2W'
    'lQqvj2gTYBWk/Zd6bA3GrH4dVYrbmayHS3fVNxvTdmnOt+MRMhLcUHro6bC47S8GwuVDZhyLzb+1y4gLhtGGVwUDbWoU/XPIZMIVjWDMq4Iyr49oO14VHX'
    'x6pJnwqujTD+ynar2rovPvjBQvzQEpfa+MXBNeFTRcVrd11BBa74Zs7vjkp2PLq4IXbm44M14VQNfLgle1/+Kdw2ztGpB2enPDmeqqIPE83tBWuiGTRrc3'
    'qM2uChLuGM5900e8c1+1PWgEH7hqYX2z8faXKX4jFEmhfCgnG1h3leKBHTbyXd+qJWTMId/uwyHfqqtDfr2tbtV2+M+1O9lZUYRREZwA7grujlvYiPVCb7'
    'pUwrdOMNNweqFVi5kXG2cbtd5juSGcz6bvEM5n03+qzmfTd3jns+FUDobIulNtF+eORBNP/eXqT8gva/qI9csaJMibGwfyzxvdpaje46pRPYmqJdhTg+uD'
    'MjDTRI2GCXflbHTI+4Kz9IyIgGclAvSSPbBS6G2QRlY3AGB1FzBKaTdG3JbEX0zYBHyh4HfxUIjf6y1ywG9YciD/YFRuDKUNf9VCTsO/eiFn5LWCZ3gGvq'
    'Za81ZXzvA0SMOGNE9vxVOjCuZRPLUVInrDqkR85BDEm0L8dRbgXhmIz4vBvKXp6KwoqLl9OzssK0FkbxG7NormzRN5HbSSZnG1g2a6bMqMoicGltNUfIUU'
    '4xsMExs7p8QTk+xQ7IWV06R8DvEp/6dBDWYWRYo6ftD9tpL92j7s5xi9knEErBVE9vVCoeobPBgKV17R8NubgE24am4Daenz18pG1l6StKrnsXNr0I+d71'
    '92xPDeLk5OdndB7UchkXekUi8p5ltriJMYxU8n4xmwS/J0ZNJmE+vKn0pZJGETSWgYrCbdKKC43+Nvh834EkzwwzQITyiD4FDTSSg1rJ9KTQmmVw5LmOgq'
    'V+LJYbCswUBNQnd//6fn4TV0JLtxYUMGvYzUgisa1iMoicdLR8SZtWFWOW4dMQaTJHH/XYBdk9GjfpNjba0317n1kxvMVWKYJ+zZrLcZu4xtYjAmcTggO9'
    'wGhnr4OsQCBZdYDsR9gtVupprzB2cSq87fYagjf1tlQkEP+bUfPQRq+W35OKR/7OdVEWUj84vQMuX80WKRPa1Bijg9mCHJkzjrTuJswDeVhTeS9d7symG+'
    'S6aPvYs4qMsa5dqbstA10iKhxt3PkRIZPwnpLQ0kDmvg4nJCq87hiGfXJ8pXQnj5t/ZU38/DB0VyRvUPeiebq+jkvw4xDFHLC9lgzRflNt16RcL2Rt4D67'
    '/KWn0Q85uHa/umJ10a+uKGWsB7fmQ5pVbfsUG6ScTq+yaRM4fSNbP6EO8XDovLYvXwPd/IZvSBcOIjDdaxgfTlq5Fqoh9Ip0fORSe19OqdEexqV30vrx5+'
    '77pBuzKkeViBvbFRXMqqB3kp/wlq0MmlQq3XD9zfKDr1wLoxbBdi9Bfgd4fAVyp24Lo68Uznq/0bgytHsNteQwS7D0fS8mJgFK3jhTBWzRfCDPl1J1Y/rz'
    't5dYjdkhJjoHTDs/78fsMwLLIGRpAPR9Kya2Aj9JUGX4gNrHdz+U9kaTYwNLw3YhZrA+vnwqHxjorLz/o4StVf6G4esSvZgbHA3cO9th3YzHP3cK92Bwb+'
    'V/U8QxYFRaqnQ1f9h9p9jbHoHxjlflKHyTaT+9qTnGn9PkxWcmCsjU6I0WGxttAhcGobcA+eFmuD02JpPPklDo21EvvQETBIxfNfdPwrOqLWVnpErc1TY3'
    'V5orZ8+pCcgifNYvXgHovcmeX+abG2+GmxvHRoVoG8wOBylgfHw5Taz4T5SbLHxPGzDorm3jr8R8UEXYfuCJdorzHNEqzeYmxEHNQSFBnA0afN/mnDwT5w'
    'JNpprJV93VlmCI8VbR45x4o2N/Sxos0/jWNFohuNf2xHwDlyF6Z1lxkj73DO5mE9nLN5WA/niNZHwrKu7ow6zEdwBOaf+QeWncH3x6tlDwuOqkySDOxIeH'
    'IFihh5Wsvkl5+8jGrbpR3WA4B1yDMjD75ZAFFrFpYMcL7cysqg7FsFXCpMktJZFZdA0ALfU1Ly26SDYfWjEp6K7CB4hjySzRIVq566F9M8GSIRahEltxIl'
    'jYiSngyYb0/01uImVI63PbVA3fnVH5+PvZGxuanB+0S+ekLwdNeEA23JvZQ8PQFopZDV4pBkVei2Tku4r98ixGCtUtaA1ZHoE0CA8AeJ+Cf/xifnYN2jJ0'
    'kzl7CpAkOJ/qUEtqC8RoeEurwU9LfTPZeERhpK3HDnaUW/Rv9R/PXSXgqifiBLeApGdvzmZAQ9bDIPgg4aNQE1xaIC67ks4iNdyFp5lrWjbhwMYJVQE0HI'
    'qfniEgYoEYBtgO5CXdhiNgXQmlOpo6q8f/6dO+6Ekmohv2/BvXgJwDAFWBfbglGiApJM7BJkhb+e6pltuA6kMuI38AUM5+A51Yk5pJSfY99CVs+jQJGyNm'
    'IUGMizEB6i6ZaPqQdPF7lPVYI1l6J19BoiEAO6xbuWga7BOFPyPEabG/8x5+RhMKfz7MCcCwtfL92aa8rLXZ6T5915MKI4Xbnmto78JhzyowALMCgFibxR'
    'hexor9lrhpWwh5V3tOXG5NW84kE9GtTTnd3Fa/KcruxYGBvwpyVoVwE4i8WtciE7TowK6FoThNzM6FxhiqJIiolYlqHX471x2ZSMGXbBTqa8cW2e+Tt4Gu'
    '21eLu0AaCFbCvkmwDUkLK7eq3Z3eT9vVROnST9PNvkwZ+9sw7+yWYz+MfLuvinKTsK/7jZ3fEPy3r4B/JAHWkorwI4rMvbzSNjBUCrd3fmmqZIP4cvWfyS'
    'gqOJnbksklsFTFGK1k2JzhRpb0jMiERVJGamSFlIdEWiIhLdKRK0640SibJIHDVFArC93UUiF4m7T5EAbM/zmxaJ3hSJeWlkNeAiYrbdvLGF7G7Afhw41d'
    'sVP+3qf1Lzf4dpEzBtgrfL723mAbEBdz5KQR6ZJiC1GWk6xhtfAMy3AP2as/BCny3ZJKrw/JLinL96qbbsBJ8+u0X02a2UPhzosyvkayX6uN6uhN/dPJfk'
    'G7Iz7/LSAsmgaXEw34T4GUXozTcVck1ek5+VUCJyIU12F1mgNsdzwiwsyKKFmJLEoMx4magiyuITKIVZMphK4LBcyXcidROQpQIMDhCnl7aByOJruS5mgK'
    'dEs3x4mpVLmq3YaG9N9tYgfksjc6ZhCPBCzs27PsO6BRJsrUicVuRLCfgWJqBdiarIzN6EAvIfM00/qQ825YJNGUgYwaY4qIEvUWAHbKqWsikDNt0d8nk4'
    '+LOj4An6j4LHG+UB/6WJRdHUmEJWVUHsgAWzEwBS6LfcnctQh9UA/y51GXsVMaZKWTL4Xbwq3X4hpKcqkKsSApEDVf8jVV62jECri3CVgJSEBvOlEP0pkG'
    'uA/iaBfsCGhxB6Au+7o9jYXXQYxFyIdUzAKSzE+m5IlwDru/myA6cbXxuA7uIUmZhWcfJUUcoVsk3y/jz2Hw3tjCExicvwzzDFLFdcJ3VmU/kZ2bSlxJLc'
    'LTT1BBqDioF8fLWT9CXQ7DByswfwHGhrotzMdRJ0PX8iVCX3tyq1P+V4WA5BqL6cnCiXTaEVun9gK/1pnoflZtUKtl9uNoFt5v+aTYPqU3UNMN3mTDGEe1'
    'N4zR4Kb1B3gufSkTYJjG9EykeTUD5gSDR5qVYII+cZrcAfMJZQ+WvCuHKSZ7eGKjvExEZ1vckzgXlpRwD2d2AChYS2bBNAjeHomqAHqObpWBIrU7FWNeDy'
    'OGQgcCN+V8zEYED0wXz+10Jmd6b2/OFy8KRI2DAuHhRCSNbJv/IsafOfuDTHpnB9AUobajDZJvGRJNJkyIGIJXwAyj1QbKRQJcS34m9E9qjGPO2npbEodI'
    'zhWHZwAwRUn0OBYCmUuTEg9mLrXRznIG4QBFC9EtCkY1of2EqEFi4ARLUpf6HSIV4nSQ+6MFmQBlXIjcp/71LY9vSBVKK3dUwcjqiurGuKvLiY4yDZ0lOk'
    '792wad6V3wonzy1UlvOPKQVAF++gqTL/Ar0Z/ts79Ob5b5vorcj813UKgOqNQo586O6lAukdOMMg3yOfZ/JPlMmCcj2W5aWeWeSSLO8poUITZFHjWUy/Y4'
    'DA6VOg94BvxCXKZvGhiVSiPGr2wL7r3QBR69ypwFVNCJOfskY5yOYgiOM5ZMzRAcmyGWD7uTFZNyAl0W5UnhbQojl46UQ4QrCK2+QOLw2gPjeG6kKVP2yA'
    '1t5R5R4lAEpwyURFaFhFXFPI7Y78kfOQQ0YdRBPaDyG/4Eq194VvnDGoJDIHKOgeTuWAukwcdRF75QhNgmUeJUZguGwSrPCAUohQg3gWhHuE8sFMLvv5Hq'
    'YETdzPgwkPUQJeiIkBK3trcz3mFNUC43mo2Zlx8sYIG9EFbQMRJQQ5udcE47SJLpFOUP5Am5shntGowACsNUocYdHSG5E254ByMsIwYyX2CEgHq/LcKOBX'
    '1MpIgvijFdcmu/uPYETx/KITCqDOiUevgAuPoGHDGyXucvB2x3PWab+oBromvjsduQxtFWc8D967AbkzpnsQixQZR9ybnS4khBTKRJ9LWohYhTyt7rMTuR'
    'ho/vtu4l3z3yPuV6BHroet+7CoWG2BpgkfPU2InqYQPQECwq5moq66sa5GfXMozGFXTR3IlHTA7a0DoLxW2wG9Ovo69aZvE75nOnIu0deN0zeTpC80X2cS'
    'TyW1oKk3FMWHgB5Nk9XTuClJ42o7UT2Za+yEFjGqX8Ovs06pvkEzPBQTtil4TOe3wzVQJYLoHRcrBQKtkSg6QgYsytVO7eXqwJYzYCtDDhRYFWILM+RGUR'
    'YQYQATTCbo4eGiPY4yorWrC8XpKrcQNLmqJbc7agDd+d2pU6j+oAhcZQATQg1q+MGFD3490MrqlgKtyjSQNvlfFADvebOrMz4hAzyFKQA56pLpvlAC4A4E'
    'J2h/rIgTN8BJEeQ6zMS5TClGHOhBDCE4/cax4RA2RkENETYyETZcgY0M4iKNWMACLqIkho6QjUBNQevZr8tJFzXgulLVNrYw+spfUlDhNBZOi8KKaYbGU8'
    'IlLnIOsaW+qkpRZbnSHLSaSjQGa59DwbZhgg0TfIKAqGRNA8P8QaAl9dYEqjdlhaYQmSGkkdB0IqGZCXNn3UigjIoEyu5x+en68tMpJz+9jlyW5GcWLbmB'
    '/PT6MT+OKpE7uyflDskZFA/xWaYpHAVC9OTSxB09QE8L4HsA6yGw6bLCPkm/fgJdm7CsmhncRXMEC0RkDqnoRFTMVDMtVEUbp6SbmTrQJt1zbqoO530AUz'
    'ec8yTOTyKcc7OvsQ8EOViULScCkhkPrJwxJivMvHJIVRnDPv01NIdUBS2rCgiAtmLGWSXQVsw4uyK0oAWueoFMN5Mk2mZDw+Zo4HCVts0m8o3PUWJovzkU'
    '5TDaS/JL7lsqTD5UAe4P0pQOBgsqky/ejHt/KWFNxUmkqQg/Utlaf0uQ+G97ZKMPuIUX7P/9Rmwpqb+1mby/exlW1mNffI9DfZsy5QNQ3csr5jNj6yC0Fs'
    'O9BvlZ81ihdNtTSxhcINPseThy8nowXuLf5mIFPVLnBangv0oxz1P4xw3MZrBVbaKvsTKjVHQID5UZhXBGQYnKIrmCodFzMJoVkrBKONuQoGUoaOW4oAW4'
    'kyOchSM8FGY4sFk40EPBJpLLrzs4hWjvMdzN08hZoKc0ZHFpyEth4uVh4uVh4hVgYnS1Tk+YtulMneHXEG2sLp7DclAHeT57tDXu2y8DlwXkRfQvLnXSkN'
    'vzzWHmHIs8NYA2GB4ztInmZDRYeR5dIAsZwdNAhv1bJvbUJd9cQawHVrZ92GjfCYLjgMaq/G/0Gyyf+zBDPE+SMmG8TsithA2jU8mGU5ZhfE90EYnV/7cF'
    'akKq0MRu/hAAxAMKMZ943aPg7xX0aIuawfYUakuJtQUaa6+N/SJo7O+SjU3puzGDGjNijT3XR2OPSEFrD0nJ5jZIfbdnUXturL1P+mjvjbC910rae6+K9l'
    'xqz4u1N4v13t7msL2vS9rbWrE9T1qTlaNGR1Oja6RYq+f00eriQGbmF7Fkq6exvnvZAg3KaKIPCl3XR3OXhM0tL2luRZnmko1NMN+w8TKdmI9QbwO6NemW'
    'NH+e8PAANypAGcsqtEcJQr0jcNbpeRajx4YI1hTbY+A4XY+GG3XIJcc3tMO2YCGnBzswIPZzBm3DCA+9lO+FpOZh/ToTUEVmR7hvJ7UGvuHKPS220EfhND'
    'VjOhq7hXXSS09F5xjVP9aByyt4GVNATEh4j49/EUcKcOoDkvFRCo/NuEQLpzUWTH8lez8o5Sog0Au6lCIFpdP3Q0wFLXPaWMLNW3IjoiapTM5AQyntKHsI'
    'W34TEhScrTxy+opXeR6hyMBV7YYwE7wJLyuwOPttBR9xwb8pem6DDP8/e28DJtdVHQi+v3r1ql5VV7XUklvqtvSqIkiTr2U1G0Xos7UTnj9kyzYwmf2y35'
    'fZZb7JfJPZQHWzcbdaGiCGbhsvURiHKMQ4DjFEEMM4jGE8jgOyLMlqx9iWMB4Nn2E9xEuE8bIOURxBPIxhjL3n5/69V6+qf9yt7tetEKvr3Xffveece+45'
    '55577rnYgYEmWKlRkNDoUAbrG4x1YBIgC+BtRA3sxWy5EeBqIahmEJOifxsB4YgIlxTCOPgUYiGjJYgDUNEHZMwr3EsS92AW3BECA0b0rhN3KGA2cEAYsB'
    'BtzU212JPtJLd+YdeaDCLc/3Vcr2C7nh8aPdFu1ZznQBRsJ/yYFY1FdqFtOxFMhXonllKtNINkOwqwZhFGArboqappXRcjfINb7EikBfZa7NRrIHotpnoF'
    '/uNekSndJe3VWHIkenXC+Uza19MrlTvtNKBytxNtPILSXlIo26ARUN7SAcoPZ0MJ/E+becY6pxHouU6zC8R3iUILo0Asg1HkWioYSmyr08vEFMS9a4ihsU'
    'E/QpCNCxPYnqTDbBvxYNt9qARCYw3BobzheylCt4HrNLGSAYs7nr5levcu3LwHwLhvbBsFx1VUWjF+l/FmNq4Ct7VN8WeeLLSwe0t0H97ugD1N+sy6wj7+'
    'EK7ryH7GC9yusk9hQbyDhE4MZuvJh0SWJfjv5ukP8b/XD4zSIUywimeazm/GvwVegdGGx+EpEUTK1CcBXVw9wr4mW7MYkZvoA3kaRn3aFc8o7CCal7rFLK'
    'oHmvgWFlLFAzjFvvAfDk9brSvoiia0E+C/sbh2YGwUDvXheomKoRDgwXJ4q94Q8HBWcUD0BH7OyBttWNgR2CKPUNlvwwkMXkuwZUMpJQGAD8FyPuYWZuqH'
    '0bkxOlMLMZD5YPwqRWmfOykgE4HZAOy5B0URgQJVTohnDu626cyqvY9ime0ZlRsMxuMxHg/8+Sj9tLlTaAhuEX8Ci0TMBEEJ8DXw+i0JJySWgTZpoGwJoW'
    'NA6GhQeF3TBu1o057hBgE8J2Rac+9niFDHHLs4hfA9xaAyfHiV5RX2k1SEA3AQzC0oOIsFMAEsjtSQxEWwC/QIvyjYGU5pehC++w3FGUBvCHiKkd3gPgmK'
    'xyJsfAMb38Cm0AGbwgy8ImwiD+GieG/qhtkZYNh6oFnYjydX1aAWjE4KRidWh06sGUYFSIYwg8+GaAAnaW38C4g9TbT7xHo7mML3gmgh7LOrIS1I2jiNCs'
    'PMQ1ogQiCwighVA77qXIggadCoIHiVq+xnHuIDI76ApHqV/W2ahb4YKV9DU4AHBY3fDk2PAU3PvKBhYl1lP8vQxBijVKWJizsl3xEwVqPKTLOGhGwC5OdE'
    'aWEG5xCVQgvPidKeGQjZcIn4ONmusp8XL6CJinjB99Z9/yF5ZKaHOQNG6QVRZkcVVfYD1Z9qAFcARo3zLL4aLpDNwwnv7W9WUCjGtagy0KxweBOEbiEtPv'
    'sFpMUOpAWoBhcJABLwgujEu8r+kaJFBdp+kdkDsYWGC/ub7oxo2SUTcgC8FNR8Ab2x6eYlfV9SbcK5bNiV+zFBTB+cmxFjg+C3/0/yAX6JpPXBDQriE6R9'
    'BaYpLgQjH+M8XYhtcKkMB+wq+2XBTBV64zco0CT5hiU9jIurefBlgS4sL8EZGFXgO2gRmdChf10gIh3whgeKm0AqoZi6mV46kiV7DZbsNVjS6cCSeGz8gx'
    'hzVmGZB0PyUxJFrI3EkzhdDiuyiEBpOByR6eIXwB40LSpSQVZQQfaCgnQjl1Uk6cV1pl6ssF4ERobtXqEdX5EyEHQjlZKOfEUOGZgVDNU61JGVbB25Dt8D'
    'i65L6kgshsKZJpXDW/WmQpSMegcwoIX6Co3O2uEDC8E1iPWqGLdekLYzPCclw1Ykw1YEw1Ykw1ayGFawXR2hAQuQuZsAcGkKQnYAcPLDn3cCI9Ko4zqR3R'
    'Hw5818dI6G+M9FywIkQgWij4kRgYVnQNSQ8Q7iP6qJuaylArjcsayF0oWECHqoabWLZhHVw6ciuYfFMR3sGmYM/sHlPjD+NTh3djD7NHwEoIhClDjFZ06J'
    'ekabPs6z/TM0GmAzw09QdPe+iUbJRzDiQ6ftlmifSqXwsdhuoA5QsqI5KtHy48/30cc/fcoyP2a8fMHVSA5/hhvEwunjQiNhuzQhm+CehQGv0jAUxDITpR'
    'Wh4UmGx4QP1j5geACDGL5ADF9VDI+8SuYP1SPzGOYxpmUAlzs1jCICIa9mszVNNNAHbpKtXVISMAOpHN6qN9VReCF643NDDaxIfAZIE3n3Nz3Jop5gUY9Z'
    '1Cf7PcWiPq3F4WOml2yjINsoiDYKso1CVhs0radwsLQ8a7oDTVCvFSV7q3gJc4vmgYRoBn4R6+NQ+Bhv7XGwrJfN+hVmfb8iZCSghP6kCoAAqyJfsK7mIF'
    '9b6bcc53nuy2NofppzR0k7QKKQGUz2QUPupYacP9uXatWw/ekZ6axs/yqzbiYDVGmkfZy5JgNgMRTONKlcmBD0hmCGtCQDoqeQu/KJ6a+yb6WyRwpqRbSD'
    '2R8JwvaQxZOFz2TSNLDUNIjh7rSZZqe1kY8z4TebRVhpsH0HUx8oVCQKFRSFoDLcuw2kHOCWmS8GWFgUSDpl0wIFSRFbTdKiSPZncaZJ5fBWvSmQMUlt4x'
    'IIDGxkKDISdgiTAMLKfTJFAX8yGojJAckitmV1ZnMri80taplojEtsZiIAYUZ8xYREGpZYrJe0WC+w+4/EOjX9iGwa6hNP4whEdPgPGLkFjjlagpBhi5pC'
    'LFpQKUDxt/RgEs+jGL6CWUKgKBD0JYK+QNCXCPpZCAqsAILRGVGVpyZiVWCsChornIfCpOL22rDyGSsfD4rSfLcU+DSSiJGnEZUYhf+S6n1EMu8h+eOj8s'
    'dt8sfH5I/D8sfH6cft9O8d9O+d9O8n8d/6H6JxFj5Ug6ULr+SvYDsZtBZSrojsHMAiKiruBzKSFCgB/dBtPIDXHpHcQqKMQwRBMbLayVikdnvgZDC8L8NW'
    'BmYEMsUYzcFGkf2gZWwL4lHAfQlyvWn9Jrh74y2RNQDd1q8jkVsCr2y7MOS+SAdDWD6c/qzBGQpaSwNKP2CUyogSnqFvhoiSrVDy0yiVGaUAUwu1o2RrlM'
    'CN2RElm1EKGKUANwGTKPmMUhko2BElm7MoQfASJHdi/eQgSucZpYD4G1GqIErA42VGyQGUyoRSmVEKGCXgPw47STE70Z5QwvAFQKmchZLwVoeMUkgm7gA6'
    'iQglB34ySgEA2REl2h6x8EAIpKoiM5t9MDMQHM2poZCn4I+PEzMiouHOCfrt4Ac+jiamlzSJQiTMcyzZoGR6+qZxkJXYainq8EkJP/lO8hObPvE7fUIcdS'
    '7xSas1im9gtkQ4cybZDhyF8Yh79xFT4c+pawbwU1oDtpgZEyPn8MgB69JFQ0jMJDPiGiVz5Bw5csSMTpeRU8zII1cUI1ccQOCZGYuzjlzAI1cMhdtHac8K'
    'iUdLG5EgJx3Sno7Snsi++5pl9C1G7F10JlnKtFmS5QEQKpYyI+GEncNWRNDFgxjgewQyqTkDsvuDmSaVw1vtQUSgsKuQzuLDqrY8A8If6DAOHbL9RCJauC'
    'QOsN9HiWlVXCJKz7AUvWAq2DL9KJIaAkEaSDUUCDUU8EAXcdOmTX5KNeSAImxWo2AU9S65DloprQR2QcBaKZiTVioaWqmIWskVRqPGDX6Q/0YYHAJzVrBK'
    'b0nUlWGFg031Q0GSFAFsSQBbEMCWBLC7EKAKDlATd1vjbiPuPuPua9xtxJ29qdxyG+424w7/gDuPjYeyMBaKEsiiALIojYViF2OhAmwKFp+GE8B8f2tGfE'
    'zAFnFa2AysTcCCFXEz7bHXkO3YLCIxNBk/kLIhuBKklMDwvSIaB79Eo/R5qe/vkT++QD/upX+/RP/eRyr/DlL5HysIT+/9xw1Pb8NOe3Idw1FOVmUorGHh'
    'jHENZ4w7P2+qQ/L6AepfuImENe3q/j3KQyH6B8+Uy/27sn/P6N8z+nc79A+eAVf071H/X070X0j378/SfyeX9Rz6p4UiQHCUBsc+0IQVE//GhbAw/h4VBT'
    '6vi3klf5V9VhQ7XAyyVLw4dVx5A6NCwplwxnhDAgt8V/LdI6pbf6xJbk6LnaHQBrAqzOGr7KdUHShz+S3U9lVtaOdJCS054803T4g3tm7c43Yfo2Wa4sdv'
    'LDM/Pr3M/PitZefHZwx+fCbNj89n8+OFTvx4riM//qALPz43B358cQ78eL4jP77QkR+/n+THHy0zP760zPz442Xnx5cNfnw5zY+3nsjkx8MnOvDj9IlO/P'
    'jRE5358ZYTs/Pjx07Mzo+3nejEj4dOdOLHj+Cb8HG9jfyI1PC3nyDWlNboKbXkp3Jb2WSPyhd3nFBbuNDwnSdkMkN49YT0lvCK+TH52OLl5hn1fJX9SfO7'
    'p5LfPZn67qzx3V1pRJ6TcB1JInJOln86hcjz8sVnE4jcbQL0QhKg76cA+oEB0OfN715Mfnc+9d0F47t70ogI9rjCvjeJyLQs/0IKkVvliy8lELnPBIg4Qg'
    'P0kRNJgD56QgN0v/ndx5Lf3Zb67rDx3QNpRB6TBD7agbW+nELkSfniWAKR411Y65EUZZ8yKHvS/O5M8rtHu7DWqTQi35dwPdqBtR5JIXJevngsgcgTXVjr'
    'uRRALxoAnTG/+0Hyu+e7sNaTaUQ+IjnlbAfWeiqFyG3yxTcSiDzdhbVuSbHIxwwW+Zb53UeT393ahbWeIUTOVOzaFK6Fvs3Qw7oHl9TJKBfcbk1GubTv+X'
    'ZSY533fFGH4GEIakV5KApib0V5KNw2D4XLHgqvzUNRyNjrGhAKMO2hIN++m+2hIFe9VD9JDz5tg7JaKhhbYAgUdiU8FAVSzM+eoPAbcmARdV0mramdnZR2'
    'dkKBqyBr0SBrcS5kjRxlnKBLAncWI7nFH9AEI1BKY83yKPjjapjkUrq4nP3NqnZxVcnFVeU1dcgurh5QmdX2xbWDi392cTkQhAIurmqWi8thF1cPu7h6Or'
    'q4wm4uLspaD71Ac8LFhViCq552asFHR/FnEhPCg70DApNsBGiv5DkaMOkoKGC2m9Zo0jEAEW5VdgxUtRejiF4M4RYoJr0YDnsxyO8NFUPaNQph+j2PfYEf'
    'zBPRMtB2FnvQowrTKkLGL7B/T6gwLeYYGablzBah1JFrZiTbsKMoKrZEN2wrAgwQpuXsB89lc+GsOZPiTWRNiD+tKiYMBBN6mgk9YkKx/1plJqSDCtlM6E'
    'kmxCMZENPWmQktZkJL7GN4ggk9xYTVOTChZTChCBVsyhgkW3rQlPPMy3KeeeRdx83uGeG/Fjwzqlm50w55NhlM/oUDbF5rVNQnFvaQhRO+LWJhD1nYYxb2'
    'MlnYYxbGNQdg4rZwwryALAKs8gPSJdM+XJXRYSOX1V/T04Le0xu5mwB53FlvC2lIbuR6XTdyvbgoNnK9i7qRC7GsXnoj18vcyPXERq7XeSPXy9rI9ahlCv'
    'LBPQZI7tCwOu/nevPcz/WM/VzP2M91sNPnxX4u+TZ5d0VvfwpDgvZ4RUwOb45+S74dNXZ7XzHoIKjQabfXy9rt9brs9nrz3O31DL+6R1qbT2RSKA4moU5i'
    'q/d/Gd3I3ZHYB5aECL/Hl8U0hIf+3pNk+SHz4xJDPZEZ+CX92HT2yqNMtFck951cse8k5KGdlocOy8NCZGUJAkvLQxz0TvLQ4glC0hDDGFEa2kIakuyq40'
    'lpFBadd53Qh48Huhzefirw9hP+Bhf5AXwPP0oHOFD8o1+UUw9D82/7orIaMXID2h+LS7gjYWOaJuzvgIoVvw9JFj5YpDBecEyfbAuBvv9kKgT6yyc7hkD7'
    'Rgg0BUDTLFGxz0Z8sr8fWE7HJ3fymMzBY+SnA6qtRAD77NG7ui0VUK3iTAlX0iXJ+GcMK7v/pBDHxxNEc9CcddlEwbcnO5PLNslV7EYuvPDHIJcZo2/Pj1'
    'z2opOrqMl18qQMN3YFuRwmF55KEO/g51FJuUeT7IaUE4yG4n9uUfY+Dcaxkxchzl51tISR9tDFY4JS6aB7pOIpTcUnaOr+D8cOp+Lnv8eXG4CQuLFhY6Lx'
    '75GJgDERf+nRRQAYbOhOgpyDg7VoAE9BvldLpI09CEd8J0iLYXwGv3BAs0LGOUwRCwb4QbAkPX6ByX99mcoXcs2WZcZYJ34AuqIgbGgdTwxNYmfUsOwBV5'
    'XUokf/utxBifMQTqgE1tzc56g5RzZXUM1xW65sy1FgTlK7JZn0Vqa+5ubu9vDyLm7LF235oi2P2wpEQ45sCK8Hw6SOE3zsCKwQnHEQL2/jyaPPvwEOOomF'
    '/fQ5jHo8RWng0VSCZISUQ5BGAi8n+AcY/zJyLZXgxQWU5V6MFIR64EUDPJCiRp2OM9ZrYSxvRMNcTd8jeaw+pWPoohU4VOXEfHif3zlZQfCR1fNWyCMKdo'
    'Qd2Pj/thXgswuqFo5S2a545veFrPc+LLu4Bw9O3EM6T/Hk41MgnwJ8UjUr+OTLpx58KsinzQi4ABlfePLF1tQLNxQp7l3OUEWvROXIxRp2mCRi0IJ5wfkd'
    'BL0gyUKqCtE5UNRtiPhQm69zwAlqX4PW27UYKk+5sQSBYVva0SPqpUcUr9qA2WsOVd2AO+t8wlz/p/iq55ftWrjBq1UvL6yr9JfW9Vzu1sONA/XqFn99ZV'
    'N5fY/l9IaXeb3VwaCvsrnU1zPoQv2BWnVLEeqX1/VskQSbhrRklVqoyQ3OBH64wu7DEyb3iVMXXGEjGRwgiO5XIeY2bwxg4QMPKQLHn4CJZ8eXHVRjgMNx'
    'u9etqy9nd3XU6Aqdgnzy5ZjuC+/puN1L9It3GFk4h7h0h913FZ8SNJqnM/x0MrD++6iLNHPLKQnfneIQedX8HR6t2B4RkfOpLh7N6oJOw9X/oGMXT2R3cU'
    'Z3YXyVpNhtJzMp9rFEcT8fOIS9IqlHYN8lIosZDfYxtIgxPOgq++Mn1d7MQfzg9pN6PP8oPZ4IJ17Vkhzw4nwG/I5s8O/MBv+TieLNHEsPuy0dsML1xdio'
    '4s1Pn3xdvHkkG9TPZoN6dzaon+8Kqubte07Ol7e/cDKD8e5NAUeFtF6q/5nBjU6CG2lxgNyY6uGpLNY++1BGD3R+sv7xjvz+jWx+fzp7Sj2QhdnxLMweTR'
    'GdCr+cKBSZZe5PFG4RkoAIc7cBtp8A+5GTmWA/xsXymzu59ImTmciIyOYkMoeOZyDz0eMZyNx2PAOZjx3PQOZwojDiQoqQrn/CwDBIYEix0+0Y3nE8C8M7'
    'k6Wf5NJPHk/jLebPXcdZP36aADtC/36W/r2boLqdoKLotZaozd9fjZ6pafst0t7BXqiRpjkzBKhHOIZBCyUBLPXUNISVAPdu3vPX5X9C1mdgSLk/RimXKE'
    'FJaCVKOs/Lz2cN+D1ZA05RbPU/6sh+92YPzpcyB+e+TsNw/kSmGHuRvOgYA36BKvwI/61/tuMUplrtwPzoRCbXH80iwv1ZRHggi+spcK1+JwKTaviZrIa/'
    'kdXw01kNUwRS/Y8zGn45q+EfZTX8UlbDFEpS/2RGwx8/kdHw7ScyGqYQhvqfdOSHO7OH4JMnsvjhruyB+XQWNEeyoKE4hPpdHaG5Oxuaz2dCc082NF/Igu'
    'beLGgomKD+qY7Q3JcNzf2Z0DyQDc2Xs6A5mgUNRQTUP90RmuPZ0JzMhOZUNjSPZEHzaBY0tK1f/9OO0DyRDc2ZTGiezIbmqSxozmZBQ3vz9SMdoXk6G5pv'
    'ZULzzImURZxhp72ULeB+fCLTTnvZ3PTneA3e8ac4kDGx3c8BGS1lSv70xOsyJV/JBvHVbBCnTxogPmeAeM4E8fkUiLe8Pmv31mxr9yPZ1u4hE0SOsWAQKX'
    'ZDgshBFBrEj84JRJPtnstiu29nsd13TmRI5WdPZFhP505kWE+0H1f/TEeufT6ba7+fybU/MOcQemmeNBDHZ9WMORCE8PmT5G6QHXer+qIYGqh0hnyE4Xm8'
    '5lZ4Ug0/Fbg1RFKYhLOK7tTEjSCbjgqkfFKQLTO+ndKDNWw5QHR+SZGFAjaarsgeSKnIpbMC/KTKDQZ8cBfbaLNYgmz7BW8Rl4injEJlBLYPwpFMg+izmd'
    'bq3aKUtlvirbSBEX9oXG/LAKUcTpGJ7j1w9YKR17BD0w3FDqNwGxL/ZuWDY/Ctt0jy4E8v7KM5MuTc+inI3dR7M+WlDTfyhbd4mTMV38LF50KxC4znI2DH'
    'dR/DIAby2qoM7BHuq26uQavN9USj11P14H4hcPRZrgVpTK1QN4BeeFt76tCjZYoLz/RJ6IfIfOjkiTPcb+gpC5QfLUKkFNM07HB2/5nI/oOoOH7B92zfd3'
    '3ft/yQKfPdk4IyyLZEh+8acw86fZ73Iuh+Y9wL9LHwBd78oswm2snuyds8ibIFmg+414GxAdZ7YXuO8snVxtFzbxRcEJ5oG3eY7MjS137SXRjGkBGK3zUl'
    '7HarD0n0QkLqUs68XQy58jpCVgX7IA3b3mrBGPGaIMQzbYR4JkmIZwlnFwlBySooEcs47e25Mbm3XUibi/c74QaXFAKY7CuiHGeF+A9hSqkNCA8ohrsPDq'
    'YHxsS6fPFf/HHyxhMKzQLfSCfeWbBT2uCDUehop4v/XAyRg+QA/l6Ch1pvJToS3djYlC2aqrVT9ZkMqj5rElCQzkuQTnN1pf45Ycu3e+J2sMZ8qt1NgUru'
    'rNELu0qNRSu71PpTLjXYKe60tOTB/IYaTAT2G8mBfJqZFweSTlU6+MU5qlODkB/Fz5DeAoL4bHkz77gSH8DWjbRDHUkGbE2jRkMWWXDEE1gbQ7fHoQRuzs'
    'GsHVA6YeC3AS8FVmg0KG6nRTcfI0s5UnHQkDZ8YCWPLvuEcHTqyiHOUV252JWDXTkYMkRdcc4F+KDAlws36WBdK+PrYoevHYYLacFXomLAon8t32Taxkjf'
    'yGCkp5MzcVLwkp3kJf3NlTwcYXizLTeSLCnhlXJOiPkFamjSyMAJdTyLeq2pHypSa12JIH8Tdhxhb296yzj0jA+wtYYATEAL+Fg+SFIMBgCfeg4CESdmwv'
    '2YNhxaG7YuCHkJ8xY8KReYRMPWkYcp6Uo8/TCdDuSLXCOb49rgkg8GcHKCL87iYxIBb/B6dPUJNcBUvMAUe6Tilqacm0pTXHr3wxn7KcjvRx/HL0EtODaq'
    'NTIXjj1Muv7Y46JRWJdxyXFdcpJLTuqSRwgJ3MnWZY9yrUd1yWNUC6TAY7rsCSoDg+AJXXaGvzzzuNxcwGfa1aKsIs88LtzvYNU+ro5/QPDPqcflIQ+0g5'
    '7VDT7FDT6pS85yyVO65BtcclaXPM0l39Al3+KSp3XJt7nkW48rs/I7+uc5/InbelDxKI0SZbIClr/6EFgv0Vuce8TYgcuNBqOm6zYprOiaKsX90HCgbt3B'
    'tOO9fwLycZHJJeIwZs4r9tzjcpvcppxGkk4Fg/YCDwpPoIhWjhsi6jat9zbhMOnz4jPcZQdljRluv/84xV19BdICQxqYsa+I24m8eJyOpr9t8zXFvb+178'
    'zDn41Kbxva8ML/+T/9rz98+LNH3vbmX/jeyU2/+c9OHeFMuuW3vXjD+G2f+p29VO9fbf2//81Nu6neB278pWPvGvsVrEcHu2c40IbwgU1+Diuw9uOxeuCZ'
    'Fx6XYSYElf12cR6q9Mdvs+j/zsX/mq4l+EIjRNqgi/R9jTDUeeQbaDcHiruvYKaGlqo2JTHD90iqF1Lvr6fb9CgYGNNWvZPaquLtqnCoGcMQCWAI7RLB5u'
    '+dgYxKNpwlxxxWrrCM75Yzd5dz38Ni9BMdhryZy3eW9yCfw2Vxf8VjAjmPT4qf3pXWcfGzeKV1TPyEqyKOip/sqp2RX9LTw/Jjejohv6enh2QT9PQgPZUb'
    'NofHwyoPhF1LwIw8SDMNblnBqUo/OTW69XaiCkX20VxuWCKRXbMHM4w1XBetdhhhgh5u0yFAW811nNz0GJfWya/c4nuW7fhBLhWeZSg4Kgr46QQ/rVOvH+'
    'KC9aLAwTwTDiaWwpStFly00eBEqqBQ+I6kqoz/OiOnRw2CxyHZUHBQSxWAqgdPs1MZIY1nvcnaQHaS86+opx4Er/zoCTkAU/DVT58Qo38FC4om+/TPPS41'
    'ZHzhcQLdo7zSLMgeF1rjIdYWdlKEybcn+K0WXqBPvJaS6hQzJySBvM1KtAJ6kGRS+N2SCylgbgoovrCLHplFk9AW9EJ0iTMnXeIq+mpd4nXRJagznkuqFb'
    'tNrUDYudYlHuUQfbazJL+tsyRHyjwkZHkwiU9ME2cCh+b7Esjt1sOMjKh0ktGYoGR0EljulTQCJlGC0D6Dc4qaW4QLimgeWV+hLCEWiOmSWM+SmC4ZYjrI'
    'FtOU4b1kiOkgW0wHFJjVSUaXhSDjGjTs7xQyOkjJ6KC7jPYF13BLxC7vzJLRxvt9UkaXUWiZMrqQktHlpIwuN6z5yWjLlNGWlsa2FqWOFsyuFKkkuaWMth'
    'JymDJCgJz1Z5WzdoactUUSFpCzHqkQn5egSIeUrC3zqjIla3u5VMhasbCCAiFrRaJpIWvL6rWQtb2ZstZGWYuQ+ShyMQE0phoMeVLOT9aipLWZKZ7Tlg2N'
    'J0a6tVQI77luIm56nb3FNJFx7j1IMoF+HmXxMC+z+ZbTglvgQkEs2WXfKkve5JC8eYt9SJc8wyWHdck5LrlTl7zAJUd0yxe45XtOKyH3Evd+72nFSrDOh1'
    'sBp0UVU77RsQGu/yV8De4r+YEWah/vJNRkVTokB5VdJZ0brhLefAiNxWtBCfkGywD6WVQ0o3TsFFnOaxoMHhZogB6977Qa3S+fVir1AYXWz14r7rKPnlYD'
    'e9/DCkciKmTHQWl4WJPq47IYKPJxXXw7Ffsg+G/XhXeowjtE55Au251psU360dN0sg30Ren6AS66RRftG9CzHOJYvZkWJ3ej0W+ih8u+foCLpnURfkVzDK'
    'WUM9OA9KMNdc8DH2wgRmha72QvMZGC5E/ItKHXXJMYBG8yK0ZpuVwS2XJox4HoR9YdKF1BzB1MesyCDEfQMF+PsTSAcHnMhFalNUFPa4ZkKN/w0ay+t1HD'
    'dMkzzTp8FanKdapcF5WhFtxFCcnHSg0hwzFuEW1CkG5wASNIUt4mIRzeScl/G2HCFCf/cvITLKiy2JVS1TYsWKfBQwiZcSGG1ZkQ7AKEXccHHNAAQxGJ57'
    'mc6wcwRf16blLwTaNPcVZjA+0uS9LBjjL93Ig/aYxnGpfRwST+3Y+/P8q/N+HvW/j3Zsii24Q77qPaTHMQ9IojBLWStFdRfLTTUiV1oDRIwmgDgHp5dFkE'
    '/wEjXR71w69+5B+s7+r6eO4R6/dR/U1QaxPV3wy/NnP9UjTQAhAq0SBmu9qIcnqjFtcU17sejzHC4blrWWJvvIrxZeFNVKA8cGwA6yl6BbMRMZeeznp6Qi'
    'I7Zoh1751hsd9EG7htvmIh/cIhprNSdNriNFkcECGmzwGUBIOILOtQ626eXqz+iyxMqIxf33vaMCW0GWGrdzRLiE2jxLQ5RphVeNock9OGhFeTEtT2JKaN'
    'zTOhEvXArl/btNmI06aqpo2qXKfKctps5GlTpGlDJzENmWcaKzCP/0oaK8WMaVNlTUKf4oxw8HIMun6EiyhLZ0r7l0ztz+5QPWnANYjuQTFpiGPZKlJylO'
    'fO7Xru3KXnzqf13LnNmDu3GnPnY8bc+Ujm3EnNG2uFzptP63lDFACPAc8areOuYC5qJPWhVlN4box9C2rW4LHINs2FhXec7mIB3Vtxy2KRtzIdhd/Wy7Yu'
    'PkPTQ9i25Fta/x97+2AGxN5v4crzO8IV4MXuDTiqV98yfdt0HR69yS9efeE198OH/mdtlCaWnR1dmAt2IBbaHIhkgbEDsWi6D+290vZqd1woRyE4GAt8oL'
    'yQ9BV65BiUvkIffYVQVJK+Qh98hJSo/CsNmVqaFqGhsQgtZy9Cy7gIDY1FaDl7EVpGuEpJXyEmKAet4O2Hs2NNK8tXyAd8y6l1aPkLfFsBr0MrDLJXFcIM'
    '7zfr6CuszuIrpOyXQhH1oIUXpNahllyH9oCUr8LmstN9HVpNrUMdaQXVeMUpfYUl7Sv09eo00EvSoraYnISvsJTwFfqJNWqQ8BUW23yFDp6yzvYV1vUatp'
    'dmi1jDWnoN6wnPabNGLlAn5SuUK9Wkr7CXltFpX6GX9hV6c/MVwjqzRcf/MfsDtHITb4L5fOcTrF9dluqesX6t4wo2tX7thbJKyldY5SlX0lMuUFNOuHXw'
    'tIEdX3iCYCrw3U8v81NpoS5Bz3QJ+oZL0KMkDF1dgnfU6LhxF1dgF81RtHsct1AM2gSfklcwsU4rj+gxqSdOaqV2ims9cjqpTQz9cgXrEqTBIyktFL8PiX'
    '86W3A7atsmovDeUU6sy8Sm44i/+N6W4bPbbj2KLVXJ3QM78uJFBeeedPlZpstPLK0Dpt5XWTvvrcIUjw/jtdpMcSqvhGHbWlbQ5zmN50mpAo/pMqU1n06p'
    'SqVkSRA+JjFN+57EcjX+RXSBGvLdee8oOlpfUHwDp/PB9MC2jD02IjhkCAGtrKl8XNkhj4lCTzOWJxirlrQozujPnzhtej9bomlh+Up6FUODSE2TTMIkSe'
    'wuCr8EIvSYLntEeo6PtZklEpxfJP0sieBqJjVVoftedNo+a26bQZGr9XoBszFLwmiyRHrUKFBEEbQVv0OiLablk6fZPaC8Vcq5fFQ4l1lsClvBkV5UrEHf'
    'xvZ+3QqIlAt0UZmH2gf2rzE6hO5AtuLqDVXwfuHlAZDA4mmLTvshq5Jb82Ht1tTrj6+e1uuPh6XpEhfVkF/9EcNqYVPlMb0KYNeQkxh4arw101A3VzwtRa'
    'SYwJNCQMIsvb4qYiu/L7zDYWQZzmAZvopP11flxbXCaDh1WtThlGSnuY62u1At0cqugCFOAakkm1aYfMGxcQiViICbgnzfw9dA/1MKGBdvi7fwW2TggHaf'
    'HoIlFMXJvQgMcLzNVYxnKXmO+rRP4SupQG5UpXzFyAqNCcN3Q/1LfFBErPHgkkNx/ZRc4UldGNusWIQCdRKKUOypneSaFtc8kVaqx7VSZTbjSAe6utNui3'
    'QoyEgHMNC2WybMwGcTGhfrlBH2YJthD4XssIfIrbpp0SnIJ9I+t6iVn9k3oE3cgYudDC52uthgsd+uKam8oLn+Y8D1pyyD7WNXv/x420ute6++NTVflJ1v'
    '6uVvBxZz3tdJKYm5+PXTSbeAzGfSOUwSueUBIVEk4/zTqjxttIvf1UKt3KldyiWCT597WMZbYRSnob0+zy4FkFITqJ0+r6l4rx6nu/VwHhUOGCHG1l0H9n'
    'NBEOZzD6sz/p+XRBkS7bCS4CBKSxcj6PdK/74Ambwnf/c3cA3AQc4kEssO6Uj9IxjXCneFSgpjY2KlJVq9tmq18cQDKcS6WUaCKj3rLKdarAZluK83rFT9'
    'UrVq40YS6kZFQaFoyFWLPyg6Tjs4+w0jnIPijrU7P2uhYTcoP3x72/UvcroJ1YExnZLt1f8jx/rV7xN//5P4+xfi7/3qXA+MCNlL+AC84d7J7eHPw/rnIf'
    '1zOjW3+ecRc4aoBjHwkAH8dczuAEA+I/1W9IG8BNqO/6ss/0yy/Nuy/LPJ8r+W5X+WLPcowwEFvllXn3r1wx+ZfuHhc8DykmKBEg88MR7V01KKc1OUm66T'
    'v1JbwjQsamCVeteqQcpZU8pqOWlzjSNiBrSLy1poyEdDpoU1U9iFH5xr7J0UGInYOyVQHKFtOO5Ox9w9wKKB4+4MIETcXb8c+W8qIO85g++r5ovwF1ghor'
    'TY5dx9RipImMmHv36HnMm3fl19CNGI99KHf1mwe1SAA0Q0nyHht8s5f0bPZN31+a8JCXDuDOMESYsgSnJ0Av0MLt7kDneuQbbI8QnU/hjd603KQK0h5/yT'
    'FKgFRxmulUtd0KEViIO890kVoxFXJ1FafY1zWwWTlM4ZcntElLAvLoFs8jBblos3KI/hP+iAhKdH8elReCrD0+FoDP5rNfCqvCPw+wj8rsT7KN7GjV94kt'
    'gajCO8IRkK7vka8zmEiDR9UcR1ME6kWeWiF2StEn8GQhNKz3PFimrsXlktkAVco6hqnJc1yqIAbRPMSIfL6iplc6pAECOWYG5lZxJDzcCP0MCMce4kYahJ'
    'MjIWjzBFKG0JOmL5Hub48JRA+HmGoKQgOCchKCiEz0mEPY1wmk7Py8+KrRRJAkkS28SvIhHmhsqqoTojXGjx/xPaGPGN/8/I4xSB4PUzas+X2tjlvIR/wl'
    's8SkkFM+msUPLnwvpfHwZxuxl+UxlMLfGxeLxPPE6JRvjn83KywBTB+fikfH6T473FOavfVjDo/Rn9DOkwnj0jr+9sXEfTKhI16DareNpXIA3Jdq+0rqIo'
    '+jMi5BUO12DsMxTRh5hlDe73iI98nYPF/Ni9rhG46gyDhfcbn7Kuo5vmAjLh/RvRM8P3QmJSMPFE6RKL+A6vgMQlFV2hQ/RXmWpsunjbYdc8irwHNb2flq'
    'Lg3FkxOXc5JExicQiFaINhJddiu0i750VN+Hm7qglbiTfKCi/oCneqCq6sgGJH93XX1xUoRLsd1pZdzm34q36c7us46wtnjKjQhCowzGdlCMAOC7p5Wj+B'
    'QfGMfgKuf1Y/gcI6p5/KgIp+gsw0L+gnyExzXj8BE1zQT+uAs/RT3y7nZf20cZfzin7q3+VMn1FPm0E266fBXc4h+bTdejN5RbdbI00btmvv1C92IkHv0s'
    '+7kD+P6Oc9qA08oQ2w3X+CfIaLgP2c92iXc0rULgilwuYTXuAE2Y92OU+cEf528WFlktL67nKOq8oON/ToGRlJmaFxyFcA5Ud0+aGvS09rsvy2r6fYz0FM'
    'dsflSTox9oLG7sqm6JxOc2AKJhKU8VlpuBI3Pam46cKT+lOhJs+dURsVlJWJ9eU52cAYyl1OXQYD+STVRYPidgKiTmtevFCHzuqJvviG4AKdYxQThFn/HV'
    'Xe0iiMCixwvh3GU1zUK9RAkKGjVwjOU/QGHu9bZ/ymm+DhRIaoOv31ZNXNxu+y1LnP8+iTwh1iuRfZ4okUO6Ysqh+jCRXOFEWovpxRcLpiK0W7bLe2YMye'
    'K2agXP4c4RbIGTTEPNT0ruPsfqinr1OWETEqGAX/aN1A1W+Es3MWnxa6YF2HHVyJ0X/jkPNrgv0GoCTG2TMAnzPf/8txMQPQPXeltcWQq0MMGJnnW2M0vo'
    '/z8l9/DVceq++t+km6vMFtb6Jru4owNL6nqboUh6dlPZsLnubXjvFEr10ueIZfe8YTvS5wwbP82jee6HWRC87x68B4otclLnieX5eNJ3odcsEL/LpiPNHr'
    'Khec59c9xhO9rnHBBX5dN57odS8XvMSv1xlP9Ho9F7zMr/uMJ3q9gQte4dcbjSd6fZk4+chD1G880etNXHArv95sPNHrAS44xK8HjSd6fblwr2PBXvSoKa'
    'b5V+MTFMpGDxXKJIfPUjSC/Qu33V0HZi4VCzl4LUzpCRTPd0omElyDXDvCnd+pOn8zF9zFsO3kpyP8tIuf7uanPfx0Dz/9E+OJGvrlyA3P4FEhtngikHFP'
    'h8JAon+HnKMu/9ph7+bV3Ltheop3+4CrIxRr7luTHz0dNh1KQPc02BQYdkjl2633gKcyUfG4an0Pt/4eSmM67QPRQLSSeELp1TtNJ1eTHWPGvEiVPROOhn'
    '8N6eSmkj3sIV/GnmThvvi1fw4ze1+y1Guy48Mzi3c5v5F8/HVZPRDuS/H4NgwIIRkvCt6KCmI/p/7ju7XVmwYfg4jF0bMJ9RWnVH3FGm/Fd9mIuBwYXexg'
    'cYuD3XvG8UrLaVRERdBQB1V2cnGumHyFE5wXGh/i1yDN5IHxBvqwyffILlaujDWA38B7CAngxKP4AIrC8CvuJeLOk7gdyMvXkaboK2p7unadatdV7bqqXW'
    'ffeKDr9lLdXjlwvapqbxg+713EgXtbk5cUcsrDcOgx9dTZ6vo4LUVogMiziA8TlA2RB8Wb61h5ORirDqOlapvDJWrXde2IakeqdqRqR7J2pGs3qHZD1W6o'
    '2g1ZG2x1VX2Eqo+o6iOq+ggz2bStK7+ZKr9ZctmbVd03w9kDK/xrunJlYYyWwVHkQJKr9WnbZMjiOF5CnGg0wDiRubGMI1imiWlsx0H7ouaVq0CbsthiKd'
    'SKMOKV3oR/6KxC5Nre1cfZGMl610vvXJMoh91LRFFEaXsX0Tsv812D3hUy343QOz/5TqgwWuHT+yK9h5Xqjbxg5RH5pDbncEspbc7ta/KiaJ8suGnYeoty'
    'ioE/5z3SP7bLeVuXgaVs1bC2n0CTct9A/DdzGN7wBmsuCieDgTLa+qw84S4/+zX1PaB4AbfBaNUq1NDZkHLvwsr1K7TKU/ielQoHKKibwMMwipcWys7hf9'
    'ZjIb/8jSa6DckFMkkexIbVBfsh59ebNrPzaxRfsEvzOI67+jlGSpUb2t1SeHc24sMFIWQIeEBldugnJWcBDjV2/ExqzBxxM3xL7Fp2Q85ZeuT+l7bBQmwQ'
    'rD16uSLCDcWmjMSN/g5b7zHmB04l2Alqk45kTeGsNRu1daOOslVVoxSTLWuPkUdtr3x8n15S7h/QvTuvs3fs0QRhAb3/68XGfYd94yL2kY1hRh/vXioqLm'
    'JH3Zkl3dH/sfgYTcLcXsRuOuGT1c17Fx8bg60XsbdOSHXpbZJ0nKm7pyNzFUwiWIshIea0NZCSeOEcFO2vh7+T1qyiXyV3Pb6RpjsQSqlmrxsNBasWjym4'
    'ZgckmBcgwdIBUpkXIJWlA6Q+L0DqSwdI37wA6Vs6QPrnBUj/0gEyOC9ABpcOkGhegERLB8i2eQGybekAGZoXIENLB8jwvAAZXjpARuYFyMjSAbJzXoDsXD'
    'Agf94BkFmVrep7d6ZDNHO1gWsWw0KAFYtCUS1zUBNng3qzXoSJEG9jVyQDZG1/ZC6DdNd7Wo1EZ3hvqTBGjHV/9kJ+OppY4EL+nbadsKgwVFDXyxiyrp21'
    'NxcsbnOVxW2uvrjN9S1uc/2L29zg4jYXLW5z2xa3uaHFbW54cZsbWdzmdi5uc7sXt7k9r6u5/2Dr9mTUBrb3LlnxAeUVMuXulXq7+gFK8yJcjvsTtcRdH4'
    'vmFjWB1d7zeQIrXCHeMgAbLBTYYBmArSwU2MoyAFtfKLD1ZQC2b6HA9i0DsP0LBbZ/GYAdXCiwg8sAbLRQYKNlAHbbQoHdtgzADi0U2KFlAHZ4ocAOLzWw'
    '/64d2BFxeYWxgTVi7GXNpe+dJhAC2YHZgXmzNbed+H8BZ5BwC3/fnL/43+ELb15f/HP4wqcvzhpBIR3Mp6bKvcinncTG4H56mH1/1OFzkrB9eHF2Qc+2h7'
    'l4qw6jYNVhVFl1GNVXHUZ9qw6j/lWH0eCqwyhadRhtW3UYDa06jIbzjdEjOrgNbGu80GwukWyUsC04ODGHkK+LgMNfJHDAU3IWng2sjXNenwl9ugTD2r3x'
    'AZGH3RYZbOSRA7oGCG9BmmiIC98gWi+x7fTWxVtzfCUN9JwIP7V/2an948yVAGcQUeGRNnASHG7E0hswRtI2d92ctgVUMijVMdCK7P2ANE6L/ePiFOr7NE'
    'morkXZ/S8q3kZE81rEO1ijeFfWKN71NYp33xrFu3+N4j24RvGO1ije29Yo3kNrFO/hNYr3yBrFe+caxXv3WsD7H+zMQxzzwNtKYzm2ohF+qR1hOIcICOpl'
    'OEejjmLajv3x1oPp04nzG2lnP2G/YrFWi/C1iHWwJrGurEms62sS6741iXX/msR6cE1iHa1JrLetSayH1iTWw2sS65E1ifXONYn17tWI9d/PhvWeWbG257'
    'S27oyuLdG9CDvaP7Mx/W33zfeE0g4O0mUDynhx4ulX3XFKk6szPDkTAiuJOWS8/a47vlfjD7nXZ1xMAqXy6WDGOEy2PP2Rm5AcF2e0Ty4oEkGuvpc//ON1'
    'wR/kHP5KzuGv5xz+vpzD359z+AdzDn+Uc/i35Rz+oZzDP5xz+EdyDv/OnMO/e/nhf3DWdJRNO40BRVUvf7LJJOmHrbmRHpLH0fPYCmOducIvEuB5OYc/yD'
    'n8lZzDX885/H05h78/5/AP5hz+KOfwb8s5/EM5h3845/CP5Bz+nTmHf/fyw38sYfpnwZ9l+oN3/dTYstv+f2RnpCp51+zZTN611NlM/re2ZCYyA/5wt04i'
    'a/am/0V703TZ/axNzwnw7NbdJW3dW6TW71/ITFzm2ff1xbrYAvaseg/k+lqLtjst1G0dAHkNLvVbbmmzL9VutNDbTNINbVushoYWq6HhxWpoZLEa2rnQhp'
    'KHvLfPWyrAQfvmssylpxNz6Qp7HobFFTYsLOHK6YPmnHFSF8csj4T4w3aBN+u9D3asL4bJuI8hQ104qftjumeUXiBQRn0CzFuJQAUrEajKSgSqvhKB6luJ'
    'QPWvRKAGVyJQ0UoEattKBGpoJQI1vBKBGlmJQO1cXKD+wp7/7VBpoPDCx92LClbbzROOefNE+GG746q/w713c/A4EHXVlRGzU+4V27jpKj5NCbD4CtxZoy'
    'v1EUYjhlLbiLYOo7RFiKR30SIka3O5ces3wtcWjr0+yrjSsSeHyW9kp9h//QQIckCAYCkJUMkBASpLSYB6DghQX0oC9OWAAH1LSYD+HBCgfykJMJgDAgwu'
    'JQGiHBAgWkoCbMsBAbYtJQGGckCAoaUkwHAOCDC8lAQYyQEBRpaSADtzQICdnQnws9dNgN2LTIDkVY2Lgf7uzui/PFf0m9Z89oWV7yCJt32xB35PZ8zTW1'
    '52Xra8Xt8xyImcH4PMOfyVnMNfzzn8fTmHvz/n8A/mHP4o5/Bvyzn8QzmHfzjn8I/kHP6dOYd/90R+j0Euf3DiB9qvVhZ7j4nFC/2ZNYJqfsHOH2i/KDmr'
    'a/XTW8qug65dB0vZdaVr15Wl7Lretev6Unbd17XrvqXsur9r1/1L2fVg164Hl7LrqGvX0VJ2va1r19uWsuuhrl0PLWXXw127Hl7Krke6dj2ylF3v7Nr1zs'
    'Xr+s72sJndXfvevWh9t/knrYR/8og2Z7Zb725a4nIy72D2dWZdLzNbmhvMsrT+1PJp/anl0/pTy6f1p5ZP608tn9afWj6tP7V8Wn9q+bT+1PJp/anl0/pT'
    'y6f1p5ZP608tn9afWkatP7UStP4nssN4s3ZIwSq4aAlhv2rbhbmERKNDoi0omkKdMTfqHgn4expeW9wz3LDiGqR4D9gNHho1eBfuXE5due20b4tPXg40uF'
    'Sh4q0ONILVgUZldaBRXx1o9K0ONPpXBxqDqwONaHWgsW11oDG0OtAYXh1ojKwONHYuAhrnlhsN7Gf360ekPepRGv5fybjlYJ4YWgkM3SwMrXYMO6DjyuGb'
    'bWhusdsdjQjKu3RuJdltZvKlxVgx3tK+LvNWAAzBCoChsgJgqK8AGPpWAAz9KwCGwRUAQ7QCYNi2AmAYWgEwDF9sGB40kgrMoi/mnpHposUAOXNUMzkAPc'
    'gv6JX8gl7PL+h9+QW9P7+gD+YX9Ci/oG/LL+hD+QV9OCeg/067HYV2EkL/NlE87cg3RxCN+vjALucut37s1unFjLSZdnQyJG1MEdF0zlgbroZsyeyPk60m'
    'pSa6HlPI2hjHbC/kJkx7P9wsiQ6F5b4M06SAtsnWOAWCNU+BypqnQH3NU6BvzVOgf81TYHDNUyBa8xTYtuYpMLTmKTC85ikwsuYpsHPNU2D32qLAT7JTBS'
    '+IAlYa37EVjfqt6cHfYU/GH9pvXCQDaBtpfYkooy2MN3AAhXjrwfQVM/PlgfxQQaf3vUQFzPF7iQqY6PcSFTDb7yUqYMrfS1TAvL+XqIDJfy9RATMAX6IC'
    'pgG+RAXMBXyJCpgQ+BIVMCvwJSpgauBLVMD8wKuTCj+z50GFPXOigj1H30In9G2J/kUIfZh5XXl4gQDjy57K7XWhEOQfhUr+UajnH4W+/KPQn38UBvOPQp'
    'R/FLblH4Wh/KMwnH8URvKPws78o7B7RaBwfEEZe9EanxV652LnS55jAHQMJ3/peWyF5XueK/zi9LKXc/iDnMNfyTn89ZzD35dz+PtzDv9gzuGPcg7/tpzD'
    'P5Rz+IdzDv9IzuHfmXP4dy8//CcS1n8W/J2s/9fs8bFlN/+fntf6C6MTodFJYzBivocQwh17D8Cv6embrhlY9kG5P+OMcPyaRautt8tjjFdaZ8OMs5V26j'
    'Qk5jyahMBNtwVvd0FmpPpXjLOVtm4FELsAWzC7nF9bLJi35RDmoRzCPJxDmEdyCPPOlQ7z9xPS8Ap7Vmkowrl5HVJP6qj6weZsV7jqbabaQZasF0c+nk3v'
    'LUMit9ieNE7FJ7VX00nkhoscfVzeUYR3zL1lSt1sHrCHtHFQHUdWx7lnaEuFgIV3WnXI+5yRHe7iYJRoKImVNytGolWJlbfSMQrmi1Gw0jGqzBejykrHqD'
    '5fjOorHaO++WLUt9Ix6p8vRv0rHaPB+WI0uNIxiuaLUbTSMdo2X4y2rXSMhuaL0dBKx2h4vhgNr3SMRuaL0chKx2jnfDHaOQtGf7fcGO2eH0bN9MU3c7nN'
    'Rq5Oln349sx3+GZLQ/267hf29uf7fuQg5/BXcg5/Pefw9+Uc/v6cwz+Yc/ijnMO/LefwD+Uc/uGcwz+Sc/h35hz+3csP/4MLijYFHPYv+17zn7+erf53s3'
    'l+sRLvOql7gGDdMtdFS7PjsqXpZS1cIBjAoYWWo9qHW3G8jDuCbHH1j7HWwTN5WKmpbtemI3zQor0fy+d4c2bH5c7KJkRq4WcSw9PnGVPE8NYWIYKOhAjW'
    'FiEqHQlRWVuEqHckRH1tEaKvIyH61hYh+jsSon9tEWKwIyEG1xYhoo6EiNYWIbZ1JMS2tUWIoY6EGFpbhBjuSIjhtUWIkY6EGFlbhNjZkRA7F0SIz+aVEL'
    's7EGLWW23nf49tbpllT0dm2bMgZvlewiHUtIxkwrGlUgBpJBHopjVLPiTDP4RQTmVnA7p4FyE9355hmRMgcd6jazLwtFvzwRJxjKwVjOXPXnNvyMDSWV1Y'
    'vpKNpbu6sPwf2Vh6qwvLn2ZjWVhdWP4kG0t/dWH5cjaWxdWF5X/PxjJYXVj+OBvL0urC8r9lY1leXVi+lI1luLqw/MdsLCurC8sfZWNZXV1Y/jAby57Vhe'
    'WFbCxr+cOy2/LSXoTlpcN5sJYXyb+1ba99KOkkKiPkxNa1CllXj8+8xtPFQ42jKx9V+4YMVD80T1TtXKDqZKH6wXmi6uQCVTcL1ZvmiaqbC1S9LFR/e56o'
    'erlAtZCF6gfmiWohF6j6Wai+f56o+rlAtZiF6vvmiWoxF6gGWaj+23miGuQC1VIWqgfniWopF6iWs1A9ME9Uy7lANcxCdXKeqIa5QLWSher+eaJayQWq1S'
    'xUJ+aJajUXqPZkoTo+T1R7lh/Vrywost9e/gTSCwPcySvgbl4B9/IKeCGvgPt5BbyYV8CDvAJeyivg5bwCHuYV8EpeAa/mFfCevAJeW37A/9i27alZQKVI'
    'P/H6austBJp1UdPsAk2H53agc5nJeWxBfNA/GV92YIXx8BzpHbvLnyR7wUTfmFeiF8ZyCrifV8CLOWbzDXll81JeuaWcV8DDvAJeySvg1bwC3pNXwGvLD/'
    'gz6ez1nRMX4kkTu+30DiQvtNsPCIn0hDH8oOcmvDLOCclf74I2+WN0yRxUdbohkaLlcmEmMx2uWsyCVYtZZdViVl+1mPWtWsz6Vy1mg6sWs2jVYrZt1WI2'
    'tGoxG161mI2sWsx2rlrMdi8DZv9l4enXM5Owp3GL7NlQshcbpQVG+UzkNconr4C7eQXcyyvghbwC7ucV8GJeAQ/yCngpr4CX8wp4mFfAK3kFvJpXwHvyCn'
    'ht+QE/pKN8sgGfg82sYqt/NePu3FPi7lxppXfMJ5bO0m7PTaNMqkTtFy9L++87qcMNc8wB1yETXNMxE7k55kpPZYCzzAxwC93g2WG/CxO/Lf56bwUTpOu+'
    '0BomSHCJIHPZhVrDBKlfIshc9rzWMEH6LxFkLjtsa5gg0SWCzGU/bw0TZOgSQeaye7iGCTJyiSBz2atcwwTZfXEJcmglpoAnkjjZO6OSEou+Kfq36R3sHf'
    'ZkMidhi/M96FQP0jtkz5LlwTa8YZiP0M7I8kC1rItz5ux8GlWJoUK8RZv0awdbZ01h664pbL01hW1hTWHrrylsi2sK22BNYVtaU9iW1xS24ZrCtrKmsK2u'
    'KWx71hS2tVWD7V90yrOvN9nZNTHaxIz58daDbSg73VHOBgi/ulGv/vfjjW3pRPUdoyg6A602wnMIdJBHoCt5BLqeR6D78gh0fx6BHswj0FEegd6WR6CH8g'
    'j0cB6BHskj0DvzCPTuFQj0vbMBvWdWoO2E7d2OwiJCu7Dg6A/lNXfjB/MK+E15Bfy38wr4B/IK+PvzCvj78gr4v80r4AfzCviBvAI+mVfA9+cV8Im8Aj6e'
    'V8BvvJQge84JsrfnIkH2QwtLsDEZv7riLnbZnp8M2QujujMZv1LMK9VXXIrs7XlNkb09PymyF8bn7mT8ci2vfF7KK7uU8wp4mFfAK3kFvJpXwHvyCnhtLK'
    'crBnt/XlOx5RVwN6+Ae3kFvJBXwP28Al7MK+BBXgEv5RXwcl4BD/MKeCWvgFfzCnhPXgGvLT/gv7s4qdhes8hh8SsZudjOilxsR2fLxfaJObm26eew9e6L'
    'FpH931wYWuet+L/43Pk7Ca/Kwfi1reMQ7oIIbkP8IOTFRhBu/RYdzQ7i1+zxqh3yM/8LMYGiAUgYffe0g1ABdhGctV53XdVSzePbI/R2r2xQNtC3y+kPIw'
    'cJLk9zWxU7ZOiy/hc5Pess23G9SsUvVCpuMfBK5bASihbqL//u9DS2oUt+KkpCVfLnt3JJOWQAIcgYVzYHKRCHKtnjE/xqh71FQlVK1MY6aJzDR6cAcPjX'
    'abV9EqhP6uITrPgh8baoAPq9aQbIh5L6pw7zQyGMpw/b9U+KR0/V/nuBkIu1//vv8YODDz8TDzBMMGQPfPMOfKLv7PHwcV8MOz5vHYf/cHhh8OufwAabcO'
    'SdvohomdfiUjw0r0YkzS2OwS12N27h7xzFJLjfIDmIGMZOMowzG8PYkmF2zM4w9hwYhjA2ngXaKSYyav3UqJViLKMWPYtaBrPxQrqFM0zwnJPiuaZDLASf'
    '8mgkWTPitxNJptStEm86HXgz1XQWHxvtGxws2k+ysdmMKpxoZ26DKPQsiKIZnnmOfop3Jv8bv/hlajYYzf+9MTJ6hnDz9FO80xOG3/3s90x2V/OnSSgiSr'
    'LH8CEPVSNzJQjUfmNq2Mmpcfe0TZPDnYcodZKi1BUzAxhZ5fCAyfby33FU5TVV7FQ87bkWW6UHBGyn/DnkiB/XXmnx5IH0FbWOcyZyxYwJw2IhDP0wDAOY'
    'MiFGKzKN/xFpXDMKfpIu+MKtVKC5zt1bLWr5aSuWtgVL0wUKmFWDiQLCaE/qc9/8nNjWTrFtlzZQAtsGl3auV5FU5ipMOfp3uzUI7i8goYnox6ZTmL+oSV'
    'F/+ff071fxdxg+WCQpjLWlDGb5DFX+SLBycJDiSvm5Fi4eq80qh5eG265aGLcxVQyO06RJsaFZ8ydZNX+SVfMLt2bUXDjjmnWQaKmKhnGgcuksBq+nu82q'
    'Pbe+s+eI8Soh/Ls2lJpECRhTt6V0mmDmSH1sOmOk1Mwza76YNfovJkefp6Uxz9Q0Fe9fTb0XU/d5m6ausoLKB+NXYJmgLaDed+D8ACo8f+whwGlPq+FIew'
    'vhQCWGc/Ol5wjXfWJuZhgsvdCTWygWfa9YdK2gaLuoTuufPmzwJphCxk8aEoP+xpimX6We++Uz5FECSzz8jjMLlightAGGE7sbgmjASXJwJx3NtF6UAn65'
    'XCyUy17ZKqMY4G9lZ9yGxFmDMJeiNBnaq9Znq5qmXKocRugffjcxQhU18SKgINP3h7a2HtKrLyWYMU/VMFcCQ86e3OWMGILftLp7b2B5bdCxZFl2wS0UPK'
    'egydCwK4UUu0CRl2ITKHJTnAJFTopZoMjWtRpSveCh4rr8KWmzy6mEn/Dt3qkYF+JWA6CHfF12w3VhKQeXZzc8+FOfbBQoQVfDBxUEhUX4A4UB/IHCUmQ1'
    'yvBt6L41nn7iU9B8uRWF8eWT8dYDzUpUGo8xm1cYB9c1qwMT8GMLvemJAhC7FjzbcIKjFhXHJ5p19E5MPyba4Kcz4qkS+diSE2EjPVEBhHst8uCjClV7Ul'
    'aDp6gMuX0aZWy61QzjOnA9io9TVqsBoMAANTBBGfxxpFj2sEp89O/+hGWlp3868anfvwt/7oIhtuKjh6ZxmX70m6RD4wf58bh4PMaPT4hHUflUsvKj9Mit'
    '0r94eK8MPMRPURmZS/wENdUMUXsnqg/KH/2ju5y3J9/1yR/10dg+sMvZplvdI35Cg7vrPyJDnD+dng7qz6D0wvRsQ8ClHsiFyGu4KBBgVK1GD1I+Difj6Q'
    'u0eKlfN9CoR26jhm+jnrgwGZ8rjsOP6LqBqD7RqMQu0L+GPAGj4MOwxIhNbRz+gW8nrrJx4D1ZPtVqVuOe8ahqvHTkyw/hy2ripXjzQXxTSX4WtBohvNp6'
    'baMq2aCKw1+j4a8BiDDgPfBATOHG01GLuIGWZhEWhpB5zro2HALvEAy5oCZk8ESaWPX/eljTDQZzKAwfse0Sz58jf/vgNM4hohquW8bjyiS07QPdaGEIp0'
    '+wN7sBPTQK8J8P/xWhrhcVYI74VLMH1G8RLYSXXyN93moGiJqHFAlghlstfgTcPPjEbsG0LMJLmJYFGEpABP9M24SgHU9DPV4bNiyJZ2CwO5gAXviXHmNL'
    'RdstF/UC/cZ4zqODUnzhuuvZb+JXv91C9RHbN8iK0A+ysJg3V1k/L35Kmbbd+ourgSCYxPCNkVW1de9vED+p4R32D+qK/yXxh9HXJ6cH/IzkTzg/pdkaF+'
    'LA2SgiBRpv3Kv6MSAiQI3J/obune3RP3enISXZP6z7h6cIha/oyNEUsXT/rwdl+XoP45rAfGfI7SFOT214HRJDcQb/hcwEyDXYjRjMJ8451wzscoLwFheO'
    '6KXY5r4/+BSB5E2iYGWI1rXg2N5VNopbLqhjAbSKnCzLBlWZB2V+SxRv4W+tJP8V0ZK57z9yV5Ux1dWQ/S1UG7LRN9nfrr/F8XBM+LtfwNZAxfHTED250L'
    'Awiv4NTnKXdGPVEkks0VK/lpZW3wUlEEBb8BM0jUPAQ20EOYCyHgnyLgGyQm2nQq0iiEsTEhTHIFpokn4O9F7/DApmCS79u916rK5G+lFrrBWfJzNk4kp4'
    'Ed7e4xan7A+Vp35umlw3Fy7Yo01rGz0QzUQbL2HWgyLYwCD7gAARSPcI5BA8FBglZ7Lpx4f/6vC0hcYLqHw/vvCIfPKuPnxq+pZbDh0+jO5Ad/KLV79sf7'
    'hZPPTvG87Vhw4fmb75lkOH6hE+u8Jklv0+UkeuEJz+aF0WP14H6YEGNuB0AUwrK/4Hu/7XKFw3x3viJo70Z3732LQ1QDIycN7qClkcUfqvH7utyGcSv+S2'
    'cE7hz/t16X269EVHlQLhuDSI7/uZdU3VhrJjnnp91FOvD4NADSqgDSTAp7xmqVFWUJRR/jXJvjgPdzU6wAdUEVf+xI5PemQqVgaaAbQI9JhG9n/EQ1Zo+k'
    'Dc6VfdawZmgObTzvXAXoBmRA6BZnX07fgcVVuNKhmNfjyFNaqQ5w30QsMnjyo83uzsA9IeciJ/VJZDEy+DXManEHSKF1UGGhVQi+dtQJIxm2o1egCSJzxU'
    'h3b8KMFJWst338q+DwAiiF+0yXjl8UGq1xGfKqj4qiWHQrFjM4gCdFmcQq4kF51ZA1uDOr1R7w5U0tut88CjvTSpo94Zxi6gZqAKNjNtYzNhVAcs7RbBjb'
    '8msaULMJxlRuWH8BNNkxp8MxD5++kbNOlA41VINzZ9VullWm7CrlE5KiF+pAAtUowXUIMS5j4iGMRbb1AI2tAJ9NrCTuEzbJ8odPRVYB6LhsZudf7qAVd+'
    'BRUdVNR2fMhmC11QCGjhAIs/cfNUw1bMZSOeL9wMfypRBZqP4BY/MXr33mJLYqtSarRpV9FtivPJnEtWo66arbea5RS31lcgt5Y1tzKb9s6JTZFFq1CHXH'
    'bEsnFxEgXLtCQGshAPIfId719E5e3WGHAGdLi/UUWY/EY1NFsAssGHkiMzuauOv2GNZgu2qqVEmKuFSKPEBjVAUMPuazhBeHxa8T0k1xs9cvbUePaUafaA'
    'tYpSqkzzxIl6aJzYgxHVWoQ4Eofc48BpjEENMSBTvRqVoBrNgV5kNfiuLonIY79XcHS0D3Vf1CMnM3jzQ6CAlL44OlB/lMxS+CCYAaFAQ47fTE9NNHuIUm'
    'UkEc3YH5ItDz0zC18QGZyF8RoKXxAAZke9ZLX68dbrUTWIJozZBwgBqWvA4ER5bVLhJiWovhYrvvAzdptBK59gq3ZQ/jo+CNO4/mekctm8oBeosahVegoX'
    'YpqF9TtZA0tn7x69WQYN7wnDx37ejqbEt9JKbkLF/3T1ldbf3WzLDrZb90LBC2bBF6Hgb82C+6DgB7JAmXO7nLfpKmB9w5LChiE4f7OdaXJolf3UBiz9Yz'
    'In2A6x0KSUdFBUxKzmv5YsPD6IiznM442bwdrAbVpaa1iySicrx2mzctAlIUF+Q8NKr0WanliNKMu/Wdg7DsLKVg78vegOt9HWi/zUmsUBm4X8OHCTMSyi'
    'bP4A+Na6FrwbuBxOrXW2gy2P3kHk/tLeqqL4CPhBJPEbIZzZgnWw1ajidEffyIdA31ZhZlZQJMOUghy1FhwxAmcJSmYPJS3qROj+VSgUP1+Gnx6sgY23P9'
    'VvX6K3N5lvf6zfXqC3H6C3Hhf9CIvwpx/fiPqoHr8PxUMNkyHXcOrBqhkEOcg3+FMRq+WopNeLRP/QWFWFUREmfjCArsOoAOQukXpjvyN5GEXJkq24UH5M'
    'Nlgx2/uqnPaj4VExWjuWq5bx9WZdDVbTJ04cAwEP6gtp3KzBg19/ljVnh09EfbMqLkRxde0hY3vEKKAUiuBeChtICaXpb7YVt8R/YxnTXNbAaW7Kgi9eDV'
    'J8YpzmP4uChpX8Aqe9M9E2/bejgMCQn/EJkhWhaZL/sN4sV1VFBOKXx/dWE02OwEo9HrlGzZRTW3kZQMOKDjX0EdkpifAA3JUk+/h+nbawfNidlUX/LxeF'
    'kxO67P+jMrjV8FdJk5HjyY6cG9TC/dDlwIcaCHDu2I1ePaBqYbsz6h1r6SXriLR/5Lp3lnrQdwUQVH4PHGyPuKltmTyCLTRxtEE1NTzy9GBYFa55qfw6HH'
    '5oMBQNkgkmRS7MuH78PH4hAvMBvcQefPjMVmA+fLDeUbWycQMt7wLkNlhJ1ij8lDaNADvCzyM8bBn54pf3zo7Q+xL6yKdZ1Gqomr+K9hV05rPAcDRKwswh'
    'vLigFwt6I+cdwvSkkbOMkYMFhrY/E6NQ7zZag8l6dsZo1eY8WnVztBSWoBzqk2BBS2zbBlBii8iFxiSG2YFTY5xmBxLInDqolbfqAoUPhn0pyEAuxVb9bl'
    '7nK31RkRyChBNjKugpidGoqga1phkB56wiQgmIgOYyOl7RxkX7FkR6CCTwohJIevnVNhSZNRDzPfiSRCQYjTgDcYo6uImEViW6RzAKRHMDiTkbm6szmdjJ'
    'LsiURLsf0EZXLfwvYnwZ0h320f5GTZMUJBD4LKNxhbKToARiBas2+4YB0M61+DP18cY6+Pudf3DHG+vRsVsbb/TB3yOHvYnGBnCCnrLGGxt5c+IyKD9XAx'
    '8OOKX74fefXoCD1JviI9NQdTOsZWjnAnptDGgu/VXgJarnR5vQrMffgDR0E/Xheh9+4DbGdH0ceARagm2MwsF46xjsX+CPaBw94NWoH76BrkehNay6GdY9'
    'wHRGfdDBommoBtkVPPE1gNYDw3ZZVBoA7zUGgcEPK2MODcAcBy+FYooIntTU0VoL6rUalwOeFZfXCyU1cWB0WBrdt6UlpAb2eORy+QTyiHR54ZRYpaNdgA'
    'UbyR0eld9ZdRI8tSW6XEgUX/nOG1ujAETNIMtBFGC8XIl6Gr1iCVPnsh7Y3gQjZGu0AQQTef5omEfB0Uu82IsLtFqjF4wnMnJ4loIBI5bXgjVhNRcCd4Ir'
    'OGQY7QSMWzWMCBQCN0fA+qHfrWxt8dhuEWPbS0MJTo3EAHNptEUMcK8Y4N6J+SLikEJBzr5Okt0WY9GJ+h1IXu2AmSA3wIgEj9aD1D0YrYt6YcNiQbDW9n'
    'YFdOvrAFQOANEWZugW/tUrZ2gvz9BeGpotyRn6uoYgKkmcrFlw0sp0Swf0tnRHj6CDKTtH6ELcEiN3UZEW0AP4MMCK2Q3DlGpp9hqSVikXpVH6QaMo5VLS'
    'GqoAYrIK2hKFU3UMTbEC+BTwV6WDjaPlCBo5WsZYSEGYmohIiFILBJG2p9DGZCJ5UY1Qx72vhscBlKCLEvqZPQboJmxWFcLChmQdEGocezWOrsaxonGsss'
    'ES4QoIDAfo1I16hQkRSj/h7NCZxgNyTmxoPqBLHWMWo/IA2tPpsakZJrA2DgybqsoWsHZnjOBCF9c9lbSJ6jM3tpmoDGMVLfqamqzJrxthhzHlUaTFEw8v'
    '2ayRtD3xj8/DK3rHgWYTkywtz7ArkyNZu7abUaloIWzKDPxraaPPwD/y0vinLLyoTOt57g26sDLNVivLbJVD38kG0irZMky/jO1UtLsSLoZ2I7AOMYSvur'
    'g2t/WytDrG0RfoYahglAbxMFjq0sPg48+L7mF4H3sYbkx6GCroKq7AvKrSXjgFYGgrWzoZ2GGnCPR+JtCrtkGhN8rwSUGHX2squfuuG6o8+h0X/zxfaTHv'
    '0aLe04t5snLZv6safIfhblS+LggEGQw/NWT3T2mXxds4zkctAfiTlwZbeARFL/NxvTIOItWLYSPMO0gSPSBXeBH39oEXDkKADYgWcDwdbHiV5Fo7vncrtQ'
    'fbdMmVSYlWJnR0gIIMAgww0G7hRBHY1OnFyzyhosk50bDb4gN6Aohywv9zcDsw8veKsFXbNPlL0MneCY6IfQhjYzh+Rg4vhFzg5t9xKqPYmQgKnPgEV5IF'
    'tNl0Ep+g8sP0F5Qa/ZX+8VLsH+zxXIxjDeMZ+vyRQ9MpHwqY+9j6X9GLR6l1H83ur3LTGGb1mOjlcdHLE4fUgY7T9NmZTq1+jV48qVv9OjcVxpR1VsQPRT'
    'qyCBekT3xT5LDdH7n1zwmZERUyaYnBJl1p6QxAwIlJSweJa9ISChxNy4KgpS9o6ci9hrnRsoCtm7QsIBmYlgVNy4KgpS9o6XSnJbVq0pJaZVoWQqaapKWj'
    'aVlQIVlSnOAmf5lECvzooR/1z0sKe5kUdnCydKMwjKuXoLCPJDcpDAW+prAnKFwQFPblEaq5UdjD1k0Ke0gcprCnKewJChcEhf3uFKZWTQpTq0xhL2RaHt'
    'csKinstVEYba+SpHA1ReGgA4W9SxSeO4VxE9dltdgb+9Khag9ErkltCA2TX+wdR9o67YT3QcZ3JTxMMztB+AKOhEl4KChowtuC8J4gfEEQ3p8b4W1s3SS8'
    'jTRjwtua8LYgvCcIX+hOeGrVJDy1yoRH5YgkPq4lhiS8reM5XQwelTxdMKhc66zkihdLyRUvKblLSq5NyRUyRTBGuIpa4Hj1ryXBYC9M59lpiex1kchpwT'
    'BPiZwlGPzZBYM/f8HgdxAMfrtgALecbQqG0twEQzCbYCimBUMxLRigoNhZMBQFbYOFC4bi7IKhOH/BUOwgGIqzCQagtBlO3ER1gkcAmIhi+oKSAf8/7N3D'
    'G35hg2sLx6iAqhE9OjBE4P6ZtgG014TaeM2GVQ9OlyaHvZdlCA7A927xs4Cn9S98FWNO3SstGxnjSouek0s+Hl83VueHTJpg2IBcRvaDl4W2yuWge7xdGI'
    'hI8pKIDg9EJHlRRZIXKZLcgZ11N+agKIood+lgIGzHeyqSvJCIJKdtHORVjOgSkeQuRpK75FAE4hRw9VvAuPFpOhmhIslLFEleQmBgzwEggNfF9khyAXpo'
    'rMorxqpcbW9TM2o/69chrAniT3vkIUmMqoXtnpoI8a1glFoDTwDJAxMRFihvnvKw7Kbydbixsx4I0geLf45HrlA8srvDdpob4vWT8foDUX2HHcBPwHH9Ad'
    'ykcQ/E0+/D3ZjX4ChKYyOwRFQZhQ+FYXX3hgFwGri4JaG+L4P0XI9hs9iCK1poYQBxcRxjtOpX2M4Y0DI80IKdKHr2cdsHn/vxinsYH7iHejK+ADtWmwDg'
    'zbxDo8jSdKMeuRnoRpvRBQcF0NU9fJ50PR7IoV99uFET9aHLwzb3+v8MY3niKVi/92EsRCFaj3+AWxAYr2mNoj8Af1vN8mijVKEomWK0Hmr2ATtwJRhvrt'
    'EohbAp0If8AruMLexKdvS5DXRoJCpgVC38GQX2LCI4A7CZA3G1Nh4fugxcxxvhqVkg3yqc0YrwV8GV56PA3XAAtqAK+MeaADoq1xfPPEmZd4PHV3IS5gQD'
    'bn/1NaQ6tFA+gNtFuI+J0XtljALpGaeIdKTzBAW7lcfj4kH6BVz7K+i9hN/v0O7w34jKECtaJaWiEIwhDtzuAA2MKnSyqWvrdrJ1DKCA2UrBqZMyZNylM5'
    'mgoXG7Fo+FBDhofjTQotNXNvvMHIxBBPoCkwkvKRHekoTvRGcFMIhEST699SmEG+4YD7DgmH7VxhkBpwzhx4SiaQF8Q0hLeFU8CHgz1pbCGmI3fwUlscDb'
    '0nhj3hZ2agqvsEIb4z2zwUsTI5sKQIPNKJM2sx8ZI1tRZKxTogHkQqQkRoRRpbxlYrr4xOaVy7ud+AuVidjKqv97dXi8XL9HqXdX78rV/9yo8QXSWeHX6v'
    'ZlMjY/gquKOEAxPkwEL2L4IP28evrmaZDIb5HOZj5wxrVE9NPZDXiCj2vDOejps1DbE1WAaYaTtX8M8X8VUcTyuc6JcbYlCge5cCgldtBb6tERCGi5DH9e'
    'KOIhB3r04c+0g8c0HDohh6Uwhrid5nAoJlenSIF9pIALKmwXTzn1jzWLGBd6lIQYaJQh3uZ/hzwsiSbVO0kVlrHVAp7VQ/clAMJHAWDfKUCfcwUmFWzF34'
    'SbUQHqsQCYBGO9m2ViggI1gC7AqHItBZmDmYaBpJhgAj+Afbyw/v8kgk9Q6ELoMsGE8s4h3YTwErJBVELUCsiEhbAjtBE1whiSIl8g7GY7UQVlayewKYpR'
    'wWoxrMbXBtTCuR3Rsccw+2QXTluyO0FBHNXra2ZOB5nzKTLr/rNptb4BVy9BfJbK/ovyDGCMBRp7QcYKW0S8w8CQ0NBmgzIO3tUs0JYM0kjtTO5u4iYkHk'
    'CU34BGoGjpOoYLD1NMvoW7QnWMnr4Ct1QBjHUcF6NOJ3D4c3O9CGrGzWNkWVwD7k3acwW015lBjXg+ebQFmgLLI/4aRanH7g1dPCnltCclTHtSStqoLwuj'
    'PhRGfUlNkLmuUMP0CrUkjPqyNurLwqgPhVFfmnWFGqZXqCVh1JdxnEM9ziVt1JeFUY8WRp9JNhipx/ikAUTVQE6GMMZTpii7Mfj7h3zmusCR4Gj9BpLO5U'
    'kM+AnwnEJjIy11TnsiL1G0AS1YfB2CyXPe4nE5iHc3A/BTjT5p4MM55PgMNwcz50rrn+HRh40ITIDHLfnYQ0kceyhgtvTd4w2lyWE2j0GcFKxpbNpYKcR3'
    'vg+mei/G2kQlmGLr4XhBtBHYr/VOmu4Qq+TRIuX9vGMLxthlGHzIO5h4vEIcLInK+wxx6HN8PcqWlhAjPosRqGYr+RHT6U+KAYiLfLCrULXFYdMAB/yFIg'
    'wRtYOZRjjZVRDyTIBFE/wm6GBOlAgC0L0bMHTK5+ghWosgefsh7BcOQYyCtQBWMoW0DfGg934YFZwVdoO9zLCH84Y9TMHOIEN7pX1gEpTxrBPIV/hv30Az'
    'hIFwUZKGLEkRdFIjIDz3kloKCDvARMBPnNp7K8MfXdaohEQKWPV4aPSqNc1bgQ1AsIKd7Mc/wYEjq4EYtiUZNSGD1sVbrwNoCmCCgFGpF0fv0ibZbhyXMv'
    'JSTUYzFHhjGg7ryWMNx3/JfqM0JuqwaBHGhHlEHVo8LE8nC2shvnDiD0R+vCacxSZJt0uZDodP4ktdHph2hDjOVow38hHGSTQq4JuH8Zti3EdCkw5A7XJE'
    'c4ZxcSHRNGmmEphlphkC68p+YYKIT+9LwTMoys+myiNy1H2wRfHW5uqbl9mo5oqwtwNTkzsqgImkV0aY9u5PN8gkZsLE//SGZklvxAsyAgkKEK8BB14hog'
    '9X/miPOmAVaVVV1qrKMde4MP+LTDaMGzQICjgj/xfpSH0dJCqu6aanb6JUCXA+Cs6dXj+Atul0HY8HwPHu8QGozTWKRg1gklbWC1CUrxXj11xg+vo16IWB'
    '/XfwX8OPOso3OjTRC2g21002OGkF6EBaKrfgtC6IZ5gcavEM5+gnmxtaEBTWtGEFje4BDFFCmefT9ipq0Y245LixeRkuhCl+tC/aAPY51oEJj1OMQgxgBR'
    'Xx99fS6cs62vDCHHE5LAOMGDiJjEELPmZ0cMARsEE7CtbLhHY4aeFVP0hwOK0A0zGCvu2ofhDW49E4uM/4PD3EggHTNzZhGGyEha3GZlgbrZukJQSI4wE6'
    '0IpSfRBmz+UA3brJ5hY8QUWSZ6ubsIxtBoDXMJfTghzJIhbk2Cw6T/rFQ3MrhNXRTjv6BuHZhthG+8ZROiULPwv/VC+OdkflMbDYto6hY2crOX7QeosK1y'
    'GFIkBjI27El1BQEWuiLCVjBobxMjJu0RuDsZkwxDgCm6BfSGOFMTAb0eDdjFG09EA2MVTzuJqPa71/Ms5vqNqrmBFlI1qfhag4ih5RedzIw7PPpB/BqYwn'
    'imj6b0TFyRU2kh1HqiLAJak7A3K2hDOSQCcTgLQ1cjwrEz8ujpMaDOS6ayDGlT90XxqNe/HA4mVA7kHwJGwU6gVPpZXIOZj5lug7ADlHujfidm3ECbNBag'
    'HXQn2EOqtBbi3rrZOEqks7Ttd2YJAgOng8XUGRV6pgKPYxGtEQb5LxpUV6UOm0ZjAGahVzouCKGpJJ8Gy8HOfm5VE/rUk2wIRMSDu1Zhb7Jh9q9RQsB2I/'
    'QF0rNSTkZpXlZkXLzc26JR9jEZXcLGi5OdBNbrqYzYKFHxgYSipuJbk50CY3dY3LgXZZLyCgvCBOpb2xJUGIRMlIm9BuUEeR6KgJwrjxc6bgLUrBCz8wOw'
    '+ggWvDZhSNNrbBd83RxhtI+jbeCIJyY0LURG9MSrrmz7ON+HNRQ8jlzZxkAf2YU4QNOdw5eQgkLEJ3MQAJNhH0B6IfoatS7gJE7LUinQOHXiCAFsZ9CGTd'
    'm6I3RNugJuSBiI+8rxUjYluvGUDfXV266ExRSBBWMdNF4zL8B12YnE0gehOJxjdq0djcJOVis4Ar303oqbosBFFcGNMicDO6b6MhMmxRKPTFaBkWx0Fiwq'
    'Ygxy25csOThccW1EU22H64FUEnGgotlJZA1oNAAxBrIPqL6MBq0XlXoCSrL2JYXAKLJvDIDqQhwjMT0JaDWKCXOyriCXXcW4RnUDQO77oQDFiHclk0Raxe'
    'LE53iybDZJs2qvKXIadE1AcnDWFhgtog2oy2dv9BABjUloPqSKgtaGsQYoohjncAna29yKgYLFfDsXUPklh1J3nbQ2kFUALNDSSwikINDAIvCjVAaPXy8X'
    'SBBVbzuJot1QBBitVIDRTRBCX1KDVApUXzE+ae1gBFrQHg56/EmBEDrk8rok6+DBcKLvoDQUkD/XGTwr0OCboOuleiKNo4NoonNAGoDbRkcNFuiAbbFxcI'
    'H+oyWJPTCU3M1GHdQDoQ9GwJUu20Zvu4vp+UkKOUEC0PAlW5sQ7fiuQEG+FoaBSMJpqN1pnCumsFsfiINnYHTMprksBZEnrjGO5grYsD2vbBVoAfCtEmlt'
    'RvQkn9pujnaQWlFhi+8ov6qWhwPCbrt51VGu54orndMalle41le4/hwIlA+mw1fDh8wBbsCX+guQWIalrJhp1szWYn4zkaR6QpdGn8gusHhKlsLcxURgmN'
    '8hqTWm3BKSzyoWwyTWJlDm9V5DuAhjGYaJukYSws4q1k4KJ2CnAOlOLiNZTMuQS+eZgY8GcjmMdFYR7H70dZxHt37UayYxrJwBuO2HojfbyR0ygUcZHq4z'
    'H9raNkNm9tRVuuH0AG1+pkU0qdDLA6Qes5QKuZxI+fFD/rQHTini2Knw0sbS7DlfokmN0Bz7/mIB6bvhz4ub4fFDr8xiNVtSx1sUmqCw/IwNvywMI10hSb'
    'tKaAdpuOVBb44L/diPLdDRYyJadRPrXggJ4h9hi7yHAmjUX9uKx6tYi6gGXcOoyZMmTcBpZ5UsyVUEUWqIx2FvxRjlCAr3wwNniTWSc38WB5yYKwZAhCRw'
    'tChwWhCwwb4cj5IPMcSvUVHByVUVGm5GYVMk6SvQfyW+7Hh17hwpYyDmuAc2pwQr+RMsxWMoyyzDXW41shw8DnMgpfgIV6Of9yQtnUZmgqNL5C4V9qEaBo'
    'Fm+M1gsJBQTcAHOH9AcqU+sa5JdfvgY39WHrTo3JgCQkqkM8wuLg2TfQ573sXbqOjH5MSNCiDHNpevoGPV1NT1csLbKJhlsLimglJo2fIJqLRFNvEkRzsU'
    'XK1IfLqshXRHNxV5SIRr8k0VwkWik0vkL28ZFoSLBAeJEEwdx5EQyE2hTlH7+eD0QoGd2BQinVm0khgzR2BmmQMHYmYWzNF8UEYexRykcJhKFfgjBIFtvg'
    'pSIrNRAaFjAVkqaotB3n8ogG+NzHRpBauF5+e/shimG9v0An/lP6iaJEKPebHXb02pRYQwV69bEl4bUx9VGGCiqAszmeDnDgif5FdGWBbNoItsGraNHhJH'
    'SuG0AFhprIp81vPJFV6KKRiC9mUUpNctrwogJ+CtW0OVM1bREKabNQSGWhkLawQgIFuC6tkFxWSEGWQipoheTgiLd7bXBT2lRIQVIhOdEW5crZwq6cwNRJ'
    'm1M6qV/qJJw4HXTSZXQ4K6GTNtJWASqjGiqgXuAsUEYD+BvDQAazlNFmvXYhY4qV0SApo83GssVVy5biOww19FZg1eJYQ28vR1vGwMlUxAUy5H3A5COoRB'
    'IzEZgIjPPLRZodNs7B6SCNcxIuGyhtRcuQUh5Xc6TiKrHi8pXigj3KTdE6MRTSgHbI+GaNBWFCRVNrBa2oxDzdTWsVUWuhAnBJawFDg+aVCvFy3AyhMgel'
    'XYaJTa5/U8LUJnBhNusnCeGzTpvjm/CtED7ro3WjicaiTYYt3tv5rS2E1EB3WML2YcMxQIsb1sMwA5DvMIsRS3Lyx9DLX0aHF7ykXgyZD2JQ7x3ASGq5Py'
    'ksfqEpXdSULmrKTWR2sKtIaErX0JQwhsVmiY3jjqMoNmDIDVecYf0yjraX2OqgNU5RkpzqCvo6oxEdG0PqrRO6DIV9b/YbJ9QfO0jdrCrwppb1BuUFl7Xt'
    'wSzTOADFp9B0FAp4k6mAA6GAi91MlEiAWqREaZs683sxPUWQPLN90q6feYoU8K2aIvZoorGokJgiHd8aU6QbLCEuYFvNQXYM6uUmxlWAqG9ukccq4SiZSs'
    'pVtwenZgmIdLICIl0RVaiCHEVAZEEFRBYoIBIiGshFhDuxFHNBOw9BhA54GRBZTgREhhgVgdlzMaGDCIgs4oZkEZf0uPNXRudYGbeCpyktnwqI9Cgg0pPh'
    'SGL/slNApBOasQ1mSKTVKSTS1iGRoGFRyy5BSGQxKyQyoIDGkgyJLHUJiSzxyt0IiSxjCyG1UFQhkUUOifRFSGQgQiJ9ERIZipDIIi47yt1DIos6JLKoQy'
    'KLOiSy2B4SGWSFRLocElnmkMiSDIkEt6QnQyKtUU5dBYnDICSyDCGRJVGJYyOhBkptCoksoseMNriTIZHAQiiq4M8oh/BxSGSJQiLRkQ/uJXhqlseQ3fox'
    'CAh+lVVIZBljIeGk/bxCIgtmSGQpFRJZEPSlCLyM8L0CBi2CCz4dEsnBe446cCJevJ3TFzi2lgNDdGkYh/dRXpYoMFMlGIk9XkUI0VdK6kV/BWa0yNui07'
    'IMcs6Nyymxg0VZHyiTC4gizr5hJbJvcA3YwODsG5ZI/WCJ+4V0X3y6ZW5hnqER5tmBYnaaYvZSUcy5iBSzkxRDMU8hZUXcWMf48IjFZcSp9zFgNaSVQaNI'
    'YXeNgPy/TV/m0sBpYclp0WkW6IhQq3PAqkUBq2UVsFpqC1gty4DVkhmwWlDjF7LWDsUIGgGrBXA67tWXOMw6hoX5jWGBx1B+BQqkbQwtHsMBGsOCMYaWGM'
    'NCYgy5Buwy8hgWxBgWJnhnRveFARIgKHgMw0T0rZWIvk2ObPaQLkr0LVwu9KNLJsIlE+GSiZB3EyGhKjLlpmvTnSxC2rULykVW9kutG5fSepidmM5FJKa9'
    'xMRcY4ZFQiF3sTGiQpfhXVwTYUltkBVoc9xfu2RzXLI5Ltkca8PmyFKOlPKS12aU9xKCocYxz2yLjAdTy5FcY6EHQYT8OEiJJy38F3f/KPmkRZLy8mTyyZ'
    'VnM8yXGPbSEOOSzp/r8PC4wOdqeAow5Dw8hcTwCBOrIIZnQI4WDk+Bh6fAw1Og4RlIDs8K19nHL/kJLunsSzp7DevsxdPEa07DLyqKl+yB5bUHFk3LryHr'
    '4XxobzByctjiGC3lprsbr2yLMeQMTjlYvf8XRTs0KKIQL922KKbwHqoEDVJtukcaT6ryn34Mv5KpAnZC2SBEvomG2AYR1SnWAu5tkCcmqbQP/hz+nY/jTd'
    'F1+P7nKfxMfU9hH5BVGgboMgwbEQcR8WxtfAS/4rO0cLr9UYvi9NSXm3F8p0Af3ffVP8CEfnjrMKd8svi6Tyu+K8DExwW2SPC+YI59pvQn8eGg/u3DImdb'
    'JIypYnyWGgvoODoctA3G8DxCEVoaw1Th+JIBwmgx6/9n703D7CqOBNGz3aXq3JKOQIVlSuBTt7Fb0MjINi3zCn82R9bC0mPPm/emf8ybecM37017pqC7XS'
    'W1xj1t0JUQRgIEkkGYTW7RltCCAIHEYhBQgNrIWNgyCFwWsigWY7w8I9vYY2yBXkTkFnnuuVttEkbFh26ePHEiMyMzIyMjIyOS7SYjoIwdJqNIGbue0RlX'
    'F+mCzi4FUqaK5LDL4bIGCW9gbqO8eqPYpopyEtEQbBdKU8JrDA2fIjUS730bo0W8Et7WJKltQsug0NO8AL35oCAQwD2fJkhrqNkmYh61wx1v4ZmZHIRoUr'
    'YLYgLrPNUDdy9ERhiGklzTvBuLilBY0zGjEAyxNhqa6JktSmamhpZ0cgcBsSg8NgZKcIXWnTUzCWRa3RbEMCR0E18NKOpqHjMNxBAxkvSwgMvxbBiR0KpH'
    'Gcx2DASAt8yPI3f3dDn2gSshhm30EpYsiopEP4pxVT5edSNELM/T/mARXWwGtwZiWENomfbunGRIylc+XuEBf/MCLcR3jItYPmlpXWRfTnSA4ql3ojSXx5'
    'uwIO9TSR3kknXRXLqMEAkwuCgNcHjnxxUkKotOmtMBfQxArwjH5MfhdYh7NmBzXjM5MfoA8xcgAVR2CYegmrn01dPL0185Bj4kczdohBoVaPyWo25vgwhw'
    'Pl7KiSdRjehbnLwYGA7iVAJ7xdECwRukzwIxnyL4kPMd7GVXuVYGdwyieg7dBaQhK8aNjFIQ0nDV8dRElCE9sshrVpt8TKYmWyxWrAqFAaqdJnRIzr4LAU'
    'LPZOymDPW0x3raq4ADkLLCq3MQ6Nr4XZDhlWOKZleAxQJiUPem64CWeTRZcenQa8bmCnqeL/RW15i86qDI304dkQYgjjtNYClTHDm4xLtxpbB1n/QVYZQn'
    '4liDg4aDjgqpJXI2/sHFwN/ydY8zSSah/hfK5GsO+naQEGc7/0kkZ629dXFl6zcidExF4AJAf/1Jk/x/VRJD+InkYu9s5y8losErK5WtFRd8VkXPoGusEy'
    'MiorwDDLb1aNgPx0QHT4oGseozPWblr9f05IB/MXStAgnSr92FKYhiAwgMYlnSXoji3pkq+hhd7aAERGpzZ6qASgpRgNnQY5Pt7CKhmKKMcMHOUgRVj24V'
    'bb7hGmqzDAQKdxagw7dVgsTJ7G8k6yCNRAy7pwb0Hz0R3FQGLT8Xo3X+M82HaM1yEXRU1V2uUHK6mL1vUOtFsdaLkv1C0UgTYBYsTyWTnGKS1DjZm9FibE'
    'H0XVPNpVc+lK4mwN+0DUhbWfZVGszw8bIrH1LJpSZ5tUpKKonc/SY5pJJnu68t17Cvm+RPDOwbJvcXJvegyX2LOuIV1w0WKZdZVCqJQuioxqNAKzjtycSa'
    'WMikKwQzQKeWHsXsWZA4EipIQ3UhEL73Qf7s76ebQBjslyIuyuDOLkY0rsZPZruAu3IyOAOAqDfowfPkvqS4sD+5Fn6DBf3ozXdhsvV12Kh49AMrJWbCfN'
    'iz2cVM/IGNRX+4JOcFi9xLshge0AEjt03C2JJZPAqD40yUoUsg1MkDwnEriEY4E+8m5lfMYpUiyAx8XMQq9eGNkC60q/bFKEevprAFg0iYF4ths9/wQQwj'
    'Sb0kA6b42l4LLZnnqu6Zpnp4mhgW5wnvjvRuuuhyCmlJGWeI8QJ1OclENIS2+9SJwi2wKweVjOTylsDgJJ9JDmauSXwU4UtacCYRYWH+Gkc+IlCMilzcpa'
    'PNqMTphpehwwfCIuzlxbA8TcyWcvBZx6l8/j/F+Os4FxJtgk1CCyU8GyMszSFYv91t131VfPLYV+GRUp/5v+E++lkSxIvJISxomjw9b8VlE2z967L1dCUX'
    'XtPcja5Dbie82HnRqmsqsuX0bUx9sju1Bmom96Oim2NLrtyjKcdsaplyjxO7Jrxtfv/VK8WSMJF8xWUNThcZnKcRQFVXrjbiYY9zvBptyMiHVvFXx4WmpJ'
    '9eJUtSAxFJolkPEKRBDdQIBcHrq1frQsgllS83hcVkP3vjUpDihKT5/XIAJd2Sv5l6PbdC1Ku5GpCDcHCiFv1ErJRDYqHR2A5fqVqpmWZziAHtoRW8WbSO'
    'va7qbXi7KasygppDOC0QXv5W4mQNGLQasLblvvmZ1Td54OGgq00C6eIC+2j3ct5HPlwA9wHCF30FLg5/L1cPVxYvnIkfkknozMqVNs2fuopX+baR0vw2yZ'
    '9iR0iPgmvS+jRvrmynwJM8u4wGQYkm9KdJ/ZEusEMu2UIGpXkInj43CBnU0TIoaUtSK+pPUosr8iAxh6eADB8rUeb4LpU6rotuf+cvBq9vf5d8qDcZQgW0'
    'cCOplmVE8ukkm9FKkFAKrWpoa/byZ9KFu6xjbOqIN6eojij6S/mfUrAZCB1Vv8nhabgcLr2G+gt9EAMzKqGG7AbRg5B8WSSd8D8g6B3Pb34Hehy2rLMqyK'
    '7B2atfxIcl8DD1kz7CxL2zsHqVgWffxNeQNft7O9f0/H/Tzjtn9qKJ2xdM/d2/0WLf5K7/zZ8SHq+kIhQoo69T2/JO8ov1cfiyD2JidAuOh2iL3F8JuXOP'
    'Y4Jd7YE7pHvIQ+OZJnMpqChkbPZOkzt0Qm+ydgX5aHNN7sopvebYqVJhcbRW3igGLb1FPw38VUl/VUq/mqxfTcZLtfwV1GAvNWGI1eDgTZC9fRCzP2Vyt9'
    'ysckURAX91Injoow+Wtqt437//OT6/UgHXgpTE9VUmTrkI9JcS4IUKSmSxh9rfT/WJTDhd7Fep3BwUodRTns4U1RN65IF43NgRW9edKMtJ3uBNvHH91N7k'
    'tYcehvwdvMp718dA/IcfwxmjauyGP2gDYVQukgcrnnYvTKIPjAF0fy/bMBnYl6JGdxDdSt/QcIjZgBBDQQ4LNSDkdWg5LNSAEENBDgs9ILhXbhwZhu56JK'
    'iRYXpdjwQ1MqpfTVYjwwwIMRLUsNADQrRSDYtPWbnY9pwECIQrQ4xbLp7BIRHckJ4pHhP2LwhkMb6I7MyplDnVzowpM8agcmIEMgIclBWj4acHHjBjuFMo'
    'R4QZC6LfYo+iR09WT9Od7h7ng+rpDLd8tqshT/V3VbxP+gOwO9A5ezBnl8mBLUsF+NselZPsheFMNaBUEqnSaQiq8WhGohiCajyqkRhdcSWOJoFRjTeMM9'
    'AHkd0nRz+n0M8urIxCjkY/yoIvi2e5GYbL+dGvCZRRFKYWHhs5IPmfpnvWhadp5gnvYeKhEs40d36Pc2q0HEVNydboX9hXgJiAerWYZ0MkCJzHETgVOCVW'
    'eeTqsj+6ZXkKBzjOKufojA6L6mGTBZ+m6Kf8Qsro0hmL5os6Ys9V3l4pgvbEOXHfA5x2kdIWPBmJG7gUBzup/AqX1criVSwAUGXVKsxbrvJCVQIKDGI1Da'
    'TWXtB0utM2IXAhFJ/WDKGCD6NFhEI17ZgT5ls6hV6UHj/q3tpZzoEnBoEHOGCc+1wHg76ZDr7ly2nK5/jTsE+FeuLFWiqOjo/BDw1MLayt4DYQNKNNMR4g'
    'OzqXAtYl12XBtuaGE5zoa6QpuJFWtB9CKEG2GfAVl8OTFhhnJYy5EPZGqytCy2tlXleV2S7ewD+F3uj6CglvQN3vrsEaVw54wN7Rozshd5CF0isKGDkT34'
    'dc56XenXUxLgs+Keel33S8Xe6Sv3R0hA+HX4FsDpSsBZGvBJ5v9tp72thxFHr2iqUiSC3xCUoxW5/EwbGzTUy/sl8tAbli5w0qle8tF81PuOIOhS4tRohD'
    'gVjdtd6vd3JKJnSkTOhXC4SJGENaKPRsodAzQuFRIxC63R4TCrFpn731ox+a/dloS262IUqt3bMjds+k0wBVTSC1iHRAGJyl9FRxlp5KTom/ilbTRhj6cU'
    '+bGvaeFjE/DSM9cUxMzdiZEDg++flWq+TEUK+lE0NziIqbkvC/4+ewfBoEEoUbIIpKUcBPd+Kys4Diu9D2q1I8r4vONgHh5ERLuWepxHn9+AbWsolCdwAl'
    'XeO7bWpOWqKHdAUZ/QPeoD9XhCKl/ZRL7kDh8hv1HDpXBZcs5B4WnFn00sEYCkfoVwS5BEUTxiAWBZHr9dIpjHgIRBBsD4Ng56Qbe1wD4BRazHUKJ40+7i'
    'FUDyAC4yr8MiT5QSh+yQCFqugKWxq09wrw8E44ucAUOm0CTwB0oI+mN9JTbeHzHV7JoejyEOwkmYglcVE1L6LwwKEPftlGAO0coJ3qqh/BGSg2qyjNHWRw'
    '74LU+tl1xgsY6jQEAzEoRrIcnG4ukkQYoMBHlUpsPsPTG+zoIUf4zIy1+BGLKD/CBXFsqoTZa90qaIc/yppQkbEbfUfEvHjbd/OLEhL51ZHWTLkL0HsB86'
    'KkMwOTWdSZscl87Q2oy9IlgZ5zAoaU0FK0xKVQSBXwYYWVoWJg4JiP2Bul3JtMDS1mvOE1mKLDZiC1oqQKGKQi07ZyQMzT7IGceXoSw9LvQOA1vXNiDyjx'
    'sEdsNT5K9V8JH3DjT0AoIDr89RTK9dXrAP8tg3dsoXOPXcUxYqLaLtrkDRCFKI1ai6LM9pCYSmSv0L4HcwSch/IwvYARhZ79yWNSOOjTKNRNtjT7UimP+a'
    'g01aSwYHSflhhMsQZMkcGIMw1W4Ut7y2Innv4qYF8BdWvghjehiTKeqqXUCMtaKtrXgJmiYXAA0rmnS1oX+9xTA01lxgUWLpDFbcjJzaCLa6GLDTrAcv3T'
    'D2X2F+WH4a0fAH6vqNPjvPyG9tcbdLvi/ClZKdc8UG6o80dNzj1DnpH05ySkMxX6Y7C4ovG0EgsyH+we8si2AlcPcVyMZwOHPwN3k4J5amH6cxjfMgCczP'
    'mIOAdw5TjH40jEpGxsYZJDyBWPeCdwnPON2+EA2b3a5/zhqysr2kAJThkPw9b3+GhopQjoqBuOC1sOJYPpzvOH3eRjFIMpuSc4Gx/DZN/1K8lpDH0+QX4e'
    'mM9zIugVbQCe+B2cur5F2vmf0mc58VlUp9TkCaDl3+Inf+AlTRKfGHvgAOKbPfFr92xnzbIL8av7IfnqzxKV/KZJXm6SN/5UJ598Qye/9xOdfP51St7rn+'
    '385MeUfAvOe9f89lQF8NIdZUi++CQkt60rK4Atd56oAO674kSVu3RlqHL/5cq8Su4Bhz2gHI32LBckwPT3KQ1SNdJBtRC6GJf97sAMDIwOL7J0Nz6I6jrV'
    'EUrRC36s/koC6qJg2yJMWFQuFRoLT5SGqGJUiTFVDmREHsVg4d05YOAnRr4eYxDwzaGRB+oGOUdIvJYACLu4Qr7BOGfLifH1cXQqBOkXIA2hUIBxzxWGFf'
    'TeT3r0ez95E+IikL1xXk0EmrQl1YDp+IRWdaycKgKxGpzuvAOlUjgLSvuUVuSeJskNzZJSACuFQj3qXiTltuzFnAzZeFh6oBK08cRbkKnkI31YRi9RhfPB'
    'VSKWEgfnd52rKph4NkOir3pFTFAB4Kc5FgZYIiP/UDcBlmSZPLVc7FcRUQLpO06+OqXcZlr9YRQJ48K5httgYKypqH6jDoMWYDdd2DthkuPZf44XyrbDZc'
    'tF6Dbd933Xxw6j4NIuHhlDUnqaJnw+x+faf470FzexD4V9fMTPNROEWqlgVdguVf9+cJbcIQMhmWadZj/+hf14uv043X78qP14hv04w378mP34cfvxE/bj'
    'meKx5nBloxWW2WRwZWoow2qjx4Pm6TfTTvUEBeWmXl//tbqv70Oum3Tq13wmIwiE4r4Hj4gUE+czSrz+JbVgomyBy/tLXF+xwW9dntHgmtDbVrLqaWgaon'
    'Jspdqz6zr8YHKt5v6S8B1f6/VGokaJUSMFcPWVDL3FXMBOxBk83B1TYo9K7FKJgcPdrLLII/H8ZF4VNb+9mnUX7YAG+MJJmzS4mhOLX7XWwx4Dd6EGDBgN'
    'Km4v7CWP6yT6cr2zBadB9N6P4IG3oC9DDMGo7/lY9NcVN40qZ6wNmjudBptVMJ9TMhQw8znymNLVcckMx008sQGsGJYn2LJNQxCRUzxTQFURmwNKRBZyBt'
    '0rwNUqwNYfNUoNMz1VWIk8a5U53TlJrdkqY2qPc5JaVXucqZYkZBGQ7X1hQxpEuyVmXC9S69JUe1XKsVUp0PHqpUlJDtc6Cmv6uQ5WzTkdtBD9FVoqnt/X'
    'QfYAJMR20NzST35oLO+mkQJKKxBPK2E4KDYw+LqZ+HNjH6Tbvug5rFd0g1GJigMclGJBWgjODb9edDsWsb5cEmDsMlDoYLwk2E/+gPwaOskh9LgMv/tcYf'
    'H5krBTTg5gYED4/RH5dAU1MNnfg56fov06yfNkne8k71D0Jbg7sYjCqJVI4bBVxHdavEjEDrzNPY+MofE4557ar+6t/Wpb7VfbM1/RTvS+qlddGMLLxQp3'
    '0IkdRLxAXQ6GO8afAGUlNN/P44+4a4PmuvgD98fwBwJLDHQX2RijeAOwZc6oBmQ/np39RHb2k9nZO7Oz/zU7+1vZ2U9lZ+/Kzv52dvbT2dnfyc7enZ39TH'
    'b2d7Ozv5edvSc7+/vZ2c9mZz+Xnb239pB6PmNIheQhcwFGQsSAN6RXw5d/NrcLMjwRhQAzYgidAodg6DR0ARpd9KOKNYfGeXkKBAFHrODteS75jKbPfPrs'
    'E4gndoRj01KfePifveiD89wuVWQ7opnQn2w97F+AmQFmthHbuwDNCDuSf+xdkMw4H+5YwoXU3rBSdEsWf/DwOtPI+cPzkj9IvtAGs5R4Qz2+ENbmC2Ftvh'
    'DW5gth63whlHyhJPhCR9N8AW5CDICmmDGE4jGG8P5mCBjzNPHJba7mAJoljA4HEG+LuNjDSY3iCAXOEdoQbYfkCMABSpoDhHgROtzsu+38vEYdMwrZ41kQ'
    '3PD+IdzRddDRdOyDyshd2I0OwAO8NacCtNM5GJ6W5Oi2TEBWzy5d0MNzGw/qC62AXWq50I8mAAsTH0JM9IvjHA+uICXFvhheiSy0PBAhMfAoxycpGS0mxL'
    'FFYY4QepVxtaf0hXhogUUGFG18rjjAwdgwOXUwUzAaFw9P/n3LEkNL8EUMSVTE0xp5ytOGwO2ZwBiMsMANiQJxaiNil4fCvNuj0yh5asPagU6utU29PNSV'
    'Up2U5Fx2lnPbKcCtZV/NMF2lhcjPmuQ8c2Vjjsn9gkmepZIz4Sa/zr1IGhlB7pn8aHi685c9zjl2zsweZ5ad88keJ7Fzpvc4s+WxAds4TFxojnfwUo1ShA'
    'mtkGdEcWkwwPWVuGOM9pLiB07FvgCDbuvhxWC5fpis4mHOQJ/DuZoIfxXn5tj7W32eHIutocQUEKY51s5Zid/r1nq0/4pt1fW6gczsh4coO2fnDohcX+aC'
    'Pvn55fpQ1P5PNX4n7FsCiGM6wXc819Pi/5NAqxkQd0EZdvQ4F5QKofkM36MeKKjWK+GSdhoso3jlXHwN2q8LcKoCBvxRnXZBGW9+gYmIn88FzKrhAmRoL1'
    '9GB1tL16wilf6QeKzQI6LSH3jyg+eWWR/sXZb6wJNWAApAvYx9EVQHmKuN4YUUhlBerM1UNWG9Z4ecsFONnXdAarM9zlycDoaA3cqXMb4/j8LdgzKufR7H'
    'eS6e7/YlbYaYkHle9AJtLIOQXcJxQ5krKgoK2L7kw/PoNOUHMj8aVDtda/L8BcxoXZMfu+IQ4cNWieeXuNnJF3BLKxoVzbNtO1A/h0ZQn9XDGofktmuZas'
    'ZMPKSBzwai2vkKyxqqBq5Hx8/rUEvTE45FnfNlITN6aEBWtUqr8oS2yXr/CWBeshGoy3GNns+d3x3o6atZHKgLtT5U0goDz3qy73zsptxcrhKOCQiy81xV'
    'NN35ASiy23BugdwrxtjKrV/V/NVD7ugkg+LN9fimpHfwMJMuMl2h6tXjzKUOhyCWOCac5IfVaF2Bdh9Dm4FGz3DqN2AMQ6QgbNP6Q2jQCzyrwwuN+jRFuL'
    'mWsuUiZQsW/VCOQvPus3iHbN9ytsjM9Gab1eIcTXat1+1wOCf6+z5z8jIDNSVC/JmndISKzZX6aEmnTkfupihQgeO/2dGLcprIz63J44aWgkucUu7Xr6p0'
    'jU/h7Q11EpbSu8Lru25gr3Hq/mi5tcLOzsb6mxsshW8a689IXRwarAeysKY++hGpoNuV0jJ6qfqb9BfXMT0sP0/0xGkiG0F4xQVVnqAUfZVfCHXMmg6G6+'
    'ew4uTHsObG0RCjL2Ciwgc2sDZWk2B3/dcbrq5xwCRe7yP9doch4MtVnY/DDVlreZ7V0GTjVZbu2oleSX2qC1lOvVRIqcVhZsM141eXy2uPcjB/QYRI1Mfe'
    'Q8IoQCLci6eOfDkXasiCCCCO7gAKJLhKdwAgIf4DXm+7QNwCh4kADpIuosvxJ88TUi4qTytfonj3eE8cnQm5GFsMbErwf4h0CPdL+vhhsCODLQefkw6uRI'
    'w6wHlIGFq1q1ySmx0lNwuDK5nwVMKnRDeGewLhXorkIYlX9CkZSHm0TUYo2TBzZVzc7E9cWRkRaxMqbDq6W8EEnyeYnIIL0edRO7yQ9S6plxQasR3DNzas'
    'tx9jwC3Uuot6E8ckDyS9ouq+rLqvXTRg1R1pQGb6mhgWcSFaj6vkCt2adrrv8m+ltwVRS7BN9FXFXjbJV0zyVZN8zSR/LJN0CT9PFBXRlbXGWVhcco5Qqw'
    'KuqYBrKuCaCrimAq6pgJuuAAVkB+dVJNSARxYUTiBi2N/FvggXrU67RUhOkvGtVed4qPLH8RAdmZM25jQGqeCozTcLKj6pxsJUwxBVcIoNYx98UF0GVuBk'
    '1yFApyLop8iRm/ocr+4oSzAwvdqlJBIyh0LTbzGNHyIhvcdx7LXWF94YxCVG+dCLUzAQtoBo3ouRiyk6H44iUPAJ+hCyUJqtd5odFSz5rtqUMMNLuKYL6g'
    'OoYtfZ7snRa7QJ/DHZF8hSu0vKGJfZ5JTw+UZ8Plec+afuTAtXN9BsgkH0yvhPmfDANyURYK0k40SSJUlJGGaWlGFmuzSDdNCA0YPrrJKgaPKGhCJjSBgf'
    'XAci9vLAWz8DbGO9BPLwdCIF1C6NNsX0LAq2ApdBTCm6DLSuSH2OBpcl0Xfo9cZ0Ka0Av8XjRbrEH/0ivVU72gn7cDOE3TEywj7cAmEjvs1VhI1ShB14Dx'
    'B2oBnCPj4ywg60QFiHawokYRVVtRB2mpbC3Y8YKe0U6IIZSkX0Sx/uRyNNp8Otku854r79xFDknFhG/eNcutj5ibn8zQdQSwi/J5S9fmk1SCpIcd0BtNj/'
    'RkBD9rVFG+kUQBp9Xue4oLC1ASK0M5UfB33CfkVv1uAKc5+KWYaBynw8VkXVnzB3QW07CBke7rQw7aPGDCSm/m4vZDiKwrqbVIITJYBPbyLE7gs1gytWBf'
    'QEQAjVM0EZvLE7IBSKGn1so3fx4hFQiT4oQ5MABbreCySARCrXJXSjcz6uD/wtWUm5kkDgBtCmGLqLpNHyrisJSx/hDQSaKa/TcTRqdML7fHPVj9+HZ6Kq'
    'EVRReOebALQ7hc3Oq3zy3mcrsLDQaUozAEJPDwlAcm0Xu3u32+NSrp8sjsCJAphBi+UdBUMK6Ev6YZgM/nlSEypNcqGArHqdYNULwT4sytPPH6HKYOrPmc'
    'DR4/yrATrD+ehMb5A/QyDz/RzJqSS8M7ZGCvZEaXOFjSkozoCBfMJsLQYkoIQSUUK91DT+/jV8Glv3jJ+dgFazQZLTy38XysID6GXii5rc2/Z4vSSja7e0'
    'KMblk1+9eYm5QVsu4M0iyLz7ElBE6yqg6rqYbEflpUuXCJLtW1U6n/xWAWP6TZUuJvcx+PsY/NsAM4s8jUH6bpNefBDS6LwlEs8rtgIuR+BdztKLt9pwy/'
    'E7vIazRyJaBRnM4pYNqC/2qhau2moqumPAVHTHHlPR1U3gWc3wPMLwPMLw3NQEnpsYnkcZnkcZnjVN4FnD8DzG8DzG8NzWBJ7bGJ4BhmeA4VnfBJ71DM/j'
    'DM/jDM+mJvBsYnieYHie0HjgdKw3eebuxqjuZKieHDCf491U+RCQXRXtOkGxQVFN8RcF8wiX/4OF8/AYyZ5zaqbdcTvaZiXks1DOnyJumHYMOnycgqYAXQ'
    'HOpOQOlcwjuwafVi4mI+HZDYpGV85FZuC1bgirgxHu8WoT1Ki0AKOSqmLjvCFCwSZCIEqpnNOL+xc9waGKWMd1uzxNgnWDposCURPyKR2RY0xOEbSUVjSR'
    '9ZvWO2sFNhWccWkVytOebJrM2JIBdDsBLVlanKnBtmeA7cjI25mRtzsjbzMUMQuKWLZy7QA4C9Pl7M2AvTdd5/1ZDXvD6WWUL0kKw2BSyaJI8tGwbj+j9A'
    'GW3pdN9Qqa24XRTSvVkmwtk1IZQpGxfVSGMDvkgjTik8oQrGgg4KQWxFW5wsemulTWS0XLhKcSUn2Qp1tpgRZaPeHhGmosPHUWJRS5CS/KcPPkuU/QAH1L'
    'oyXJ3AVmUx/9xJgPJuvguphMnoJnpfbt/2T9AE2ySmURFkiGdIuwZuZ6DtB8HVpV5sT1EzK0sN5u1G/p5p92ooi1fLHNnbBImobjRWg3e65z20W6MO2rsY'
    'iTI9D1V8o0OgAkWhco9nmBXEk6Zv0tCj+mBYyNAwfF8DbWWYshq93OcvvBd7nOyZN/R3EM3qZT7ToVypSTLIPqiWUX72ur1ErM1QsrCk7mCUsryNK6xeMV'
    'UJ8SPRfpOd9fJteYoGzEx6/A6wn03C7dDYs4422C0bWLn6L4cST3A+foqralqnrn4w6REiq/HKERP0Xx48j+LCA/RB+nwJtQ3gVfo+QzlZ3+tqPzdr9XfI'
    'XcENWC6U79IvhI6zUTt0Bcsj3ZohcdSOsVRLqUlPO1KN3u00CAmgB77EbHlAV0lKPY5M4hxwwHrDTsIX3UUObpDn2bqPJji9ialsusZLloWmJgVeaFvdzC'
    'QOTZGbqBbb1Y+S2DZoVdx9JbdrH8XamGYwgCGLOi4XlqeF43nLrCarukgPRye4Zz4LCfEq/3Yw4K2Gj0NUBEUvUELyc4b9YNCLeseNf1FErhjdIvU1+34W'
    'ZYxEAIBPNqx+c284y2LjLZZpLFZInJXWJyLzO5KknmqkGvcrmKvmwTboeNsQiGzdwcxtycRszNqcPccA9C41Ixt3XtbnERbRAc2CC4fIPgSUW+VMGjabm9'
    'QcgT6xEbhLwZONR0s0EosA1CTmwQ5Ie0QaB0gW0QCmyDkGMbhBzbIORSG4RcaiOQS28EcrRrsDLsnYFvS0ayhrQzkDU0O4MC2xnkUjuDbDyrGZ5HGJ5HGJ'
    '6bmsBzE8PzKMPzKMOzpgk8axiexxiexxie25rAcxvDM8DwDDA865vAs57heZzheZzh2dQEnk0MzxMMj9kZeGgEZ+8MslHdyVCZnQF6JdQ7A1/sDHzN2R36'
    'FapL0F5l7gwKaic/iJsJed6UE3sQdJmtUrgMyeQhYPp8B+4j8s33K2kUitt8u35QuxT0+YGXxr30TsGRe/4cIIGVEaxrqRokhBii5G2i+KZSPpvpIGSQml'
    '6zf58tEXgwJl1ZA0MQOwVOIdpKvVkQ1n7aRgiPUt+gU9GWuWSOuGTBF/fOUlyykOKSufRbxiVzyCWx5sAlC8glX5swYi5pmB3jmJwhGu6ZFxxT7fyIlarO'
    'bZYfIv9LVj79YEV4w6/ijytS75E98ucVqed63FLcfS8wlil314Zl5ptmmRay1QzZIwxZs3zTQnYTQ/YoQ9Ys87SQrWHIHmPImuWgFrLbGLIBhqxZNmohW8'
    '+QPc6QNctLLWSbGLInGLIWGKqF706Grw5X9Rpz1S/SrBO+RLRrjm2DOCOFwS7OxFXL2EWy2Mmol1rod5kZuRo+0mmWfxPLv4nlr2H5a1j+bSz/Npa/nuWv'
    'Z/mbWP4mln8ny79zl80tfGzljkHGIB5l/PexQaVAISL7hsjw0S5L8+EppxtEaKHOkUsIV+aQP5Aq49Q7nvHEuuLK9Uyysbdfh2ERpWq77k5TwXXPyKNxGA'
    '7vKGAkC4NZz2AW/8TA3M5gbmcwlzOYDQxmA4NZzmA2MpiNDGYFg9nEYDYxmFUMZjOD2cxgVjOYOzQMEkNBvP2KgVi3m1GE5a9n+YtfZVRg+Zez/A063/Rm'
    'paQEA4rCcbCE/TrMVTafvcrm666y+axVNo+rLEXbeaADVlnLCq4MEsE+sJ78xDzh6vuRw64wRwFzEX4U/72vMZs2clUnN450ANTU6YeTtWw7bNl22LLtVC'
    '3bXr1l22HLtsOWbSe1bDupZdoRy7hxXDqgOKkjTkFkGhdznWYc9iFen4d4feodizCG7TSxnDt1z0YsZI2Xc6fuAYmFrPFy7tQ9JbGQNV7OnbpHJRayxsu5'
    'U/e8xELWeDl36h6aWMgaL+cNT04sfNnLedXxidf4+CR1lEEKOnOU4cjTDaf+UYZTfZSRr3OUIXVVwsla1lGGU3WU8Rnp0JLqkuYV6qp/wLRoAaK+fo9h0k'
    'tZ+np2Erp0a6pawiubqJYq/iyhIQwkhfLGky2dUoF1OivawW3Xuu+q4iB9lyxCO61aPKG/THpnZPcaF0dSwD4Sd1KECcu6tabOReEVr6LkNA/ZaCxvVS3R'
    '3cY92DhiAIGJQz7byQGCpN8aJweOcHKAP0t8TpmmlWj5bCVavq4SLZ+lRDML18boqNke4syVW7a33zTpptRly9CGwGXqMp7xzpuGJ0xW4vw7+rj/2A7x2A'
    '7xKNwhypm4S85EtbRglXAm/oBJV+SAMujTW8Lf/sDMwrdZ+h2WXjxo0pez9HKWXsHSq1l6FUvfxNJrWPo2ll7P0ptY+s7BjC3hE7sUx4Zll9KCP+ygtPhw'
    'O+4ASQ5VW0O5XyCtpqupmrENTDbiQu1pTaKDCzUs+6RJzJMm8cs1u5utULQ8u5bOsPZHULP1DLAoNg+eWbs9qrBHp5XkPaBq7db61ir+m7V2+62v3VLnKa'
    '4H22v3kdxaCS/pgF/4TB8wdaFqsdpIAKdOXSlOgjis/KKkJh5xi1NXomTZVYNzgOiq0q5O7zTwOyFbf1thIBWV7xp1tuxRWcutrujSPGsXTHrdhm6Xatcm'
    'ldcVODultI/jBm7IJ0tnQEgqmYmXslUKTsXZGz82KSe5Gt44BrJXoY8ExUngs7TuisGAlXP46sS0LUG27YDHbQd8YzsQcNsB7T9udplcB8HZgsyYS49FeW'
    'wMF8exue2WdUFIxkbow0Md3cc6C60LOuwsVx7gi5yctinI6bP5nDqRh9SEEVgXQBAA4jvCUEBGQTWTklqBwyoRxgLJp3pnYUiTGL7VF1UQKqQRAOGbCRo8'
    'b4QASp5CyKg6TOQehn5K4qedfuh2kFF+OyZZMsl2nUT7g3ABXSWCMYCxRMGeJm1iUMLr/J5Y6sxWBXKz7QwUnDo7BrsHjCtsjA1K1cYGITKdUJ65+9R6cP'
    'QMJywXwMsOPJ+e0yGsX1TANLk6vuBREHmyay/RaXkJEa1acmlvFeW3fEuxQEi/oNJhsloB466QwdzJYG5iMHcxmLsYzBoGczeDuZvB3MZgtjKYrQxmPYO5'
    'h8Hcw2A2MZh7Gcy9DOZOBrNNw7ShJY0j+kEMLnC3ncdOaMcx0K7XHhiPQ2K/VuIq6pzcFbTR2Z9P2qcrmKoaLFLADpgik6Cn7FDqnAAklum3Wfodll68zK'
    'QvZ+nlLL2CpX/11CVoDFGSJXVkD0ddA4RWNWDpd1h68S6Tvpyll7P0Cpa2dPSs4e86utjVrMI3sfQalr6Npdez9CaWJi1/e9xRZ86V22WRBCqLZOk1LH0b'
    'S69n6U0sfadO5/DqxjMbZMPVxCbLFWY9s26QaeluHzQGkFQGU+eD7eJgynaRirbyxHBmCo97dgn0DufhQkBWfIVk65JmIErGbkPLRbLsiYSty8GJtBQ7gn'
    'Voc5w2NMeRpjx0pzKEMQ4DDDhYWZwwkOEMjBOTXGKSl8kkMe4A2VBFLKbKpIgvrTDbRmpTE2arA8K66oAwSx0QorAV4px/ZtJ77bR4dK1nju32j+32j8Bu'
    'X54F59PzjW34f2vNNWnUghPQsmrBjQabUxnTIT1/+DyzZ0a+uu20kagz/mt+UnuU1/yk9liu+UntEVvzk9rjsuYntUdfzU+eYJ/c2cwn1jBiKmR7+PhyGX'
    'NIYURDyK02JxD6Ii6jxW6m3RgJVIpbX2FO7n/L8t9m+W+z/HdY/jssfzGzAFjMLAMuZ/mXs/zlLH85y1/B8lewfNtMwv0TNZPYvsuMn+3cZOJ+Lmblkvu4'
    'mJVLHqoSs3LJN6vELFC5Md3U40bMSpldPKkr4YoBWUPPFv30qDmWv6bjmDhzTJw5Js6MqzhzbD06th4dW48y16PdORMZivTjjtGPu1w/7snTHpe8y+Ltuv'
    'S5D95bRP032UDEOgv130U7C/Tfvsnx9O06T1h4KBFzilm58KKnSOOFWgXta8qjZlwdxRV1atmQo5e1ZbFOXo0K84pZ0UrW08ohx1rvVsbW4/VK265Wu8n2'
    '441Djr0a3hjbz7ey452pMhWgzhvu0glrQn6HoBLza2c1J6+aGxj3Im+uF7BZEtD1gjzTeufZrbM8u5mWZ9pw+9pB0bp2EMj7BkfRaH5xoi1dAYUyLBWFK7'
    'E/FfnKG4E45Y1AevJGICx5I5CNvBGIQt4IJB+vBUHHrxZ0vAZyjc/lGk8sH15Tco2XIdcIv3vH5Jr3slzjHTm5xjI6rSvXWIan5ubZbHMiuu4gWTdoqcJj'
    'vrnJhihHxpfsbBRCKZETB2EkicNnaj+60V8gDw/JUEC/XFLv5WW1XkofIMLfpDwHSRu3eE0bt3jDNm4RjuelcYuf6fZk3QxhqEp0ii06obkPu5uwbottkw'
    'qUK4GnMGmTyj916dMB9mnaEhXXVqSMe7SY3YR353WYpFZE1UqxH9qBJMgQV6dUiasowfp2Fgq7RSbQTpEeJDIQusqThCX+hqmsojISkfJvTku0hSrZFmVi'
    'lWrTqZJOhTrVrj0IGGm4qKXhIpOGi0YaLqak4aIlDRdT0nDRloaLaWm4aEvDxbQ0XExJw0UmDRdtabhgpOGiHPxFWxou1GL5sq+KRhouVkvDuWFIw0Wcs+'
    'CTI6H7cDWk4VaPTotswhQbTZhinQmDvmSgdmbCPFXM1DUO1NA1Hs6ShQ8zWfgxJiQ81posfJjJwo8xWRj6zJKFB1KyML63ZOGBtCzMo9vV1TUOZAnHIAU0'
    'i2D1QJaEDOJCswhuGsgSk0GuaBbBmoEsWRkEkGYR3DaQJTCDpNIsgvUDWVIziDTNItg0kCU6C73gY430gkpOGrhEc87WdYHsboxnX953pMmtsMK0/L1Yl1'
    '3L+V5REXNk1suv8fvEWdYxblJ1jZ+btGpL29Q1/mHeJfSzV16/7srrZ628PjISHxnJrzpQSVRIJgozPSXknd+lTSTRMeKkRL+5CKIfdg3fS6Jxdsg8JnKH'
    'iEbsKnCuU+BcJ0+3LGJ3pvaHmEg/h+YuR15cupAwaT+JuBOv5RtxxcFsH4rct2Lje4FF5jOxWM8zSr6Je4FF5jixWM89Sr6Je4FF5j2xWM9HSr6Je4FF5k'
    'KxWM9RSr6Je4FF5kexWM9bSr6Je4FF5kyxWM9lSr6Je4FF5lGxWM9vSj515F4H2Z0MWbOXAu3LgBiY4IvdQcbdfuJ9Yu9iKwnIpNr4xrKcPJKqQM1H3Pqr'
    'NMt/m+W/zfLfYfnvsHxSFaj0LpN/Ocu/nOUvZ/nLWf4Klr+C5Tf2XKAA2UerGbLVLP8mln8Ty1/D8tew/NtY/m0sfz3LX8/yN7H8TSz/TpZ/5y6bEZLafD'
    'tbcZiqIG+rCvK2qiCfoSrIZ6gK8kxVkOeqArLENHYhTzLzS+kBQa1vKM/DfiytKhiJk5o8c1KTb+SkJl/HSY30U2ic1Bz0wGWzrolHa9Sh5ejqHHYj0521'
    'mOxivhsg7/f0Oq9flx25BGpzTgxUkDywEkMDConl/gpLs/wHWfoBBvNNDsPzdTqtj6GI09O8M9FHpAw/bVoClyPKoBQ4M0w2rPTwfgc50v4hbgSWFfvKvq'
    'EWdAWMOA+doqPLS+vFpbVeLKrxQuSio3GUyzasFcqXzR8hp+g8qgNIcBj7KnpJBnux9SMuu8irtvwereXmYDAw93TxtrK6v6sA6M5uoPQjrjWhAqYTCaxb'
    'uxT2UAQ9TIZa1Y/4NGQ9X7gOTQ1ZLzVk/fRbNmSxAnhNDIesJ2OgQMTNG9F5QzEVH2fTgNXwZNNaS1GUnGVkMMQtBwrc/T4nFWYjWW91iID7IMCF0hfqvq'
    '/p93OsGD/w7Vev5+8A+PaVtYEf/1oK+G4KCpWPXs4E309vfRNqy092raiBPUUkl0X4hnSH8CvPnI3DfBqkyEj0rwiaYArykjsopJOXioskauYl163i1SBP'
    '/b+6jhNxMoXQSSbqq0kUt+HZryJS+jdVIm/JdUjB5Lj0O1nru65LEcVLfnaNnWXX9ZGrRHSyl80H96+uRcX1N2a8obqvvDazEHr34IaaFUiWrKqBEap26N'
    'qqtty7umYx8MGODVUfbN9Qu153pZClhn7y+yvF8Muq96s1abR0A4s5psPPC8/z2zn93NDuifstUkDd19cqA4A3pIGXLa8NvOTaFPCN19UBTsVMA/Bnre/Z'
    'sJWfrCZCTuSfvHVt7RKuXZ6qzp23syhjSBcKzYM2xWdiNAgIQoET1EZy9zUpJNewNnWrAIAxhAn7rzQBb7yhVod922ZJUkb5r4kzr1tHJQXG+TciiV6gfR'
    '4IEB3LDLZfnLzm/N1ML1DFQtyO5Hnvb2d6RR5vTLGuO9KcrlKHLb56bQr4d+Zrw8l+3QGls/Bpom3XW7xbQG7tTEHSZFhFzGdVmvl0sFa+xoJJXteukNho'
    '9q6sPd+uuZ69MzVfHGbV50nO3WvVYijManRleVWj0x/+uLr69OlT19RcQGqtcsl3rq/1Zt/1VkeJpROG0hx90VK09erVzbZVXt0FZap/lrynC8v3DCNaz7'
    'H52MNiCN1CnXtLRucKHPpe8tOgJJvpKdTi39foLlLyqw3o12QGEQ0G4e+pf+jf+igrGSjfKhDKFd/wNUq7ws9QhZ+pWWFZhqjZKzdYNdtO325v3Ni1GTWT'
    'KC9b7GXVLHmdcL/eGPfOl2vi/vW1CndyAyH62XI5dCwcJSDD61MA8lMiH1r22pQqnDteFkj3HSRSVhHyIFX4YKMKY2HL7MK+Ul3YXlnYA2tdTvBvUhnfbK'
    'aMpbFVxpK4qoyKLONRt8bQWEKlLWluaDyw2BoaL9O3Lzf49pD8+OlfZg7P5B0a+u+sqo/lLYHk9nsZkv1Z/S0LFeAHhww4fHC3+QDgl1/PPnfDFHmTdT92'
    'a425vZez8fxknVE3GSh8Dc0L00tX1p4n193E8H7j+lHD+yDDC5h/uYqT4cnr6pAhm+EMSbxvLmH1vboeHei8oNYMvoph+XldLNvfzOB+AsuLD7ORsbb2yB'
    'gSjtmTHy9npf6gDrwA/8OVDHz9cCu57VFWyaX1OjhZ8ko1lt0CS+WXjsHy9VHBcvi6elgqtdexm+5hdNlVm4zA4xB8x2UM/LVV9fn1ocOuNcLfPVw9I+VE'
    '3/1jRtjf1q6G7IffbmHgv1lVE3yP7P1HVzH+ubnBMrMssjl/VJMrn2aQXlG7zgcF8M9uZnX+4apGA/bbfMD+dFW97v11Rvf+XmC59Yeq0OTRhtz2p79IrZ'
    'oktl17I5cfoR0gsm1eSzEPk903uGe7G9c+ZEcdZnFoT7KdQxDCn6zkCGUrMDzDilc8FuocwzP8eo3Lg58Dsh5nz2E3DB9yXX9REnW7GN1Ux8BzTscwiBSo'
    'L5onw+B5yYfOpx0REImi1X3mAgx352D0GHQGg+GGUXeGwf3mdni0OzosQT90Hn0Zi6epF3T4oSjFhS3XJefSy3PEy0/jS8CxSLgMQr1vSLFpxH4NzZzOp3'
    'A2friS3H9LYs3rtsLzniTCGjqIs7a+7/eOsSI7xXh0IdufgFuX5fSFVTrh88gKxLWc+uVFjCBpqmUc/EH6UXaAexez7CSlYZ7sd1zlx2bxycqQyBVOXvJK'
    'c6hNenKYJ7xIYZ6jsC2pxrZk+Nguq8Z22fCxLa3GtnT42C6vxnb58LF9pRrbV4aP7YpqbFcMDxt3nAUa7INMQaydZLgYGDk9uiv/CAN251l6aG+5S4Y0Eu'
    'GjcD/9/UvSWmoAM2NWm4rl8XDdT25ddamsPPjO+C7zI2OGc7KWwdzFYO5iMOsYzN0M5m4Gs5HBbGUwWxnMFgZzD4O5h8FsZTD3Mph7Gcx2BrONwWzTMKoT'
    '1JGoPHsibT2GtYwNn5mTwWgGvgRdsc50xbqqrtif1RXranfFTlbl9azK61mzdjGY2xnM7QxmN4PZwGA2MJg9DGYjg9nIYPYymE0MZhODGWQwmxnMZgazn8'
    'HcwWDuaNQVYl6kfcH6ti9Y1/iCdav9ybnM5NZlJrcuM7l1q33BDtOfnHBx4ma7OHHrujhxs1ycuHhw45J5zVQ3v8jEstUHo1DIhMBxPT8IsyLYC/MmdMRI'
    'RPuy5V+KrIo3rzWHVpsHTOd4YjW8g72+g722zKYqAaPTQOMit7Ii91QXyV7fsadekaVcGFrB+DCqnXOBbvyWdcygyFVXekC1+4tLpLE33ahgp30uccudpg'
    'K3alBgiesYe2QwaxnMXQzmLgazjsHczWDuZjAbGcxWBrOVwWxhMPcwmHsYzFYGcy+DuZfBbGcw2xjMNg2jTOSy+njL9hqEvfXSuoTdywh7K/Nftp0RlsGs'
    'ZTB3MZi7GMw6BnM3g7mbwWxkMFsZzFYGs4XB3MNg7mEwWxnMvQzmXgazncFsYzDb9tYjLI5kMOJHE5wvGWF1i5RPyasirhb7n1O9lsuir7HzJx9nXrL0al'
    'OZ9VvYirLbVHgZg7mdwdzOYK5mMBsYzAYGs5LBbGQwGxnM9QxmE4PZxGBuZDCbGcxmBnMrg7mDwdyhYdLetBSxhTMruG+SIvWOKlI/WZ/U+9Ok3sFIvYOR'
    'ej8jNYO5ncHczmCuZjAbGMwGBrOSwWxkMBsZzPUMZhOD2cRgbmQwmxnMZgZzK4O5g8Hcsb8ZUpcCvXwfimh9/LJcF87JWBc2snVhV9W68BB7/RB7XRHbVN'
    'iD0lIpi9sTSQ/EFLZ8Qbo0sThox4qMM36pIb//ckNu34DRG1veNGM9tMdpSKUHGZUGq6nEXj802JBKe5xGZGI8jPPvLzXk3l9uyLsbsO1qMpV8PZyOre3H'
    '1vb3yNrumUF7ew3a/rr+oP0Wo+2v2aC9ndGWwaxlMHcxmLsYzDoGczeDuZvBbGQwWxnMVgazhcHcw2DuYTBbGcy9DOZeBrOdwWxjMMYHbPZSLgl7fw3C/k'
    'v9QfsCI+y/sEF7f5ZDXSAsg7nr/iyHukBYBnP3/VkOdYGwDGbr/VkOdYGwDOae+7Mc6gJhGcy992c51AXCMphtDGbbC3UJG4ZDHiqQ7b23a++9PbP39lJ7'
    'b1qrzN7bY3tvj+29veq9t5vQzdN0HBazSumDCEcseQPkyBQtiaUG1+UhnEStEMzOzvemVrp1TDVhlLlgGMDyt7P8nSx/J8vfy/L3MhVHIFYz07jwZG7tAs'
    '75bSu+8AHU4HP7XCfDPtdYGiM5apnpemkzXUca3XppM93sF4tqvBC5aTPd/1NrH8A9y4QEzOkHkkVwE4gp0KjvJNSOKeI6jFFZ8MdPiadwn+u6i7Dhtz4N'
    'rcVjDY8dayQrwUR/Qo40ITmsEACuRUCyWl2HKVTTgsplYu230DcNALxGAH5dgH8AxVGgIFC1+Jk+fAp/40HbeIM80X/UqIJoVL4Q6tbXKJ16Y2JDsMRtGt'
    'JrGtJvDlJQoIyabcjciJllb0GyaH7sAiH6gCZ+X+wt6LdRIerffgbd+M9IKmfhyVRf10yBHKGQkg54JRZl4KO7IMlDxkYFofC4RHIxao8354OIAPwa94af'
    'ozEGZUjsCT8iHkA2MVM1Du2o1pnkRlFP/HjAkRb/4dN4QwDNOJ6/BYf9LZ04d+hB2waWZcYZ7u7oYrQALMN54a2d6n2x2xMDPHYfL/tzO+hezzw0YqCv6D'
    'hNfBGacm6mciTbmKbwPx3N00Zl05225JI+MpKUYDEW4P4VWR/7dF5H54r0FifgKcYarW2ixILeAlS+Q/nqY2HEHLufMxwL3rOvFIrEM/kuy6cHCQImmW1h'
    '+IjrFhYlD/4ciVe5aVXFUa31ktwC6pjtUyjizINT6DoFQQrfsmfi+iDoBex42X/rPcN1QL38IZp85Zzwdrq9iCwYYkcvVC/y8kUkXrTrF+S7VuCHCYLBLf'
    'ILQHcdLujvJ/dTiSdYPQ30Ct0BD5ecSsxcT+3LnkRFZXrOj81/qBh/FBTFS11kJWcCL4G/QrGtPSx1TJgYTTru+MmdJ3xgygdP7Jp60skfirvLf3bKhz/y'
    '59NOPe200/7i9Okz2d9HR/h3xoyPffwv9UnX5OlOZVbszO0405P9Nc17cKpK7ZgKwz36Bt36IRY/EdYx3enwTg4GGJEg9eGPeJYd3eN40a/pY9r99lmFYg'
    'YUW/0ZhKdY2OP8KiqdyWu5mGr5iUa1NBXyNLoJC852fxfpxxxgf8s8ti9AttJ3truns/QJOadxSjwlQVgdLpsFXA+shGMHAqWc7b6hkEB6Z6TI8kQ0p+Pj'
    'eJK+UOUMBHM7Pp5VMRdqMhCUPh5aLX/C1A0MkiseJ9uSWWWfyjblDQTdgVqCcY2n8353YYx2CEBgvALjLhR3FxxSEdFhmptBKR9rE5o2qfYh43gqKn2Md8'
    'fl1B0zGnaHQHBWr2ybWBoKMIp6HPFK/Hs6AuQXAnkRRuTFvdRZVt5kzAusPBqVSdtcuBUCDf8nWFov6JghG2fqu20WffOR0gzeiq9QK85orhVY0AVlODEG'
    'PP/cqfOwNr09ztdlTvIvnb14Uz4p9iX+Qlb122R+0Jd4PH+tzId+dim/dIapYkziEFbyo40qCRymdLHA2Zts+ck/ovA/Acl1yMExK7giinmwvMND6aOcEF'
    'cRIaY32Z3lXjk2h3DeqIacgLklnVuazgu4mgo4vckCejIL+GiqgNNDNQcGO7v1rOqBJ/nBcbInFuCaUPqLRuCRBX5aI/CTLfBTG4FPtcCnNQI/zQL/80bg'
    '0yzwjzQCn2mBf7gR+JkW+Ck2vwokELjHWTxQWfolHGELcK7TilGSOx8BU+ol5oQXhXaDfRVKAaZ/MVpQ8pbKRy6n3hTxjQ8yai8vP2kXMd5Kf8aY2SnyXV'
    '6ImKVyxruCfNfN38HW7y0cgxg0ycr9LeV+iI/mm2k0n9w030DW841OxvcpZ50ir0PMD1gL0GZuV4+zvrN0smojVOLZTr4giOwfRMgYoDteiEonNYD9oYId'
    'jEpTw+r3L6r3+6JSV8b7H6n3+6PSiRnvX1LvD0SlD2a8f1m9H4pKU0Kzpnyv06Q/bUbda1HpAyAwRL8jup/A6f4Nontnk1wEyPFdVcQjnWYJEjnfppwBp2'
    '8OX0oCfNylvnqSYCIbZNF86r0nDKV90Z871GcPdFYvXabb7+8sdfJGraNGTR5Gox6ratR3qhuVPE15Ac/616p2JTspS7ZNZT5Kmb69Bn8zo3XJg5QpW+iU'
    'JvMGrqcGHj+MBj5e1cBnMhq4u7qBT1U38FtZDRzIauDDWQ18yG7g8byBt1MDj2u9gTjcb+8sHceRbSBkk4aHbENnaRJHtpGQRcNDtrGzFHFkmwjZxOEh29'
    'RZmsiRbSZkE4YxKLZ1CmGRTy0fOmWrAri3U0qJPuu/eyjTk5mlCbwud1BdOoZRl+1i/LBy7rPL6TDllL3pzhYqqdSgJP1Jt2cVSp6UlI6Ho72T0IajidZI'
    'nu2t0KXUbtfsHqpZWws1Q0mjB74rtfEuupfwFJvZpIpNkB4aH4J++Ekktq/IN1KvXo9wcxpDftHK/3FUKobWBgJF/7kdBansDAym5E3Q/vxMT7Lpzofn6J'
    '3xAVBUnA7HT/LxTRcfleoIDB3xQ2ryfJCJfMBZaJZUWCX4DChG1uBe3xy+HYcSoSKilH8Sxt+wLypIlYkjN0MFq79pCIh7vCI2MKjjkresfERKarEeZ7LM'
    'kfCnJHh54ZRSXrWN/p3m/SIqe/TqFxHUUh1bSJxG+dfjVD6b/hAUgoU+/BBMc6reVd4tgKqyn14H1a8PLw76hMRKEL6C+GVEbJz2D16YvoOJWpod4FEHNZ'
    'HJu/4FaHwau9GKKyuV1NyQ04U+WbzHXPmc7pwlrVXR3HyPE92BakgoClGvVagP59CyWH7w2TkdHkeN0wZO0cQ8cCwV0sv/DCqkk4NC6s+B/134z4NfvxCC'
    '5bMzn4Z03sxFF7FtvZDGbtzHLk1D8QXU/D50YTKlL5kyDwbJIjT3V+//xrpgLSz+d+SSAx5+9M0LUQ+Mtwic6JGlVrzcMry+50LUlkBi64X9yVpUZVBku0'
    'ISRLdXiKbR/UuraAt1RU00KpSJyNE3BQyU8WAKWoBuvTCJ+7F1nKRWm7wxb5Nn2gTf/S/BGNMDJgxXCHW0UhTDFga3Ou4cc3+kqPc8tAnS2xl88vvKgd5J'
    'QcZCvLwxP8Z56i6IA1JF9yUBnAW8C8OsDPYmnr62bDATLtTPayDJdB3Fb6ag5nShPKwVPGUqXr6B7JydHcvsvMw2GvBAs8c89egZejeXo2iHMAPD8PpxJA'
    'd6fW2GIgpuTIgypxmqPB6Qjx3z2acFd6IpAfpsxuymw3YJGSy0cUBsm8GNwcK5CF5/GamJA5kPsMtqbS4AlAMCEQcMaBq9oB9PPrQmnnzwkrpeFbl9Sjkn'
    '5CGpuHeMqj9HlFMvXKPRh1IeRE0VknBBjIcHePFL6vZDU59e2iy6YSOCYGWdkdAE0NSmiatoUnkXywG/xGmKeNACRpCARAxDDY+ogc40c1nnG66gho+0IC'
    'rgBxGShJFDj5TEnQ+76bBSlEPIDKMzQGlMtgV9NJr06RUM+6+DUlIieIqa3YdTIPlDpGTA5kiHX3d7GZplwf7+EOky4bwR1ZKli/F4ZndAInOfuAgwSE9F'
    '+fQaPcXy6SA9VVz5+ASc7vjkfSnZ9cgqKddgn0F/0TGQm3w3A2QhlMVA9lWD+CmQ1wO9KCmQHAdhY3I+6spJInOZhKg7QNgeIN+tOjQIUocGsKZoyUZA+O'
    'oB8fTBayXWnOG+0ImnlKwT/YRWNanZB55mTjTQPuNdH4cqqI86cQT0Mdxw/HDYQo5XDV1wM6YUgC90mjFFw6dMjonlYPFBFIKDuD/qoeOGrZ/ZkF+vP0Zi'
    '0YQjiz9EwhsZCUGZdAWiAu1wPHnJdwK5VS/0CbOPb6ExsaITEl8ow58O+D4RMr4d8GMIyNgVaP1Dis2ky9yJkAItjEo8SnHM+bBL58Oqt00nJe9iQU9Zow'
    'APLcUqZJ0feQbbuzjGF4qzGi7vc2F66azwiuPl0orLxuN0JQNwbX/+BrTcEM4VwGSDHYHi/uiRRcjMzqt1KoqnCQAy4RLHAUMY+F/9NXoGwxFhQAEnnh0j'
    '/MM9taTMDzuhKWwrjyYp6t2z7KTfQcVo7Bp96Olqv/5RUKBejKdR22fFeH4UAWHvF8kiJO+bpekeO2KZ6oFSSx3s0svkMty1vW6py7ad+uD/bPe7EVoVTX'
    'cemwWEhUkIvxZIDAYHF2tThL+FY8go5B1VCtmAQxml202xauEIDfkicXZoJrBzpETsawagmTlg9JheGldrZEaOGZ4I+0cJywemK+YUG5NuxhEiG53SgUdm'
    'HVyrDk2UjpAZ08LJOlblE0QixU5L8ehSKPxUyD37KVwyE6Im0JpNe8o1TFaKqtKRFVqAWIIqiqZ0/wzlzzglpbroUnA+SakkmvZSOSRNyEcjocp2C4rY0r'
    'VoumOdeXhV0iQnAWhnqtqcJQqXVVWwjqJ2Ge2u9ekIiCE3yKLIOlUzcCFd4rNIM2d4tGkLucj9vU7RxrRM6Eqxk61/vcnjxBtQOleQ+zqTyqK+fjbUDQ4u'
    'abusDvvYCdF8PB4BDRSv0rMRr9L3aZagwGOKvNQqcbqzJ6pXwLMRKIB4Ac9ZBXyviQK+W7eA5yJQBzWpPdQcHbT26uFbUT9qjHaiyIUnSJL5am0Q8I1nIw'
    'ahHSdrzcBjs6DDHsNVVvFd2lUMWI2K+/qVMmAyDNB+KmdfJwpfttIL87PVXiiYIOX2Clst0pwVJK8LmBexIHoD9UFl1NcJ+0kCRmkNlU2AwyXZUWgXNy9K'
    'Hl6Ewht6aQdS4iHoQkjl5MVo+RjwtV8W6ler4YjVeqSIM/bDnNOioKc0bl6YIS1UdqJooFVmWtEVLUcFGYO7WSu63va5fPEoKNcmeGABFSaxxs+7OPGoqb'
    'TXqvO+unZa85MWc5g2WhFHVmbPP+vKiP6RK/Lkmd6UkmtlTnfyyR9BBgZ+ksdvycUIgAqQw38PNKMkqgxcobe650JU+QGFwp+fpLdimHMZ9rRdYoy40n6J'
    'u2BcxfTJzw5fihX1PXIIgsY7KS09ivquEXWe6zTz45VI+mMavtnaISj9yZLjnuSddJKS4U46KSydbP2d9Cf+x6304HHKeD+fdOzv2N+xv2N/R+jvg/B3Iv'
    'x14R88d6m/k7rofVfWH/sen0K58sZGg4OW8nrtAgHp5s6UrX70q+XiAC3bmB78edOpixGzHUSiSop4SbdYJd3SKVHzL2/p5HcDznAhVFyvtOwHbDP67JUb'
    'xYJDLhmzgreZ2kKBOJKeykSR050KKAyccyEz3ayfRX/VMTUGiJVCpTBVlZUjvdxUI0zmeHkVt1+WZ+4nVa5EkaLEIiEogQNki3PRFsycu4uTc4fchdVXZ4'
    'BU0po6Q5yjLF7qigTgRjMzJpcBviXw1rn4bOcGeHmibUJw+VJyTTbdWQqJQHRsB/oE6kaKdOdx64y+m4Vpcz/qckn4jJ2/w7OHiy+imCvFheQZyMfagHbu'
    'a1SboAcLhES+x1lNiVyPcz1U4YMpZd9uVLVULlXq/d0RH6NTVIEe/cztmCJH1pQsLHQYIezIM3B9AC+XzO34gMTwgRSGp+16PB3x+yYnyHqUfV2TE7Jn0w'
    'fMbEKF7Ql6Fp1QXZ5v19hLl4rmI74wysso6QRWEpySduqS5JQSylzYQSzVdwyEJYPLs8R2yONZReERimeJyR7wLMFpcjxL2oDkZZ6cnJOTgshA0zVpJAEW'
    '5ZZS9WoYGMcLGbzsMTuMFUtRKQ0GYHLmCUmeLgfGXhceXUGwP0iZeQi3BKOfE32OC9n2xoP9K8x62LdMCuvwmSibz6Cx1toVt5JSIkDld3ICqqaNRnsCGf'
    'EKazqzgUgm9psjFgKAlE8paRfnCrt18eChGVdVMUiedtTEZr7Jo8q26o02wwUV555r2MuyJ8J24hGY+MpTmALQ2tmYyvQOTyd6nCimn5JEZ9CgVVIzRUD2'
    'JHno4CUdsnptzVfvOLQZaha4iOY3zQAnbbIm+VodDFaNeL0Gu/Z46izagk5GTUm6oxFPEKrt8rninEc/gdIkOfTmpXTq0Rf9ZoVcetX7OeSUEixibl1Zw7'
    '7hjQ55xworIba6qF9oersrP5VbXtfjJlg3VHCewUmVa3TDr6BeY+IF6viK9Mk9kKs0TTun4rWN+Th2hV5B5g9MJXsQbtgh0JNCYw7p2UvCkaYwDDodFzC+'
    'JsoKvCoUKz2QkErH3cIqAIulgzNnIWoswU5EvN4lX2OV+oX2xkL4XKdECNt48cXe+gj3pBCKWoOqLkHXB0KRsoVueSJeMm7boi6HLl321Yr8VJCHkfZVSV'
    'rPIq1u5i5TK/l5tVamCQWDIxQMFd9J/eGBEf+b9Cf+l+PXASdNisb7eZLVe5MylGLswGu6Q+tUzJVzHq5PK1GKMqq7gw6aiaAmHEdmlF7VYIDhugayLIQI'
    'W5QIzWlXN024muK0wX4Ybysj4olZtdXcRt3j/RxYUJSNMKsOKVDkLnvnwxLikouAc0EdXFnUD3zO7zJlfZrm1oQMVate2xzGlYGfTECDDbIZcOYlhQX9qS'
    '/78Z2H+mZMgLGlSPiAoV+c+1Vhne60w5sw800e3rRnvNFq6LbMzwJ4U8x8A5p9XKCqEU6SCPOZnx1H+umsN0XB7KoRthmddTUhoQOOnwPkw2OeyfMFl2F3'
    'xmFNUyeKgpmsdJmK+lyjor55paWi/j1qpwGYGW7Os7xA8x52+dRQat1fo2+O6BBZv2Do5hrqV8EtMZLyzqkmPajSFRms9DWVcRCjek/4pPeLqWY5ERKBvN'
    'JoPwLzpyjNqHMXPieYLlycBh/+xws6XGutTiqvC38dnrolrz1N0yu6OY1RAV0yFXHPY65x4RL+E+hOwHzM3ix1a72p1HwT04s4/QKtZFzaLMYiBctvuJyc'
    'UgvqYthEfVEHH+BCDuuHs90drB/uZ2l9T6DiYfAf3W+evscIFHXNjVNh2aduFCbWhTUOebL1Lra+K1uQp1mQp1uQcHmBPz5oPz5qP8KlHREfTt/04Y8fxZ'
    'HiEhuFu1vsti1c/xFhIc09IgDhF3z44zb7sUdiVTd7eX1mWg37uAV5n131h+3Hx+3Hp+yWPGM/fidVf3N/jNzouBhMVbsfcKRFIp2WwR6xHBgLRDK4mtqn'
    '/A+QkwJ4ROM7WAxy4NUAnQ4AY/alIZicE67wHE3ehIVzAVOTgUAWr7wdAAzYEYlIxg5aBxFVILk70E5q0EJJmg+VcBdSKdlIn2BXsfd1WseflMbR9bSGme'
    'ntZPkvmHy4oWdg1Bn2LGA4hU965rY3XoU3xamr8tgBv2Iwv2NoX1DwYOABw21toGazhr6501x35h0Nr77eya10VGGgamL5m8ycPRsuOamHSgWio6qLlXjD'
    'WgxU6vhuyzmBtAeA2F5Qv8UViKrqMUPOtLpPm/xarInZ/GJ+ZOfHKr9o50Ptp5niT5Fsfgj5fvxJ7/SkID06fQtsPNGWFpJo7ukmeINbPO+cgkM13yuenq'
    'CnnHwaoKdAPj1KT7582kFPnnx6iJ5c+RQJdn/YnUfcvkgDu0Mb42W49/Ckew9FV6gl89dJpkSHvqCtLDBWvDTADVLePA79PV4n5m4+CvLF/xAvbDcfgBzN'
    'ayHqK8hTee3iQ/tnZi4+zAILtgZud8qKTQmCnyIblQRiKndNyOelv6IElS9y4ZzVAc++eU46QG4JzPN/g30wSis5loUWeo55PgeXXLfb0cqkmbDllIR7C5'
    'fw5EHPHidbPmTlmmV8ltCQvUuShit+w3AXWNQp8aNyKfMMViGOo5ZR8sitcJIpIkntR2pRd/Si7uhF/ZDnti/6MxR7YFReVHZPoaQxGwG6oU8rMtwo9dJY'
    'pV6PvimjhMQuRt3IL8CBDGI+jEN1ywmNr4PkF1PBPhUmZzl/kRgSCFYqF2CkvQaviviq7aJyO4xXUH8nn+luj9sS8LbWhprltiSBGM5xe5Kc29Xdhr/4//'
    'ld3e0hOTTrg1KLcRuMU2VDKZFgQApAQurpPCJBA1pEksdf/P98umQCEshUdP0GU7Mf/a/HeYWrXXrzgES04CLkdkF/dztZilFWP9YhiNtFIPDfFy7Gn8qX'
    'YOeSTEFTcefcrv4ykxVhxy78eJGbOUHm8CkPRCpDfSeD+mTSS3f36SY+rnvRQ4r25EDJTdrALUOMe70Q3ak4ff3YWQuST/Qn24bAKsrDpLCXfb5CVwfwB9'
    'QYuC/kehgvrWeJZbybwy7dOji3C9LIKxxwZjYNehdPGGydNezmcuQtjcYCkD33uXK+C/LQLhk+g44vYC7SJ853EUckK00QDErijpqyJxInHf3qqCNkhHSl'
    'k3hNyJWBNYwlIWEabF785ZlC0ZLQakDKl+jh5bQfSehFtENsI3CbcadwyEUGVJRWDt+MwgZI3S9RcjtUQ7rM3joxlsTEMwgy6gZiQnOxyYKYwG1LpisCTY'
    'lyDmhRzpvTHiJyQRMZFHdx4XPlIpAW0BWIyG1xG+YSkYtd3QXJgnUDi6SYB28Tksv1zjEjrtyW5ObBCOpHq9M2uLHjIfv1LIBgHr136L22QfPNcICyZc9C'
    'SBDsQdGAUOgWyMoqB37xil3zjJl89tfY+jivRwFe5hOZ9OTyJ2tE/CGHwcnl0h/dh32ADPCSvpi8AQd9Xfj4P+RjhP7U1B4Rhxjw+qa+cdhG0WvtE9g9wh'
    'FKS5+AMhKOWJr4hDiPxUfcC/g9kp1TxT0veckFeNeX+5EA2mAQaVB2kTl7xOTJvyXCOAZE6FoZIszRyBjgnpq4Ysd8vHeqcGOpP663BJvXCZ53HVaZXEtW'
    'WWrfV4hQNx07jAb+2c6NtBxyrerZzs1LlVGeQ9Ma3fXR7sUjFayy14vQyrJTWmrRzMfrX7jE4yHnrUtdQxWaJrFjKY1R82aA9k4VO39EQGr+HmcNVi32qE'
    'pfX8oN7f67nrj9wjp7AlU6qlxJ4slaFE9sVYRFGLyyKTQz7JYmHGTQatDwlqajb2miOqbqlqajbmk66VuajrqlGYZXkTNLGY+1x5mqo7SC/GIEmZ1CLApq'
    'SDIbZ+N4WbJsykxnLSZjuMc828R73VXxTAl71AO+GYAH2hBQTrjaR0evGnQvAwWWrPO7ZPIVDFNiqnKGc9lscQ9PvH6+ouLIi+eXU88vpZ734XOlcmjiTI'
    '3iBczajvsP6A8RZM5FufxTfSTW00xKJlW5z4u9CSUUqNG9XZDP+3ny/HYODj6RrGDoMTRgRSeNl2LaWK+WuukwikpDgwgJYBR+JZXlhtqAFe+bifqRJ0QZ'
    '+o40OyINvYTbuJUrYbWU5I6JmOtnqw9jtOGNUzH2ZnrTwhddcgqaqK+AAIdA6axJ4GaRwE2TgA0noAQpTpkMjcHX+EGdaKNr0cWtpotbTRfXoosKsincOM'
    'qk8rIJzQ1XeTRFmcuEL4I8QoCovwDuMgjNnAXzubLW/aSP7GYw/Qz+OO2MSirDciB/sECbjsrBibCYh6K+mWUuwwWUlWk9Y5lWRiWVkVnmgA9ldnRXRWBF'
    'Prcg9pAk08JHAjMN6d/pNBWjBbiYlaxohDjHULcfLZjpRWyImAlKN5n7q8aMkzVmnPpjxqkeM071mHGsMeNUjxmnesw41phx1JhxzJhxrNlhuAO5KSjL25'
    'h53X58CvSTtDwo6Az0vyPycmJK0kUlj66U4AUmWkoicX1JmW+sJJl35Y14VOl2iWGzciPlrVV5qluDxLPuZT02G90e9zjfR36LU4H1PhsD4IVpNp44dCyA'
    'tkb4vH529BVcylJhLKcjf4cdTRlPdfSqATIEcJnwXTWj6jCM487rYPMQzxec1FEpMZBczs3BH6gmXGKWCC3N7HnPl2xEgelxeuFCydjN4q3POYqq5HQiDW'
    '2wXXFRW+FTPnzxfiR9HcsrYAwA9nUBAEzso7ElKyO5ka4KXZpKF4YTtHZhnrCkr10YP5KhfRgeyTyJPpzxCLveafNDYPU/0XHb4U9dSQy50xo4g6vMTdYu'
    '6sPTuOWzk5ccOo9LgSyem3yRIGA4TCSAtlC1EVZ9caomhs63BacQx2ki62mdlVdZ39FZOZW1W2dBv+LxqCoAJAl5S4I5WJxrn42hELRiLkqCpzuDOAnA9h'
    'EU49GVV0qbx/QplzrX2uKhk19ugPfibOByaIJ3hvPD2eTePyc2Ubg9HpwtnMKCXWBXdw73Qn6/cJisavtcxcPgeoQ9iT6PA43ckaJFSh+ijUm2PbkPfS7g'
    'djRahnUsg3Ee9S8pLUUemvCRRlOCFAyIr0CK/ApQETUhBdSV0C4QDNj6hfOChWcDxXBApKLMqupC1XooqS6FvjhbXwrdR0m4ijQ7DKeRt2o4XxQVclWFaK'
    'rIKmGx4V2+EIiZLCU5Q8WV4hSxBrpAgmNee5hJSVcpziDB0z5qSik0hi+4jC+knD6VGs5UYawJp/TCb0Aezu7Rc7h0Gu5Kp+HW3FWfTBTX/gP2yUT2ictY'
    'h2dYh59RITRvbLFCvjjqabpCYbg38rxF7qXiCgzwDFCynteas2jpTGjCf4SVvZP+gN10ZvxNhr98gWUU8Z+2dvkUpsCFxQYkjjv++OM79YpNq5InVyVt1+'
    'srAY8se33iV7iqutFSyQhi8n0A/KyCPgIWz439050rZ8vNJL66arYwJ7tqNp8oJHVEsE+ebE+fEwWeE5VsPYeMvcQGZl4frpLSUnMyCzMvaxDJCkzHChCM'
    'rsGbLtUArDP5Dhs/g23X/AHU6J8vGzgXPPQOsPovkfWHX4gYSbu/agzk7oUoc3ws0fTJR4XkJVcgiaUF6/Hc25jdFlhAqMgKUjXaUJEusBHfcdWghBh+Yw'
    'EJNqES7aRqWCJuhTppMXXSpJqNBBueFK2uTNNqcZpWw+tr4YFMGNbGEnGfelZ4H3NbwEuqNok3ttHGFtaXWsEaE1Jk6IAjMijFY3qoRbx/U5iISCdWj2DK'
    'XzzXsjROfUp0yPiU8tWncdaXL9X48iX+ZWSZsGiYNyWMxtYxMU0zMrGarL00chFTS8a238T1s8lvIqx+JCqDJZSkF1NZPFvx0JaJVQgy75+NngFAOTMbBu'
    'M6EAsqaIgTXUNYSthDWyFzK2SGZhcPmGI1DWI5C3D2ErHCmtM0TBf+wGxRNBW8FMpolwW3s02EjJdCGwfuiVCg+J5CgdVcCyiKJvq7JDDUljxPgVrFR+c9'
    'A6hJilTAWqtnEZSOT9HymloJa1dHMbqWalXkVvFcs2Q4vw8dtxPqWdBZYIZQ8Yxw+XhFRhHRwiU+PVHx9I5B1QXyhJ8XvF4AD1JtLwcJFCKtcmX/EgzH8H'
    'F3ABtw55OXUh2hPFqAwAvELPBpV1L7tDMQDBfix2P/b+HXv/giENJir39Lt64RHpkq5HEg0AXNlCyeT8UPvlwOZh3Gvw/9NVPAxSrzMoHVt52ngEirJeUM'
    'r39mbD9HSjxXQcKCP/QwnolEK6+sYR79Sw/uAlsy+rbZQG30zgc+LmfjASBo8x6cLdZtsXbTNAmgkwXpze4S9j8omccZSga9z8QwGKx9gcjw8MYMZZ3hnl'
    'xGFyJmtoPs1ieVxSApF1BCp5vhBZQZhxxyjAZ1vG+2vEgdyNsZTPDUmAPlyeFwAU44SVbVaHBFxNN+cNcW/SitXMXGLRbTfPFcQYQrZ1dzxUasPvx+ye1Y'
    'ROfywFOTyHbkNxtv3pPLbSAbbF/KHp+RYI7vd2FIrunArsgZ/YQ+iIsNj9D0vCGoPweOnuU8V8dctG59sXfCJNe3//C8AVfKeejnB896wSQ/kARBs6Ui6M'
    'CghI+JcmeI8rrRzAEiNsHJMfxMglNoF80z28lutDskG9PukgzL7UKHgEILTjjJgALasbAft1IfgzclfCO8e5XIgxYcglIOqWn6y3D5aYbYuWBmTmTCwO2G'
    'zLzIDEQmHKVBtBo4HKdMX2S29TiTILNdZHoisx2vZbjgU10ULTJDvFQiA3yT4Qbs0cACpaAsrIr4qkivMN4kHrD1xuDBw5WkysvG5im+uDCyxUZjiwPVFO'
    'l5SUr76BBQFR+wxhfwaDOnWkojErNzKViF32sB1m8BNmgBNtcCbL4F2IKAzYDELNlDPvSQDMuOURWruqYE3VJCo7tUt+TUuMFumcS7JcfGjwwuLt2x0Usz'
    'jmSHBnGgX5rx5Kgxyjo0L5rSVl2KL0apjT0Qo7QWVm9MsPpjgjUYE6y5McGaHxOs1mC2cGZgzMDHhjxamoG+VwQMDK/Pu22LKG4QHTKAaDwZlWMOmMAA76'
    'kUhVFcHg42Cv45+oQJvH0We8FsYQDmCFs7esvtJgRiEXneOgCIMRMqvVOni8lGlr+L5W9h+btZ/laWv4flb2f5e1n+gyx/kOXvYPn7Wf4Ayx9i+bzOuxjM'
    'ayz9BoPZzfJ/wfL3sPyDLH8vy3+L5Q+y/N+z/P0s/xDLN3X2KUBlt09WIrC2oL6wFyxZDpKJHIYiRw55QRcoiygCJt4TgZGGKpUu6Hv4egAVVxAnsKrXfd'
    'nrVqfnqzt9J6MTIx+jGCMYoxcjF6MWIxajFSMVoxQjFKMTI5NK5im6J1BHxRpXVPKRSiGZfZBT2OhqFH5xE7GQ+LV4Dvd7IpKmkNN+IE/P6ExfZO0nw0UQ'
    'LekoiCK9sDM4EKoFHiX4xSpxykVQEumWOR7AIj7IgqcLzeh5V7opUlUWhbsQnPNs6yBcyKMQB7NP1SjoV6kc3hXUT3m666Se0GK1Hy02pA9NoMelvETrwF'
    '+4CcTifwNtCfrZTgPPHskcQ1xFUkLsGc4Vs6PLiSr3+cqPclP0davp69YmFyztgsJxfbLiDZLk9cO+OKFrpp/qoesmx3dkiZLVu9l9541y3/m0WFDbvTp9'
    'Z3cUdaOnTgKw73WPApmvwq9ltz2GVjKJaT1uCB3VzfpElY5fua3GGa4opFfmHRB5onp4VL1V+M2CSUOllR06t9iuclV5Ua8BlqXJEwuBdxDp55LnNYed8c'
    'LZbeyKDe3RM+5eG8Vx99af+ri7rPVxt98ad/ZAG97YuXykg79OJcq8GsRV+2TJ5FGQvpALymVjWI2maXGdiKw8VrSgMG20zysL96g2DUyFeN0w3OsoUkYx'
    'o25pySxqqo9yXcafcBO4oH+kNP1HrH0D2UJMVblVHd5UdcXGlNiUHFKfMyUb2iXVZjS6DbFTryGzDbpBw1nK5HrbKCRxL7KQ2d6kOvOvjbXji5JJ15GXqC'
    'OpYrVYHnAl9KC6CA2meDPPcPjy4urOR1WVp0eNJ0ZN7NnDyW159l4yFuU3PcRWuGPU/OFN2C9n1Cam+1s4nXhlPFYZf3RocadbY9RjwYgfDFHIvbNaacvO'
    'RYJDqIopKeJ0wE+XaIwBGvKCWNkCu8LgWOKZMa/DMScUZxoNMbpYMckpE/VREnjfCUcuerUsaylLMimsjZS9bR33Boy0xv86ulJH6yQHBHD+MNJmLBt/uY'
    'WCzM9Pc4FwYys1OUwWNmzZQyYOFpddTWwsRkyzB1uRb8aipsPmqbuPrBA0ykyDM8cgXG0vX5HdyF5ateDkq4pzjfGq+hl2MWOmN6Na9KGYAUbwSXfZHM49'
    '2Nci2HDGXtWsGT/CL1w6ql3ijqNoU2OCt9hBB8apg9aPa7WGPXVXufXkoWrdCa4NYywkPWiEJFUhZSgtjxlEMa4ZaNaER4fzEOHM6W1K54mwurDe+mpPIc'
    '8nkLSKK/W+x1RVfbVI/0cXb2OmSJ/dzdWbRl9uGsXVwQijSrK6CE2WX5f4NTVZw+gkyRvlHMCjqYVMHUTXrA6hH384hz0CCp+aPXDVmCo5+CWUqmsnFs9F'
    'jjuuap+aFPnGaAsXy6RwofQYjLkIHipO+/vLQrf5J6QGqknjy7xMPZCMO5TSA8mLNnpImQYO+5oTs8pscBszlDeiyP2dUJeLG1Eu3ogSwc+qb0Q5XcLEit'
    '+Iwjy8SqHvlw5PI1WTpv9OX5PDMeZkoyDbIznmKLZRfz2hbZlrrt6luondbN1HF8/UnQfqJvIFY8HGNgBeBMYLZv2sv2OxzJj+pMsHaDufQ730mAh+LTKo'
    'cdFs1ezhNaNEBFXwKPOk8dB09Y2PpsuYl7/PNV197zlNV9+fhqarHuGPtNamRaZ51GnEatJ21/jXdIzkw/ekhqyvoYbMPfIasr7ha8gW1dWQfdp8P2h0ZJ'
    'IF1ROThIS0Zpz1Py0ygSOrNavZafeNcbXGSNQ6clq0mpR81cdbNI32Ci9U7xXosF4fl1tbOtfa0rl6nLG9hW/mhWs5sjA+P8qujMGStTfxyYesBYB7E5f2'
    'Jj6pppUvjED5wtAfe6ZwL7VJ5Zof6aqEkIpb9mjKP6Nff02uQdBcU1RDqve0UvwFRfwjvmV9rygc59capd8vpJzJWNsEEba2hgRPFTl42O+3dhGu3EV4eh'
    'eR6eHii+CgbSG4uGhz27w2uHLelm8rtBWVewp5uF7UHoG8qi1H0dpyFGtuOax9xsTQ2tIU6uAvWPgLreEHs5uOfB3keQt5vmXkczpydbDnLOy51rBnYgws'
    'jEGr9Q06/DrIfQu53zJyCEdfB7tnYfdaxZ7DQKa1sbsWdrdl7HpXnYW82V11ais9nmr0mnzl525tZZ4Mhp2SEYzHqthaAMl3lTAcdcuONhyFfMY86Vypn9'
    'dRyy4k75aR7/eaYwohfYrLOK5+SImozBAvwwkL2uNeQj7KxlVNX5Pi146tdSYJHuRaqez8Kanka9LzTLP9qG2ZOagsEEdkVDm/daPKhbZRpaXpT/XDx5po'
    'iH19ZX2DA+Cq41/WS0JJnTqYNe4yXT2LmD37MHWG46J8rtk3y8fK9KL1mTYeiuaadNg8aopmlJqOaZnrEvuo1TLP/9PQMr+X5RmXyzPuSOSZo05BXbNbth'
    '8FJput8+v3pDK6Zh+cZOQLfqfsj0gX5wgrp0cm3Q2lpDumkd5XZbXZWCP9H7WqpVqqkpEJuZaMmXnFxr0v+cLo551/+VFghVmTzreNtxVm67PxyOmOa1Jt'
    'cVN2Jq+Mkp2JcJ/m9nJda7jGd/NHh2bTnAiyO7wvSLvoIlMAa2tlUC1SeMZerSMit5m95My1V4Q3T9ouKPsYeAfcwoCzFnzMdYEztHJAUazQyyZYS3ahsy'
    'v4ej7yzvlk/YzfHnYuEMphu2DYQSEMBjc2RVPw4/l9MvZxt7hlf0E393Gm9JA5s4nzzMDwjPYeC8JnMlNszkZXVwWvDZfF9sxs1uoa6KJTLwHX4H7dy17L'
    'Y2V/MxaCx/pb9/d5ZumpUiw0K+mLRWwYnbXvWGe11Fl3jKPFrFzvMCIKLFbvovKFlr6mj05v8Ud5PAxTTdfySPJqjiSPRpLbYCS5ciS5NJJcNZK8hiPJlS'
    'PJtUeSa48kt5mR5LKz3dRIogs+/3ummGqbBVfZA/Pu5RhJtNhD078WJ4nZnQq+bByb7bVn+39o0s5YzFQ3lr5LzVytbQKzfezlwGpIralofIDvEA4lOvZL'
    '0fHiDHm6eYFeuwHRI7Fs7QeUz3hZ2ItVy9lIbYCbHNp+zaHt2+wHhl0Oh3YO3LbBo0dDO8fYT0DsJyeGtj+q7MfLGNpe8+xn/bgYWI94CduXNQZaV4AfGw'
    'IZQ+CO0VTvzxlj/f6aUZVlRqLfP7ZSZqyU14x79xzrj3r98Q1/NPftIz+bOdZJGZ30d3V3/qN0pmHUA4dbUQ9UlU7nUiMx+hcxad7PW749R9udixGLZ5uP'
    'rIZh1Jbo98Pom5p9mEf+GcPf2Lxh1M/yjgngY6gCGtIqoOyLNfuaPcasNnwyfvoUbzFDwdoKNN78mxMpcMoshQlzXJH299HigDxwbECOwoB85IheERrxav'
    'RmXWXByI57j42XjPHyzyPWIKR1BrY56Yi1BiO2nG7uqLumTV2VFfF/sQ1FpisnQPasMUe8Hs4F66A3LTJVcc5/38R5YsNbAVUV//cjPKXMNrsZHaxjU9cD'
    'KaxXj64Vvhk8VZJuho17VRuzr+AONX0F96w6NNKGS1m3W8/KFDEkseqV2JRd1vOpZn5+uObqNQbcSPENjjK+9CD7dxmGZLWWJukKrFEVR9OKOxhjLe+1Yz'
    'XHmrTariJeZcwr1KgGq1uvwf4RkSTTqrqqWv9zPHRX2XN4HIse+1YP1So6zRluGdflp8Vpkr0oDDVeFC5qSh6qYqMkF7U6l7P8sh5o2S8ra+pQS+vfZ4e9'
    'VJgmjAa5DjRJrv88JmUZ/F9ofanL3sI1aMfcpiSdhqqVB8ZnK9HydZ2GZkEjav8BjeafRnUZaq0J/zROjjuz+n38yz6S7Tb9fd9Rece3Icmy2fNgY/Y8om'
    'mSWf6Blsr/z6OkDH5eVYWZdMG1tPAfxtyrZNbsGc9SB49IqWbGLBiDu7oNmzqaRjzBWBvxPDBGMuxIL+k2pPLGca/4cGv6yBhtF0fnUm7D6q89qlw+ZnG0'
    'o7WG40jDoeHV0HDKne+FW7IN6cyZXiEdi2uMb8MOUw7Z31gOyf6wia38iiPnlTFrnh4V1RkcbnXGZniYGbh83G7GNqTM/9FI8E6rAeGfi7Kxouf789Fv6s'
    '6jbLNepZog0jRqxQNeDQ9+hjQsfqSMvwpHv2U8qbFKpsNn40hIx5OkzLydmQNdi4cB6HN2PrrNG4Dj4/xC9EupHC7SYoGyIfpLmyHuHoetxxxw6RPpdBJ9'
    'N4qMat+NbpcIs8t9N2Ie+m50le/GZe7oKyuG14XLxsB1V5Va/EjXpEWafLXpmqScVOI5p3G5uy9zcmofF3j82bzpyBNHlbZjeHRtfCRcP25Zs4x4sAVGnF'
    '2nA00fU5eZO+yutE+bReTTZnQDpaUml9sc6cekDoOt1WHZiOpgTbG00VOLk2mxO4qakOERYzTVIrmxVovsPMrUIsNjP/cdaR3J8Kr99FGpMBleW+4dP2uF'
    'UfMwcueR0qcMUyYfkfBSuwHVYk2jKx0tMuXvH806l+H1RQ33ZP9LuCe7eVx23MNbnpqyhUtbgGz3dATJTIfup9d16O6apc67iMIwoDEwnig5ff0Dsnv9VF'
    'zJHO7DaCeGAdHJaLjPuM2Gu3Wj5TZboNbrbBbmYfrMvsYdic8C5bGgOx310hrrxoECjnVEXtub283jopca3rBcOyZ1G03R8oYx11sNj3LN7p0OtLB3Wnb0'
    '+WlzW7lPh1d4L6ILdHRn9yJzzIjeyvAy3UVwmY4uO+SStYvgUl3Sfl45wKWwvRevOnTB9IE7dGj9M79PqH3Sd3Xdi9gVh4AGE34BL/ALwOic3x2oSw5BTU'
    '/aaaWkns0YtqYQPuw1dP5dpYhz+vkZvFK49Vep28ijIarbgmp1GwWB6RfaNphNfRajy4VpHRyrylGkjNs9Ni7k3qdDcQzVeAdak752j423ufdpv46PUtRt'
    'abH9ytHmP+59OjYaK1HrK3YfHhXHcO9T4ntOeK45hvshEV3aQnNPcB5NDfLFxnDY9yfHRk18oDVJ9Vuj7VXt/bsQj5m6vTU2/a+j7CPtfdqho3lPLjfGJw'
    'bLjj5vaO/TUfO2d+Qdn71PSX/N0erj7H3aH4tHEltsdA6TfnZEXZx59V2ckUs7j7rbJdd0w+9uV3Wel+X/w8voblcNEG+k3e3J7j6KTsJak5dWH+VOy96n'
    '7KOGf7Ii+Sc7MF7+yd6nxB8tV2TGwvinTJz+QfWuGZpTFeUyFQU8Q7Wt72EfVeamfxxft2mW7hb2IRgLXhXdW38hzf7kMJ4D119ZDWdLuxs6MF6O2t6nM/'
    'NInMm2tp7uGw+3a+/T3l/OuGhtSxF2+Jh8qk/Xq99YMIK5h37KJ5VFffqpkORRSUQ8VXAC3tnM88XfmCXiRdkBdZgMiUx0mtSAsaSLucpYuTTyC1FNFl+S'
    'RXuMSNmzYChkvy4vFOwzHhWeaVuMQJ9FC+1gG5XKoUIfGoukVzdlLHJrU1FC9jUVJYS/7q5eUEXskqoIclWeQikItHAXOnsYcbSr+jtpNYZ1FYbZwwj4WI'
    'XklqMo6lpV5f6futKZJZdV92wNDpPm4rtGMSCNNdTcjKHmjmWQmtGg1lADas0ehjO7qm7tG4WKPl+/oiknEE+89wyEhzfdDzQg/aojrqsak0l+oMGwvcr7'
    '09+ppClTc+dylAf+Fs0kdkpmXlWrakuBv98DjXV5Y92RNPavzVR6uQlRdag5UVUe+TZaIodGKXZvPclr9LzxEkS0apT95nKs59e9lihI3mSzR8MbLK/aaH'
    'hv5fjG2Snm2BZd1zMlL/rTNT0iNhV0oHk/g+moOkJKk06yqxWVI8d/oBn8i8fCIlPIn+o8shEJx6QKB1qqwqdr+l1rahB8uqbbtKY+/6dRtasSw6rZlo9u'
    '2QdaKvv2I3Z5rrUBevuRckk0/FGc8pozglE81Ozn143P1aDWhvd143ONrrVx/18aL9zp2/w4YtyLyml8ZBSZxdavG1vPHWIBvUpabDZbqcaylNusLHV+Xa'
    'PilsSyFWPlgYH6rGUiMen/pSak/wNNSv8tjrkDR9eYOzDKY+7AcMbcirGyfx7eQGluP3dgHPZzT4/0cvZo+6sS0c3Vd7Qlb7Yt17TelubC0QyzPutH9eK7'
    '9hGoCGpLqq4sVV7+RR2X1j+5Wt+RcbY6HLLtG0uy3Z9l1DB6ZJu4sEdcfQRVPsX6AvO44kI4vs0i17u1jqJZhFVX1nvX0eXJaQQ90NvaxlWpyVxiTP1Zu9'
    'aaRf1fKeUg3XPBhRNPoYNMNRx0nMtxFxbyvnj3/2fv/cMkq6pD0bPPOXXqVJ2q7prfzfQgpwqMAzJAvuc3kIEoxysMMEbj/XLfP++7N3nv3nffe9Wj0j+Y'
    '8OWS6UZQiUEdkHtDriYZDSpR1FGJGQOGGR24iIgjF3RCRhi9GEmEESMmBJF568f+dU6dqq7qru7p7qnmY+rsffbZe+211l577bXXXtvU/Weiz9GY+z3ybu'
    'rvrKTIICnu9EDxfQuFqgUbbe/ta6ineaDuof6Kz/nHUJrHwL9n0fvSR+AP93f671c8pXn06M6TokDgGIObHnuSZF9c/Aum54/ev+tF0ehzQO0Fl4/fXdJR'
    'l+ZBtb2LYxaax4yQv249Mpd168cWWYWZy9jfuzjGw3kQ5MHFisi94KP6IwsfhWgeeL5/GRgTxru6jHxR7AhdgHKLWJCLmGw0miaHdtFpiGI6dpASEuNzx8'
    '4TC4SdQwupHwkMVKcdmtnfcgcOa/SQlpdodychW2MypEbN15a83aALUvz7bm3UKVvB+FytBEeUQb3B/uoB9SZFsKxH5w7rdnG77j9cqCl2LoPrhgW3CHRB'
    'y79ZGIws2oB610KbBrrA4f3LwCrQRTe+tBQNAl3A/Y1lYwvojgjiZK9T5yLMPruUjAJd4PkfTha8i69zPLrcrANdkO/DJ80w0AVws9sEunZ6+PPFXs3OZe'
    'x/+KQZBbogxncWF4OLNqr/6KRYB7pA+HLwMphcYl4GCwjPEwsJz2cWdtOC4jVADSUcOXmjRuzqcuCIHctj175bxFveZ3/bhffZkS69z+a2su8W6B35K3sK'
    'LcqUjuUyX+yyF/Sl1KY/k3Lht9O77dUnF8qm0G/uX/Bd9MkVtIs+uZx30SdX3C56tz1aUnvT3QL96Elfi/Zf2Cy7LenJJb8lvUAQPrn4EN632KvafnP3yd'
    'manezeAf7k3kssi9ZufT/6DPyLK8rTBrXpm46kKaF95CUYz5VdUHllVxMDeuzCcEsO/2LG80A1H9/zQ9O+8IRLwL+wGY/UxZBMGEUJfgvNRoC/xWYjTIJm'
    'HMYhJkujSWWqEcYB5GFDQVwcRS97H8v4cWEUwjmByyu/hCA/oxQsYKIJ8S7D2MFITs4k+lQwNU6cEDvqDoR1suK5UCAnN1V2GI0sdQx5ibaCeikysRSU4a'
    'WU9o+NXcMHbooPXJsP3taHOwfTpLxynme3zXHet/VhrzsN2zf66koeZxgV6GYthdRyhZd1uEKRLNarbHHT7sxFa6PyZE6facx2d4LlyCKcYLk0l//cTldM'
    'pLvyf+meIEFbL+PieJCuJLCgeFW0cgcqNlwbxlK7UbcjS7nUcjA1g+WEAZCkkODe36e1ZfaCuUXm5qtyUKJny9S0KFqmxQxG3n+yb7FN89PuxYYm3fyHls'
    'a1smmg3rEY8SnMTLJrsTZM0718fvEdik/ynPTfl9SSLk2N/5gCrdtFWW/CuLc2npxTG99b4JXRSZ4IfrvTRJC7bOptdvjg4qx8Ohvjeg121N2OUf9DKGVr'
    'vXmhwva1jO52myE2NG/uMaCODKCTv0Nthcw4MofgQfON4JTt279N961D8FkdYna2Kj+44DEXuzCp2QDNLF4QyDYQ/NcFUo7mYM0+SeG7sk1/eFFHeI8Mkz'
    '9Guw5rM9a1vEgNVZIavfL2v5mzPDB19APeJ7uE97cXpC1T///TuzzLt5HO0o+vnGzDZh6ACxpArTvd4CTHcOsNhHuWnhNG98DPI8zfkW7C/P2Xvns1dB/u'
    '6vf67R7QfdNfOdlWnflxxWcXHfz5wfu1pWE2ml8nTl5Uwt7gfGjJ74R335cPLd7m94LFDnxyUYD64OLsEHcP0LeWmu6UVfF6jav2oYXQpk4CUE8sOFB/2b'
    'WpOu8OxdabEnMFEp1pkMH8259/P9HD+fdvLi1Fcb5U6DGy45E5RHZckMiHR+Yc+fDTC3J5+QJx28199Y6dL+q+tdQU4vly/4GTriLPtwePL02leb7d2n/S'
    '1Oj5Qv7EvKa1Pl0NvEDS6OiSXjTMl3IfX5xlxHyF8McXZ2ExXzC/tqh3dy4Qw3904ddL88XzknGrfYr2uh/nC1Hn7labcZ2V98U72atMXX2VaRl9YNl9dp'
    'SIS86wkIuesOQIa5x1x7LOumNxwaor5tr4QlTwubXqQfOoN0F3zqOPrH0BqkvXnUJZYD+v7rbee9qDd6zM8vjOeof8cPUd1X1ymmVC9dPVlWtcnAWd6PcY'
    'XyJOrYzDebiScgX98fPkuhZypdR3MvbFm/OppeXN+dTJ9eZ8ail6czJQi+5eyc0uIeW+7wNoaTpSPrUIjpRPLYIjJbdxMpTivjPKwrlLMpJ+4MLgVvrhZn'
    'ctgD9TQ+1Q5W1xNqZSo+Y2TGDY0ezFmMSzUUbd9MeronYrdlRfcI9oeCfAujYyVY+0XrSJLH5udkBsdmUG1u1ONTe7zqoZ+HOcpVhTFL3PBSICRddOATcd'
    'e/Z2+q481QTqXF33vEvh1bFjQD56tdkF7ZaW28gER48ho/LzEev5Mev5sPX8sPX8oPV8yHo+YD3faz3vt57vtp73Wc93Wc93Ws936GcXLpv38TQcNORAF2'
    'MvAe3FgxXGlVXAxQ0ghGU/1yYze+BGbWCP2t/tAUxtNC+As27cI1CY1X6GbGreAPu+G97Af9k3MHjeA2/cxM2+8bY574U3XuLxm+jnkVg1jWMBiAWgBbtg'
    'zDz01yQgvcTdlVTGYakz8609Mw7Scat7t3zpJ3tM5n7MxCpE3QdIC1vdA7KYIFFxSH/kTUG10RRcQX4v5T3Ib5JQ9fuwzIhVxvMyY0bonG+kizCeY3eU13'
    'f8H0kV/HTId4TrOZEHWbV/xj4D5wn5VNB5ns4LdJ6v84o6L9R5JZ1X1nmRzqvovKrOG9J5wzqvpvNWwYw0BKIOQibFFfx1p+Iy/gLOQvz18eQl/BYQh/Ab'
    '4DoRfotTE/QXww3B2yfwsndgicur6Lo+LOuryvoiWV9J1leU9QWyvkKqvlVcnyCBX8dqd8OUUHUqfhQlwNVjSO36avgfR66HwryhehNCWtB50IarkBirl+'
    'VY5ZV0XkXnRTpvSOdVdV5N5w3rvILOW6XzAp23RucJnQcn2bjTQnYakFOTyBmSyKlI5JQlcsIUcoRCto/I9qC+NbK+VbK+YVlfVdYXyfpKsr5iqj5XIdu/'
    'DGrzcPQ1k+J4vJrmyLjZoIfRuqeo4eOPX3EGtMjQwu0rLVymxWQ3hMiVMfCxlieeliK+lh0FLTECjWq42oefGSxGQ5BBgy/R4Em54Eq5IFgucF8ILTg10/'
    'idpvEbRdEBX5SmWUqSRMe+TLFkhSIg1BvueFJA45U/ldTGJ7AgS3kXEshJHotqVGpghvB2Jnu+uUcmCyzW4VA5phzQGuDQK8n7usNt0vTQKFalkn6Ik6RA'
    'HGJw4iJ8OwFafFgvArGAQAB70UwsMsL8zMzuyUYoZxO8oPxg4lwB1Yq4MJXMTE/SgXP8HO1tjvk8ZM0Usqf059AG2OZOOHFh10S9iJWB9TMNYskCsYQLrR'
    'KBEjZNzZQzBqRRc1wE9c48InFTh2SAFTeBLjhPsQ6MLu+XV6kDyfViOxgkFQ5x/sepmJEdE6ZvUZiGVxEy5xTPkjgZ8wn7dPlbrfJ28YZHH0CrMG52VNH8'
    'B3BMksKFtWACAUY3TWAqCekEqjZOtJacaTa7t+27dcZZdT3rd+spCBZm76Hsd3H2f8JV84zA+TlGmsWoVSf7HkaOkHM21n7GePI7zSHXdYBkn+eXSD2pvF'
    'T44XzxqtgZB20qIp2FfhGw6MejYmT6TFI0Qd0aq7u6MaIhaEtfwDqHgR228GPds9sGLo4R8yQ7ET5aIBCQiAw/qbe+/bx8mw8jlnCwNdkZ0O9jcUAyVd0x'
    'yopRWrZwg8AfQ2HBEUHR9fzQVN/wznfOahQuqwLjYpiEgMAv0NigSkUiOaCAkRdfhjUQzQuUDfMCiMYmUrmJCulmR2qsLuqmGCICjMrOdpQPUGmAZnGXQo'
    'ubT2DFhYHRqE1kWEDHDIiWMC7C7FGol6GJcuJeWRXwM92EuQUGDP5/1ShUgzoWTCguBndAa7wfh3XhMQV8Go8kURsBnnCogIocV0CsIh/GFTo7Dy9jH59E'
    'LDaD8lz73a0COx1FqhNBHUECLcWDXkDDAEMJZD1RDEoZxFWo1bY4CwzONO4lCgiHQAeA0Ufy2q8P0ohD61I6/6uI9YSPbnjZl1+jl/SR7oZNi7gCUOdAQZ'
    'ShAHF5YAiusVK0mAdQeB7sDYDg9PDJ3Ymfro1p3J/nODsRthrZRUbg2w1sIYGn9fSE9a3DwvR2DT3h29X0hG9XVYJsaw43BG1udWqVgnkNawW60C6ZeRSF'
    '03kCtQQcuKSnpF9Ukr2/30KKw34zruAAV8UaAjoA2xatZPm2jxjesKsV989XmnFL8Z9CZkvJfcUmkAWaENhEy+vPFxHlG1oov6eMTU9PAmSIw5mZV2irbj'
    'Rb7pYyMwGWGuUpG1e+QP8UQgFr9pc4OQjQxjNlCg2Ri0hJ9oa/E/rAlwZY2CNyNQJ8N9aoSLrGlAbhIPC3iQyDHFIheq/RfLGq4mWBIANOOsvDEC46C5QD'
    '6DFM4jE8uRMHQR4EbIYCWFBzgCyPxXMsxg9KsRn7YzgyY2+sjsLdrVcqJFc99d7D9zMzHiixvpz9cbTDuJx+MwosVNh4XqG6sBIBZT0Sz1IaOQeBXmdchf'
    'uCB3FauAL1e5ZQIMOu2lWX0yPduCh2oWp1MHGvqNJcpDIFaoQ4lNO0JnwJkwEYda0UvfZSFPbNa/gP4W3KsCGj0pZdMFgFQU4LxGYy8x0562NYEQiuQ3RC'
    'VRlIWHHR1mQ+Qq4ANXdnLJAH8AlE3GWkEXhoSoNIPMmrgFRjxMeIM4BiAjYuvdi/YnQMogdhUf8tyaYpOgs9gUYDmHonkLqxg0XwQ3h8S7IR1VUsEmCREI'
    't4XMSnWqDICK5IdREXi/imFh+LrLeLHHDyallrF6nlVbLaLuHn1VGzS4i8OoasEnFeFRWrQJhXQ9kq4ObVEJoC3NNsDYEpULMr4M999dZLsI9v4YUCZ4hd'
    'uHaIVZWYP/GWCVb6nIuBUSzdpuGf7zyMYwV+HxOwhITf7whYDsLvEQGrFvh9QsBS0N/iHBOwOITf7wtYBsLvk6K+Gn+fErAEhN+jApQD+P2qqK/F368JmK'
    'j9zc6DqCFA+oCor8Pfg6K+HvMPgfUZIb0YWmBl4WLnURGvhTked8hDmORrILacgzCLrIvXU+YGPFsHmSJXjgQZOVJoJ0cKqFWwHCmgXmTkSKDkSKDkSIHk'
    'SLzhYH1DHB6sj+RLlGA+EgV4pB4SHDnDvAA6jC0fJuUSKVbOGyA/8AeQAkXOuKaB2/1jjdMQAztgWoKlG62LPJIz8B1IpFFlxg/0VxV4AXMEfsWrFniMUW'
    'ErwhP4TtRD7E01LsrNmQosYOkhhArDK0frIS6K5Cu1FBtrVGF5DrVXJ+PqGEGEtrNkZjd8VISPKlJbh0npN8hlY0ZcVSW1TeqO+PPWKqpPHnwvEHukqfIm'
    'hCzQ8N5aJRH2X5oK6TOFJvJG7O0YRc4HkOLqKJ5kU7hj/MDLeANKBHcsqV0D6/8RTESUCJQKD5YG7hdJzyS4in6uhTUpUOwV5yr6PbGbAK8grFgEf6AIGo'
    'ixCP7OTBPxy0k4ASNlFSxLx+slBHcdDKT1MIjW1mswUuLyNhhLOD9vgzGJo3gbjFH4hRhpX8Pf2jYYY/C7ZhuMJfhdvQ3GFpan+eBx1vvx8Zv46FJg9uQV'
    'YgFHPholISlcs3MMdYBDWDii9SKyW5uCAMuD3BbqiQ+YZu/nZjH3IQPB17nAyK7kDIi88T/4hUx9A8cZDn9aHkXRr+KK8oRaUfIOIK1IbK0qtTw84ju8wP'
    'oi1qCWhJTgx7upZnum5mp5GcejmBZ+m9179eKUq6RP9aLwS7JOWF0dMo/3qkfZkmYYtMoMDTnCc+HPoz/Xi3gBAlwM1nVaZPoqy1c5upCjclyVo7pD4knC'
    'mzz4MJkEeFFqsgVt89FzxNYZqixGM4RVldUhs1j9klqsDjmeB3uMnoH/8GO6zaRUO8qm+7+lzEfTmT+gzKPpzB9T5t+nM1+gzOfTmb+kzJfSme95HJM3fj'
    'OV+UHK/EA683bKvD2VOWxNeqQwfdZlxeku13qF7HiXG2FAONyYtC0ZKLBn9gBeCgKI6rgSsXdjW2QQux5Yl8gF2KZMN7n3b6U5jeYlF+nibuW3IILc7VVJ'
    'aqqECLvF+fjjbFiQPH6PzzuY8Obe71lcfsfjmsspn9nwE4+nGV5IQdlklZXKUAOaUV/5IHTJE9ghbOMTj0sDDibu4G6wMx2uPNztynZ2JzWPWigdI7nzcQ'
    '2CAsyRHeXHferxYvEJ1T5hlRy+k5lXvMtZhCNSIv7mrsfVkNAdBvzGAI+glZdoyg63gCQBkkOF2773cRoqjh4qnC2aEjhJz7u4Qvl6exbdOb3i7+5kPsjr'
    'yRbnk/KloNXWJzPIQkxQO9ffAI59xDOQcCVbYPsSF2jnAjbb5vyNLOPJMpI8XhrcKPo5bs0mzx/hvdyPCFgCFJJLYFmKFhcwR8IOZmBEFn0Nc2CQKGshGP'
    'nhiTKFlJN7bv4iyUX4fKRp787RemzTrqEA9+b8Ahgp7HaTfYIUms2wHgELJe4hJwe+pwycHpoRUsU/n1P8B6a4nyn+hdbiMz80xT209YEpMvX+J+a9m/f+'
    'X817HI2cn8zccI/KzsBwCI0+gK4IoumIDNadpMFem5ARg7zmp23AjsnrsDKYmsGiMiPezi8uQvOcUBnR63R9yUulJpqzRfLCD2gD/z803FF0BuW3J0isQM'
    'aLpeh0R4FwsXi5JAu8UuLGo6+75PUEbcmK/v1oIj8AX5LRhjhARmRFdXoBj3uR+jiHHS/oXe1nvkxZBxyZEyXSC2QrfyabPlLCzfB9n/+y9EEeRc7iV/eG'
    'iIjTpkBT5ALj5t3eIr7bmPvuxgDfjea+e8bHd5ty3z3s4bvTc9/tw9PCsDDOe3cb7udTFLEx8y46UyOa8A//XIH69cw0CgHqpx/9f3I60SXVSNqZlHDP48'
    '6XxNvRiAfDrUKC8ZMvQVvfesEDDVxRJYzdd8K8IKsAmRAmj32HMEtTTO2GD+Dm/7uENeS3glsQuk0x+Fz6Jh4qw+NpGEQWBtEWBicy9efCsMpg5BVBXjD/'
    'mSexzJgY4X0pnl982oNIboc25SOIp2SaHy9pJhxrFUcZAY7DMDF4HKWBd7gEW2Cp3v6LI+/fgP0JxEbPmEhoS6EDNrQY8PKxkWpypHkuWujRo4IzNmJGAz'
    '49QMOI/+VX59ArgaXt7G2U7WJjdvZDDuX7CLKd/wTnF7Dzdv4/cn4A1Enlv8T5sC03ksp/n6D8cKu7ifbaeBOzKDcxA7mJWbCdGjzpzAC2CSE3MXEzE81P'
    'zvZxvZd5J5GSsfSHgGNSZjn5STeV/JqXSn4ECvMTyVAwMZmhut9V7w6LlpebwYiL5AYKwhJ+7323KM8mmAJA9DdUubNUHZuoCnH5KPzsTKJdpqpDgnZSZO'
    'qAhmi/aPvJMdf+5KgG9DG37SdP+amO/6KQSv5RMZV8zFM1Puu2dP15X728yW95eXOgXt5RaHn5smeD/aJu5HmvLdi3F+xPbiuoT24utP3k7sD+ZJ8G6M6g'
    '7ScH6JWSrckXwxQ27iQrvt2Rw0W7iYeLqolDxbZNHC2mmvhWKdXEoTDbxLOh3cQzoWriWNieK0qq0IuhwT14ksI0TeMQ1+7g7IEMisJfa/AoPZ0qWnFgVF'
    'V5DcFDanfs/u64tGepPNj3nZqok4VLyKEX/TunVTRLjkeVkMaHEadmnBBK0NhijSfUWqhb0c899E9NVRugnkb7MCAwQMNDj1B83Cd4CQuPR2m7TZBfAKZB'
    'ksYFfnyMd9xABfv8rayCNeSbw7h5hm+O7VNvQn7zMM4WuAU3lezV73zyKRlFWWlt2ELpEeo0rodAh/VB/cV55wRNPAEpyx5vOrCiHKA0Q0XZw815wYpyQP'
    '4llqLsSt18887kkNZ3A9Q4sXY0mQEjeLvSbYQtbbjYxrRqI6QlkG4DN/NlGw/+wLQhZA+sDri8tawqd7Wm75rKC1lN31OV36xV6iBH9w1oCv6ZaFF+XZTU'
    'aoRAS69jBoani5BuMVqXjLYLOdswu5HORlYnu6SLaoMLQAwFwoE/UGZlPySP0r9bYKdqd+z8Lvi84KZVClhUMazy78VVGTkewOhwptC7Rr75rqPexFiNyv'
    '5RJjuKftvJjp+z1CCN+zGWNqTrhxqp9ui/ReTyE0Np1FtePIHaSUwry5GYFoITZCZ+CJ3Ldw5j/Xez6gKmAcAiO4iCBwhsmE4gb5MwoZ0ECpU7EqnPcajt'
    'hBf+LmIbcBAoxqQQI+AhArAHHEWt0USept74kA+k82jDH4ddbSpZe80YVUBaSeJfEwcw44ILwFVQ38M4+g8Ch4Levone6G8aPut/jzjNVE3nwjaXXQ2WOT'
    'x7NY+2VOO1VPPY7NV8p6Uav6WaI7NX80RLNYWWao7OXs2TLdUELdUcm72aH7RUU2yp5unZq/n7lmrClmqeoWpgD6FtRShdHc0wPp7nDKYsbtHfGfYgntAl'
    'NUNkSj7KJb10ycdySn6HS/rpkkdySj7BJQvpkkdzSj7JJYN0yWM5JX/AJYvpkk/nlPx7LhliScxtFCwk67KM+sJBGLU+bNCzgdkFL58CTDvwHX0c4heFa5'
    'pjOFVOJdeC41MR/PZpraJIGLIRydUEgzFvEfEgVQcXz3A9oayHmw+xeWCGJvqWklk0CUE+AjA2NJ4Njce1YJUaJmwYAFoP7KXAK7WC5yVroKKDuBO6Fr4u'
    'WVAqqLjr2CI+Qm/WQ2sdQY2QLUHLuE2gaNsK4o88J0ogaKei50Nx2jSpHTjjagMKech9nswl4CmrrCV7X9qfygF32ltx4Wic3vXHct0JPmO8i4j7YYgvrq'
    'Pue+wetxsv5oEtVqVcItzoNgJngUo4q+6EcQizKm6jvXICHLngAZz9dl+BliTEOLi+av9w2WdJHIboXFYclWUYoHCh2AHYzsK5IR6HuQG2accBb4Ar2OOC'
    'H38cvZITd7weqV74dblS3exugl1B+TgCLvXycS341MvHWr2mHiv1VeoxBOdo+ejX15ATKqbqa/UCHT3lNrsP44kg2HwGJeeq+npA2Abc+EXnI1Ks18VwWd'
    'II2AFg0xQtf2TkQhdg4KKN5DeL2spasNCR/hRhr9fIb0eSIbwqSU7hO4EJ67gzEJex0GpdqJJbqISFVulC5dxCIRaqyUKnJeFkS4kilhjW1QS51ZDv35Au'
    '5OcWWg9lqrqM21om3ghbqS4yT4PtldKgtwHLNNlWo/jPlcxXkMwHKH6Z2Y/ZlT+CdiRT4shCrnQVV7oprqSRh+6L3hWjwJ8bkE03GDYtYIECDsyEKbqVyV'
    '4xA0Xz3cYUf8DwYW6w6b4BeroBab/B7qab080Ns3XTzXZzA3Vzg+rmhmw3ffIB4W66CZ02yumm0sBB9oRR9MUR8avTqltrpYb5IGuYcAUXLF21sgv91eot'
    '+G/yM8wRgAut3+IpmnqAjg6ylYAV2yIq3yHb7EBbhtkEThjg0C6C4oqqIPEjmnEa4A5Iq4ewtgelGeTi7FZMbiSdsVFFB7Uh7HOF/aGLyR3w1TBp5pDAs1'
    'PD0AQ6gcA/4Mtz5WgDfaVqO+CXy+yFZUUVsgDrWBt6lCpz9u9g0xHdNwYPZVzB4CAB7h0ai6OdWN/bUYPm/V8XeoL9qEGloNOCf0sRdGzYlS8mN0NyDfyC'
    'sRDcWorJBU0QJEU0h4GXDPUGvFkIFOBGAhu8aagv9RH4PbdZPw1+Gs36RviJm/VR+IGlb30T/IJaUj8dfkFBqL8KfmF1XD8DfkEJqcfwCwuVeh1+X9esN+'
    'AHVlH1M+EXF3Jnwe8lzfqr4QfPof0K/MIarP4a+L2o2diM6DibUd44BxPDxMb110LetmbjXMzaEsvM8xI8n0A4qp8PU0hULwMVz2eBAfPjAbXlgZ5bIDiQ'
    'IDvBP6BejuJfiX8FqXlB/Br8+VVet7MjLtEMHUjgg/prWz2jrcVCKNfdJc8VhVJQDJ1qFJ+J/ATfxRfEvwrbMTPXNRtnQ1V47AUMIecBeB63ch0uRl6bhN'
    'dAD3ZCF89D3+nzpM/z2VBg05VUVhXp+YfQNjPzO8j/zFER9pxMFGfGr8WfBtQ+cg1bLcAoelW1EteZlUP+gRkSF4wlOrzh0SP6kIJjcqUytNw7G/XQ2WVN'
    '2fjVMHKuqpa526KHbleoXhnqBGtt4KzwWpoxZHNFaSEpgsfQFdVSfCaOtxfpZQPMRNyQy1aFV+Fwg8MtuNf86pQV6XR889pk+vJqGJ+lrDqAxcuqJcuqU4'
    'o38YapZTEqVkoR6sDY0KvZahTryoqZykKrsjA+Q1ZmLETFSti+siBTWdGqrJhbWRHRZ9jFIPJM4iYSMvDqxut2NulHIhXFZopTiz2QrNQryQJYrJI8w4KN'
    '85Kn8NxSqg4NLfaCQX7ZI5DBvN4CMuouaQjOy20+ovbfUnVhG70dyGOtIAM6/B7QEUQ21ZimaJfMZVOyzNbpxyouK2DPS+Qoh6B/DQ24KN7MiCvGo6Q+oZ'
    'Z5Nn51Lgy8jTprC2ZtORgPH2wU5QQWn30wls+vjeLT4tOw1+W8yeg0CzvnxBvgrAWpIHFFMVHqo9qVZHIE7IKfCjoodo+tApwcRCfH5Oomj9gq60PwtA6e'
    '8CQMeb8QIMDgYG6usiKUqnWNMdj50iF0LUb6wHXKy9CPJh5BcRiNStOqsGwYRmkWr+eOAdNAIyKdBq/WuIiqQJEMrNTp1fCeoDy/apQpeUAKdQRWqEC1iV'
    'mvAL6Ky1qfAg2rSNjnnGZ9GDlkhNF1Dp4QsjLY0KnMnT6AXMUdxaGpSfRAHEcor5lEcvjwuGoqWXVNHUyY58TD6MAQKx3G4gKl9khOwO6OEC4Q9nMAsuGD'
    'LDoEcYGAfXpkjN3EHruvGm1gzdCFLQdVjcPAWYqvACe1jE7Ew2v44E7Ev1T3h4A2DeS9uEhjD8mvX4kJfHuBfnueZI5VGswi8m05LutvISdTPsI2mg04Ug'
    'qnsnBVDntNFWOeVvbvuIimb/QfRnYqkqUavcZxH4YtGD8tiVFppvDamCk8baag8/h4JFnZK7we7BWFlL3Ck/aKgI41g/m5iBs0dxFK4bZitbIKjAGjmLJe'
    'FGkBVVQLqKJcQMX+TtIkYaEOslVKffiWtz9gHRWYdRSenm54uVYNz7JqeGTVKMFvjKscD60auBMDVo0KWsPHYRHgoVVjyKwuh41Vo2asGquMVWO1sWqsMV'
    'aNtcaqsc5YNdYbq8YGs2oNjFVjhNzb66cleAIZhKq2asAQBfMFWjVGLatGQKvbTeRyhOjZAOdCaMtpCHu9Xn67MWPV8GChiPxfxULrdKFKbiFyk16rC5Vz'
    'C6WMKKO2VUOVSFlQNmasGlQIuWK8cTqy72jWmrIxY+HgD0Ylk1H50yy7ysaMsYOLb4Lx79Gc49lWgDDHCuBJRj2dpueNGRMAfQGNaBMA1Yoba8zBnsXBox'
    'YHk5/eKHmV8cj16PxIAUwDAZos8ZimZukibZtKCwhSv4MFZFOKl2BAMufYPBJC90PaSrX77uX0PTSDdBy6jggYzSCAPgP0awSEhIBQISC0ELDRFgYWMjaS'
    'NTbeqJER0PEjRoaHyPDykKHsJAHZSX5oPCJxy7bCj290LnTpTK2n7B1kbRpp4guHbJv6UW2oumAKkBM2rPKlQgArfFUOFu/q8QtCl9wn9OdHTJ2HzeOD5v'
    'F18kngyh+2946ViLgkDeCNN2Iea+YRpMAbT8AvO+/wFCvY5ciRO/7K7Z3RAJDPlA0eXiyZ5xq7uVI6Uj6GoKpuxVKy6m1OhallhXyJfhkWxHRptzctdnvs'
    '+EbeYvSJap2/n8GjXkC3+k6ITfAOoBEGc5r6TJ320F/GPfvY2fkZ5FCIQaSTZNZ9QScLNOvoJInHZ3WSVhfP6CStXJ7WSVoVHdPJMrul1umMIapwOGFXk5'
    'kn8RjE61znjTMze8/YDfL+UjgVFdVrUKQWD6H5VfkXYDXTr3dRuGxu0qunc16h7acG70KweaGeVk2eoYUYfFCiIlXp8AoZZZmx53/JjFBm7FcZRZlxTGUE'
    'MuOmp2VGQWbsUxm+zDiiMjzMAI9FAAtOfHl47IV9aOFdLZn5gnKfWKV7MSydaLnAF7OdHJY+tPB6FZ5KM/mbQTGET+A8dI37zl61UNClEgJHM9r+4CdCAx'
    '+YE5OyNZqzHnxx1pGyxq57w+2dKWvvBG1Sjvbhjq57trvYcPst/F7dxoZ7dxsb7s1tDF22hnt32Rru3WVruDeXLXTBGu7NBQtdqoa7dKlCfwkSXFJE1W4j'
    'aoroT0TWH56M/7YXEB3dKbk+hJjCPz9iUS4dVT3pqErnECgf420k/uUUU4Z8gATGQlA+Kuj/48r8YbsqDM6BPlvkxoHfgCU6+k6o3VeVJ4mgmhIZ1YEaVJ'
    'PC62ingKdiZscItgYovAtMjcWJRhGZE/R/OFYIxyl1IpholIjHb8S4GlCRmscEWrXh3AKFY0juFHr6gWGGX4JjLseC4QKbmqlththBnxF0KMWX1phpP2Kg'
    'HPjJBBblIAcM7nrNazYn1GFIs/A9X4W62CPdeTgkm3q8w+TulXNuxujsKaOzEwQBnVkIIp5r6VCoQP8C0pOrTpYmR6UXlMU1h3VhPAxI1jh2vTuBcZFoxY'
    'URR5TnkyfPVWQd5FrdtcjxDasOzAkNVzuFsd8W7u6lHMLanI6wTGqehs2XRhuXbItZ1y3wUQss66KrDo3gsiPnwIgyEHm2B1mbox2W6TFzlgL6qk5TQJUX'
    '4a2CAfuJaS+xAL3EMLuRyi4oPzOMW0HueEozEy2dE8a9T0Ajil2wg0L6MGlPOaG7KKSrX7vu6YMutr9fG3c59JfGagtISLSVVUjeBNKr0E2KmsyhdtQr8b'
    '4Vj40YB3kkn0PrGYd4xENcikM4q8ZqL6jv9BTdSuJQDbaGdA4DH4aG4Cisoqk/wzjleODKscrHXAzvsk0XU6FP2Ktud5PPXOkPKf/JEzA7we9TJzBkxNKA'
    '6aiE6XtLCKYnJEx/t4RgOiJh+tslBNN3JEzfXUIwPSZhenwJwfSohOl/LiGYDkuYvr2EYHpEwvStJQTTwxKmby4hmB6SMH1jCcH0oITp60sIpgckTP9jCc'
    'F0SMJ0/xKC6asSpq8tIZgOSJgOpmH6IwrBzoCoSjGEucDDc6YGA6qrQEVf0TEIWp6B0c2F0VMw8s5gC4zqYUQD9hEZG94ARVHGjvw1mum6AMztDjB3NsCg'
    'WWqzicfiNXT3ehptuAfiqG0jBhVDTsO6gwJqW+cVtsvDHy+Dl90LdJaCgZfvN2GY8rvVydhN6DJOcRdcCosF3/2S66Pg4/Rilu9pSaw+/hk2WHvPDEWBRX'
    '3cVC+sBGrnAk5Xtetb555RI3xaqHYDNqVa112OpedeM/nQbj4xpYr81Pr23fJb+hKtDAgfn69yk5fElVWO/amqevL3m/whbufL3lDpyF40uKcG9dwB9ZYx'
    '9fwB9ZYx9cIB9ZYx9WoD6i1j6sUrnXpfWcnUgwiiA/ItX/LNTK908h1eyeSDEEfzJN9cSdcF2ThsQpZ4vMnLH2aoOqAotjOg6Mqi6C8GFF1hFP2XAUVXGE'
    'V/MqDoCqPoUwOKrjCK3jeg6AqjKF5CcMpR9GlX+C37ow29QwqdxRBSEJ3wsEpDhWY/1MM92YvFo/Z2ag2dNckTlNEF/sCMJ9EFCzhIQvAf5lDxjCchWcBT'
    'kdoUmdp971osIFIsICh8oK4evQhVIpJAywvwECPscysbuQhwlsqo4MWP1POmDC2p0Os1ZVzJAZbbYdkdYHkRsOwPsLwIWA4HWF4ELNcGWF4ELMcLgOUfDr'
    'CcwTIcpR8w84Kj+YB1w3XfsPy/BlhuUZgHSF4EfXmA5EVQlwdIXgRteYDkRVCWB0heBF15oMMthqo8wPLCa8oYn7HPWL7FXambBbmmdLshiNFFzcdw4zmw'
    '0dn4LdrgvylEIfeYFF5uNiIZKA0FnbO/YTfGp7YvLPEJEvkFRoEAbF1ON9S4O/Dqo06sEnEpjLHtZHcGvHbdEXZ3BHfnT1zrJJqiMH9BQTYaog19uxgUGi'
    'Qmc+7YoOBUTsexka6m8xBx7CGiE1FuxIBcaosJFCJIbdpxeZdrqK2QpI/rEYLSwwGDTAg8ezaugnw4fJ0RJuly2RF5WWwLizhZFnFSLOL0wiJiFhbpieMv'
    'o+sebTnLEbCytcQiXU8ak08VVq4oQTwdSU8lrf1zl7OolEcfkTXELH3t3NPF8/ElAQFF8Trr7jddndZNVymEJAqApXOFbfQp0kjaS9JWQYHAefPnCY/opL'
    'GEtRrOgEDMHr3uXIvXljMc5gzViLAS3YkUCiWMsg+FgUdXVkffbzeJ2ghr2jMq3fzttkpNNys13SUysc7WxeLy7+Jx0To5picKjGu1pPvr9tLf9/uzH0Sv'
    'yWhLKTEo5jC4SdsR+QIfswnCDgKfv+8s8IUt8EU7ge/kdzFX4Is2At/pWuA7LQLfyRf4CG/spAU+FW3MyctGV9e1wH8yT6NZSNXZzVGdO3NBqhrRVnV2bd'
    'XZtVVnN8rvYHEFrQ3kNCh1m7P5MtkjOZaBFHEdZSXI9N1pp+I4Fsc7+SqOk6/iOJLj4eYkqeI4GRVHUJ1tON5pw/G6uvzlUfQLEu9ZxV9KFx70BQiYsc4g'
    'ENY7E6jXvGFcyvlECojNVSdnZSw6roxZjsJof8N8hL28sFbCsW6X9A2Tfd3mbM6f/qKXVmjnu+l7Pwl/2ZLsvNO+8y+v1M5f1k3vX5x/709Kf5UkbNNjTZ'
    'D2PX9mmfa8g/aegxLs/1eKfejpLDzumZ77qZ6TvuK19Nzvquc+91wklp4GkaIQNFgS1OkiDN1duBmeNdDncbnwvFCqSatC6kVpnSUWLQqpLNKqkHoRfbmj'
    '6trdjGUIYpylXa2XOnwVR84sTbXkGCKkKnMf3VPT0gCp8Oqbb1x/HeeqK1P8qmj9Qu/JLAli7dbE+t3xbonlzk4stx2xXEUs0Y5YogtiuW2IJToTS3QmVu'
    'sXbQTVu/w5DV+vk6ByO3KAK+MH94sDPMUBrj1cJ3mBgZePDHhgFh64wV+xxvS71R3PU2Qx1Gm4Qwtu6YT5C7ceZrVIiKVlkZiTCdqySOSe+3nZW5o7kUw8'
    'L0Wj2MunZcusICebXBHgdS0CvBYR4M0uAry0CPDYPt+LCPA6iwAvVwR4HUSA114E3Odr6p8y2w2S6yR7na3Ttmzw2mxP5aHGQoxoixhUodvwnzs7/3Htfj'
    '4X+nrvSrEfN5diwZ4YMBXGJo+BjPh4M23rdrkvDvixBiy1m97dtYLHStT6ySXjKML99GLBEJEsy36kXp/rnI12LP3ele/Vx+doCUUXkbp8jaMwXAGBo9Ru'
    '+yiUmpkeT9WgY8uaMLszSl7LeLnTMuRrjjHsbUJM59Tj6FCyCl2QQRY61MX6UWPY9xqL3df4UROnmGriD9Aqq0Pq2sGFabKjpshCCrjvwGBEMViQnmM4Yt'
    'ziMEjH43B5FnxUMyVwDcsDfiIRk8CA0W/pTreFMGhaThU2iG373UWl4UJUWuy50j/yl6oSkJHDRu23hwoY3fXyInfOd7ue892WOd+dfc5303O+nM56Eblu'
    '5znfzZ3z3Q5zvtvequPYqNMbVGMZlwyUyGdH/335MYbaS5H9m54cH/DGgvDGC7arykKGn2+4mXlCqgWinVogEnbAS6sFjvXele+NWuBJ/zhSC7yMWiBILR'
    'CcP4pTB6oFIqUWSA89UgeEARjRYesFmW78GFitNsFzXFeXAW1W14bBAu+IMLb4tTL7CXmxZvS/dVmQL8Gka62jj7lZ34Rz2R9a+T8LcthruBYZx6CD0gfa'
    'qMjn4g4oeRLHjnTSaKLfouKy9u7F8n5tcZlc+CqJcLmtVsfbq24kL1eWWWcNwa3ROEqSw49TDZug9RupSvoXSiAAMd+6SW0NRxZWdAIE21nmDSdgpCv8d4'
    '0ji55uWxzxuUR0w14BOHI0jv6sXziifc8ViKC9/RpoUu6tvGHWRwydvTIx1MdBdvaKHGTT88SPVg46n4gxeCNnVgPAjOgXAJfNEYK3dgGA3TZBow40YbUO'
    'V6vqa9h+H/lLyXOzu+W0wm5T+I0t+lBMulDaJoAq1Va+eLu1ih8VcyyYKyYSGcSWa/Ef050DG6nApb+fsj1mXcn8Lnrp0bmxtIOgL22Ov5TH2GZ1E+RabP'
    '9Av7Wvru0f6Br/QKTONKrKuM8IZ+qe6Hw4QKzAwwFEYVxz/R32vbXLCd14z0TJJ7WwzMxOuyWt326Xky37cm/K9N7TfoO+3uDU5mWoLdU5up6XsWH6r3us'
    'q+joPQ3nCon6QOJwF55m3D6By83P+Ys30J2cge52sSPhzrYj4do7Em5qR2LFD3CXDrJho+AGpEZ4Lh8YK8T5dL8yzkFjDdB8HrNsEHDN81XG0it5BUsqhh'
    'nMDCtmZhCDmWEwM7SdGU4MZoblPzOojb8JXIB0mBv0hrJanMQuTBINv4lzisML5KOpaQIK7eg0UagXsZgE1PuTDdo0SIbZ0/Wc7AoFouwj404mpV0QwgaX'
    'K9GfFgYzzQpSUVIsaGkizKKz6iLAJHWfdxOApQ6C5CQrr6gzjyUzMxDDC6MJWM4ohs8C3vDpwPydWNiTbBkTn04k4STy5wf8nEPFK8jRj5BmbS615VI5J7'
    'edJLvmUid9lI55X3GpM2uPvc4HzSSXOjaXOukeF2WPuziFipybnjD/1NrVDZrW7LUMnCD7cyyz2LQOBLYyjGQXJ+Xt1npGz+hUHc/pee3O6dlOXSLfqQuG'
    'tD6tZzt1CenU5bVDhdfhbjJdaRunrn3uqRBlY5al5xblSDeGmsWjtrS3vVBJ8EfPiqXuJzH7dr/qrUj3VpjeCtnbe0+RcD/mCG+uA1oae6Jb7H10JUUDms'
    'twctIocmwnXEbRf0h7lbaGZWvbhOim+vf7K1u+HVvBUYQshpN+ztDaMfZSypPTHQ42KuH99VMx5o45/tLFwHW6Hbgz7vIJyTOXuXF2TWA2DBRXPAbe7y7T'
    'gD4Loxre454q8X7M1GOJ5iPzEs0f908dTfNY+wNHxRWrVcu5u5P23OHwh1gZy6+wt+XXYHmextjsMvjfzR58NF1zV8uIZc51xQHX9ch1xd64bi6r2GL37P'
    'ePrgjas58mgearlAbOp2UabSPN+LzbUjAhZjybMXsK3VBQ0XWMD+hIChq5gYQAea0xRTwCyDrC4km4+MiGb8PldIbLnr8iLqzBUw6wYFfhcx72qYsLzKk7'
    'VQUiGm0vic3v+oM3ZA826gOIZifxKdxfzD/caDwtnbbOkxdZRfJ2KdvWPYjHDl+Mr6x47OODeOyd4rGPD+KxZzh+rvHYxwfx2FdePPbxQTz2QTz2OcRjH1'
    '/58djHV3489vFTLB77+CAe+/ggHvsgHvupEY99fBCP3V78/+kKD/oIJ07rlu83qU064iPJCev0kb0ZlaPut7pCOm0kotMumExb/nBb+MPN5w+BBHXT/GGi'
    'yHTNH66WiE5OBBh3qYeC0rQVbWgrJG2Fdt2Oc4LWtIQLyg0NtHALGlv9yV/XzGWao2azoYFkA6x72aGBRLvQQG6O4DAT4xOnaqhI5DpP297ZgVzHiaRxZh'
    '0YsKz1eRFmvV6iSHodokg6XUeRdNpEkXTyHY49Hcc4HUXS6TWKpGM5HHu5kYiN0Pm/0yp41ppnyfS0Lp8j23MogTIP277JH9z2mr5TVwf2Z6eWy6tOknfB'
    'a0P0Hg9EpOKBiHnGAxEcD0T0Hg8kT5RFH+Xo56nAGK4VGCO1FyyHpsUmgMbZ2EKFILYPZQrFHG73zOGnFSlb+OHLfqwXTSOkHshEZDrQFYss45AxuSzyNh'
    'OzVAFBYums2XcdQtZy6cCRZSufR43FvteoYJzuO4yZGle2r7WkyJFT70x6ypIyG8eYmf49/tINN28J+ZaoooMIoq0RRHvnAyNfv34KriZkJItBbPnW2PLz'
    'ESnzmLOC/Hl1hc9Z04M5a6XMWdODOWswZy30nDU9mLOW4JyVWWcNnDrhi8mV5dQ5OXDq7OTUOTlw6sxw/FydOicHTp0rz6lzcuDUOXDqnINT5+TKd+qcXP'
    'lOnZOnmFPn5MCpc3Lg1Dlw6jw1nDonB06dtlMnXOLsr/SbvMftGL5whecJefqkg5+Vbc1u51QlZouKPdut8C2GUMuFKmMBTcSOOdwFP6v31M+9peuyqSln'
    'Ua3tpd5ovHZs47XT5grvuV7f3dPV3XMh2WLe3f0lX5//P/Xu7rakgWPx1dm5d3e7nW3V3YfO97oKne9lQucXWtmvYIfO9zKh83VsWcHDqQ3v+fm8Z+rs05'
    'XdqQuVAdcpW9HrTWCE1JRrzOEBy678iavl8+L8Pg+yn4fz+7zY0+elnlo/33yWuaU7v/wdp9TJDTVrkGXWTV7BaOav4GQADDg4v9F+dP/Jsjm/oSgscig8'
    'OMWxQKc4jg1OcRj9AXmZ7qRK8d7gLMe8znK8fe5nOfRKgaR+R4qoMx3fG5zpsCMrSoeg/ADQ0krWwRa0UL5B7DaR6xTkzGVFrKuLVM+ox7Nck5pzbIFwaM'
    'tJiUfFzP9VZNkrdYOq9nx3Y1f6ZPCtHDlXu3qpq12597Pd6+q1udf1NqFVQbxgns6ocHvQulw5y2nIuh4Z71Gt0x020E+c9q13xJqyAILWNFeNlJt8fz3O'
    '0rQ1LviiJX2fsoLq20JboQxUDSEdq7MB0Rqe3G7HVmn8Q8AyqtQjzxajCh5wzD1MeZYgvJApmUERjlfNnm3A9uRsTITgVtQdhOTVA7dguKPUJXl3lCev1d'
    'FduslbPJ17ka8Wmy0CuHXRlkt0ZJ5qajGueT1PHTeHdK27twRuLoKMmqQLtMaRZnR+L/eOLbTyInXlHVuH3GUZbNNMcTSIDNMbLAopMdJYTEXgTGHRQ/O3'
    'h1hEFM2CRQ9vnDJYvM1b5I0Qp91GiDPPjRDH3idw7H2Ctrwt2lLFbeXtXqmCHA2ygKgyK2+7aar86yl0I4ixLvH0kDMg2AQS5+nh5hR27oBwuhkQjo36L4'
    'mcjeJ2QVot2AVD784HbuQCZhl0ZpuVZVJwHwoGPlrL+U5PSxvPnVc7zaAOz6CzsoyTmkHtiTrvlphWT4GVaiwz1pCPeifVEcxraw2h4eXNdXh5tjXEs60h'
    'XmRvkHQloF32f5+foPO0oPN6FHRHVs6NMktMFzyycm6qWWKY/eEKvQFniaH5n06ak5/IcfLr1bDnthr2TPWWk59o0RjktkR3GgOfk5jTmns2jaHVmXxJWR'
    'bnctzQsizmaww/ChZ5AX0qXUi0FIwF0pTcxiSgrrdaDLPAqe3S+GvmhGTL2tzyzpDzjb0B9SG345I+s8uTWuksCXTOaaWTj04jtx7M7JO1DQvE3DU8bvY2'
    'yPg/PP4biTeVYlfDo9JKDBeNA3T4BGCWphrOWxveROyMgUJTROb2RtFuNQVqgwdbe0XY2ptAw/2Mf+Uof/TWSRx2ujya+tUn+gOPPxkffNLPTxyz36J2V5'
    'PSLisT7o+njZdzojf16D7mTwFf+7smUm5jH19Eh+WTt6/S6lomjT1jtuqWOFcpB1ncP9RbhCgQYM44gOrxVdBZUWeTIc4hqNrbDpHW/ljKdc7NeJNlz4F6'
    'WuFLD+0knEQN+/tLftOlFcVyUWKjWGgU0wa5sFGMGDiAJjVGsYtR+iwUGw90g2KRQrHIoDh7laWjJ/VcFH9+FhPUylOyWknmto6KTiRzs6OCli0dR0Vnko'
    'mWUdGRZP/NW5HbNV0NJUfThbwdnNahJMxQcmYdSp0dfVtOrWvTYC5d/qfIRvVsVfwyfCfsvnm6bx7FPEnznIC++apvgiWn7ps5m2T65qX65rUoqrKYj0hq'
    '36kngxyHvcFGzzLRBOR+gdnssfnNt+d7xQ3Mg9bsL+zZ3+t69rdsOXl8NdgCkgujvzm1t4DyhKLXi9BHnrSY1ONdR82kXmSk4YII/Z8vy/2hZa+2/nxZbh'
    '4te7S/y1v2O0tLjwZubzS4uZCjZq7EbSdpu7T1F6cX/cUhndkxOnNaf8nTmS39xeldfzkVN6ROBItsPxhsSC26rSS7KbUghpIshu1Nrc4GkVN7o+rDJvAm'
    '3arAXlNYwpx5CJrWALH2nlbotpNBzl50r7WYwmwL/DEebsfpW/MyHUrjkZDsnVauJKn5XK6Lk6HxpKSPSSIzhuNGJcEZPvk9/j6yeTkXwj8zUTXbkc+azt'
    'suh3uTL7goteSLoyd0Z87yxWmVL6YVYSWirlZhBkFbnOxW9S9wI8jPL31uS2l/om3hD1pDh4dIx8PbKypyVe7ZyScthNjqpUtGY7Jmsr04hTQ3L1aK042G'
    'MycLjW2M7p+hhprNnn52TKBvp7tA352NPV0wnD15rVSGE3nn22bbypChUrIbGUIlG24Oa4pOrNnxYP6cprcUH/RNBWjHmiKXNUUH1hT9G/rhYOjPeegXB3'
    'NN7wxXHDBcTwzXjQNbmOvAdiXGFep8bjFl4iOVdSea5W13HWgl+oJlpZ19vsuLX+G1HQddxq/w5hG/Agx7HeNXeO3o7nWIX6ErbTMufpQzLlq2E3BcxCpU'
    '3ezKmOhmu2yBbl2ZS4CFft+6ku9K3RHRxQGi+4XoF9xWJS811lu2DAZYnyvW3VyFIxwoHE5qMgo7TUbFwWSUh7PiYALvCmcfm8Xm6GRsjpcpo+MxRxodRb'
    'dGx8syVsegW6vje92VHcuxWzfk6GtiKccu7tgJzz5xcirczNSTK230olg5XrK98XQ3K78gd+W3XEZD2Gk0nEqyrbgSZFuxEzX3noJ3JfXkphh9d/nckNTb'
    'tPbd5XMvUm8de3qZ3obU2zR0KsnhsBMiOoiw4ikjwsJOIuw7i3gc02t3CMOb6yEMz2YVz2YVL5rP1Yde1yYXr8Xk4nW4+tBLm1y8eV592OGKkMHknX+Hg+'
    'H8jwin9sk9MxT7YWbmAIjd2+6hEA9vnJF/4kL3RpnlXOi+/Nf68QXz+Kx5fFo+vgu/jS90b+Zvk2PP3o6dPHwMD2NfCu3fLl9Akx+hx70yA85q1/4OQdoY'
    'zQzhFS9yG30h/wNazzy/uzn0bxzhen4hKIalclQ5//zzq0PDtVWr16xdd/768/Fvw8hpG0c3nf6qM+J648yzXv0rr9l89jmvPd/8nbvlvPPlrXTHCRPhFD'
    '4/h88T4KB4MT8mTu2j2EVcEhHGKudFWO6H+AwLzy2U+nuZOpdSP5Kp11LqGZk6h1L/IFNnU+ofZWozpX4sU6+h1LMy9SuRhgtSr440xJA6i1I/kakzZX+e'
    'l8GzZzDKMCUqDfJjxpe3EvHgwH1xe7WOGf9k9f5n9FyDiOaQ+CmhAo99b2YeaHhXK3vwFudFdrNOXBUb+nxBfAaWNgGBypnnJC/5aIH2D8IJQmhofLSJNR'
    'L36tW7XTLzlmhOEajhtzZe97Gpf6YuF+idj+/gyacQ6IWDGDLaiyyQ4oICiMeoLCgDVuP8nV9Y7r/WxlniyVDU0Hd6jYBscX5uARIyKqBmsAn4EwYP9Flr'
    'Np02iL2rMajBT3UUzxpsiP5Mp3B7lChUqUeaKICyONK0g9QZkaYepF5lASkqp0cGTlHZRKl/lqlRSv2LTG2MNGEhdVqGZc7YXh3RZNJVNnAXviEOxsJmih'
    'Bk86gGouFPdMNohabhtODqLBsALo454/A/gKHJwscsLiP6EHIP1uUNFJSSPspA0jjoEsunRbLGhC80wq9eMBH5IVrIBJX+uSzdVbERQuy/SsRuoNRLMrWe'
    'Ur+QqXWUelmm1lLqlzK1hlKvyNRqSp2QqVWUmrmHUzVKXS9Tw5R6l0wNUeoGmapS6kaZqlDq3TIVUeo9MlWm1HtlqqSZ46Z7KJ59mJCGTCkQPFAkpA/+QH'
    '5QpNT7ZCqg1B/KVIFSN8uUT6n3y5RHqQ9QtQ86yQs/IJXoylFpWdQZVXxNmQqwL95zHwImah/mWfM8sQ9zGjh/3ae4iqgvmgeT2jsv5vc06luqFVK07rnH'
    'Eq2UiNhfK7o+EJVpFo2yZfrgM/ic4B4Cpj5HKY9StX/cQyoCTfaYz9Bs5QSaM8fQu/cK3giQc9/1f154K2Ww9pjM/HnhHaAGzXzv93aCLbHusMS6ZdMVJC'
    '33bHoH6o7/Ub+jt7/+FqqBjabJJe+A7rxJluBR/DHCDz79OcFb3on7GlihcxWN6r26wEdVAQD14h0NHx3v3gQWQ6gIkoXReoDq8BbnDv3Fx3WVBSz8/3Lh'
    'DTsa7mi9AE3A1zCkRutFLHwXocKjq2mb9RCz/kJ+j893Uq11Qu2nKB8ePq0aSJ4davLdJ9ytT2gYPqmhdhm7gApPqRcRbp28CogBImcqObx2vEpXJKAuuS'
    'k5HZQ9b3yUOeKMOl9r8eYqFU7wupEkuqoB0FMAlDE48uXBHWdALAcHUxzS3lLx6m3cMUJp+R2oWvyFTBeS8tsb/jaJJScOMB1uk4Rw4iKWL22TeIdWDmCB'
    '8jbZJVTnn3be2fAoO9omkcFXIJR3jm1jlGFDILYo4w7VEkBHGR9TTcUlztir2orLnPEJ1RZMQpRBuI+il9bL/ay+KHowrH4Cil5iKXpn4l9UYVXvTP4DjW'
    '896nqcGj2TVL4zzR9of/KgCqlswzLx93biR3biGTvxDzJhlOKGq1U8mL+aWvuDGaep1b3E5cQP5d0dpLHH7lidQxxdCqqEdyntD6IsgXTswrBOaUENvF6C'
    'loaACWlPQDcBevIprCULjG2sRcYU6YHmPZxXJ2I11VIXJmIxVfu4XD4oFRHvIpQKoqXeq67/2MbDs3biOTtx3E78RN4Z4rBKuM25hWtURE3pDxam1ExvY9'
    'NG84RG5kSTry8Z8oTrkJYX6lYg4doJ304IKxEbVcDoNwLc/2+1S/xTtoSbLfGzbAk/W+IFRojRjQQrzJLDj+FlkHBtCBva4u1Vl2v7kIQIb4qkZygL+o48'
    '8Z54VHBWjSp2DtDAR5W77ug5rE3lwlQutHqHyp13kO4ngVpipxtFTt0Bo7W57lSvyEZkmEXkz+eDSHT4ziDS6QWRRpPthFF3NozO0oqeq0K52AmnDvLcpl'
    'R5mrDDKdZvONOhAzMQO60fWK9lsf7P9uD+F5VQxUfGk5Ht1Rq/fVGNBYkC9dW/2lW8ZCd+YSdethO/tBOvcMVaYzaqtGe0Y1ctS9/LzE0YpPv6vImD8mrG'
    'iYM78XadmZlrx+UJYn6vXsNbOsAJyp1SZAmA6+WjSEYAazfeY2P0hntsjL7L7vgJ1QmEEzNm7pEdYaUdGO98tSbIgZ5XlAhXQ+mSv5A8o5cIycgUCPaJBs'
    'UiOdhw3g4n1J2dY/oY6rsldJ7phJfqhJfqhGc6AZ2decVjPEm9iGHxSGFy5EK4LURkPXsH/Hg54Fg4dbrDaZYqgl69x0b3e7Xpi5GKrHixahImN25yGEZQ'
    '7dk/mFFw/IFdxfvsxB/aiZvtxPvNnIYTHa8veGyqi7IQ1j2yabAyyKUFjw5aHciqPqCqspcNmDpfLlZoD2d7ldExPC4rUl98gWqtbM+2aZdN9FJDriygG1'
    'UtaqooMAWtJmwThlTs655aPAEuhdQD5bqFDcLelVWmx5uasnr1hSqmbinjRQ0YnuqO7h6YvWOzOFJLpctIhkNgT15maJso1whzf6alTP/s2tlojZtZw+oA'
    'gFA9/JxemeV0MlMngummP3RTH6ZLp6lxnqZltk+kz5ml5zDT4PebQ2VHyD9HSFb5ggRMSA5KcVYU3Soo2qUxwNJgAvs42rP3gh69SnjpP9ehpTLojIeFnA'
    'ZpACRrp+Q6Wq7QOUOYRTpl2MoqeeC+YXwibbOJrp8LTH2CZ2bmEoAnWuPU7iQa0YIeCXxFdM0CGM072MZrn8Cf6MsSGdK8/zBzH/AyPaktn6OYYK2GM/Zj'
    'xpAHiyC0i9Q+tof3aeDxz6XYgcc7qAV5QZ80cgjaCX5MDjtcu2irhwSB2qLhdFQu6ETyhnH9TZ24Hk0b7w7dddNiN9KPxdsJYMKPPXuf6vmd5vEu83jHs/'
    'exxrbZvVfyf2ZroYH2FVoHOWMYcBSXQJEcFQ13K39mdiT8Bt4nSUspvn56L7eAZ7u5IgwXi6EHVEUuIfhebUTQ3xIKwq3uvmfvUzPBR5/VglWh5gxywtzM'
    '/UNz72buX72Aj9S/ekAGE3okiwXBxJYKqpHtO9RO3fOsBRCBUi9lcYJqQb2skVYHuwQYAYbp7kBYs08m07AK98anIFB3A+Pg4zpxGG0okLtjFC2RIvk+Ub'
    'pRQYe+6mR9iIZeEUmJmjK/HMaXNVh9NVYlzz+5hzkDor41VrOVorHmysZaEMRD0LqYamI/6+vi1XLgxaEM4tCMi2Non6BugzvqOiqOwXyHxupBFNc+U18P'
    'Xw7p6+lfcdizdchDaVDEftWL7P4uJuQpTA5qeJk8L1V3lA4S0So5jtjGCz9YB6yqQc1wFcmJ8SNF9JI6S56EONeEUF1cnKiH8RCa84ckTCeQfSKLDbCDqk'
    '/AOZJPQGGsF91L33hwZu/MzJ44Xn/TG8UNvwkArY7XIFyVuEr3OkJVQvYEMJi4IGOHyHV3OF4FupFBNxYl63FcbcKSfh1Yf8TUBFjBytiJchJur6pRfYRG'
    'EPMzPceuGdNxoHcN6R2N4iNqIlPczGPqqPw4ll329fCNi3pQxwU9kuNAjuQo+qdV3moQA4VpLQhIDF5wofcglyWhWrvQOyCFAIqJHxiB8Kx5fMY8Pr3gYu'
    'L78xYTzxsxcay9mDhgxvvTSmJsYQSwxHhWSYzNjACWGN83EuMYiwksQE3WS60So5wrMSIjMSrQQx/nWVDfq8SFfuJiqjEET0P0hNoQDO3qdh7PyKLDMeqC'
    'iZf4+OJyMHGSNhIPXU7RL2rc40MIFue5dXJFetDkwLc0tcmc0XoNBEB9FVRTw0ZX44iuwXZdfVWMkie591k235Io8EEp2uwCQ+AYvg5y49UoBlYjjfAr3J'
    'FfhV9drb6glqHE2a5TXwOD0EkOcU5N10OgNOM1F0KqBmkiUVO/vhrN1ldvl2wwtNU9LAkNj4qJVafRr/cxk0eNN1bDODN51FpjFQwyyXFDjFPCHqCyKtEG'
    'sGpcryJcz4Koh+eHqCMtiHosi6ijGUQd7oSoqkQUwFuNh1P8QRVznuSPIyZH8sdRmSO7XW3tdnWO3a4uaLeHTbeHcrs91NLtoZZuDy27buthIYAdK9gICZ'
    'WC1CdA46gppWIt6hCrUalYl1YqhqVSsf7Kxgaa/oFvjCpRGFPaBKoS35eNVaN49Wfqa6Dw6hbtYbWHWgJrD4WM9lDCqkqXyUM7emkbuyz8cxWGihL/Zakw'
    'gCmkXsLeSqWhgErDalQaVmeVBk9OCqw0fF8+luSsgUpDAQgldbIR6dKglYg1SokYjtejEjGCvVFKxDB1aANx1XC8mpSItaAnDGeViCLCCMAVSf2KqxOw71'
    'bDmsbj6uREUsDLslchslYD8lbFyD2wvxNMAv8h72j641QxhbrIEDBaRKpUqxbiWFqItbKAb4NdycvgWbL3kKkOUQUt7L1XZiFrhbu0vnJUL4OOGn1FKTG2'
    'vqPbUWf3etJ3sDtG5ylotQTVn6eNovOs0oSkhhJFB0731oLOU7F0ng+AkvO8uNDb/xwrPTdD+jCk98n0+yC9D9J3yvRNkN4D6b0yjZ5hzzsXerfL9I34Pa'
    'T3yLTUqW56LqVTzTxndKoPHdfGpD3HtSK11zx+xDzebh5vO77Qmtatx+erad1xXGtatxxvq2kRMnhBRp1i9Yq6ygsywhCqV5sZLahebWa0wJIL9/HpsUy2'
    'bHokawI1yfoXAYK6VFb/qubqX0NG/xqOfZLEsGobx/mBZOUwnECEn027GqtQ9fLj2vb6ala9VoMOUFPqALyACWI1Syyf55g1jIIbsdOc56JY3OzeZHI8zr'
    'nZ5Pics8fkFDjnNpMTcM7tJqfIOR8xOSHn7DU5Jc65w+SUOedOkxNxzl0mp8I5+0xOlXPuNjlDnLPf5AwnNJveK3NG62uieE19LaBnDc6dAsX8mmTTeH0t'
    '/ICcebnz3MnTDM2da3juXJuaOwmjUALnznVkR7qRc9boegjFzXgdzp1r0ND0XIe5E8TLgee0pFFjWBETVcpDJo8aR6PNgyaPWmusBSuRySOSNtbDtGzyiK'
    'iNDaCimjwia2MERKPJI8I2TgO5aPKItI2NW91jJo+I2xgF6WjyiLwNcH59xuQRgRung+g0eUTixqtgAjR5ROTGGVvdF0wekbkRb3VfNHlE6EZ9q/vycyxK'
    'fB4bNApgSNQk+wNtapLvYUasSYaP1/MjcHq8gR+BxWFOrUnejk/jR2DqeCM/AjfHo/wIbBxv4kfg3/h0fgTGjV/Fj8Cx8Rn8CKwax/wIPBrXadzOwpzUub'
    'kz54MtzHkoy5wPZ5jzQCfmrEnmREU0XpWSNVQx50lZ86DJkbLmYZMjZc1hkyNlzWMmR8qaIyZHypqjJkfKmmMmR8qap02OlDXPmBwpa541OVLWPG9ypKx5'
    'weRIWfOiyZGy5mWZI8lZayVnbY7krC0oOVcZcvq55PRbyOm3kNNvIaffQk6/hZx+Czn9FnL6LeT0W8jpt5DTbyGn30JOv4Wcfgs5/eVGzvpIavoAIIf10o'
    'tNuTVceq1VS6+NuNLCfjRG00uvDaDH49Jr05WN02jttD7eoJZesAgwS69I6m/ANuuhj5+pr4PCa1qWXmuspVfWcFvBqiq9Lb2GlT5YtZZeFexthCsQstci'
    'ymF1syZn6XWLVBg19GCHlWok2WtBhsql1+nZpdc6tfTaEG/Cpdfp9tJrA3XoNBoxG+I1tPTaCBPFhuzSqySXXiVeKK7nhSJyh7h8FOam9RCRuJnsU980gZ'
    'Ij2O+RxEdSg5oI986twgUb1DCJW4TAVZozQGf0YUFWQJ2SjNaNoe4XZAW9IHvMVKcWZA+rBRnkDcliR6289TLvaWvhNjLvhRtt8MMym8CYOc57obwgJKt3'
    'Kr9llYdrkLx1npBQAMXK4CvX4OpruC9+NY4a3lKJ20NFywFJ0vn175aWmroFns7X4+mqCD1T1Fo10Es4NMrfdlyb6uUiMA71yg9tDnLlF5fl0jCKHg5p3z'
    'GG1h9U23ygdiq/UJAw/Ii7m4+ZAveaAvvv0UtIBvpS3MmCIc6LevyQfEea6BwS2Ud19L5lbzuG2VUprDJ3yHWph+tSL7UudXLWpX7+RiGAqSSRh5LIsyWR'
    'kkM+ukJ7CW/ZiUTu4tGeaz/3O/reye/PoZPPy04ek53EWWH5Gzj6jlpl1+gFtWxAECwQcDLzjLGD3Clp0uczkWgyuYzd+lFYtfEPiNn3ypuHc4Da8m94Kb'
    'n2mGzMbP9H8o5P7h8il8CIzkxLisRrFQ/Rcx6chCBPhwNO7Qh7AbX7CkXN4ax8gfKkUvHcQ2ZMkLgBXs9a3AVunmegjxnObRTXaQOlCpQCQwulfEoFSZFS'
    'HqWKyaso5VIqTNZPUdWUKiVDU03WwniuhO674BuYjMInfrIG/i0kEfwbwN3CE6CAbYR/w2Q1VAFO8vpTkofwVYRO2B59VKaPXPqoRB/BFi840sF34FpbVl'
    '8ekl8O45dF+nKIvgzoyyp9WcAvQR9oRPh5ZapRUp8flZ+fjp+vo8+r9HmBPt9En6+Ff/FL9dHD8qPT8KNV9FGJPhL00Qh9VGNoGVAcL3QSy0dtYIYUkWiV'
    'mQJrf0u8NsTj+GLnr2gK+kogyvJkzF8cNydj7qSBe4K9v+qWxxjZAWjUuHIuwgRGbRvDsM5XyIBEcBSGw4XRGRiHz8AgfFFiAhncsukt5riMoAMxHh2IoY'
    'JU5NevoFouwaMyb5Iv+NDKXcfVgZHPHFeHVgSJDXkO5lO6wKdVgYaQ52BcPMmCtxarczDkrfpZ/cXnjlvnYFw8B4OF4RyMN0pbGnSKBs/BsNxp8oKFvF/3'
    '6Uo+ryphP+EvHpdnYO5W+Zj4S0o87UDqmWKTvWa/wNLJU0ct5KEX0GvgoIA89CKyh15cPvTiSqX+zbjEJJ7ACujYC50bH6s76tiLiKTr5xeOq+Mpt1/bBF'
    'jokMtfHteHYN7eAM/9zx83Z1iubvBp81AeeLlblQUkwZkT9G3ep4qrgyqy+zKEW3knuy815S4EICAOm8nL1wK6aXzvaibTyW7uGzwJOoiEJSvgSEPBBcG9'
    'cRQ7h5tyx/ZIPZjO73zpuHTipAM70MHPHbcO7EBfPnPcOrADwH5aKXHqIM5n1QfcoW3MbXTuxpGnaliB+7QHUXal9xyYkWHxe6V0e3eSyeaQ6wgvssebOg'
    'exX9nPeehREg9OwAd84PVcLk/K7DZ+Blg+ZSvfWzgbXUyF7eZ4r5p0VR2OVYeTfKqFQS22FZr/0EsYkY2niFMYBrKAn5OD6Le5WbM4Sh8gGp1KS/E3EpdW'
    'FEhcpBO54kFwgjsNMkgxLQjXdR3GwzYWSww1ZFSl4x4itWgjFSqS+DBf0QtPYjuKjqGXnzk/eBGM2dqnyAFR6hYVEJv8vMWJG84Unf9Bbyr494pRZHBAR1'
    'PLR+yB+jJG5DW1GM2+gt0U7kG1dpTht98ONzU1sx/Wmpo/sq9WNRMmdSjrjKJHNuBJ/z0f/AgWOquBR7rx+naZETYKU+q5goTYMJWccY3KqY03OSZNEBd2'
    'wWQdTDVAIIWAL1lgMwhDtFuUqrgvHNQ+SzNCyX4dlxDIdPl6KaKNX1rbXs6jg4tscc5lj+r9P/4wxUJEgvzpH5BGtPcfvjyja4px1O2CwIm42kY5Rx9k38'
    'rkJt3HkSZ6xyX7R+CryHJzJTebIR/GJrq0gi+bB/1x0d/vAIP1m7QuPcC1vInsKOBkpyJOqhdXoINfCD38DUBIie4uwFkA0EeRNprnCwywAdO0rPVtiBvT'
    'QqTqi6EOIesQeXW4qTpEuzpcWYebV4efqsNtV4cn6/Dy6ghSdXh2HTayYH4N22EsTGHM7wPGCn3AWNAHjBV7xBjqmJrlNrsXkW4jvSurDhy0Js50+8KZxT'
    '7gOegDngt9wLO/KJzp9QFjbh8wJvqAMae/nOkxZ4L+C9qQOzZP5kze0OyH5Exe366anhCe/Hq7anrCeXJJs3e0z4VRk4v7g71t/cHer/UHexc158S013Zg'
    'WpeZ1ukT017UH7T/Wn/Qvq0/aL94sZj2kv5g79f7g73X9wd7b+g700ZR9IerMMSkVPpDep0NxaCUXT+BM1tFJ3CDIBBwuEMQOHhUi3ygPArWAm5ZYb1Aey'
    '4uWyu5XIBmn5kH/2TGIc8o9DOEtR5YI2Ye4Dywy10yTnkc7hlnJv7o4cxHcGYXv3so8x3YqfSntbz2wB5pfZ5qVr2yqliV13q6iodmqSLOhWJGtIVCvrKq'
    'qOdCkarioVmquCAfF+2hONBSxa/m46I9FHYVMW0+Obyr7vFTyFvqbpMuW/YnsBJ0kAO2LLBNENXTATfNC4OgRkmY3Rwcubk48g2Ufj6O/CyOYjoi5Usg2a'
    'CIqqlPllfw0qwHuKBmSKxKwVWTIbFqrPsYUcebUJRmJVkCZPUiDibw84cyHcGYXz4CBNumlZgcKEKYjxE1Ci5fxfyRVuGuMQT1YKNcS2HuiFrLiKpBP7k+'
    'rjGw4PLz4fLz4QqwUQlXkc7NSbg8Cy5EjITLy4HLl4FP8TqdNFzhnPEVYKMSrtLc8XUWwxVn4Cr3BV/R3PF1LsO1OQNXpS/4qs4dX69juC7IwDU0P3zJ8T'
    'hM2xASLpGPL5GPr0sYrotofPNAxXOSEI2RT6CBPhHdtUkULeNikDUuFrsxLoYx7BIW0bhYguNytnGR716PqnjOI5TGxch+jW5ETqZ8PULhGPXLuFick3Gx'
    'qEzXLvueofM8+qzXQ6xu74FbmGxMx5AjpkUJ3Ru1j15GilDhODrDM2viTnSU4DZaMk0UdilBNXGlTfBKI5aNqAauTGbGcMDQa2/0LKDRs4z7QK5HkHPrHM'
    '0ksxiq2IugemQU2LK+6QmRy35DcYQhoODhN+jQbZGO0CrtPsrX7susT2NMk1Q9wq4HHZGIzEbLj/K1fFXdDLhIpepz0/XV0vX5qfpcuz6qbSa80q7MS1c2'
    'sstS+O2KKM6Fi5EPvFb0+sgIGRxHAxz3jmMMroaHPdIrKVa4pDW1cBmF6BpBzwFEA2zxT1BUHUpR7J0JEKWwWoMioSkS6iIhF6lkBo4fV/IHTth54LR0V9'
    'M0zHZ3VrK20EGk66r1SNcsm7jp6sJeyEpxyS/LpSvX1nngOB0HTth54AxwPAuOZxk4Hg8c0aeBU4r9sThoggXInncGw2fBhg+4xw9G0IKPoGs7jCCXRxBq'
    'tf4YGI4HCtdA4VoZClcHrgfT9T8PDVxRlqUrijvH7WsbSHdRXEDcObomLKbrRdCH/vmLQgm3D5A6/aVEn10NXt/sx8hov33ZZ5K039ftDd6LmnMizDLaTn'
    'fn7sUwJ8Jc0h94X993wsC8e3T1wErbvZUWra1RjpU2YittaFtpQ2WljcbJuquttGG3VtpwzlZaOl1Mp56hdd5267hoKBueCc0168hpFOspLndQaMv5LBxG'
    'dD2C1D91NSn9021dwtm18YljqZpnO0FHQzM9KS/dnshd3vlbHEMYGFAkMkUiXSRKWRw1E5DFMY8Jyu1WjsyZus9ey6qmnNfntosb0v/pOr5UbW66tjaLmk'
    'hxcpjLBFG2J9HS7cksTNC99awrJrCsZ5Y8WPasIG1UK4Ibru3ADS2WoIFQX4JCvQMFQbv6qT+waszdqiHD18WF2hexa3jQusl+UyonV562WZnL2vjzu60K'
    'dbJzbXp1iUsYmF+lXJUQ2hWChLLqvLZDnXphBBCqMT5rlztUCCz3M7qAW48pMkSj3NOsD8es9dhy+MJsZHhyxSN549GFmszzDR/HEJwARebXw+dteOITz2'
    '/6qeWGTxdy0lBy5KqF/NBya/W51iBTq8u1eu1q9WWtbn6tIddaztTqc62FdrUGslaPpQrW6lu1VrjWoUytAddanBfSvQVBursgSBcLgnRnjkh/MYSl65kY'
    'cgLs2GON4Cx+1NK2mJW2YTfSFiL37IKFXIAH+uuRLW3p8upGBaPWxyUpbSv267iSkrZUvl6JKJhSn6RtOCdpG+atZSF2Zr2Ss5at8Fq2ZK9lS2otWxmHLl'
    'tr2VK3a9nSXNaykVzGgL1D667gDCpDbICgDBKgZMiSMeJSrFfYpVCEpgv2ay3mAWGhSMUUqegiFS7iZjrhx+44hihG8CqpTtxtdYK2YFOlrE7c3U0netmJ'
    '76ITqIOCcUbNeRLI2btiNpRn7U1XunBkdOH+M0VHXQ5K15osYgZqXZ/Uur9q0XH+an5q3f60Wrd/3mrd/ha1bv/81Lr2Xe6s1v1JAY/2zEutU+/PhWA6u8'
    'ebMD9mVY4iLMBio3wYHQQDyeyiiAUZZUTXie9jo6D0qhy2wJYEzRzwfBs8o8xI8LzO4FHnNGi9KpqtEJbzIAxtCI1iJCEszAKhb0PYq9JqIBQEIYQdamZ0'
    'KoxxUrEhNEoWxU+CQBuzQBjYEBpdbB7s6S1h9nSXPHuKJc+ezhJgz8FSYbBUYGXvr7rVCv9qCS8V9ne7VNi/5JcK+3tYKuxfqKVC70zR9VLh7tDeX8+Kma'
    'AbMQOXu+xqYPTAzDIhsJYJxdZlQpBdJgQLsEwI5iRkgii1UVFs2YxqHevC8VxoCpV0PIWGqj8MFkSAg+OPBmGg3W7x2BQccMd9eYxtXZGadOJcUfdpF8Wv'
    '2t4WHPAapV29xNcRlqT3RRGj9QVSWSlTKGzgA5yfgjaeG/ix1P5LeKI3gM9K1HOAp8RbOLLqAIMF7oZogNpTxJWVi1ndQly4Wrbhqg/5K7fdV1DzdRjVOs'
    'DWYKq/irhUo/0iiFIG0bXLUm0rp0SDjXIYUU3pfUO+zwX2RRlgva9Yh9XeswXhD6RGj1JD9ElqpPgV6LVbOy4jXUvArvI6JGQzB187CjmxYlq0SICSyxxC'
    'xwF2NfP5pETXZufzhpC8IeY5Ipdyj9C2MSzC9tzud8PtEFR/FywxA7rdVja5ybDIiDm28qZ6yR4OzA1l9qmTw6Fsv8bw606mPLvXl/VwIAasRyfJ5AbUwN'
    '3+mAK++CCWwOeh1NkOF6BWb7FAQFE5QKRxGFkQWUh6jH7dKEr6u3ylQyMkNqPYx8RhgWxH3rY3BKE4hR6ovwXLoz97HrTDgH7QP4OSQI1hzIR/UTTCD8Yq'
    'nqmh98reGX98AmNAn7FzAt7BQzxOp99xjiiZBd9ZTbVy7GMbESqFvFTO5W0swHE6KN6/wxc4yFNxcTnF7WUOH+4T0Mj0pRwb5twokRQnB8ToGzG0CTiQ5t'
    'oBPfpLj2t7o4c2n8+ZHgNi9IsY0cB4NjCeKfPH33S2k/jNTMElaTy7r7PxzHTiviVvPLtvVuNZTm/6bTzrnSm6Np79U2jtKm3iu1gye0y+vcdU0Pp+yxYo'
    'RmzDKEpqMijI8eDlzAQsngEmltJFJbRRShdYShdYShdIShfTUrogpTTcM40qfax3vs5S00AfG8BQZgWcBpz8aQB35OX93o4Mhanj57XBh1hUfMActTAocV'
    'MoEe1QYrb6OqDEXVyU+AuEEj+FErcdSrz0zqzZRbRR4mVRItLgupwUbcF1e0JJQCjpYxsSJUEKJSDN+yZzvIHMSckcdyBzWr1fBjInI3OcU1HmDPwJ++NP'
    'eFA61/naue7g/PwJv2pVqJPz8Se0K2R/wq/Oz5+wfZc7+xP+dXGlqtZP/oQawB9gpF1gAQrGk4/CMFlJyvLsnVwB6u/snVwBCm1rJ0Wmky3TRd/Grrfix6'
    '57KoxdcSqMXWdljN2BMX1gTGdz6MFu7aYHl7Ax/avdGtO/uuSN6V/twZj+1YUypvfOFINDa4u8yLy/ZcV1//wWmQ+kF5kPzHuR+UDLIvOB+S0y23d5lkVm'
    'aREXmcD2x+AOi5nahK3rQNYY6Dg4x7MygBP9hNyBH4MWrXlflgCNB76aGG/RAnQDubprv1pauEXqycOQ1n37jKQFWOSeRCT5C4OkBVgk5yFJMNxuC9yiE9'
    'xur0hSune/Gmu7yC4t4iL71JZd7kB29WeRf8rLLmcguwZGhoGRwawn7+92PXn/EjYyPNCtkeGBJW9keKAHI8MDC2Vk6J0pBkaGRTYyfL1lxf31+RkZHkob'
    'GR6at5HhoRYjw0PzMzK073JnI8MzLp6wzlXUR8irPau2WxErAjxL0O4cgbDOEWjieerwgCNcvN7WnC6opNKsCqW1jJAn/hJN/IE18Ydy4g9SE7/cqCnJiT'
    '9zwEBVu9lqNNm7x8cdjYyCTxsUY8krMBIZ1Ai3YzqfHSjg2YGCOjvg49mB6McLiOnEmxwg20b2QIcb6HA8C3+92+n660tYh3uoWx3uoSWvwz3Ugw730ELp'
    'cL0zxUCHW2Qd7pstCs0356fDPZLW4R6Ztw73SIsO98j8dLj2Xe6sw/2xj/EuFmqjiAytidiOx0FperatY0/+pLiQfoJkwpxD2/3Y2SDL4Bza7seGARnc8t'
    'sWdtuzOsz0jTW8k8ga7klkDXESWcNZUNYYqMgDFZmVnG92qw19cwmryI90qyI/suRV5Ed6UJEfWSgVuXemGKjIi6wif7tFX/z2/FTkR9Mq8qPzVpEfbVGR'
    'H52fity+y51V5Pv7qyJrBwSaiG37VmDbt/TUnDz5TrBq7R5nxlDF5Nwsr1qag7asd/kTcblRUpj5eoHJgDEnxVnvo/cNjDnp0HqnWoFRyAWj0D0YLTrT/f'
    '1Vp086G7lLg43E0mAjZ7HYaKB6D1RvVp6+3a2W9e0lrHo/2q3q/eiSV70f7UH1fnShVO/emaL7gNolUepjaFwTIbRkIoSWWwPmRqmAuVEqYG6UEzA3c4U1'
    'RwgN5imBojlJoAiD0QmONRzA1ZpzC5Mb6aCyDYpXBzHieCe1zgGaMWpslRRWjDY7RFu9Q3SRZhWjyhbhhX0Tq+Cgs1BI8LWpqF6oyMqhiuVLrUqyvLkpo/'
    'YJ5KwWJ1Z54q/chDCw1mG/EgR65oN+gnaC/fRBPyH3ecVEXVRyDhDOozpkf9EhQDQWQKThSJ3GfV8nP2RuRaplld6CAA/otWToBau3l0IRDaTWXKRWiaXW'
    'HK8EUJxeSY8HsCsD84dkfa4PcQBOIJ0cIMN6WNSI42sUhb6CpC8t/LCgQ8VDZAOvgg28mc/owxlGLy48o5dSjF6a630BA5IsJklA9jww0JhOisZkZtkUo0'
    'tPNT0fk1caTcqLMxWXclmcnOV84tOyPoggUi5yks196SKXmYoNL/7WvKs7yarTgHBLj3Agx95TEuWBHFt8HSo1CNBWSDf7qCFixkUxNS6G9LgYJpYfphm7'
    '2v8Z25g0K60DRHrj7mZfXGL3Yht2H1o8du+TJjUgzOITBuTQpwRsocD4hWIHjt83A0IYrLBOcuzJJ2F0DoOJFWDZyq+iN4B5fKqOmwn8wgNDFl2u0+Ebl7'
    'YKQZmMaXfBxy1EkF7NpLbrUmejbhY7AQTa6mJFKhO+k9UAemrNCMy5X/cAXKxxZ921oXZaIHDSUIMpWr7wEWqBcqP9N/gWZA3cxEObEfCTDzVa+2I/A7XQ'
    'UDvYlK8M5m/F/tcd4A66WdQbv8zKoCLX4QVj7i68+7U4jn2SrxOoagwYGFHvTsEwwnwPJR9A7NDWa51kcxPJh9u1ySYwoGOJNzoXUomRpnqq6adQP8X4vZ'
    'v8DgaXQms9iX1X7b64CI1AgzzZ6/HaBTC5c/t8bang9qdV+3BriWnfUZvWANa1cgc49qOXXOI8EuCMC94OMMjiNA/X5Pp33Rju1Mi8DkNeaUwFpjBuSDGK'
    'HALRI/JAy4AiuCoIQQwIgIJCkS6xqameRvTTWv1U008V/RQ2Te3qKW4Sr3VCpU+oDDQqA4JCICo9RCVAhHD6aVRSiSL/BPxT4B+ffzz+cflHmCpD7vq1qu'
    'tO9B1PeIx7GEoTHdFvEO4bhBdshBcyCBdgTLdwjhbytAHcN6i3y1JJnQ6bdFmlTlcwXTHpWpOEgk6vxfRakx7B9IhJb8L0JpOOGbYYYetMrgKRy9fk8hly'
    'mBosiuHgS/fSJpwqS7urkjawsyqJBZubknqgQElybnEKkr5w+bAk+BanSBzABEXsQIs+0tWXdP0jj8YUCi/aLFX9gPSVtKUB+3FwDmlHVdNVsiP4MqZHN+'
    'YA7AUNewE7WFD9zDKoSJfV/SzofhZ0Pwu6nwXdz4LuZ0H3s4AdLKh+KtmBWzgSdk8yYkx3JCoSEX0YPpx4AphzQC56uhsWgWgPM8CLDbF++MEuC7jbGop5'
    'TfkFXjxDh5p0WjQJGyodF/Sb65gHsCYA4TpDmNfAeIN9TkQTThAwWkhae8h88DVeZoOKTPR/CiFlImpHLs5QdRe7xTLWvRSvtiP1BXG9HbblJEGwPE3NJI'
    'rhQ9xWxXNlWJge6Iux6LeEO602r1xUkWjQ4mzKbXrymuvLaXvXHxuWDkVcVjdn2oGGogmqNFWti5AiH1FHYJwBBG5yHyhrG68clW1grg+IkrmgI4GG7vJm'
    '47RCkmnN49bgam6YPs6BJrGLhFGgEPI2wY+UcBPCMX4AyP+k4LKeBpEcmIjCeJ83+jJ58q5tsnQAYbYrx6fYfSvd6unjp6gH4Fx4GWdR2+BkRdT3E7qxzp'
    'oFPVR2rt3BspJnmibPh3II+3SDUcPdLrnkUuASUuIYewiI5I6Ea3ARTg25PWFwT9fgVPs76C7mJH/GSI0ik4g+jXOuvBSR5m+JswPJBMJOZ/YKNFHHSH98'
    '9JPfQ7GIOlCy5XL457WXT6ivBTvRNAry+wJ/Jj+hMfrOceDhspy3C8kF6Cjt8OBJ4onkRefyKgxwJKmL6BhV3I6+cEkNGDehu6740tNziWl+E+f+8pXU0G'
    '+PJx+Hrv3nK6t4+XqanZK/mCa/D5Bsb6lqJirgRVw78dpOlvWC93pxVkA9KxiD99jT0ehsGIus183ccyvoiM995I8/4O9MvnwMfYe2cibqU7ui75VERTmQ'
    'HHCAjXl7lxBwwNlB62aXPBpaVReaPIskjOCCS9RKYAkv6mXirTKBCrKE72OM6RYwl7wtCJ08cXOGLhSYrKBe9XBJU5DTXoRzMeo+PtZaRVatInGL4F0Sl2'
    'hcwNuzXVILI5yDUQjrdA3TNZMewfSIScdceYyVV3BOrZg5taLmogp2u4qGpfoQwljB+WaIW5aCNEJSRWrK0WBiWTmnIpQODSWEksrSZDGE42mIypbrwyQu'
    'nXgY7iaDKoYRmXi5ZuytejfSBzjiChr8EaE5F8VxNJHCcn8wbBWmojotMa7TFUxXTFpSQKfXYnqtSUuK6PQmTG8y6UWlkCqLT6QN0BNpA/RE2gA9kTZAT6'
    'QN0BNpA/RE2kBbOg+zeEQBKgk53/ECAEiESTJKouZSE95K/kfQCEydrjWJZDo90iQS6XTMlRNReqcGfJrWzSRR8qiBUPJ4kQiU6LTHC4pzMJNulzr6AUd5'
    'qaxBSUaWGl5w4oz/rQrYL6XIi8do7pArQFLmdoySPQIUqmllpzP/kcoDcZVejZNFEedfEMpvrYL0i4HUaC5C168mTYBYViQXXN4IR8nRrExCFd7E4WjzXK'
    'rmN/HuwRJdYg2zB80YZWLAclLeieaO0rmOABFbovkUDCHWJ6xN8iRQoHkc5wsHtJ7kgiSGNuqRDTlNQ0VUqaDd/6M59L8Xqz3/+eax4MI/DvzjcDqoevje'
    'qUbUbZoWUJGpkDYBPNkArgjAAlUBe3CjOBkXxwgpRdR4YYsODKSlpPwOMKCVd44lF0wgbxQT2vspJaUdaEeD7hMHV5Lpq6ol+irZYspVSrKhEjQ0l5oroV'
    'TPuRaapC9AcxX0Bi0ZFybfxS+POJeP1qtWA8kFsBtZSobHsQlQEMNmqonhHTA5lhJ/F25YyBECG1pvkWOkDJjA5UCI5j++gL0sb0on1sJpPzIjJWLjIO59'
    'AMOGbLWPy2PJdTuqTvuv+pVPd6mDf2jxKmms8UkLt4v7tN8CZylSIxygBAyXoogLFlEpAzRbIkCuuSXbhLLysqJHMXnu43tAaymOUrgKok85VZ4xngamlI'
    'KATmdoyiAvWTUUJWggBJJX82ii7yqosxtGcO3UqUxL91TmZFqDK/l2CWjbxgfb46kHl1DgbAmTy8zMAbJf1H5MO1cuWYBkITfyYfaJyjA/1Y6QD+a/dZL9'
    'H4CH2qdxKyr5Mj3fRc9/Tc+foed76Pmz9HwvPX+Onr9Cz/vwufZFyhHRf8LVgMB1srXx9PvNodMdD/9cn37Armb/uR6aLwUx+jA+OubxyO0wEtF0DEm5Vo'
    '8+Kv7/9s4DIIqj7/8ze4WqgqJYQNaCgApSpNkPOHqToogFDzgEBQ65A8SKvVfsvWssib3XJGo0tiQmRmM3xhiTGBM1Gk38f2d3qbk8ed/4vE/e9x92+Ozc'
    '7szO7uzOd+a3s7OLeHfOGluVcHNX6MNNE+4+2E3tDZkwC2vSHJ2Nk6TVGI8hF2ZYrfDhxrHVZXfibFQ83om4KHRWc1IHBOslwE2NkCxPs9kzAV5mdY2duM'
    'bCHSbrX5Z6k0PEW25eIR2GhUWI0EPBEnhf6HlHB4NDRC3x+FjPt7BWGLqNoI9vXMc47bKnFxfFJfZehIVFrHB3VZEKRnWXhatKePb2Euvvxk1SCR/RBM9D'
    'OIN0iEKWyzYs3yFlTwe6CmkKt+o4reJ9F5XuOFny6OkXntDI2Thm4XkmfuFObLDQpXDcIrJKGeTKihczeizZwfhw7OkVltiN+9oZ4vVDmTzJyojQj1heJi'
    'msJpVgLgnHZ7VHeCZqSqyOST/Ei4K7c5aXceK5FX4L11WIwE6HtFJIxMKeVOSsUpaE82vBEj8uJG7J+sSo1buVF94TFkqojI6iw8tz6T6oOZEOmHXR44Cd'
    'rb4QCwJbtjo6WbiNFfbqPLCNjAQRYbrVdWVzKv3+QZXGl/0mJEOwsOlm4T5eLNbYTYVSJ/71I2gj46Xd9Oq2+o0PxBzn1eq0cFaEn2eEnxarD+K7mqhtrC'
    'xKNITIiJKYEUtSh9Ql9UkjYkcc8KzJkTiTNqQd8STexI90JF2wvZqEkggSTbqTBNKT9Cb9iIakkwFkIMkhg4mBFJGhZAQpIWPJRDKFTCezSCmZTxaRZWQl'
    'WUPWk7fIFvIO2Un2kP3kEDlK3iUnyGlyllwgH5NPyefkC3KT3CH3yNfkIfmePCZPyXPykvxG8PiOmlALWptaUxtqSxtTe9qMtqROtDV1pe7Ui/rSDrQz7U'
    'YDaTANo1E0lsbTHrQX7UNTaBrNoFk0m+poPi2gQ9h1oWPoeDqJTqUz6Bw6jy6kS+hyuoqupRvpZvo23U530b30AD1Cj9P36Sl6hp6jF+kleplepdfpLXqX'
    'fkW/od/RH+hP9Bl9QV9Rwsk4JWcGy7wOV5drwDXi7DgHrjnnyDlzbbl2nCfnzflxHbkuXACn5kK5CC6a684lcElcb64fp+HSuQHcQC6XG8wZuCJuKDeCK+'
    'HGcRO5Kdx0bhZXys3nFnPLuJXcGm499xa3hdvG7eT2cPu5Q9xR7l3uJHeaO8td4D7mPuU+577gbnJ3uHvc19xD7nvuMfeUe8695H7jqEwuM5FZyGrLrGU2'
    'MltZY5m9rJmMEArHoRTIiBxOgdKgJCbEFM6MmMNZwFmif64WqY0yUodYwVmjrNQl9YgNXH24BsQWriFKTyPSGK4JSpEdsYdritLkwDoH4ZrDtSAt4RzhWh'
    'EnOGc4F9Iarg1cWzhX4gbXDs6deMB5wnnBtUdJ9CY+cL5wfsQfrgNcR7hOcJ1RRruQrnDd4Fi9FAAXCBeEkqsmwXAhcKFwYXDhcBFwkXBRcNFwMXCxcN3h'
    '4uDi4RLgEuF6CK4nXBJcL7hkuN5wfQTXF64fXApcf8Fp4FLh0gSXDqcVXAbcALhMwWXBDRTcILhsweUILhdOJ7g8uMGCyxecXnAGuALBFQquSHBDBFcsuK'
    'GCGya44YIbIbiRghsFh+n169fkteQTRsnr16MgY8xej4LDGvr6NWRIMCMoK3KUEFOUDEuUCMJxnBxl35QzR+nHh9/knFwuV8pN5eZySzneUFJySrlSqTRV'
    'mistlbWxIWcqN1Wampqam1qa1jY9fHXHpW2Hb5D3rh86vfMYiQ8O5Pd8fP3yjmM3tpF7E6YHxH81Y/W90bvvlez5at3hB2M3kkeHDjw6PBN/d0evuTt644'
    'MDBx8sKXl0aDTylqMZQqKA+xDiOISka3N0uU56Pi1fqzeQeIMm30CCXGM16Xxc1oDMst+R2gwEarO1aQYSpe7FBxfk8kVZhkw+uiAnVZuvJ5matEF6os4p'
    'yNYYsnS5fKiwrM/V6v2HpOgzdUUpmvRCTW6aNj1FU5ii1xoMWbkDyiN4urt7p+gKtflp2bq0QSlpxWnZWj1x1JNYTX62Lr9KtGyklafR61MysrIN2nyiKk'
    'jP0vHB4kJ8QZ42n4835Gu1BqxDBliMNEOcJkuvrZpOvja9IE2bos/LzzJoUzKys9IGVYuRka/J0eoHZeWR4PJf4ulIzCOaAoMO+8ZMXBWkK8otP5mp2Zqh'
    'utxquxuA81LlaHFWC7UoxZrcAk02Longpely8nAKU7O1JLDip9ETkK/JHaAlYbmFmuysdD5TO8Q1LVOTr0ljSWfl8iE4Zj5Em5uldTbkuPBpunQt6anV5O'
    'lyI3X56cZzmmLIRDnI1GVDhll6DXYNNeaKvj4nbXhG1oDh+oy04QPSvYDv8PQhnsNT9UOG64vSyACk4YZASD4+QRXHB8ckkQBVdJAqjEd5dVUFJZGeYZFB'
    'fEKcKok4unsmkbiYwIgoVTSfhDIVohJ/qRJ6kGSdrnKxbRbWI4EEx8QlJEar+e6J6vgEouqeQEJjotR8WFRsXEwPdZQ6OoEEqgJjolR8RHRYSGgCkkxQRf'
    'JYE6BCO4zjUMep4+L54LiYKL5XPIkJjYqJjuEDIlWBEQGqeFRhCTFIHqklqAMTYuLiSZQqPgFbEFUs7iEiw9TRfKHeDRHUQSqEk4RQNR8cFh8aFh3Ci1FJ'
    'YKQK0mB7xwJ2ixy5usape6ijQ9R8eEwE1gaFxSXwcapA/FR5xRHpxPABOIrEWBLsmqyOQ90aE6vuhbyFh/VUxSUi9fAYEh+piuXjE8ICI3gPPjw2moSowl'
    'R8iDo6PiYxIkxaFxoWkxikjsahBzEvSBUXwUfgAINiorC7KIK40UF8NE5YpGtCYExMJAmLJNGhkSRWFUlU8b3CkdEkzOJ6YtaezdQ9MAtPxCwsAbOoeMx6'
    'xGEWz2YqzJIDYlmUGMxiojELDccsmM2Sw9hmbObFZhHBmIWwmWcQSyUQs9gAFqBiCfggqSQvlgqbebJZkmc4rnJ0hCoiMVTFh4XE8CEx8eowsXj1RL5I2Q'
    'VIwJXERWSrwkNw/MHE3cPTq723j6+fvyogMEgdzDKlFi5aUKI6sgOfgGLEB8WF9VATnCzXmGiWgJoPRCrqBDVJjAoLVcXh0HpiLc5FHGbqWDXLGWYgNi4s'
    'CuUrThWCZS82iwhWsysXzSfg0ALUahKfGKtmMoiLUiWEYQfxMYGBatIrJj6+l1M8H4YrGh3EFkPDKhbFbaJUcWExPWPiIoNwQSJTWH7j+Ta8tMY/iEQnxA'
    'eSeCwHiSuZwkiyKtpL+IHTikMOYJc7EgUcZYp3RQlJjFeRnj2DeXEfPeNwBiLVKKNhKuLlT0LVKG28WOE2i8rKzfIj7f2Ihx/x9iWeviRBN6hYF6RDleLk'
    '7x2gMRiytbwvCU7i4yPC2BWIDotOUEcHxfD+PgRSC+iFwopjZ/nGmkIPNy8f4g8j2Zv4wjyBjeJN2nsTL2/i6U08vEm8UBvxrDYi3u2JZ3tcqpi4mMSQ0A'
    'AIjsdMjVS9UMITYqLCYOh4kfhYPiomKgbnJiaRR3FPUCfEJ3pCUkliDgMSEwQ1eJL2niQwW1MstQe8Z3n9hJ9qVVxCKM5hFB8eFoXluNgQURosmnCiIGSc'
    'pwRVdARWecPS8hD2cWLH+3tuXD9246NPTu+5cexz3qPsdAeJpxu3GMTfnfi5E1934uNOvN1Je3fi5U483VEdxfGe7T3cYb0F6nJRqRbka/m8fF2aVq/X5f'
    'PlLSHaSF6Tm85ry9tVTVpaAar4Yj5Pw+psZEfPazIy0C6zuGgaXLNZo8KjGczQ5eewFldIoaxZycrOMhS7kZ6Z2lzeqbxZc+Kz9DwaZd6g453EhsipLa/P'
    '06ZlZWRp9bwhE6kILVdqAXaGI8Rh5CHxYr68weCdsc80ba5BM0DrwqdqcSx8UWZWWiYvti6wF7KzsZ5nO8zTprvxobgeSAvNVwGCxfZY2FV+ln4Qr8uATQ'
    'IrIptlLLWYT9MU6NlPKTUcKdJKz9extPgcHU5gRr52cAEOIBsZDMuFQaPRI2KuYKGw5MSmnuVGY0ByuWICmqJcXp+FE2zQ5Gp1BfrsYh7nWY/NtblufJxw'
    'VHpesg/YAaBpZU2d3o012cXibx4nWzj0+Gh1PK8XThIOKyNfl8PrcSbSYR3w6QVadtgsWpFWM4jP0SCpwNhENz4hE+dflydc4Uxtdh6uaXZ2lrZQY9CKR4'
    's/tlmaTm9gOcnT6fXMLsDlGIA2CY1cLKqYgEh1B+mAK3aaWmDgB2m1ebxGz+cU4Gqw461aHMqD4Jel7IY6KOn3qRmJKexBvLb5Qq7YpZBOUJltEpuv42GF'
    'sezFafMgRcEagUpQcgpQdHAh/JgBw6dnDcgy6NkpztbmDjBkViQRwopYMM4/rqWwccWmHu3/YNt4lLRK5UVTqENCVcpxQW66Nt81H9asc3lhc3Hjw3Igxk'
    'JsVUVG4jXQDsnT5uq17DIUZumhFF6fo9MZMlGB4VI4MZPQSSjj+vKCz8QG8xcmaDorySwVlIxcgzYXKijTG19gwNXQS2qr0CYKR7nCHF2ceMl2diNqwS7j'
    'NUz1PDMIpayJdjHLsF6XgX3wsIaFiPmGrAxYh3qhQsjJyslKE3eVim2LkbAOZ4NlS5ePM5mLjAmFGSZlepEmX/vHlwInWqgpiiW9i6aukLa+WG/Q5rDahU'
    'kBmYWhIVQ23u6ZQ9vyTqwdE5Z9sOwmmKxSRcGuSYZGz3ICabECyPKUCdXmsguSzWdlCHvIyk3T5eej/ivbrVCTsRsVVDHlByaIp8DgqsvIKKsmUHfpxCSM'
    'nj83XsVnVqqg2I6kGoVtI9R1WYW4oE56nF9W3pzK0hMTQP2ZJRQb5AeFjBes9bIoLOVKB8JqWkN+gXCi0LRqUSCEwy8/47835auIx2kIJlc2c3JjLYpeh+'
    'sdJ54P5zjc2OHauxBJzPFlYnZmN2lt+cRcvSZD25Yvj+ecW5CdXR49uKLmq7KBC/mDIkrQWOr5WFUgLLOIGGe0+o5o9h3R7jui4XdEy++Ipt8Rbb8jGn9H'
    'tP6OaCgRB/gCH+AN2gMv4Ak8QDxa4F4xfDDat/xm/NmN287c2NaM9ErslQiLFvcFYcmwAmAhNsMf6ciTXv7oPAe9fPmKOw28XlJ+r4Hfgd0xC1Inq9S4G8'
    'DPiiyV3f7gPJdplU/XsfZEZ0AFn5enyzdUrUtw9gwFqB91uVkGHTtfbuZIT9pU2kLPx4UEePt4I1WhlBfopQo+KxdFXSPILwlRPLy9vbE5+hAIehHYuC/C'
    'ehHQq0DQ60TQr8B6JPFQDSjIv54sgRkwl5brENab9e+fqNDnga5n9GN1Q8dI1RXoJunGnspgWY71tERYpGWL/44DKLn3Gl0wo7hRpiPrjnAY7j5MPbRv8Z'
    'AhC4oOFN4sMCnwMmj0pfmnBv+W55dXoNuV+yynQ87o7DODGgxKH7gryySrd+aOARYDMjLe17bQjku/nxaZtjPVLnWC5sf+/ftfTFGl7O7n0m9FX9u+s/tY'
    '9pnUW9l7fLIyeVIvi16zkhokLevZque2Hh17fJCYmPhlgiFBkbAwvk380bjEuG+7j+1u131PbGzstzGTY1rFnIhOj1ZEr48Kjfo2clZk+8irEaMjnCMuhh'
    'eHtwg/F1Yc5hj2UeioUNfQayHTQjqFfBe8Irh7sDx4nzpb3Ux9OWh6UFDQq8BdgTmBrQJvBSwOSAywDjinmqwKVslV73Yb3a1bt9ddf1bdDjysnh7SPcwi'
    '4mCkJvp1zNzuzePfSnDusbqnTa/RyQ96h/fd0O91SpxmZeo3ae5o4bYN+CaTHxg/aGz2OzlXcl/rmg8OyE/RDzXMKdhQeKDowyFXiu8N/X7Y0+G/jPhtJK'
    '4jaSkLUQ40m2q5uc4Hde/Uf97Qwq6RQ4vmzo6tnB3aWLu9dL/hdcBnmn+PTrZdz6uGBtmF7ArrGnk02qv7kviniQFJY5J39bnc79v+P6Z+nX4hY31mzsCW'
    '2WdyUnR38hLzd+vlBarC7KJxQ6YUjxjad5jL8LvDp4ywH7lspNmo1FEbRn0+6hn62p7B34Bls1HLRtqPnDLi7nCX4X2HjRg6pXjckOwiVaG8YLc+Mf9OXo'
    'ruTE7L7JyB6zMvZHyd/mPqt/0v99vVZ0xyQNLTxCXxXt2PRneN3BVmFzI06LzKtmuPTtP8D/jc8Hrpbu3m0KaVs7Nji+aNHCzsnje8U/+DupvrTLUcaBai'
    'bCn7u/dPyLVX+1/Mf1bwU+IPft81/cb0/tO7929dv/751auXb1969JHiQvOzwacNJze99+CY55EJB7/cF7nn+E7V9nNva7dYbDqyYeS6yDUuq2xW1F7WcI'
    'nHouQFpfOulfrMWTWr6czN0yOmvZpydPLcScMnFk4YO37NuMtj7ccWjrk7Om30zyXLS3qVOJeYl0xKR6enrAHlmMa7Xe76TtcJXft2bd/VsuvdLge6zO6S'
    '2aVbF9su33c+0XlpZ0PniM7NO7/odLHThk6jOvXo5NpJ3umLjjs6Tu7Yv6Nvx9od73U41KG0Q1aHbh1sO3zvf8J/qX++f5g/7//M75zfWr+hft39nPx+87'
    '3ku8l3tG9PX1dfue9Vn20+E3z6+Hj6mPnc9N7lPcW7P+pTS+/b7fe2n94+tb1f+1rt73rt85rulebl51XL647nXs9pnhpPH08Lz5seuzwmefT18PBQelx1'
    'f9t9rHtP9zbur9t93G59u6Htoto1a/fE7QO3JW65bio3G7f7rgdcp7v2d/V0VbhebvtW22Fto9o6tH3c5r02c9tktPFtY9bmauvNrYe3jmxt3/o7lyMuM1'
    'z6ubi5/OZ83nmZc45zJ2cL56tObzkVOQU72TjdabWt1chWka0atbrvuMtxtGOUY2PHr1ruaDmyZXjL+i1vt9jSorCFqoVFi8+ar2ie1dyz+atm7zeb3iyx'
    'mX2ze/xW3sB3xCPQUw7THeIdGjpcb7qqaUZTl6bf2W+zz7f3tn9mt8+u2M7f7kWTfU2Kmvg0edJ4e+Pcxq0bf9VoVaM+jeo3Ot9wYsOuDZ/abrHV2Na3Pd'
    '1geAO3Bjfrz6jfuf5DmwU2ATbf1ptXr1O9O3Un1HWue9p6gLXcermVj9XZOil1HtUeVltee3It81oTLH+1yLH4zNzHfLrZZVNrUx+TLspGisUoi6gPUJfb'
    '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'
    'BevkBi/BK/ArYK8RvpbuFihAhy/5M/2jR7hc//gK9v+Y/hX0z/WvpP95/ZvQCv2b0r+uf3QT/0v9m1Pj+regFfq3pH9d/7Xom+u/Nv179V+H/u/XvxU1rn'
    '9r+p/Rf11qXP/1qKh/G/rf0/8/rf2vT9+s/W9Ajevflv697X/D/6L+G1FR/42pqP8mtGr7b0dF/dtT4/pvSkX9O9Df65+nv9d/MyrqvzkV9d+CivpvSUX9'
    'O1JR/62o2P47UVH/ztS4/l2oqP/WtKr+22C5LXCVHvq5UVH/+GZLFf2706r696Ci/j2pqH8v+tfa//Z/oH9vWlX/PrSq/n1pVf370b/W/vvTP27/O1BR//'
    'jUC+kEOoMuoCsV9d+Nsi8LifoPgB8IgoCaivoPhh/CdAPCQDiIYO0mFfUfBT+aivqPgR8LuoM4Kuo/nor6T4CfCHqAnkxHVNR/L/jJVNR/b/h9QF+mJyrq'
    'PwV+f6ABqSANpAMtFfWfAX8AFfWfCT8LDASDqKj/bCrqP4eK+s9l7SzIA4NBPtDTCv0b8LsAFFJR/0Xwh4BiKup/KBgGhlNR/yNoVf2PxO9R0gNopv/RVN'
    'T/GPhjwTgwHkwAE5kewWRaof8p+D2V6ZKK+p8OfwZrm5k2wWyhVxfapKL+59Kq+p+H3/PBAirqfyEV9b+IivpfTEX9L6Gi/peCZbRC/8upqP8VVNT/Svir'
    'wGoq6n8NFfW/FqxjuqYV+t/A9A3eYvqmov43U1H/W6io/61U1P/bVNT/O7Sa/qmo/+1U1P8O5oNdVNT/birqfw8V9b+XVtX/Pirqfz8V9X+Aivo/SEX9Hw'
    'KHwREq6v8orap/NnjgOKs/qKj/91gdwtKgov5Pwj/F6hEq6v80rar/M/j9IatXqKj/c1TU/3kq6v8Cq2PAR1TU/8e0qv4/AZfAp1TU/2dsv8zuoKL+r8Bn'
    'PftfUFH/12hV/V9nxwJu1uj/d/pn9v+b6J/Z/8b0X/n+/+/Qf+X7/3+lf2b/M/0z+5/pn9n/lfXP7H+mf2b/G9M/s/+Z/pn9X13/zP6vrn9m/zP9M/uf6Z'
    '/Z/0z/zP5n+mf2P9N/lft/Ktr/xvTP7H+mf2b/V9Z/Zfuf6Z/Z/0z/zP6vrH9m/1fWP7P/mf4r2/9/Rf+V7/8r65/Z/5X1z+z/yvpn9n9l/TP7/6/ov/L9'
    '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'
)


def _dirs():
    try:
        from engine import system as S
        base = Path(S.USER_DIR)
    except Exception:                                          # noqa: BLE001
        base = Path.home() / '.moviescout'
    roms, saves = base / 'roms' / 'snes', base / 'snes_saves'
    for d in (roms, saves):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    return roms, saves


def _err(text, code=400):
    return ({'error': text}, code)


def _is_rom_name(n):
    return str(n).lower().endswith(ROM_EXT + ('.zip',))


def _rom_ok(data):
    return 0x8000 <= len(data) <= MAX_ROM and len(data) % 1024 in (0, 512)


def _rom_bytes(path):
    p = Path(path)
    if not p.is_file() or not _is_rom_name(p.name):
        raise ValueError('Das ist keine SNES-Datei (.sfc, .smc oder .zip).')
    if p.stat().st_size > MAX_ROM * 4:
        raise ValueError('Datei zu groß.')
    if p.name.lower().endswith('.zip'):
        with zipfile.ZipFile(p) as z:
            names = [i for i in z.infolist() if i.filename.lower().endswith(ROM_EXT) and not i.is_dir()]
            if not names:
                raise ValueError('In dieser .zip liegt keine SNES-Datei (.sfc/.smc).')
            if names[0].file_size > MAX_ROM:
                raise ValueError('Spiel zu groß.')
            data = z.read(names[0])
    else:
        data = p.read_bytes()
    if not _rom_ok(data):
        raise ValueError('Das ist keine gültige SNES-Datei (Größe passt nicht).')
    return data


def _gast(req):
    h = req.headers or {}
    return bool(h.get('x-share') or h.get('x-token') or 'ms_share=' in str(h.get('cookie') or ''))


def _id(path):
    return hashlib.sha1(str(path).encode('utf-8')).hexdigest()[:20]


def register(api):
    global _api, _core
    _api = api
    _core = zlib.decompress(base64.b64decode(''.join(_B64)))
    page = _PAGE
    roms_dir, saves_dir = _dirs()

    def config(req):
        return {'ok': str(api.get('ok') or 'A'), 'roms': str(roms_dir), 'gamepad': bool(api.get('gamepad'))}

    def core(req):
        return _core

    def browse(req):
        if _gast(req):
            return _err('Das darf nur der Besitzer dieses Geräts.', 403)
        path = str(req.query.get('path') or '')
        try:
            from engine import medialib as ML
        except Exception:                                      # noqa: BLE001
            return _err('Der Dateibrowser fehlt in dieser MovieScout-Version.')
        if not path:
            out = []
            for z in (api.get('zuletzt') or [])[:8]:
                if Path(z).is_file():
                    out.append({'name': Path(z).stem, 'path': z, 'dir': False, 'size': Path(z).stat().st_size, 'zuletzt': True})
            out.append({'name': 'Meine ROMs (hochgeladen)', 'path': str(roms_dir), 'dir': True})
            for r in ML.roots():
                out.append({'name': r['name'], 'path': r['path'], 'dir': True})
            return {'path': '', 'parent': '', 'entries': out}
        try:
            d = ML.listdir(path)
        except Exception as e:                                 # noqa: BLE001
            return _err(str(e))
        ent = [e for e in d['entries'] if e.get('dir') or _is_rom_name(e['name'])]
        return {'path': d['path'], 'parent': d.get('parent', ''), 'entries': ent}

    def rom(req):
        if _gast(req):
            return _err('Das darf nur der Besitzer dieses Geräts.', 403)
        path = str(req.query.get('path') or '')
        try:
            data = _rom_bytes(path)
        except (ValueError, OSError, zipfile.BadZipFile) as e:
            return _err(str(e))
        z = [x for x in (api.get('zuletzt') or []) if x != path]
        api.set('zuletzt', ([path] + z)[:8])
        return data

    def upload(req):
        if _gast(req):
            return _err('Das darf nur der Besitzer dieses Geräts.', 403)
        if req.method != 'POST':
            return _err('Nur per POST', 405)
        name = ''.join(c for c in Path(str(req.query.get('name') or 'spiel.sfc')).name if c.isalnum() or c in ' ._-()')[:80] or 'spiel.sfc'
        if not _is_rom_name(name):
            return _err('Nur .sfc, .smc oder .zip.')
        data = req.body or b''
        if len(data) > MAX_ROM:
            return _err('Datei zu groß (höchstens 8 MB).')
        if not name.lower().endswith('.zip') and not _rom_ok(data):
            return _err('Das ist keine gültige SNES-Datei.')
        target = roms_dir / name
        n = 1
        while target.exists():
            n += 1
            target = roms_dir / ('%s (%d)%s' % (Path(name).stem, n, Path(name).suffix))
        target.write_bytes(data)
        return {'ok': True, 'path': str(target)}

    def _blob(req, limit, suffix):
        if _gast(req):
            return _err('Das darf nur der Besitzer dieses Geräts.', 403)
        path = str(req.query.get('path') or '')
        if not path:
            return _err('Spiel fehlt.')
        f = saves_dir / (_id(path) + ('.auto' if req.query.get('slot') == 'auto' else '') + suffix)
        if req.method == 'POST':
            body = req.body or b''
            if not body or len(body) > limit:
                return _err('Daten zu groß oder leer.')
            tmp = f.with_name(f.name + '.tmp')
            tmp.write_bytes(body)
            tmp.replace(f)
            return {'ok': True}
        if not f.is_file():
            return b''
        return f.read_bytes()

    def state(req):
        return _blob(req, MAX_STATE, '.state')

    def sram(req):
        return _blob(req, MAX_SRAM, '.sram')

    def padset(req):
        if req.method != 'POST':
            return _err('Nur per POST', 405)
        try:
            j = json.loads((req.body or b'{}').decode('utf-8'))
            p = int(j.get('p'))
            m = int(j.get('m')) & 0xFFF
        except (ValueError, TypeError):
            return _err('Ungültig.')
        if p not in (1, 2):
            return _err('Spieler 1 oder 2.')
        with _PL:
            _PADS[p] = (m, time.time())
        return {'ok': True}

    def pads(req):
        now = time.time()
        out = {'1': 0, '2': 0, 'on': []}
        with _PL:
            for p, (m, t) in _PADS.items():
                if now - t < 2.0:
                    out[str(p)] = m
                    out['on'].append(p)
        return out

    def widget():
        n = sum(1 for e in roms_dir.iterdir() if _is_rom_name(e.name)) if roms_dir.is_dir() else 0
        z = api.get('zuletzt') or []
        return {'icon': '🎮', 'text': 'SNES-Konsole',
                'sub': ('Zuletzt: %s' % Path(z[0]).stem[:40]) if z else ('%d Spiele hochgeladen' % n if n else 'Spiele auswählen und loslegen')}

    api.route('index', lambda req: page)
    api.route('pad', lambda req: _PAD)
    for name, fn in (('config', config), ('core', core), ('browse', browse), ('rom', rom), ('upload', upload), ('state', state), ('sram', sram), ('padset', padset), ('pads', pads)):
        api.route(name, fn)
    api.widget('SNES-Konsole', widget, ttl=30, icon='🎮')
