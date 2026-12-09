# -*- coding: utf-8 -*-
# Rhythmus-Rock
# IT('s) Possible 
# 2026.12.09
import random
import threading
import time

EXT_ID = 'rhythmus'
EXT_GUEST = True
EXT_NAME = 'Rhythmus-Rock'
EXT_DESCRIPTION = 'Rhythmusspiel für die Familie: Noten fallen auf dem Fernseher, getippt wird mit Handy, Touch oder Fernbedienung. Vier eigene Lieder, drei Stufen, bis zu 6 Spieler gleichzeitig, Rekordliste.'
EXT_LINKS = [('Rhythmus-Rock öffnen', 'index')]
EXT_SETTINGS = []

MAX_SPIELER = 6
TIMEOUT = 45.0
VORLAUF = 6.0
NACHLAUF = 3.0
STUFEN = ['Leicht', 'Normal', 'Schwer']

LIEDER = [
    {'id': 'popcorn', 'name': 'Popcorn-Parade', 'bpm': 118, 'wurzel': 60, 'skala': [0, 2, 4, 5, 7, 9, 11], 'folge': [0, 4, 5, 3],
     'takte': 36, 'seed': 11, 'stil': 'pop'},
    {'id': 'nacht', 'name': 'Nachtfahrt', 'bpm': 100, 'wurzel': 57, 'skala': [0, 2, 3, 5, 7, 8, 10], 'folge': [0, 5, 2, 6],
     'takte': 32, 'seed': 23, 'stil': 'chill'},
    {'id': 'disco', 'name': 'Disco-Schnitzel', 'bpm': 120, 'wurzel': 62, 'skala': [0, 2, 3, 5, 7, 9, 10], 'folge': [0, 3, 0, 4],
     'takte': 36, 'seed': 37, 'stil': 'disco'},
    {'id': 'rakete', 'name': 'Raketen-Rock', 'bpm': 138, 'wurzel': 64, 'skala': [0, 2, 3, 5, 7, 8, 10], 'folge': [0, 5, 6, 4],
     'takte': 40, 'seed': 51, 'stil': 'rock'},
]

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'spieler': {}, 'lied': LIEDER[0]['id'], 'stufe': 1, 't0': 0.0, 'dauer': 0.0, 'zuschauer': {},
            'beendet': True, 'rekord_von': []}


S.update(neu())


def lied_von(lid):
    for x in LIEDER:
        if x['id'] == lid:
            return x
    return LIEDER[0]


def dauer_von(lied):
    return lied['takte'] * 4 * 60.0 / lied['bpm'] + 1.5


def neuer_spieler(name):
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'zuletzt': time.time(), 'punkte': 0, 'combo': 0, 'maxcombo': 0,
            'perfekt': 0, 'gut': 0, 'ok': 0, 'daneben': 0, 'urteil': '', 'urteil_nr': 0}


def _zahl(v, hi):
    try:
        return max(0, min(hi, int(v)))
    except (TypeError, ValueError):
        return 0


def werte_uebernehmen(p, d):
    p['punkte'] = max(p['punkte'], _zahl(d.get('punkte'), 2000000))
    p['maxcombo'] = max(p['maxcombo'], _zahl(d.get('maxcombo'), 5000))
    p['combo'] = _zahl(d.get('combo'), 5000)
    for k in ('perfekt', 'gut', 'ok', 'daneben'):
        p[k] = max(p[k], _zahl(d.get(k), 5000))
    u = str(d.get('urteil') or '')[:10]
    if u and u != p['urteil']:
        p['urteil_nr'] += 1
    if u:
        p['urteil'] = u


def rekord_schluessel(s):
    return '%s:%d' % (s['lied'], s['stufe'])


def rekord(s):
    try:
        d = _api.get('rekorde', {}) if _api else {}
        d = d if isinstance(d, dict) else {}
        r = d.get(rekord_schluessel(s))
        return r if isinstance(r, dict) else None
    except Exception:
        return None


def _speichern(s):
    s['rekord_von'] = []
    menschen = list(s['spieler'].values())
    if not menschen:
        return
    try:
        d = _api.get('rekorde', {}) if _api else {}
        d = d if isinstance(d, dict) else {}
        key = rekord_schluessel(s)
        bestes = d.get(key) if isinstance(d.get(key), dict) else {'punkte': 0}
        for p in sorted(menschen, key=lambda q: -q['punkte']):
            if p['punkte'] > int(bestes.get('punkte', 0)):
                bestes = {'name': p['name'], 'punkte': p['punkte']}
                s['rekord_von'] = [p['name']]
        d[key] = bestes
        if _api:
            _api.set('rekorde', d)
        if len(menschen) > 1:
            top = max(p['punkte'] for p in menschen)
            if top > 0:
                sd = _api.get('siege', {}) if _api else {}
                sd = sd if isinstance(sd, dict) else {}
                for p in menschen:
                    if p['punkte'] == top:
                        sd[p['name']] = int(sd.get(p['name'], 0)) + 1
                if _api:
                    _api.set('siege', sd)
    except Exception:
        pass


def vorwaerts(s, jetzt):
    for pid in [k for k, p in s['spieler'].items() if jetzt - p['zuletzt'] > TIMEOUT]:
        del s['spieler'][pid]
    for cid in [c for c, t in s['zuschauer'].items() if jetzt - t > 6.0]:
        del s['zuschauer'][cid]
    if not s['spieler']:
        z = s['zuschauer']
        lied, stufe = s['lied'], s['stufe']
        s.clear()
        s.update(neu())
        s['zuschauer'] = z
        s['lied'], s['stufe'] = lied, stufe
        return
    if s['status'] == 'start' and jetzt >= s['t0']:
        s['status'] = 'laeuft'
    if s['status'] == 'laeuft' and jetzt >= s['t0'] + s['dauer'] + NACHLAUF:
        s['status'] = 'ende'
        if not s['beendet']:
            s['beendet'] = True
            _speichern(s)


def sicht(s, jetzt):
    lied = lied_von(s['lied'])
    liste = []
    for p in s['spieler'].values():
        liste.append({'name': p['name'], 'punkte': p['punkte'], 'combo': p['combo'], 'maxcombo': p['maxcombo'],
                      'perfekt': p['perfekt'], 'gut': p['gut'], 'ok': p['ok'], 'daneben': p['daneben'],
                      'urteil': p['urteil'], 'urteil_nr': p['urteil_nr']})
    return {'status': s['status'], 'lied': s['lied'], 'stufe': s['stufe'], 'stufen': STUFEN, 't0': s['t0'], 'dauer': s['dauer'] or dauer_von(lied),
            'jetzt': jetzt, 'spieler': liste, 'zuschauer': len(s['zuschauer']), 'platz': MAX_SPIELER - len(s['spieler']),
            'lieder': LIEDER, 'rekord': rekord(s), 'rekord_von': list(s['rekord_von'])}


def register(api):
    global _api
    _api = api

    def nur_post(fn):
        def wrap(req):
            if req.method != 'POST':
                return ({'error': 'Nur per POST'}, 405)
            return fn(req.json if isinstance(req.json, dict) else {})
        return wrap

    def takt():
        jetzt = time.time()
        vorwaerts(S, jetzt)
        return jetzt

    def spieler_von(d):
        pid = str(d.get('pid') or '')
        p = S['spieler'].get(pid)
        if p is None or p['token'] != d.get('token'):
            return None, None
        return pid, p

    def beitreten(d):
        name = str(d.get('name') or 'Spieler').strip()[:16] or 'Spieler'
        with _lock:
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Das Lied läuft schon – schau zu, beim nächsten Mal spielst du mit.'}, 409)
            if len(S['spieler']) >= MAX_SPIELER:
                return ({'error': 'Alle %d Plätze sind besetzt – du kannst zuschauen.' % MAX_SPIELER}, 409)
            namen = [p['name'] for p in S['spieler'].values()]
            basis, n = name[:13], 2
            while name in namen:
                name = '%s %d' % (basis, n)
                n += 1
            pid = '%08x' % random.getrandbits(32)
            while pid in S['spieler']:
                pid = '%08x' % random.getrandbits(32)
            p = neuer_spieler(name)
            S['spieler'][pid] = p
            return {'pid': pid, 'token': p['token'], 'name': name}

    def tick(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                takt()
                return {'error': 'weg'}
            p['zuletzt'] = time.time()
            if S['status'] in ('start', 'laeuft', 'ende') and isinstance(d.get('werte'), dict):
                werte_uebernehmen(p, d['werte'])
            jetzt = takt()
            if pid not in S['spieler']:
                return {'error': 'weg'}
            return sicht(S, jetzt)

    def zustand(req):
        with _lock:
            cid = str((req.query or {}).get('c') or '')[:24] if isinstance(req.query, dict) else ''
            if cid:
                S['zuschauer'][cid] = time.time()
            jetzt = takt()
            r = sicht(S, jetzt)
            siege = _api.get('siege', {}) or {}
            r['rang'] = sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []
            return r

    def wahl(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] in ('wartet', 'ende'):
                if d.get('lied') in [x['id'] for x in LIEDER]:
                    S['lied'] = d['lied']
                if d.get('stufe') in (0, 1, 2):
                    S['stufe'] = d['stufe']
            return {'ok': True}

    def start(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] in ('wartet', 'ende'):
                lied = lied_von(S['lied'])
                for q in S['spieler'].values():
                    q.update({'punkte': 0, 'combo': 0, 'maxcombo': 0, 'perfekt': 0, 'gut': 0, 'ok': 0, 'daneben': 0, 'urteil': '', 'urteil_nr': 0})
                S['status'] = 'start'
                S['t0'] = jetzt + VORLAUF
                S['dauer'] = dauer_von(lied)
                S['beendet'] = False
                S['rekord_von'] = []
            return {'ok': True}

    def zurueck(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] == 'ende':
                S['status'] = 'wartet'
                S['rekord_von'] = []
            return {'ok': True}

    def verlassen(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is not None:
                del S['spieler'][pid]
                takt()
            return {'ok': True}

    def widget():
        with _lock:
            takt()
            namen = [q['name'] for q in S['spieler'].values()]
            if S['status'] in ('start', 'laeuft') and namen:
                return {'icon': '🎸', 'text': 'Rhythmus-Rock läuft', 'sub': '%s · %d Spieler' % (lied_von(S['lied'])['name'], len(namen))}
            if namen:
                return {'icon': '🎸', 'text': 'Rhythmus-Rock: %s wartet' % namen[0][:16], 'sub': 'Mitspielen: Rhythmus-Rock öffnen'}
        d = _api.get('rekorde', {}) or {}
        if isinstance(d, dict) and d:
            b = max((v for v in d.values() if isinstance(v, dict)), key=lambda v: v.get('punkte', 0), default=None)
            if b:
                return {'icon': '🎸', 'text': 'Rhythmus-Rock', 'sub': 'Rekord: %s (%d)' % (b.get('name', '?'), b.get('punkte', 0))}
        return {'icon': '🎸', 'text': 'Rhythmus-Rock', 'sub': 'Mit Handys mitspielen'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('wahl', nur_post(wahl))
    api.route('start', nur_post(start))
    api.route('zurueck', nur_post(zurueck))
    api.route('verlassen', nur_post(verlassen))
    api.route('rekorde', lambda req: _api.get('rekorde', {}) or {})
    api.widget('Rhythmus-Rock', widget, ttl=5, icon='🎸')


def on_load():
    pass


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Rhythmus-Rock</title>
<style>
:root{--bg:#120a24;--ink:#120a24;--gold:#ffc83d;--acc:#4da3ff;--mut:#b4a6d8;--panel:#241546}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.5vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif}
#app{height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr) auto;gap:.4em;padding:.4em .6em}
#kopf{display:flex;justify-content:space-between;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.4em;color:var(--gold);letter-spacing:.05em}
#info{color:var(--mut);text-align:right}
#haupt{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:.8em;min-height:0}
@media (max-aspect-ratio:1/1){#haupt{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto}}
#buehne{position:relative;min-height:0;border-radius:1em;overflow:hidden;background:#0b0618}
#cv{width:100%;height:100%;display:block;touch-action:none}
#zaehler{position:absolute;inset:0;display:none;place-items:center;font-size:6em;font-weight:900;color:#fff;text-shadow:0 .05em 0 #000;pointer-events:none}
#lobby,#ergebnis{position:absolute;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:.5em;background:rgba(11,6,24,.94);padding:1em;overflow:auto;text-align:center}
#lobby h2,#ergebnis h2{font-size:1.8em;color:var(--gold)}
.z{display:flex;align-items:center;justify-content:center;gap:.6em;min-width:15em;background:var(--panel);border:.18em solid transparent;border-radius:.8em;padding:.4em 1em;font-weight:800;cursor:pointer}
.z.f{border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
.z.b{background:var(--gold);color:var(--ink);box-shadow:0 .2em 0 #0a0518}
.z.dis{opacity:.45}
.z .w{flex:1;text-align:center}
.z .p{color:var(--gold);font-size:1.3em}
#nm{font:inherit;font-weight:800;background:#fff;color:var(--ink);border:.18em solid #7d8db0;border-radius:.8em;padding:.4em 1em;width:12em;text-align:center}
#nm.f{border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
#hilfe{color:var(--mut);max-width:30em}
#rek{color:var(--gold);font-weight:800}
#brett{background:var(--panel);border-radius:.8em;padding:.5em .7em;display:flex;flex-direction:column;gap:.35em;overflow:auto;min-height:0}
#brett h3{font-size:1em;color:var(--mut)}
.sp{display:grid;grid-template-columns:1fr auto;gap:0 .6em;background:rgba(255,255,255,.08);border-radius:.6em;padding:.25em .6em;font-weight:800}
.sp.ich{outline:2px solid var(--acc)}
.sp .n{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sp .p{color:var(--gold);text-align:right}
.sp .u{font-size:.8em;color:var(--mut)}
.sp .u b{color:#7dffa0}
.sp .c{font-size:.8em;text-align:right;color:var(--mut)}
#pads{display:none;gap:.5em;padding:.2em 0}
#pads.an{display:flex}
#pads div{flex:1;height:min(20vh,20vw);border-radius:.9em;display:grid;place-items:center;font-size:2.2em;font-weight:900;color:#fff;box-shadow:0 .2em 0 rgba(0,0,0,.5);touch-action:none}
#pads div.d{transform:translateY(.15em);box-shadow:none;filter:brightness(1.4)}
.er{display:flex;justify-content:space-between;gap:1em;background:var(--panel);margin:.2em auto;width:min(92%,30em);padding:.4em 1em;border-radius:.7em;font-weight:800;text-align:left}
.er small{display:block;color:var(--mut);font-weight:600}
#menu{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,5,24,.88);text-align:center;padding:1em;z-index:5}
#menu>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #0a0518}
#menu h2{margin-bottom:.4em}
#menu .z{background:#e9e4f7;color:var(--ink);margin:.4em auto}
#menu .z.f{border-color:var(--acc)}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
</style></head><body>
<div id="app">
<div id="kopf"><b>🎸 RHYTHMUS-ROCK</b><span id="info"></span></div>
<div id="haupt">
<section id="buehne"><canvas id="cv"></canvas><div id="zaehler"></div><div id="lobby"></div><div id="ergebnis"></div></section>
<section id="brett"><h3>Spieler</h3><div id="liste"></div></section>
</div>
<div id="pads"></div>
</div>
<div id="menu"><div><h2>Pause</h2><div id="menubtn"></div></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
const FARBE=['#2f7de1','#f08a24','#2fa84f','#f5c518'],FORM=['●','■','▲','◆'];
const TASTEN={ArrowLeft:0,ArrowDown:1,ArrowUp:2,ArrowRight:3,'1':0,'2':1,'3':2,'4':3,a:0,s:1,d:2,f:3};
const CID=Math.random().toString(36).slice(2,12);
let me=null,st=null,fi=0,btnSig='',lastKey='',menuOpen=false,mi=0,busy=false,toastT=0,musikPref=null,versatz=0,off=0,samples=[];
let bau=null,bauKey='',chart=[],ni=0,ps=null,fx=[],lastU=0,ac=null,master=null,noise=null,ai=0,audioTimer=null,musikAn=false,beendetGesendet=false,testAuto=null,flash=[0,0,0,0];
try{me=JSON.parse(sessionStorage.getItem('rhythmus.me')||'null')}catch(e){}
try{const v=localStorage.getItem('rhythmus.musik');musikPref=v===null?null:v==='1';versatz=+(localStorage.getItem('rhythmus.versatz')||0)||0}catch(e){}
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2600)}
function esc(t){return String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function jetzt(){return (Date.now()+off)/1000}
function liedT(){return st?jetzt()-st.t0:0}
function rng(seed){let a=seed>>>0;return function(){a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296}}
const RHYTHMEN={
  pop:[[1,0,1,0,1,1,0,0],[1,0,0,1,1,0,1,0],[1,1,1,0,1,0,1,0],[1,0,1,1,0,1,0,0],[1,0,0,0,1,0,1,1]],
  chill:[[1,0,0,0,1,0,1,0],[1,0,0,1,0,0,1,0],[1,0,1,0,0,0,1,0],[1,0,0,0,1,0,0,0]],
  disco:[[1,0,1,1,0,1,1,0],[1,1,0,1,1,0,1,0],[0,1,1,0,1,1,0,1],[1,0,1,0,1,1,0,1]],
  rock:[[1,0,1,1,1,0,1,0],[1,1,0,1,1,1,0,0],[1,0,1,0,1,1,1,0],[1,1,1,0,1,0,1,1]]};
function bauen(p,stufe){
  const r=rng(p.seed),r2=rng(p.seed*3+7),beat=60/p.bpm,n=p.skala.length;
  const deg=(k)=>p.skala[((k%n)+n)%n]+12*Math.floor(k/n);
  const ev=[],mel=[];const lo=n-1,hi=2*n+2;let prev=n+2;
  const pats=RHYTHMEN[p.stil]||RHYTHMEN.pop;
  for(let b=0;b<p.takte;b++){
    const d=p.folge[b%p.folge.length],t0=b*4*beat;
    ev.push({t:t0,y:'pad',m:[p.wurzel+deg(d)-12,p.wurzel+deg(d+2)-12,p.wurzel+deg(d+4)-12],d:4*beat});
    for(let s=0;s<8;s++){const t=t0+s*beat/2;
      if(p.stil==='pop'){if(s===0||s===4)ev.push({t,y:'bass',m:p.wurzel+deg(d)-24,d:beat*1.8});if(s%2===0)ev.push({t,y:'hat',d:.05});if(s===0||s===4)ev.push({t,y:'kick'});if(s===2||s===6)ev.push({t,y:'snare'})}
      else if(p.stil==='chill'){if(s===0)ev.push({t,y:'bass',m:p.wurzel+deg(d)-24,d:beat*3.6});if(s===0||s===5)ev.push({t,y:'kick'});if(s===2||s===6)ev.push({t,y:'snare',l:1});if(s%2===0)ev.push({t,y:'hat',d:.04,l:1})}
      else if(p.stil==='disco'){if(s%2===0)ev.push({t,y:'kick'});if(s%2===1)ev.push({t,y:'bass',m:p.wurzel+deg(d)-12,d:beat*.45});if(s%2===0)ev.push({t,y:'bass',m:p.wurzel+deg(d)-24,d:beat*.45});if(s===2||s===6)ev.push({t,y:'snare'});if(s%2===1)ev.push({t,y:'hat',d:.09})}
      else{ev.push({t,y:'bass',m:p.wurzel+deg(d)-24,d:beat*.45});if(s===0||s===3||s===4)ev.push({t,y:'kick'});if(s===2||s===6)ev.push({t,y:'snare'});ev.push({t,y:'hat',d:.04});if(s===0&&b%4===0)ev.push({t,y:'crash'})}}
    if(b>=2&&b<p.takte-1){
      const pat=pats[Math.floor(r()*pats.length)];
      const ons=[];for(let s=0;s<8;s++)if(pat[s])ons.push(s);
      ons.forEach((s,oi)=>{
        let k;const cands=[];for(let q=lo;q<=hi;q++){const m=((q-d)%n+n)%n;if(m===0||m===2||m===4)cands.push(q)}
        if(s%2===0||oi===ons.length-1){cands.sort((a,c)=>Math.abs(a-prev)-Math.abs(c-prev));k=cands[Math.floor(r()*Math.min(2,cands.length))];if(oi===ons.length-1&&b%4===3)k=cands.filter(q=>(((q-d)%n)+n)%n===0)[0]||k}
        else{k=prev+(r()<.5?-1:1)*(r()<.7?1:2);k=Math.max(lo,Math.min(hi,k))}
        prev=k;const nxt=oi<ons.length-1?ons[oi+1]:8;
        const t=t0+s*beat/2;mel.push({t,y:'lead',m:p.wurzel+deg(k),d:Math.max(.12,(nxt-s)*beat/2*.9),k,s,solo:r2()});ev.push(mel[mel.length-1])})}}
  ev.sort((a,c)=>a.t-c.t);
  const gap=[.45,.28,.16][stufe],notes=[];let last=-9,lastL=-1,same=0;
  const take=(t,l)=>{if(t-last<gap)return false;notes.push({t,l,state:0});last=t;return true};
  const rk=mel.map((e,i)=>({i,v:e.k+r2()*.9})).sort((x,y)=>x.v-y.v);rk.forEach((x,pos)=>{mel[x.i].lane=Math.min(3,Math.floor(pos*4/mel.length))});
  mel.forEach(e=>{if(stufe===0&&e.s%2===1)return;let l=e.lane;
    if(l===lastL){same++;if(same>=3){l=(l+1+Math.floor(e.solo*2))%4;same=0}}else same=0;
    if(take(e.t,l))lastL=l});
  if(stufe===2){const extra=[];ev.forEach(e=>{if(e.y==='kick'&&e.t>2*4*beat&&e.t<(p.takte-1)*4*beat&&r2()<.5)extra.push(e.t)});
    extra.forEach(t=>{if(notes.every(x=>Math.abs(x.t-t)>=gap)){notes.push({t,l:Math.floor(r2()*4),state:0})}});notes.sort((a,c)=>a.t-c.t)}
  return {ev,notes}}
function stufeAnnahme(){return st?st.stufe:1}
function liedDaten(){return st&&st.lieder.find(x=>x.id===st.lied)||null}
function baueWennNoetig(){
  const L=liedDaten();if(!L||!st||!['start','laeuft','ende'].includes(st.status))return;
  const key=L.id+'|'+st.stufe+'|'+st.t0;if(key===bauKey)return;bauKey=key;
  bau=bauen(L,st.stufe);chart=bau.notes;ni=0;fx=[];ps={punkte:0,combo:0,maxcombo:0,perfekt:0,gut:0,ok:0,daneben:0,urteil:''};beendetGesendet=false;ai=0;stopAudio();musikAn=musikPref===null?(!me||st.zuschauer===0):musikPref;if(musikAn&&st.status!=='ende')startAudio()}
function entsperren(){try{if(!ac){ac=new (window.AudioContext||window.webkitAudioContext)();master=ac.createGain();master.gain.value=.7;master.connect(ac.destination);const b=ac.createBuffer(1,ac.sampleRate,ac.sampleRate),d=b.getChannelData(0);let x=12345;for(let i=0;i<d.length;i++){x=(x*1664525+1013904223)>>>0;d[i]=(x/4294967296)*2-1}noise=b;if(musikAn&&st&&(st.status==='start'||st.status==='laeuft')&&!audioTimer)startAudio()}if(ac.state==='suspended')ac.resume()}catch(e){}}
function frq(m){return 440*Math.pow(2,(m-69)/12)}
function ton(f,w,d,typ,v,fl){const o=ac.createOscillator(),g=ac.createGain();o.type=typ;o.frequency.value=f;let out=o;if(fl){const bq=ac.createBiquadFilter();bq.type='lowpass';bq.frequency.value=fl;o.connect(bq);out=bq}out.connect(g);g.connect(master);g.gain.setValueAtTime(0.0001,w);g.gain.exponentialRampToValueAtTime(v,w+.01);g.gain.exponentialRampToValueAtTime(0.0001,w+d);o.start(w);o.stop(w+d+.05)}
function rausch(w,d,v,typ,fr){const s=ac.createBufferSource(),g=ac.createGain(),bq=ac.createBiquadFilter();s.buffer=noise;bq.type=typ;bq.frequency.value=fr;s.connect(bq);bq.connect(g);g.connect(master);g.gain.setValueAtTime(v,w);g.gain.exponentialRampToValueAtTime(0.0001,w+d);s.start(w);s.stop(w+d+.05)}
function spiele(e,w){
  if(e.y==='lead'){ton(frq(e.m),w,e.d,'square',.07,2600)}
  else if(e.y==='bass'){ton(frq(e.m),w,Math.min(e.d,2),'sawtooth',.16,420)}
  else if(e.y==='pad'){e.m.forEach(m=>ton(frq(m+12),w,e.d*.98,'sine',.035))}
  else if(e.y==='kick'){const o=ac.createOscillator(),g=ac.createGain();o.frequency.setValueAtTime(140,w);o.frequency.exponentialRampToValueAtTime(40,w+.12);o.connect(g);g.connect(master);g.gain.setValueAtTime(.55,w);g.gain.exponentialRampToValueAtTime(0.0001,w+.18);o.start(w);o.stop(w+.2)}
  else if(e.y==='snare'){rausch(w,e.l?.1:.16,e.l?.14:.28,'bandpass',1800)}
  else if(e.y==='hat'){rausch(w,e.d||.05,e.l?.05:.09,'highpass',7000)}
  else if(e.y==='crash'){rausch(w,.9,.12,'highpass',4500)}}
function startAudio(){if(!ac)return;ai=0;clearInterval(audioTimer);audioTimer=setInterval(planen,80);planen()}
function stopAudio(){clearInterval(audioTimer);audioTimer=null}
function planen(){
  if(!ac||!bau||!st)return;const t=liedT();
  if(st.status==='ende'||t>st.dauer+1){stopAudio();return}
  while(ai<bau.ev.length&&bau.ev[ai].t<t-.05)ai++;
  while(ai<bau.ev.length&&bau.ev[ai].t<t+.7){const e=bau.ev[ai++];const w=ac.currentTime+Math.max(0,e.t-t);try{spiele(e,w)}catch(x){}}}
const URTEILE={perfekt:['PERFEKT',100,'#7dffa0'],gut:['GUT',60,'#ffe066'],ok:['OK',30,'#9fd0ff']};
function druck(l){
  if(!bau||!st||st.status!=='laeuft'||!ps||!me)return false;
  const t=liedT()-versatz/1000;flash[l]=performance.now();
  let best=-1,bd=1;
  for(let i=ni;i<chart.length;i++){const n=chart[i];if(n.t>t+.2)break;if(n.state!==0||n.l!==l)continue;const d=Math.abs(n.t-t);if(d<bd){bd=d;best=i}}
  if(best<0||bd>.19)return false;
  const n=chart[best];n.state=1;const k=bd<=.07?'perfekt':bd<=.13?'gut':'ok';
  ps[k]++;ps.combo++;ps.maxcombo=Math.max(ps.maxcombo,ps.combo);
  const mult=Math.min(4,1+Math.floor(ps.combo/10));ps.punkte+=URTEILE[k][1]*mult;ps.urteil=URTEILE[k][0];
  fx.push({l,t:performance.now(),txt:URTEILE[k][0],col:URTEILE[k][2]});lastU=performance.now();
  if(k==='perfekt'){try{navigator.vibrate&&navigator.vibrate(12)}catch(e){}}
  return true}
function verpasste(){
  if(!bau||!ps||!me||!st||st.status!=='laeuft')return;const t=liedT()-versatz/1000;
  while(ni<chart.length&&(chart[ni].state!==0||chart[ni].t<t-.19)){if(chart[ni].state===0){chart[ni].state=2;ps.daneben++;ps.combo=0;ps.urteil='DANEBEN';fx.push({l:chart[ni].l,t:performance.now(),txt:'DANEBEN',col:'#ff8f8f'})}ni++}}
function items(){
  const s=st?st.status:'wartet';
  if(!me){return (s==='wartet'||s==='ende')?[{k:'input'},{k:'btn',t:'Mitspielen',a:join}]:[]}
  if(s==='wartet')return [{k:'sel',t:'Lied',v:()=>liedDaten().name,l:()=>wechsel('lied',-1),r:()=>wechsel('lied',1)},{k:'sel',t:'Stufe',v:()=>st.stufen[st.stufe],l:()=>wechsel('stufe',-1),r:()=>wechsel('stufe',1)},{k:'btn',t:'Los geht’s',a:start},{k:'btn',t:'Platz verlassen',a:leave}];
  if(s==='ende')return [{k:'btn',t:'Nochmal',a:zurueck},{k:'btn',t:'Platz verlassen',a:leave}];
  return []}
async function wechsel(was,d){if(was==='lied'){const i=st.lieder.findIndex(x=>x.id===st.lied);const n=st.lieder[(i+d+st.lieder.length)%st.lieder.length];await post('wahl',auth({lied:n.id}))}else{await post('wahl',auth({stufe:(st.stufe+d+3)%3}))}poll(true)}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Spieler';try{localStorage.setItem('rhythmus.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('rhythmus.me',JSON.stringify(r))}catch(e){}fi=2;entsperren();poll(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;btnSig='';try{sessionStorage.removeItem('rhythmus.me')}catch(e){}fi=0;bauKey='';draw()}
async function start(){entsperren();const r=await post('start',auth());if(r.error==='weg')forget();else poll(true)}
async function zurueck(){const r=await post('zurueck',auth());if(r.error==='weg')forget();else poll(true)}
function setMenu(v){menuOpen=v;mi=0;$('#menu').style.display=v?'grid':'none';if(v)menuDraw()}
function musikText(){return musikPref===null?'Musik hier: automatisch':(musikPref?'Musik hier: an':'Musik hier: aus')}
function menuItems(){return [{t:'Weiterspielen',a:()=>setMenu(false)},{t:musikText(),l:()=>musikSet(-1),r:()=>musikSet(1),a:()=>musikSet(1)},{t:'Tipp-Versatz: '+(versatz>0?'+':'')+versatz+' ms',l:()=>vSet(-10),r:()=>vSet(10)},{t:'Platz verlassen',a:()=>{setMenu(false);leave()},show:!!me},{t:'Beenden',a:closeGame}].filter(x=>x.show!==false)}
function musikSet(d){const o=[null,true,false];let i=o.indexOf(musikPref);i=(i+d+3)%3;musikPref=o[i];try{if(musikPref===null)localStorage.removeItem('rhythmus.musik');else localStorage.setItem('rhythmus.musik',musikPref?'1':'0')}catch(e){}bauKey='';entsperren();baueWennNoetig();menuDraw()}
function vSet(d){versatz=Math.max(-300,Math.min(300,versatz+d));try{localStorage.setItem('rhythmus.versatz',String(versatz))}catch(e){}menuDraw()}
function menuDraw(){const l=menuItems();mi=Math.min(mi,l.length-1);const h=$('#menubtn');h.innerHTML='';l.forEach((x,i)=>{const b=document.createElement('div');b.className='z'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;(x.a||x.r||(()=>{}))()};h.appendChild(b)})}
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
function laeuft(){return !!(st&&['start','laeuft'].includes(st.status)&&me)}
const EMB=window.parent!==window;
window.msBack=function(){if(menuOpen){if(me)post('verlassen',auth());return false}setMenu(true);return true};
document.addEventListener('keydown',e=>{
  entsperren();
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const inp=document.activeElement&&document.activeElement.tagName==='INPUT';
  if(inp){if(k==='Enter'){e.preventDefault();document.activeElement.blur();fi=1;draw();join()}else if(k==='ArrowDown'||k==='ArrowUp'||k==='Escape'){e.preventDefault();document.activeElement.blur();draw()}return}
  if(menuOpen){const l=menuItems();if(k==='ArrowDown'){e.preventDefault();mi=Math.min(l.length-1,mi+1);menuDraw()}else if(k==='ArrowUp'){e.preventDefault();mi=Math.max(0,mi-1);menuDraw()}else if(k==='ArrowLeft'){e.preventDefault();l[mi].l&&l[mi].l()}else if(k==='ArrowRight'){e.preventDefault();l[mi].r&&l[mi].r()}else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();(l[mi].a||l[mi].r||(()=>{}))()}else if(back){e.preventDefault();setMenu(false)}return}
  if(laeuft()&&!back){const l=TASTEN[k];if(l!==undefined){e.preventDefault();if(!e.repeat)druck(l);return}}
  if(back){e.preventDefault();setMenu(true);return}
  const it=items();
  if(k==='ArrowDown'){e.preventDefault();fi=Math.min(it.length-1,fi+1);btnSig='';draw()}else if(k==='ArrowUp'){e.preventDefault();fi=Math.max(0,fi-1);btnSig='';draw()}
  else if(k==='ArrowLeft'){e.preventDefault();it[fi]&&it[fi].l&&it[fi].l()}else if(k==='ArrowRight'){e.preventDefault();it[fi]&&it[fi].r&&it[fi].r()}
  else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();const x=it[fi];if(!x)return;if(x.k==='input')$('#nm').focus();else if(x.k==='sel')x.r();else x.a()}});
document.addEventListener('pointerdown',entsperren);
$('#lobby').addEventListener('click',e=>{const t=e.target.closest('[data-i]');if(!t)return;const it=items();const i=+t.dataset.i,x=it[i];if(!x)return;fi=i;if(x.k==='sel'){const side=e.target.closest('[data-s]');if(side&&side.dataset.s==='l')x.l();else x.r()}else if(x.k==='btn')x.a()});
$('#ergebnis').addEventListener('click',e=>{const t=e.target.closest('[data-i]');if(!t)return;const x=items()[+t.dataset.i];if(x&&x.a)x.a()});
function padsBauen(){const p=$('#pads');p.innerHTML='';for(let l=0;l<4;l++){const d=document.createElement('div');d.style.background=FARBE[l];d.style.color=l===3?'#120a24':'#fff';d.textContent=FORM[l];
  d.addEventListener('pointerdown',e=>{e.preventDefault();d.classList.add('d');druck(l)});const up=()=>d.classList.remove('d');d.addEventListener('pointerup',up);d.addEventListener('pointercancel',up);d.addEventListener('pointerleave',up);p.appendChild(d)}}
padsBauen();
$('#cv').addEventListener('pointerdown',e=>{if(!laeuft()||(navigator.maxTouchPoints>0&&innerHeight>innerWidth))return;const r=e.target.getBoundingClientRect();const l=Math.min(3,Math.max(0,Math.floor((e.clientX-r.left)/r.width*4)));druck(l)});
function zeichne(){
  const cv=$('#cv');const dpr=window.devicePixelRatio||1;const W=Math.max(1,Math.round(cv.clientWidth*dpr)),H=Math.max(1,Math.round(cv.clientHeight*dpr));
  if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H}
  const x=cv.getContext('2d');x.clearRect(0,0,W,H);
  const g=x.createLinearGradient(0,0,0,H);g.addColorStop(0,'#0b0618');g.addColorStop(1,'#26104a');x.fillStyle=g;x.fillRect(0,0,W,H);
  const t=liedT();const hitY=H*.84,topY=H*.04,lw=W/4;const appr=[2.0,1.7,1.45][st?st.stufe:1];
  for(let l=0;l<4;l++){x.fillStyle=l%2?'rgba(255,255,255,.04)':'rgba(255,255,255,.08)';x.fillRect(l*lw,0,lw,H);
    const f=Math.max(0,1-(performance.now()-flash[l])/200);if(f>0){x.fillStyle=FARBE[l];x.globalAlpha=.35*f;x.fillRect(l*lw,hitY-H*.25,lw,H*.25+H*.08);x.globalAlpha=1}}
  x.strokeStyle='rgba(255,255,255,.2)';x.lineWidth=2*dpr;for(let l=1;l<4;l++){x.beginPath();x.moveTo(l*lw,0);x.lineTo(l*lw,H);x.stroke()}
  for(let l=0;l<4;l++){x.strokeStyle=FARBE[l];x.lineWidth=4*dpr;x.beginPath();x.arc(l*lw+lw/2,hitY,Math.min(lw*.36,H*.06),0,7);x.stroke()}
  if(st&&['laeuft','start'].includes(st.status)&&chart.length){
    const sz=Math.min(lw*.34,H*.055);
    for(let i=chart.length-1;i>=0;i--){const n=chart[i];const y=hitY-(n.t-t)/appr*(hitY-topY);if(y<-sz||y>H+sz)continue;if(n.state===1)continue;
      x.globalAlpha=n.state===2?.3:1;const cx=n.l*lw+lw/2;x.fillStyle=FARBE[n.l];x.beginPath();x.arc(cx,y,sz,0,7);x.fill();x.strokeStyle='#fff';x.lineWidth=3*dpr;x.stroke();
      x.fillStyle=n.l===3?'#120a24':'#fff';x.font='bold '+Math.round(sz*1.1)+'px sans-serif';x.textAlign='center';x.textBaseline='middle';x.fillText(FORM[n.l],cx,y+1);x.globalAlpha=1}}
  const now=performance.now();fx=fx.filter(f=>now-f.t<700);
  fx.forEach(f=>{const a=1-(now-f.t)/700;x.globalAlpha=a;x.fillStyle=f.col;x.font='bold '+Math.round(H*.035)+'px sans-serif';x.textAlign='center';x.fillText(f.txt,f.l*lw+lw/2,hitY-H*.09-(1-a)*H*.08);x.globalAlpha=1});
  if(ps&&me&&st&&st.status==='laeuft'){x.fillStyle='#fff';x.font='bold '+Math.round(H*.05)+'px sans-serif';x.textAlign='left';x.fillText(ps.punkte,W*.03,H*.07);
    if(ps.combo>=3){x.textAlign='right';x.fillStyle='#ffc83d';x.fillText(ps.combo+'er Serie  x'+Math.min(4,1+Math.floor(ps.combo/10)),W*.97,H*.07)}}}
function schleife(){
  try{baueWennNoetig();verpasste();
    if(st&&st.status==='laeuft'&&me&&ps&&!beendetGesendet&&liedT()>st.dauer-.5){beendetGesendet=true;berichten()}
    zeichne();const z=$('#zaehler');
    if(st&&st.status==='start'){const r=st.t0-jetzt();z.style.display='grid';z.textContent=r>0?Math.ceil(r):'Los!'}else z.style.display='none'}catch(e){}
  requestAnimationFrame(schleife)}
async function berichten(){if(me&&ps)await post('tick',auth({werte:ps}))}
function draw(){
  if(!st)return;const s=st.status;const L=liedDaten();
  let info='';
  if(s==='wartet')info=me?'Lied und Stufe wählen, dann „Los geht’s“':(st.platz>0?'Frei: '+st.platz+' Plätze':'Alle Plätze besetzt');
  else if(s==='start')info=(L?L.name:'')+' · '+st.stufen[st.stufe]+' · gleich geht’s los';
  else if(s==='laeuft')info=(L?L.name:'')+' · '+st.stufen[st.stufe];
  else info='Lied zu Ende';
  $('#info').textContent=info;
  const lb=$('#lobby');lb.style.display=s==='wartet'?'flex':'none';
  const pads=$('#pads');pads.className=(me&&['start','laeuft'].includes(s)&&navigator.maxTouchPoints>0&&innerHeight>innerWidth)?'an':'';
  if(s==='wartet'){const it=items();fi=Math.min(fi,Math.max(0,it.length-1));
    const typing=document.activeElement&&document.activeElement.id==='nm';
    const sig=JSON.stringify([it.map(x=>x.k==='sel'?x.v():x.t||x.k),fi,st.rekord,!!me,ac?1:0]);
    if(sig!==btnSig&&!typing){btnSig=sig;
      let h='<h2>Wer rockt am besten?</h2>';
      h+='<div id="hilfe">'+(me?'Noten fallen von oben. Tippe die passende Farbe, wenn die Note auf dem Ring ankommt – am Handy mit den Farbfeldern, am Fernseher mit den Pfeiltasten.':'Name eingeben und „Mitspielen“. Der Fernseher zeigt die Noten und spielt die Musik, die Handys sind die Gitarren.')+'</div>';
      if(st.rekord)h+='<div id="rek">🏆 Rekord: '+esc(st.rekord.name||'?')+' – '+st.rekord.punkte+' Punkte</div>';
      if(!me)h+='<div id="hilfe">'+(ac?'🔊 Ton ist bereit':'🔊 Taste drücken oder tippen, damit dieses Gerät Ton abspielen darf')+'</div>';
      h+=it.map((x,i)=>x.k==='input'?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(i===fi?'f':'')+'">':x.k==='sel'?'<div class="z'+(i===fi?' f':'')+'" data-i="'+i+'"><span class="p" data-s="l">◀</span><span class="w">'+x.t+': '+esc(x.v())+'</span><span class="p" data-s="r">▶</span></div>':'<div class="z b'+(i===fi?' f':'')+'" data-i="'+i+'"><span class="w">'+x.t+'</span></div>').join('');
      lb.innerHTML=h;const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('rhythmus.nm')||localStorage.getItem('rhythmus.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('rhythmus.nm',nm.value)}catch(e){}}}}}
  else btnSig='';
  const er=$('#ergebnis');
  if(s==='ende'){er.style.display='flex';const l=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);const tot=Math.max(1,chart.length);
    const sterne=(p)=>{const a=(p.perfekt+p.gut*.7+p.ok*.4)/tot;return a>=.9?5:a>=.75?4:a>=.55?3:a>=.35?2:1};
    let h='<h2>'+(l.length>1&&l[0].punkte>0?'🏆 '+esc(l[0].name)+' gewinnt!':'Geschafft!')+'</h2>';
    if(st.rekord_von&&st.rekord_von.length)h+='<div id="rek">🎉 Neuer Rekord: '+esc(st.rekord_von.join(', '))+'!</div>';
    h+=l.map(p=>'<div class="er"><span>'+esc(p.name)+'<small>'+'★'.repeat(sterne(p))+'☆'.repeat(5-sterne(p))+' · '+Math.round(100*(p.perfekt+p.gut*.7+p.ok*.4)/tot)+' % · beste Serie '+p.maxcombo+'</small></span><span class="p" style="color:#ffc83d">'+p.punkte+'</span></div>').join('');
    const it=items();fi=Math.min(fi,Math.max(0,it.length-1));
    h+=it.map((x,i)=>'<div class="z b'+(i===fi?' f':'')+'" data-i="'+i+'"><span class="w">'+x.t+'</span></div>').join('');
    er.innerHTML=h}
  else er.style.display='none';
  const sorted=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);
  $('#liste').innerHTML=sorted.map(p=>'<div class="sp'+((me&&p.name===me.name)?' ich':'')+'"><span class="n">'+esc(p.name)+'</span><span class="p">'+p.punkte+'</span><span class="u">'+(s==='laeuft'&&p.urteil?'<b>'+esc(p.urteil)+'</b>':'')+'</span><span class="c">'+(s==='laeuft'&&p.combo>=3?p.combo+'er Serie':'')+'</span></div>').join('');
  if(menuOpen)menuDraw()}
function offset(t1,t2,sj){const rtt=t2-t1;samples.push({rtt,o:sj*1000-(t1+t2)/2});if(samples.length>12)samples.shift();let b=samples[0];samples.forEach(x=>{if(x.rtt<b.rtt)b=x});off=b.o}
async function poll(once){
  try{let r;const t1=Date.now();
    if(me){r=await post('tick',auth(st&&st.status==='laeuft'&&ps&&me?{werte:ps}:{}));if(r.error==='weg'){forget();r=null}}
    if(!r||!r.status){const x=await fetch('zustand?c='+CID);r=await x.json()}
    const t2=Date.now();
    if(r&&r.status){offset(t1,t2,r.jetzt);const key=r.status+'|'+r.lied+'|'+r.stufe+'|'+r.t0;if(key!==lastKey){lastKey=key;btnSig='';if(r.status==='wartet'||r.status==='ende')fi=Math.min(fi,1);if(r.status==='wartet'){bauKey='';stopAudio();ps=null;chart=[]}}
      st=r}}catch(e){}
  draw();if(!once)setTimeout(poll,me?500:900)}
window.RH={state:()=>({me,st,ps,off,n:chart.length,musikAn,ac:ac?ac.state:null,ai,ev:bau?bau.ev.length:0}),chart:()=>chart.map(n=>({t:n.t,l:n.l,state:n.state})),
  bauen:(p,s)=>{const b=bauen(p,s);return {ev:b.ev.length,notes:b.notes.map(n=>({t:n.t,l:n.l})),last:b.ev[b.ev.length-1].t}},
  press:(l)=>druck(l),versatz:(v)=>{versatz=v},
  auto:(an)=>{clearInterval(testAuto);if(an)testAuto=setInterval(()=>{if(!st||st.status!=='laeuft')return;const t=liedT();for(let i=ni;i<chart.length;i++){const n=chart[i];if(n.t>t+.03)break;if(n.state===0&&Math.abs(n.t-t)<=.012)druck(n.l)}},4)}};
requestAnimationFrame(schleife);
poll();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>"""
