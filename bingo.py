# -*- coding: utf-8 -*-
# Bingo
# IT('s) Possible 
# 2026.12.09
import random
import threading
import time

EXT_ID = 'bingo'
EXT_GUEST = True
EXT_NAME = 'Bingo'
EXT_DESCRIPTION = 'Bingo für bis zu 8 Spieler an mehreren Geräten im Heimnetz: Der Fernseher zieht die Zahlen, jeder spielt mit Handy oder Fernbedienung. Auch mit Computer-Mitspielern.'
EXT_LINKS = [('Bingo öffnen', 'index')]
EXT_SETTINGS = [
    {'key': 'tempo', 'label': 'Sekunden zwischen den Zahlen', 'type': 'number', 'default': 7, 'min': 3, 'max': 20},
    {'key': 'modus', 'label': 'Gewonnen hat, wer …', 'type': 'select', 'default': 'linie',
     'options': [['linie', 'eine volle Reihe, Spalte oder Diagonale hat'], ['haus', 'die ganze Karte voll hat (Volles Haus)']]},
    {'key': 'markieren', 'label': 'Zahlen markieren', 'type': 'select', 'default': 'selbst',
     'options': [['selbst', 'jeder markiert selbst'], ['auto', 'automatisch (nur noch „Bingo!“ rufen)']]},
]

MAX_SPIELER = 8
MAX_BOTS = 3
TIMEOUT = 45.0
START_PAUSE = 3.0
SPERRE = 5.0
BOT_NAMEN = ['Robo', 'Bingo-Bär', 'Eule Emma', 'Fuchs Felix']
LINIEN = ([[r * 5 + c for c in range(5)] for r in range(5)] + [[r * 5 + c for r in range(5)] for c in range(5)]
          + [[0, 6, 12, 18, 24], [4, 8, 12, 16, 20]])

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'spieler': {}, 'gezogen': [], 'vorrat': [], 'naechste': 0.0, 'start': 0.0,
            'sieger': '', 'grund': '', 'runde': 0, 'ende_zeit': 0.0}


S.update(neu())


def neue_karte():
    spalten = [random.sample(range(1 + 15 * c, 16 + 15 * c), 5) for c in range(5)]
    karte = [spalten[c][r] for r in range(5) for c in range(5)]
    karte[12] = 0
    return karte


def neuer_spieler(name, bot=False):
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'bot': bot, 'karte': neue_karte(), 'marks': set(),
            'zuletzt': time.time(), 'sperre': 0.0, 'claim_at': None}


def _gueltig(p, gezogen):
    g = set(gezogen)
    return [z == 0 or (z in p['marks'] and z in g) for z in p['karte']]


def fehlend(p, gezogen, modus):
    ok = _gueltig(p, gezogen)
    if modus == 'haus':
        return ok.count(False)
    return min(sum(1 for i in linie if not ok[i]) for linie in LINIEN)


def _tempo():
    try:
        return max(3.0, min(20.0, float(_api.get('tempo') or 7))) if _api else 7.0
    except (TypeError, ValueError):
        return 7.0


def _modus():
    try:
        return 'haus' if _api and _api.get('modus') == 'haus' else 'linie'
    except Exception:
        return 'linie'


def _auto():
    try:
        return bool(_api and _api.get('markieren') == 'auto')
    except Exception:
        return False


def beanspruche(s, pid, jetzt, modus):
    p = s['spieler'].get(pid)
    if p is None or s['status'] != 'laeuft':
        return 'zu_spaet'
    if jetzt < p['sperre']:
        return 'gesperrt'
    if fehlend(p, s['gezogen'], modus) == 0:
        s['status'] = 'ende'
        s['sieger'] = p['name']
        s['grund'] = 'bingo'
        s['ende_zeit'] = jetzt
        return 'bingo'
    p['sperre'] = jetzt + SPERRE
    return 'nein'


def vorwaerts(s, jetzt, tempo, modus, auto):
    for pid in [k for k, p in s['spieler'].items() if not p['bot'] and jetzt - p['zuletzt'] > TIMEOUT]:
        del s['spieler'][pid]
    if not any(not p['bot'] for p in s['spieler'].values()):
        s.clear()
        s.update(neu())
        return
    if s['status'] == 'start' and jetzt >= s['start']:
        s['status'] = 'laeuft'
        s['vorrat'] = random.sample(range(1, 76), 75)
        s['gezogen'] = []
        s['naechste'] = jetzt + 1.5
        s['runde'] += 1
        s['sieger'] = ''
        s['grund'] = ''
    if s['status'] == 'laeuft':
        if jetzt >= s['naechste']:
            if s['vorrat']:
                z = s['vorrat'].pop()
                s['gezogen'].append(z)
                s['naechste'] = jetzt + tempo
                for p in s['spieler'].values():
                    if p['bot']:
                        p['marks'].add(z)
            else:
                s['status'] = 'ende'
                s['grund'] = 'leer'
                s['ende_zeit'] = jetzt
        if auto:
            for p in s['spieler'].values():
                if not p['bot']:
                    p['marks'] = set(s['gezogen'])
        if s['status'] == 'laeuft':
            for pid, p in list(s['spieler'].items()):
                if not p['bot']:
                    continue
                if p['claim_at'] is None and fehlend(p, s['gezogen'], modus) == 0:
                    p['claim_at'] = jetzt + random.uniform(2.0, 7.0)
                if p['claim_at'] is not None and jetzt >= p['claim_at']:
                    if beanspruche(s, pid, jetzt, modus) == 'bingo':
                        break


def _nah(s, p, modus):
    if s['status'] not in ('laeuft', 'ende'):
        return None
    return fehlend(p, s['gezogen'], modus)


def sicht(s, jetzt, modus):
    liste = []
    for pid, p in s['spieler'].items():
        liste.append({'name': p['name'], 'bot': p['bot'], 'nah': _nah(s, p, modus)})
    return {'status': s['status'], 'gezogen': list(s['gezogen']), 'spieler': liste, 'sieger': s['sieger'], 'grund': s['grund'],
            'countdown': round(max(0.0, s['start'] - jetzt), 1) if s['status'] == 'start' else 0,
            'naechste': round(max(0.0, s['naechste'] - jetzt), 1) if s['status'] == 'laeuft' else 0,
            'modus': modus, 'auto': _auto(), 'runde': s['runde'], 'platz': MAX_SPIELER - len(s['spieler'])}


def eigen(p, jetzt):
    return {'karte': list(p['karte']), 'marks': sorted(p['marks']), 'sperre': round(max(0.0, p['sperre'] - jetzt), 1)}


def _sieg(name):
    try:
        d = _api.get('siege', {})
        d = d if isinstance(d, dict) else {}
        d[name] = int(d.get(name, 0)) + 1
        _api.set('siege', d)
    except Exception:
        pass


def _runde_starten(s, jetzt):
    for p in s['spieler'].values():
        if s['runde'] > 0:
            p['karte'] = neue_karte()
        p['marks'] = set()
        p['sperre'] = 0.0
        p['claim_at'] = None
    s['gezogen'] = []
    s['vorrat'] = []
    s['sieger'] = ''
    s['grund'] = ''
    s['status'] = 'start'
    s['start'] = jetzt + START_PAUSE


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
        vorwaerts(S, jetzt, _tempo(), _modus(), _auto())
        return jetzt

    def spieler_von(d):
        p = S['spieler'].get(str(d.get('pid') or ''))
        if p is None or p['bot'] or p['token'] != d.get('token'):
            return None, None
        return str(d.get('pid')), p

    def beitreten(d):
        name = str(d.get('name') or 'Spieler').strip()[:16] or 'Spieler'
        with _lock:
            jetzt = takt()
            if S['status'] in ('start', 'laeuft'):
                return ({'error': 'Die Runde läuft schon – schau zu, in der nächsten Runde spielst du mit.'}, 409)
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
            jetzt = takt()
            if pid not in S['spieler']:
                return {'error': 'weg'}
            r = sicht(S, jetzt, _modus())
            r['ich'] = eigen(p, jetzt)
            return r

    def zustand(req):
        with _lock:
            jetzt = takt()
            r = sicht(S, jetzt, _modus())
            siege = _api.get('siege', {}) or {}
            r['rang'] = sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []
            return r

    def markieren(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            try:
                z = int(d.get('zahl'))
            except (TypeError, ValueError):
                return {'ok': False}
            if S['status'] != 'laeuft' or z not in p['karte'] or z == 0 or _auto():
                return {'ok': False, 'marks': sorted(p['marks'])}
            if z in p['marks']:
                p['marks'].discard(z)
            else:
                p['marks'].add(z)
            return {'ok': True, 'marks': sorted(p['marks'])}

    def bingo(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            erg = beanspruche(S, pid, jetzt, _modus())
            if erg == 'bingo':
                _sieg(p['name'])
            return {'ergebnis': erg}

    def start(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] in ('wartet', 'ende'):
                _runde_starten(S, jetzt)
            return {'ok': True}

    def computer(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Computer-Mitspieler gibt es nur vor dem Start.'}, 409)
            bots = [k for k, q in S['spieler'].items() if q['bot']]
            if len(bots) >= MAX_BOTS or len(S['spieler']) >= MAX_SPIELER:
                return ({'error': 'Mehr Computer-Mitspieler gibt es nicht.'}, 409)
            frei = [n for n in BOT_NAMEN if n not in [q['name'] for q in S['spieler'].values()]]
            name = frei[0] if frei else 'Computer %d' % (len(bots) + 1)
            S['spieler']['b%d' % random.getrandbits(24)] = neuer_spieler(name, True)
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
            jetzt = takt()
            menschen = [q['name'] for q in S['spieler'].values() if not q['bot']]
            if S['status'] in ('start', 'laeuft') and menschen:
                z = S['gezogen'][-1] if S['gezogen'] else '–'
                return {'icon': '🎱', 'text': 'Bingo läuft', 'sub': '%d Spieler · zuletzt %s' % (len(S['spieler']), z)}
            if menschen:
                return {'icon': '🎱', 'text': 'Bingo: %s wartet' % menschen[0][:18], 'sub': 'Mitspielen: Bingo öffnen'}
        siege = _api.get('siege', {}) or {}
        if isinstance(siege, dict) and siege:
            top = max(siege.items(), key=lambda kv: kv[1])
            return {'icon': '🎱', 'text': 'Bingo', 'sub': 'Meiste Siege: %s (%d)' % top}
        return {'icon': '🎱', 'text': 'Bingo', 'sub': 'Familienrunde starten'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('markieren', nur_post(markieren))
    api.route('bingo', nur_post(bingo))
    api.route('start', nur_post(start))
    api.route('computer', nur_post(computer))
    api.route('verlassen', nur_post(verlassen))
    api.route('siege', lambda req: _api.get('siege', {}) or {})
    api.widget('Bingo', widget, ttl=5, icon='🎱')


def on_load():
    pass


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Bingo</title>
<style>
:root{--bg:#14213d;--card:#fff;--ink:#14213d;--gold:#ffc83d;--acc:#4da3ff;--mut:#9fb0cc}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.5vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif}
#app{height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr) auto;gap:.5em;padding:.5em .7em}
#kopf{display:flex;justify-content:space-between;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.5em;color:var(--gold);letter-spacing:.08em}
#info{color:var(--mut);text-align:right}
#haupt{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1em;min-height:0}
@media (max-aspect-ratio:1/1){#haupt{grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}#tafel{display:none!important}#karte{width:min(100%,92vw,62vh)}}
#zieher{display:flex;flex-direction:column;align-items:center;gap:.5em;min-height:0}
#kugelreihe{display:flex;align-items:center;gap:.8em}
#kugel{width:min(34vmin,26vh,190px);aspect-ratio:1;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fff,#e8eef9 55%,#b9c6df);color:var(--ink);display:grid;place-items:center;border:.35em solid var(--gold);box-shadow:0 .3em 0 #0a1226;text-align:center;line-height:1}
#kugel small{font-size:.9em;font-weight:900;display:block;opacity:.8}
#kugel b{font-size:3.4em;font-weight:900;display:block}
#kugel.neu{animation:pop .6s ease-out}
@keyframes pop{0%{transform:scale(.3) rotate(-30deg)}60%{transform:scale(1.15)}100%{transform:scale(1)}}
#zuletzt{display:flex;gap:.35em;flex-wrap:wrap;justify-content:center}
#zuletzt span{background:#243b6b;border-radius:999px;padding:.1em .6em;font-weight:800}
#tafel{display:grid;grid-template-columns:repeat(15,1fr);gap:2px;width:100%;max-width:46em;font-size:.95em;min-height:0}
#tafel span{background:#1d2f57;color:#7c91bb;text-align:center;padding:.22em 0;border-radius:4px;font-weight:700}
#tafel span.g{background:#ffc83d;color:#14213d}
#tafel span.l{background:#fff;color:#14213d;outline:2px solid var(--gold)}
#seite{display:flex;flex-direction:column;align-items:center;gap:.5em;min-height:0}
#kartenwahl{width:100%;display:flex;flex-direction:column;align-items:center;gap:.4em;min-height:0}
#karte{display:grid;grid-template-columns:repeat(5,1fr);gap:.28em;width:min(100%,56vh,60vmin);aspect-ratio:1/1.12;background:#0b1530;padding:.4em;border-radius:1em}
#karte .h{display:grid;place-items:center;font-weight:900;font-size:1.3em;border-radius:.4em;color:#fff}
#karte .z{display:grid;place-items:center;background:var(--card);color:var(--ink);font-weight:900;font-size:1.5em;border-radius:.4em;position:relative;cursor:pointer;border:.15em solid transparent}
#karte .z.fr{background:var(--gold);font-size:1em}
#karte .z.m{background:#34c759;color:#fff}
#karte .z.m::after{content:"";position:absolute;inset:.18em;border-radius:50%;border:.14em solid rgba(255,255,255,.75)}
#karte .z.f{border-color:var(--acc);box-shadow:0 0 0 .18em var(--acc)}
#karte.aus{opacity:.55}
#tasten{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;align-items:center}
button,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #0a1226}
button.gross{font-size:1.5em;background:#ff5a4a;color:#fff}
button.f,#nm.f{outline:none;border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
button:disabled{opacity:.45}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#7d8db0}
#hilfe{color:var(--mut);text-align:center;max-width:30em;display:none}
#liste{display:flex;gap:.5em;flex-wrap:wrap;justify-content:center}
#liste span{background:#243b6b;border-radius:999px;padding:.15em .8em;font-weight:700}
#liste span.heiss{background:#ff7a3d;color:#fff}
#liste span.ich{outline:2px solid var(--acc)}
#msg,#menu{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,18,38,.86);text-align:center;padding:1em;z-index:5}
#msg div,#menu div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;max-width:90vw;box-shadow:0 .4em 0 #0a1226}
#msg h2{font-size:2em;color:#e8452c}
#msg small,#menu small{display:block;color:#51607f;margin-top:.4em}
#menu button{display:block;margin:.5em auto;min-width:12em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
</style></head><body>
<div id="app">
<div id="kopf"><b>🎱 BINGO</b><span id="info"></span></div>
<div id="haupt">
<section id="zieher"><div id="kugelreihe"><div id="kugel"><div><small id="bu">&nbsp;</small><b id="zahl">--</b></div></div></div><div id="zuletzt"></div><div id="tafel"></div></section>
<section id="seite"><div id="hilfe"></div><div id="kartenwahl"><div id="karte" class="aus"></div></div><div id="tasten"></div></section>
</div>
<div id="liste"></div>
</div>
<div id="msg"><div id="msgi"></div></div>
<div id="menu"><div><h2>Pause</h2><span id="menubtn"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
const FARBE=['#2f7de1','#e8452c','#7a8aa8','#2fa84f','#f08a24'];
const BUCH='BINGO';
let me=null,st=null,ich=null,cur={r:2,c:2},lastLen=-1,btnSig='',sayPref=null,menuOpen=false,mi=0,busy=false,toastT=0,cardKey='',endShown=false;
try{me=JSON.parse(sessionStorage.getItem('bingo.me')||'null')}catch(e){}
try{const v=localStorage.getItem('bingo.say');sayPref=v===null?null:v==='1'}catch(e){}
function say(){return sayPref===null?!me:sayPref}
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2600)}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;g.gain.value=v||0.12;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.12,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function klang(){ton(660,.12,0);ton(880,.18,.1)}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function ansage(z){if(!say())return;try{const u=new SpeechSynthesisUtterance(BUCH[Math.floor((z-1)/15)]+', '+z);u.lang='de-DE';u.rate=.9;speechSynthesis.cancel();speechSynthesis.speak(u)}catch(e){}}
function buchstabe(z){return BUCH[Math.floor((z-1)/15)]}
function buttons(){
  const s=st?st.status:'wartet';
  if(!me){
    const l=[{t:'nm',input:true},{t:'Mitspielen',a:join}];
    return l}
  if(s==='wartet')return [{t:'Los geht’s',a:start},{t:'Computer dazu',a:computer},{t:'Platz verlassen',a:leave}];
  if(s==='start')return [{t:'Gleich geht’s los …',a:()=>{},dis:true}];
  if(s==='laeuft')return [{t:'BINGO!',a:rufen,gross:true},{t:'Pause',a:()=>setMenu(true)}];
  if(s==='ende')return [{t:'Nochmal',a:start},{t:'Computer dazu',a:computer},{t:'Platz verlassen',a:leave}];
  return []}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Spieler';try{localStorage.setItem('bingo.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('bingo.me',JSON.stringify(r))}catch(e){}cur={r:5,c:0};poll(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;ich=null;cardKey='';btnSig='';try{sessionStorage.removeItem('bingo.me')}catch(e){}cur={r:5,c:0};draw()}
async function start(){const r=await post('start',auth());if(r.error==='weg')forget();else endShown=false}
async function computer(){const r=await post('computer',auth());if(r.error&&r.error!=='weg')toast(r.error,3500)}
async function rufen(){const r=await post('bingo',auth());const e=r.ergebnis;
  if(e==='nein')toast(st&&st.modus==='haus'?'Noch kein Volles Haus – es fehlen markierte Zahlen. Kurze Pause.':'Noch kein Bingo – dir fehlen markierte Zahlen in einer Reihe. Kurze Pause.',4200);
  else if(e==='gesperrt')toast('Kurz warten, dann nochmal probieren.',2500);
  else if(e==='zu_spaet')toast('Zu spät – die Runde ist schon vorbei.',2500);
  poll(true)}
async function mark(z){if(!me||!ich)return;if(!st||st.status!=='laeuft'){toast('Es geht los, sobald die erste Zahl gezogen ist.',2200);return}
  if(st.auto){toast('Hier wird automatisch markiert.',1800);return}
  const i=ich.marks.indexOf(z);if(i>=0)ich.marks.splice(i,1);else ich.marks.push(z);draw();
  const r=await post('markieren',auth({zahl:z}));if(r.marks)ich.marks=r.marks;if(r.error==='weg')forget();draw()}
function setMenu(v){menuOpen=v;mi=0;$('#menu').style.display=v?'grid':'none';if(v)menuDraw()}
function menuItems(){return [{t:'Weiterspielen',a:()=>setMenu(false)},{t:'Ansage: '+(say()?'an':'aus'),a:()=>{sayPref=!say();try{localStorage.setItem('bingo.say',sayPref?'1':'0')}catch(e){}menuDraw()}},{t:'Platz verlassen',a:()=>{setMenu(false);leave()},show:!!me},{t:'Beenden',a:closeGame}].filter(x=>x.show!==false)}
function menuDraw(){const l=menuItems();mi=Math.min(mi,l.length-1);const h=$('#menubtn');h.innerHTML='';l.forEach((x,i)=>{const b=document.createElement('button');b.textContent=x.t;if(i===mi)b.className='f';b.onclick=()=>{mi=i;x.a()};h.appendChild(b)})}
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
function cellFocus(){return cur.r<5?cur.r*5+cur.c:-1}
function move(dr,dc){
  const bl=buttons().length;const hasCard=!!(me&&ich);
  if(dr){let r=cur.r+dr;if(!hasCard)r=5;r=Math.max(hasCard?0:5,Math.min(5,r));if(r===5)cur.c=Math.min(cur.c,Math.max(0,bl-1));cur.r=r}
  if(dc){if(cur.r===5){cur.c=Math.max(0,Math.min(bl-1,cur.c+dc))}else cur.c=Math.max(0,Math.min(4,cur.c+dc))}
  draw()}
function act(){
  if(cur.r<5&&me&&ich){const z=ich.karte[cur.r*5+cur.c];if(z)mark(z);return}
  const b=buttons()[cur.c];if(!b)return;if(b.input){$('#nm').focus();return}if(!b.dis)b.a()}
const EMB=window.parent!==window;
window.msBack=function(){if(menuOpen){if(me)post('verlassen',auth());return false}setMenu(true);return true};
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const inp=document.activeElement&&document.activeElement.tagName==='INPUT';
  if(inp){if(k==='Enter'){e.preventDefault();document.activeElement.blur();cur={r:5,c:1};draw();join()}else if(k==='ArrowDown'||k==='ArrowUp'||k==='Escape'){e.preventDefault();document.activeElement.blur();draw()}return}
  if(menuOpen){if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();mi=Math.min(menuItems().length-1,mi+1);menuDraw()}else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();mi=Math.max(0,mi-1);menuDraw()}else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();menuItems()[mi].a()}else if(back){e.preventDefault();setMenu(false)}return}
  if(k==='ArrowUp'){e.preventDefault();move(-1,0)}else if(k==='ArrowDown'){e.preventDefault();move(1,0)}else if(k==='ArrowLeft'){e.preventDefault();move(0,-1)}else if(k==='ArrowRight'){e.preventDefault();move(0,1)}
  else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();act()}
  else if(k==='b'||k==='B'){if(me&&st&&st.status==='laeuft')rufen()}
  else if(back){e.preventDefault();setMenu(true)}});
$('#karte').addEventListener('click',e=>{const t=e.target.closest('.z');if(!t||!ich)return;const i=+t.dataset.i;cur={r:Math.floor(i/5),c:i%5};const z=ich.karte[i];if(z)mark(z);else draw()});
$('#tasten').addEventListener('click',e=>{const t=e.target.closest('[data-i]');if(!t)return;const b=buttons()[+t.dataset.i];if(!b||b.input)return;cur={r:5,c:+t.dataset.i};if(!b.dis)b.a()});
function buildBoard(){const t=$('#tafel');if(t.children.length)return;for(let i=1;i<=75;i++){const s=document.createElement('span');s.textContent=i;s.id='t'+i;t.appendChild(s)}}
function draw(){
  buildBoard();
  const g=st?st.gezogen:[];
  for(let i=1;i<=75;i++){const e=$('#t'+i);if(e){e.className=g.includes(i)?(i===g[g.length-1]?'l':'g'):''}}
  const last=g.length?g[g.length-1]:0;
  $('#zahl').textContent=last||'--';$('#bu').innerHTML=last?buchstabe(last):'&nbsp;';
  $('#kugel').style.borderColor=last?FARBE[Math.floor((last-1)/15)]:'var(--gold)';
  $('#zuletzt').innerHTML=g.slice(-6,-1).reverse().map(z=>'<span style="color:'+FARBE[Math.floor((z-1)/15)]+'">'+buchstabe(z)+' '+z+'</span>').join('');
  const kk=me&&ich?ich.karte.join(','):'';
  const kar=$('#karte');
  if(kk!==cardKey){cardKey=kk;let h='';for(let c=0;c<5;c++)h+='<div class="h" style="background:'+FARBE[c]+'">'+BUCH[c]+'</div>';
    if(kk)for(let i=0;i<25;i++){const z=ich.karte[i];h+='<div class="z'+(z?'':' fr')+'" data-i="'+i+'">'+(z||'★')+'</div>'}
    kar.innerHTML=h;kar.style.display=kk?'':'none'}
  if(kk){kar.className=st&&st.status==='laeuft'?'':'aus';const cells=kar.querySelectorAll('.z');cells.forEach((el,i)=>{const z=ich.karte[i];el.classList.toggle('m',!!z&&ich.marks.includes(z));el.classList.toggle('f',cur.r<5&&cellFocus()===i)})}
  else kar.style.display='none';
  const tb=$('#tasten');const bl=buttons();
  if(cur.r===5)cur.c=Math.min(cur.c,Math.max(0,bl.length-1));
  const sig=JSON.stringify(bl.map(b=>[b.t,!!b.dis,!!b.gross]))+'|'+(cur.r===5?cur.c:-1);
  const typing=document.activeElement&&document.activeElement.id==='nm';
  if(sig!==btnSig&&!typing){btnSig=sig;
  tb.innerHTML=bl.map((b,i)=>b.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur.r===5&&cur.c===i?'f':'')+'">':'<button data-i="'+i+'" class="'+(b.gross?'gross ':'')+(cur.r===5&&cur.c===i?'f':'')+'"'+(b.dis?' disabled':'')+'>'+b.t+'</button>').join('');
  const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('bingo.nm')||localStorage.getItem('bingo.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('bingo.nm',nm.value)}catch(e){}}}}
  const hi=$('#hilfe');const zeigHilfe=!me||(st&&st.status==='wartet');
  hi.style.display=zeigHilfe?'block':'none';
  hi.textContent=me?'Jeder bekommt eine eigene Karte. Wenn eine Zahl gezogen wird, die auf deiner Karte steht: antippen (Fernbedienung: OK). Hast du eine volle Reihe, Spalte oder Diagonale: BINGO!':'Name eingeben und „Mitspielen“. Mehrere Geräte im selben WLAN können mitspielen, der Fernseher zieht die Zahlen.';
  let info='';
  if(st){if(st.status==='wartet')info=me?'Warte auf Mitspieler …':(st.platz>0?'Frei: '+st.platz+' Plätze':'Alle Plätze besetzt');
    else if(st.status==='start')info='Gleich geht’s los: '+Math.ceil(st.countdown);
    else if(st.status==='laeuft')info='Zahl '+g.length+' von 75 · nächste in '+Math.ceil(st.naechste)+' s · '+(st.modus==='haus'?'Volles Haus':'eine Reihe genügt');
    else info='Runde vorbei'}
  $('#info').textContent=info;
  const L=$('#liste');L.innerHTML=st?st.spieler.map(p=>'<span class="'+((me&&p.name===me.name)?'ich ':'')+(p.nah!==null&&p.nah<=1&&st.status==='laeuft'?'heiss':'')+'">'+(p.bot?'🤖 ':'')+p.name+(p.nah!==null&&st.status==='laeuft'?(p.nah<=1?' · fast!':' · noch '+p.nah):'')+'</span>').join(''):'';
  const m=$('#msg');
  if(st&&st.status==='ende'){const w=st.sieger;const h=(st.grund==='bingo')?'<h2>🏆 '+w+' hat BINGO!</h2><small>'+(me?'„Nochmal“ startet eine neue Runde mit neuen Karten':'Mitspielen: Name eingeben')+'</small>':'<h2>Alle Zahlen gezogen</h2><small>Diesmal hatte niemand Bingo</small>';
    $('#msgi').innerHTML=h;m.style.display=me?'none':'grid';if(!endShown){endShown=true;if(st.grund==='bingo')fanfare();toast(st.grund==='bingo'?'🏆 '+w+' hat BINGO!':'Alle Zahlen gezogen',6000)}}
  else{m.style.display='none';if(st&&st.status!=='ende')endShown=false}
  if(menuOpen)menuDraw()}
async function poll(once){
  try{let r;if(me){r=await post('tick',auth());if(r.error==='weg'){forget();r=null}else if(r.ich){ich=r.ich}}
    if(!r||!r.status){const x=await fetch('zustand');r=await x.json();ich=null}
    if(r&&r.status){const n=r.gezogen.length;if(lastLen>=0&&n>lastLen){const k=$('#kugel');k.classList.remove('neu');void k.offsetWidth;k.classList.add('neu');ansage(r.gezogen[n-1]);if(say())klang()}lastLen=n;st=r}}catch(e){}
  draw();if(!once)setTimeout(poll,me?650:1000)}
window.BG={state:()=>({me,st,ich,cur,lastLen}),cur:()=>cur};
cur={r:5,c:0};
poll();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>"""
