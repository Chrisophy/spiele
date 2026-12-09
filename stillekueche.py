# -*- coding: utf-8 -*-
# Stille Küche
# IT('s) Possible 
# 2026.12.09
import random
import threading
import time

EXT_ID = 'stillekueche'
EXT_GUEST = True
EXT_NAME = 'Stille Küche'
EXT_DESCRIPTION = 'Kooperatives Küchenspiel für zwei: Ihr seid zwei Köche im Restaurant und müsst ein 3-Gänge-Menü servieren. Jeder würfelt heimlich, dann herrscht Redeverbot – ihr verteilt die Würfel schweigend auf Herd, Schneidebrett, Ausgabe, Kasse und Spüle. Fernseher zeigt die Küche, die Handys sind die Köche. Auch mit Computer-Koch.'
EXT_LINKS = [('Stille Küche', 'index')]
EXT_SETTINGS = [
    {'key': 'leicht', 'label': 'Leichter Modus (mehr Toleranz am Herd, eine Geduld mehr)', 'type': 'bool', 'default': False},
]

TIMEOUT = 45.0
AUS_ZEIT = 9.0
BOT_PAUSE = (1.6, 3.0)
GEDULD_MAX = 6
GEDULD_START = 4
BRAND_MAX = 3
RUNDEN = 9
TRINKGELD = 4
GANG_GEDULD = 1
GANG_BRAND = 0
BOT_NAME = 'Robo-Koch'
FARBEN = ['Rot', 'Blau']

GAENGE = [
    {'name': 'Vorspeise', 'emoji': '🥗', 'tol': 2, 'mise': 8},
    {'name': 'Hauptgang', 'emoji': '🍝', 'tol': 1, 'mise': 10},
    {'name': 'Dessert', 'emoji': '🍰', 'tol': 0, 'mise': 10},
]

SLOTS = [('herd', 0), ('herd', 1), ('mise', 0), ('mise', 1), ('bon', 0), ('bon', 1), ('kasse', 0), ('spuele', 0)]

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'spieler': {}, 'rd': 0, 'geduld': GEDULD_START, 'brand': 0, 'teller': 0, 'bons': [0, 0], 'slot': [None] * 8,
            'dran': None, 'start': None, 'aus': [], 'bis': 0.0, 'ausgang': '', 'grund': '', 'bot_at': 0.0, 'leicht': False, 'zaehlt': True}


S.update(neu())


def regeln(s):
    g = dict(GAENGE[min(2, s['rd'] // 3)])
    if s['leicht']:
        g['tol'] += 1
    return g


def neuer_spieler(name, farbe, bot=False):
    return {'name': name, 'farbe': farbe, 'token': '%016x' % random.getrandbits(64), 'bot': bot, 'zuletzt': time.time(), 'w': [], 'used': []}


def andere(s, pid):
    for k in s['spieler']:
        if k != pid:
            return k
    return None


def runde_beginnen(s, jetzt, rnd=random):
    s['slot'] = [None] * 8
    s['bons'] = rnd.sample(range(1, 7), 2)
    for p in s['spieler'].values():
        p['w'] = [rnd.randint(1, 6) for _ in range(4)]
        p['used'] = [False] * 4
    s['status'] = 'setzen'
    s['dran'] = s['start']
    s['aus'] = []
    s['bot_at'] = jetzt + random.uniform(*BOT_PAUSE)


def service_starten(s, jetzt, leicht=False, rnd=random):
    if len(s['spieler']) != 2:
        return False
    s['rd'] = 0
    s['geduld'] = GEDULD_START + (1 if leicht else 0)
    s['brand'] = 0
    s['teller'] = 0
    s['ausgang'] = ''
    s['grund'] = ''
    s['leicht'] = bool(leicht)
    s['zaehlt'] = False
    s['start'] = rnd.choice(list(s['spieler']))
    runde_beginnen(s, jetzt, rnd)
    return True


def platziert(s):
    return sum(1 for x in s['slot'] if x is not None)


def setzen(s, pid, wi, si, jetzt, rnd=random):
    p = s['spieler'].get(pid)
    if p is None or s['status'] != 'setzen' or s['dran'] != pid:
        return 'nein'
    if not isinstance(wi, int) or isinstance(wi, bool) or not 0 <= wi < 4 or p['used'][wi]:
        return 'nein'
    if not isinstance(si, int) or isinstance(si, bool) or not 0 <= si < 8 or s['slot'][si] is not None:
        return 'nein'
    p['used'][wi] = True
    s['slot'][si] = {'v': p['w'][wi], 'von': pid}
    if platziert(s) >= 8:
        auswerten(s, jetzt)
    else:
        s['dran'] = andere(s, pid)
        s['bot_at'] = jetzt + random.uniform(*BOT_PAUSE)
    return 'ok'


def auswerten(s, jetzt):
    g = regeln(s)
    sl = s['slot']
    z = []
    a, b = sl[0]['v'], sl[1]['v']
    d = abs(a - b)
    if d <= g['tol']:
        z.append({'t': 'Herd: %d und %d – gleichmäßige Hitze' % (a, b), 'ok': True})
    else:
        plus = 1 if d <= g['tol'] + 2 else 2
        s['brand'] += plus
        z.append({'t': 'Herd: %d und %d – Unterschied %d, es brennt an (Brand +%d)' % (a, b, d, plus), 'ok': False})
    a, b = sl[2]['v'], sl[3]['v']
    if a + b >= g['mise']:
        z.append({'t': 'Schneidebrett: %d + %d = %d – alles vorbereitet' % (a, b, a + b), 'ok': True})
    else:
        s['geduld'] -= 1
        z.append({'t': 'Schneidebrett: %d + %d = %d, nötig %d – Zutaten fehlen (Geduld −1)' % (a, b, a + b, g['mise']), 'ok': False})
    for i in range(2):
        v = sl[4 + i]['v']
        if v == s['bons'][i]:
            s['teller'] += 1
            z.append({'t': 'Bestellung %d: Würfel %d – serviert' % (s['bons'][i], v), 'ok': True})
        else:
            s['geduld'] -= 1
            z.append({'t': 'Bestellung %d: Würfel %d – falsches Gericht (Geduld −1)' % (s['bons'][i], v), 'ok': False})
    v = sl[6]['v']
    if v >= TRINKGELD:
        s['geduld'] = min(GEDULD_MAX, s['geduld'] + 1)
        z.append({'t': 'Kasse: %d – Trinkgeld (Geduld +1)' % v, 'ok': True})
    else:
        z.append({'t': 'Kasse: %d – kein Trinkgeld' % v, 'ok': None})
    z.append({'t': 'Spüle: %d – abgewaschen' % sl[7]['v'], 'ok': None})
    s['status'] = 'aus'
    s['bis'] = jetzt + AUS_ZEIT
    s['dran'] = None
    if s['brand'] >= BRAND_MAX:
        s['ausgang'] = 'verloren'
        s['grund'] = 'Die Küche steht in Flammen!'
    elif s['geduld'] <= 0:
        s['ausgang'] = 'verloren'
        s['grund'] = 'Die Gäste sind genervt gegangen.'
    elif s['rd'] >= RUNDEN - 1:
        s['ausgang'] = 'gewonnen'
        s['grund'] = 'Das Menü ist serviert!'
    elif s['rd'] % 3 == 2:
        s['geduld'] = min(GEDULD_MAX, s['geduld'] + GANG_GEDULD)
        s['brand'] = max(0, s['brand'] - GANG_BRAND)
        z.append({'t': 'Gang fertig: kurz durchatmen (Geduld +%d)' % GANG_GEDULD, 'ok': True})
    s['aus'] = z


def sterne(s):
    if s['ausgang'] != 'gewonnen':
        return 0
    return 1 + (1 if s['brand'] <= 1 else 0) + (1 if s['geduld'] >= 4 else 0)


def _bilanz(s):
    try:
        d = _api.get('bilanz', {}) if _api else {}
        d = d if isinstance(d, dict) else {}
        d['spiele'] = int(d.get('spiele', 0)) + 1
        if s['ausgang'] == 'gewonnen':
            d['siege'] = int(d.get('siege', 0)) + 1
            d['sterne'] = max(int(d.get('sterne', 0)), sterne(s))
        d['teller'] = max(int(d.get('teller', 0)), s['teller'])
        if _api:
            _api.set('bilanz', d)
    except Exception:
        pass


def bewertung(s, slot_i, v, w, g, eigene):
    art = SLOTS[slot_i][0]
    if art == 'bon':
        return 10.0 if v == s['bons'][SLOTS[slot_i][1]] else -6.0
    if art == 'herd':
        if w is None:
            return 2.0 - abs(v - 3.5) * 0.9
        d = abs(v - w)
        return 5.0 if d <= g['tol'] else (-5.0 if d <= g['tol'] + 2 else -11.0)
    if art == 'mise':
        if w is None:
            return -1.5 + v * 0.55
        return 5.0 if v + w >= g['mise'] else -4.0 - (g['mise'] - v - w) * 0.3
    if art == 'kasse':
        return 2.5 + (v - TRINKGELD) * 0.2 if v >= TRINKGELD else -0.4
    return 0.6


def partner_wert(s, si):
    art, i = SLOTS[si]
    if art not in ('herd', 'mise'):
        return None
    other = SLOTS.index((art, 1 - i))
    x = s['slot'][other]
    return x['v'] if x else None


def bot_zug(s, pid, rnd=random):
    p = s['spieler'][pid]
    g = regeln(s)
    frei = [i for i, x in enumerate(s['slot']) if x is None]
    best, wahl = -999.0, None
    for wi, v in enumerate(p['w']):
        if p['used'][wi]:
            continue
        for si in frei:
            sc = bewertung(s, si, v, partner_wert(s, si), g, True) + rnd.random() * 0.4
            if sc > best:
                best, wahl = sc, (wi, si)
    return wahl


def bester_plan(s):
    g = regeln(s)
    pids = list(s['spieler'])
    wuerfel = []
    for pid in pids:
        wuerfel += [(pid, i, v) for i, v in enumerate(s['spieler'][pid]['w']) if not s['spieler'][pid]['used'][i]]
    frei = [i for i, x in enumerate(s['slot']) if x is None]
    best = [-1e9, None]

    def wert(vals):
        sc = 0.0
        d = abs(vals[0] - vals[1])
        sc += 5 if d <= g['tol'] else (-5 if d <= g['tol'] + 2 else -11)
        sc += 5 if vals[2] + vals[3] >= g['mise'] else -4
        for i in range(2):
            sc += 10 if vals[4 + i] == s['bons'][i] else -6
        sc += 3 if vals[6] >= TRINKGELD else 0
        return sc

    def rec(k, used, zuord):
        if k == len(frei):
            vals = [None] * 8
            for si, (pid, wi, v) in zuord:
                vals[si] = v
            for i in range(8):
                if vals[i] is None:
                    vals[i] = s['slot'][i]['v']
            sc = wert(vals)
            if sc > best[0]:
                best[0], best[1] = sc, list(zuord)
            return
        for j, w in enumerate(wuerfel):
            if j not in used:
                rec(k + 1, used | {j}, zuord + [(frei[k], w)])
    rec(0, frozenset(), [])
    return best[1]


def vorwaerts(s, jetzt):
    for pid in [k for k, p in s['spieler'].items() if not p['bot'] and jetzt - p['zuletzt'] > TIMEOUT]:
        del s['spieler'][pid]
    if not any(not p['bot'] for p in s['spieler'].values()):
        s.clear()
        s.update(neu())
        return
    if s['status'] in ('setzen', 'aus') and len(s['spieler']) < 2:
        ausgang = dict(neu())
        s.update({k: ausgang[k] for k in ausgang if k != 'spieler'})
        for p in s['spieler'].values():
            p['w'] = []
            p['used'] = []
        return
    if s['status'] == 'setzen' and s['dran'] in s['spieler'] and s['spieler'][s['dran']]['bot'] and jetzt >= s['bot_at']:
        z = bot_zug(s, s['dran'])
        if z:
            setzen(s, s['dran'], z[0], z[1], jetzt)
    if s['status'] == 'aus' and jetzt >= s['bis']:
        if s['ausgang']:
            s['status'] = 'ende'
            if not s['zaehlt']:
                s['zaehlt'] = True
                _bilanz(s)
        else:
            s['rd'] += 1
            s['start'] = andere(s, s['start'])
            runde_beginnen(s, jetzt)


def sicht(s, jetzt, pid=None):
    g = regeln(s)
    spieler = [{'name': p['name'], 'farbe': p['farbe'], 'bot': p['bot'], 'dran': k == s['dran'], 'rest': sum(1 for u in p['used'] if not u) if p['w'] else 0}
               for k, p in s['spieler'].items()]
    slots = []
    for x in s['slot']:
        slots.append({'v': x['v'], 'farbe': s['spieler'][x['von']]['farbe'] if x['von'] in s['spieler'] else ''} if x else None)
    r = {'status': s['status'], 'rd': s['rd'], 'runde': s['rd'] % 3 + 1, 'gang': min(2, s['rd'] // 3), 'gangname': g['name'], 'emoji': g['emoji'],
         'tol': g['tol'], 'mise': g['mise'], 'trinkgeld': TRINKGELD, 'geduld': s['geduld'], 'geduld_max': GEDULD_MAX, 'brand': s['brand'], 'brand_max': BRAND_MAX,
         'teller': s['teller'], 'bons': list(s['bons']), 'slots': slots, 'spieler': spieler, 'platz': 2 - len(s['spieler']),
         'dran': (s['spieler'].get(s['dran']) or {}).get('name', '') if s['dran'] else '', 'aus': s['aus'] if s['status'] in ('aus', 'ende') else [],
         'rest': round(max(0.0, s['bis'] - jetzt), 1) if s['status'] == 'aus' else 0, 'ausgang': s['ausgang'] if s['status'] in ('aus', 'ende') else '',
         'grund': s['grund'] if s['status'] in ('aus', 'ende') else '', 'sterne': sterne(s) if s['status'] == 'ende' else 0, 'runden': RUNDEN, 'jetzt': jetzt}
    if pid is not None and pid in s['spieler']:
        p = s['spieler'][pid]
        r['ich'] = {'name': p['name'], 'farbe': p['farbe'], 'dran': s['dran'] == pid and s['status'] == 'setzen',
                    'w': [{'v': v, 'u': p['used'][i]} for i, v in enumerate(p['w'])] if p['w'] else []}
    return r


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
        if p is None or p['bot'] or p['token'] != d.get('token'):
            return None, None
        return pid, p

    def beitreten(d):
        name = str(d.get('name') or 'Koch').strip()[:16] or 'Koch'
        with _lock:
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Der Service läuft schon – schau zu, beim nächsten Mal kochst du mit.'}, 409)
            if len(S['spieler']) >= 2:
                return ({'error': 'Beide Plätze sind besetzt – du kannst zuschauen.'}, 409)
            namen = [p['name'] for p in S['spieler'].values()]
            basis, n = name[:13], 2
            while name in namen:
                name = '%s %d' % (basis, n)
                n += 1
            farbe = [f for f in FARBEN if f not in [p['farbe'] for p in S['spieler'].values()]][0]
            pid = '%08x' % random.getrandbits(32)
            while pid in S['spieler']:
                pid = '%08x' % random.getrandbits(32)
            p = neuer_spieler(name, farbe)
            S['spieler'][pid] = p
            return {'pid': pid, 'token': p['token'], 'name': name, 'farbe': farbe}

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
            r = sicht(S, jetzt, pid)
            b = _api.get('bilanz', {}) or {}
            r['bilanz'] = b if isinstance(b, dict) else {}
            return r

    def zustand(req):
        with _lock:
            jetzt = takt()
            r = sicht(S, jetzt)
            b = _api.get('bilanz', {}) or {}
            r['bilanz'] = b if isinstance(b, dict) else {}
            return r

    def setzen_route(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            p['zuletzt'] = time.time()
            takt()
            try:
                wi, si = int(d.get('w')), int(d.get('s'))
            except (TypeError, ValueError):
                return {'ergebnis': 'nein'}
            return {'ergebnis': setzen(S, pid, wi, si, time.time())}

    def start(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] not in ('wartet', 'ende'):
                return {'ok': True}
            if len(S['spieler']) != 2:
                return ({'error': 'Zum Kochen braucht ihr zwei Köche: zweites Handy mitspielen lassen oder Computer-Koch dazu.'}, 409)
            service_starten(S, jetzt, bool(_api.get('leicht')))
            return {'ok': True}

    def computer(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Computer-Koch gibt es nur vor dem Start.'}, 409)
            if len(S['spieler']) >= 2:
                return ({'error': 'Beide Plätze sind schon besetzt.'}, 409)
            farbe = [f for f in FARBEN if f not in [q['farbe'] for q in S['spieler'].values()]][0]
            S['spieler']['b%d' % random.getrandbits(24)] = neuer_spieler(BOT_NAME, farbe, True)
            return {'ok': True}

    def weiter(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            p['zuletzt'] = time.time()
            jetzt = takt()
            if S['status'] == 'aus':
                S['bis'] = jetzt
                takt()
            return {'ok': True}

    def zurueck(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] == 'ende':
                ausgang = neu()
                S.update({k: ausgang[k] for k in ausgang if k != 'spieler'})
                for q in S['spieler'].values():
                    q['w'] = []
                    q['used'] = []
            return {'ok': True}

    def verlassen(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is not None:
                del S['spieler'][pid]
                if not S['spieler'] or not any(not q['bot'] for q in S['spieler'].values()):
                    S['spieler'].clear()
                takt()
            return {'ok': True}

    def widget():
        with _lock:
            takt()
            menschen = [q['name'] for q in S['spieler'].values() if not q['bot']]
            if S['status'] in ('setzen', 'aus') and menschen:
                return {'icon': '🍳', 'text': 'Stille Küche läuft', 'sub': '%s · Runde %d von %d' % (regeln(S)['name'], S['rd'] + 1, RUNDEN)}
            if menschen:
                return {'icon': '🍳', 'text': 'Stille Küche: %s sucht Mitkoch' % menschen[0][:16], 'sub': 'Mitkochen: Stille Küche öffnen'}
        b = _api.get('bilanz', {}) or {}
        if isinstance(b, dict) and b.get('spiele'):
            return {'icon': '🍳', 'text': 'Stille Küche', 'sub': '%d von %d Services geschafft' % (b.get('siege', 0), b['spiele'])}
        return {'icon': '🍳', 'text': 'Stille Küche', 'sub': 'Zusammen kochen, ohne zu reden'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('setzen', nur_post(setzen_route))
    api.route('start', nur_post(start))
    api.route('computer', nur_post(computer))
    api.route('weiter', nur_post(weiter))
    api.route('zurueck', nur_post(zurueck))
    api.route('verlassen', nur_post(verlassen))
    api.route('bilanz', lambda req: _api.get('bilanz', {}) or {})
    api.widget('Stille Küche', widget, ttl=5, icon='🍳')


def on_load():
    pass


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Stille Küche</title>
<style>
:root{--bg:#1d1209;--ink:#1d1209;--gold:#ffc83d;--acc:#4da3ff;--mut:#d0bfa6;--panel:#33220f;--rot:#e8452c;--blau:#2f7de1}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.4vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif}
#app{height:100dvh;display:grid;grid-template-rows:auto auto minmax(0,1fr) auto auto;gap:.4em;padding:.4em .6em}
#kopf{display:flex;justify-content:space-between;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.4em;color:var(--gold);letter-spacing:.05em}
#info{color:var(--mut);text-align:right}
#werte{display:flex;flex-wrap:wrap;gap:.3em 1.2em;justify-content:center;align-items:center;font-weight:800;background:var(--panel);border-radius:.8em;padding:.25em .8em}
#werte .sw{color:#ffd9d9;background:#7a1f12;border-radius:999px;padding:0 .8em}
#haupt{position:relative;display:grid;grid-template-columns:minmax(0,3fr) minmax(0,1.1fr);gap:.8em;min-height:0}
@media (max-aspect-ratio:1/1){#haupt{grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto;align-content:start;overflow:auto}}
#brett{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));grid-auto-rows:minmax(0,1fr);gap:.5em;min-height:0}
@media (max-aspect-ratio:1/1){#brett{grid-template-columns:minmax(0,1fr);grid-auto-rows:auto;align-content:start;gap:.3em}}
.st{background:var(--panel);border-radius:.9em;padding:.4em .6em;display:flex;flex-direction:column;gap:.3em;min-height:0}
.st h3{font-size:1em;color:var(--gold)}
.st p{font-size:.75em;color:var(--mut)}
.sls{display:flex;gap:.5em;flex-wrap:wrap;align-items:flex-end;margin-top:auto;flex:none}
.sw1{display:flex;flex-direction:column;align-items:center;gap:.1em}
.sw1 small{font-size:.7em;color:var(--gold);font-weight:800}
.sl{width:3em;height:3em;border-radius:.7em;border:.2em dashed #7d6a52;display:grid;place-items:center;font-weight:900;font-size:1.5em;color:#fff;cursor:default}
.sl.rot{background:var(--rot);border:.2em solid #fff}
.sl.blau{background:var(--blau);border:.2em solid #fff}
.sl.frei.aktiv{border-color:var(--gold);cursor:pointer;background:rgba(255,200,61,.12)}
.sl.f{box-shadow:0 0 0 .2em var(--acc);border-style:solid}
#seite{background:var(--panel);border-radius:.9em;padding:.5em .7em;display:flex;flex-direction:column;gap:.5em;min-height:0;overflow:auto}
#seite h3{font-size:1em;color:var(--mut)}
.k{display:flex;align-items:center;gap:.5em;background:rgba(255,255,255,.08);border-radius:.6em;padding:.3em .6em;font-weight:800}
.k i{width:1em;height:1em;border-radius:50%;flex:none}
.k.rot i{background:var(--rot)}.k.blau i{background:var(--blau)}
.k span{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.k.dran{outline:.15em solid var(--gold)}
.k.ich{background:rgba(255,255,255,.18)}
#msg{font-weight:800;color:var(--gold);min-height:2.6em}
#tray{display:none;justify-content:center;gap:.6em;padding:.1em 0}
#tray.an{display:flex}
.w{width:3.4em;height:3.4em;border-radius:.8em;border:.2em solid #fff;display:grid;place-items:center;font-size:1.8em;font-weight:900;color:#fff;cursor:pointer;box-shadow:0 .15em 0 rgba(0,0,0,.5)}
.w.rot{background:var(--rot)}.w.blau{background:var(--blau)}
.w.u{opacity:.15;box-shadow:none;cursor:default}
.w.sel{transform:translateY(-.25em);border-color:var(--gold);box-shadow:0 0 0 .2em var(--gold)}
.w.f{box-shadow:0 0 0 .2em var(--acc)}
#tasten{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;align-items:center;min-height:2.4em}
button.b,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button.b{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #0a0518}
button.b.f,#nm.f{outline:none;border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
button.b:disabled{opacity:.45}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#7d8db0}
#ueber{position:absolute;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:.5em;background:rgba(18,10,4,.95);border-radius:1em;padding:1em;text-align:center;overflow:auto;z-index:3}
#ueber h2{font-size:1.8em;color:var(--gold)}
#ueber .txt{color:var(--mut);max-width:34em}
#ueber .z{display:flex;gap:.5em;text-align:left;background:var(--panel);border-radius:.6em;padding:.2em .8em;width:min(100%,34em);font-weight:700}
#ueber .z b{flex:none;width:1.4em}
#ueber .ok b{color:#7dffa0}.nok b{color:#ff8f8f}
#ueber .sterne{font-size:2.4em;color:var(--gold)}
#menu{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,5,24,.88);text-align:center;padding:1em;z-index:5}
#menu>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #0a0518}
#menu h2{margin-bottom:.4em}
#menu button{display:block;margin:.5em auto;min-width:12em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
@media (max-aspect-ratio:1/1){
.st{flex-direction:row;align-items:center;justify-content:space-between;padding:.3em .6em}
.sls{margin-top:0}
.sl{width:2.2em;height:2.2em;font-size:1.3em}
#seite{padding:.3em .5em;gap:.3em}#seite h3{display:none}#koeche{display:flex;gap:.4em}.k{flex:1}#msg{min-height:1.4em}}
</style></head><body>
<div id="app">
<div id="kopf"><b>🍳 STILLE KÜCHE</b><span id="info"></span></div>
<div id="werte"></div>
<div id="haupt">
<section id="brett"></section>
<section id="seite"><h3>Köche</h3><div id="koeche"></div><div id="msg"></div></section>
<div id="ueber"></div>
</div>
<div id="tray"></div>
<div id="tasten"></div>
</div>
<div id="menu"><div><h2>Pause</h2><span id="menubtn"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
let me=null,st=null,ich=null,selDie=null,cur={r:1,c:0},menuOpen=false,mi=0,busy=false,toastT=0,sig='',btnSig='',bilanz={};
try{me=JSON.parse(sessionStorage.getItem('stillekueche.me')||'null')}catch(e){}
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2600)}
function esc(t){return String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.1,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function tock(){ton(300,.08,0,'triangle',.14)}
function gutTon(){ton(660,.12,0);ton(990,.2,.1)}
function schlechtTon(){ton(200,.35,0,'sawtooth',.09)}
function pingTon(){ton(880,.07,0,'sine',.08);ton(1175,.1,.08,'sine',.08)}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function traurig(){[392,349,311,262].forEach((f,i)=>ton(f,.35,i*.3,'sawtooth',.08))}
function navItems(){
  if(!me||!ich||!st||st.status!=='setzen'||!ich.dran)return [];
  if(selDie===null)return ich.w.map((d,i)=>d.u?null:{k:'w',i}).filter(Boolean);
  return st.slots.map((x,i)=>x?null:{k:'s',i}).filter(Boolean)}
function buttons(){
  const s=st?st.status:'wartet';
  if(!me)return (s==='wartet'||s==='ende')?[{t:'nm',input:true},{t:'Mitkochen',a:join}]:[];
  if(s==='wartet'){const l=[{t:'Service starten',a:start,dis:st.spieler.length<2}];if(st.spieler.length<2)l.push({t:'Computer-Koch dazu',a:computer});l.push({t:'Platz verlassen',a:leave});return l}
  if(s==='aus')return [{t:'Weiter',a:weiter}];
  if(s==='ende')return [{t:'Nochmal',a:zurueck},{t:'Platz verlassen',a:leave}];
  return [{t:'Pause',a:()=>setMenu(true)}]}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Koch';try{localStorage.setItem('stillekueche.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('stillekueche.me',JSON.stringify(r))}catch(e){}cur={r:1,c:0};poll(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;ich=null;selDie=null;sig='';btnSig='';try{sessionStorage.removeItem('stillekueche.me')}catch(e){}cur={r:1,c:0};draw()}
async function start(){const r=await post('start',auth());if(r.error==='weg')forget();else if(r.error)toast(r.error,4200);else poll(true)}
async function computer(){const r=await post('computer',auth());if(r.error&&r.error!=='weg')toast(r.error,3500);poll(true)}
async function weiter(){const r=await post('weiter',auth());if(r.error==='weg')forget();else poll(true)}
async function zurueck(){const r=await post('zurueck',auth());if(r.error==='weg')forget();else poll(true)}
async function platziere(si){
  if(selDie===null||!ich||!ich.dran)return;
  const w=selDie;selDie=null;tock();
  const r=await post('setzen',auth({w,s:si}));
  if(r.error==='weg'){forget();return}
  if(r.ergebnis!=='ok')toast('Das ging nicht – nochmal versuchen.',2200);
  cur={r:1,c:0};poll(true)}
function setMenu(v){menuOpen=v;mi=0;$('#menu').style.display=v?'grid':'none';if(v)menuDraw()}
function menuItems(){return [{t:'Weiterspielen',a:()=>setMenu(false)},{t:'Platz verlassen',a:()=>{setMenu(false);leave()},show:!!me},{t:'Beenden',a:closeGame}].filter(x=>x.show!==false)}
function menuDraw(){const l=menuItems();mi=Math.min(mi,l.length-1);const h=$('#menubtn');h.innerHTML='';l.forEach((x,i)=>{const b=document.createElement('button');b.className='b'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;x.a()};h.appendChild(b)})}
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
function move(dr,dc){
  const it=navItems(),bl=buttons().length;
  if(dr){if(dr>0&&cur.r===0&&bl)cur={r:1,c:0};else if(dr<0&&cur.r===1&&it.length)cur={r:0,c:0}}
  if(dc){const n=cur.r===0?it.length:bl;cur.c=Math.max(0,Math.min(Math.max(0,n-1),cur.c+dc))}
  sig='';draw()}
function act(){
  const it=navItems();
  if(cur.r===0&&it.length){const x=it[Math.min(cur.c,it.length-1)];if(x.k==='w'){selDie=x.i;cur={r:0,c:0};sig='';draw()}else platziere(x.i);return}
  const b=buttons()[cur.c];if(!b)return;if(b.input){$('#nm').focus();return}if(!b.dis)b.a()}
const EMB=window.parent!==window;
window.msBack=function(){if(menuOpen){if(me)post('verlassen',auth());return false}if(selDie!==null){selDie=null;cur={r:0,c:0};sig='';draw();return true}setMenu(true);return true};
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const inp=document.activeElement&&document.activeElement.tagName==='INPUT';
  if(inp){if(k==='Enter'){e.preventDefault();document.activeElement.blur();cur={r:1,c:1};draw();join()}else if(k==='ArrowDown'||k==='ArrowUp'||k==='Escape'){e.preventDefault();document.activeElement.blur();draw()}return}
  if(menuOpen){if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();mi=Math.min(menuItems().length-1,mi+1);menuDraw()}else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();mi=Math.max(0,mi-1);menuDraw()}else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();menuItems()[mi].a()}else if(back){e.preventDefault();setMenu(false)}return}
  if(k==='ArrowUp'){e.preventDefault();move(-1,0)}else if(k==='ArrowDown'){e.preventDefault();move(1,0)}else if(k==='ArrowLeft'){e.preventDefault();move(0,-1)}else if(k==='ArrowRight'){e.preventDefault();move(0,1)}
  else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();act()}
  else if(back){e.preventDefault();if(selDie!==null){selDie=null;cur={r:0,c:0};sig='';draw()}else setMenu(true)}});
$('#tray').addEventListener('click',e=>{const t=e.target.closest('[data-w]');if(!t||!ich||!ich.dran)return;const i=+t.dataset.w;if(ich.w[i]&&ich.w[i].u)return;selDie=selDie===i?null:i;cur={r:0,c:0};sig='';draw()});
$('#brett').addEventListener('click',e=>{const t=e.target.closest('[data-s]');if(!t)return;const i=+t.dataset.s;if(st.slots[i])return;if(selDie===null){if(ich&&ich.dran)toast('Erst einen Würfel antippen.',1800);return}platziere(i)});
$('#tasten').addEventListener('click',e=>{const t=e.target.closest('[data-i]');if(!t)return;const b=buttons()[+t.dataset.i];if(!b||b.input)return;cur={r:1,c:+t.dataset.i};if(!b.dis)b.a()});
$('#ueber').addEventListener('click',e=>{if(e.target.closest('[data-weiter]'))weiter()});
function werte(){
  const g=st.geduld,gm=st.geduld_max,b=st.brand,bm=st.brand_max;
  $('#werte').innerHTML='<span>Gäste-Geduld '+'🟩'.repeat(Math.max(0,g))+'⬜'.repeat(Math.max(0,gm-g))+'</span><span>Brand '+'🔥'.repeat(b)+'⬜'.repeat(Math.max(0,bm-b))+'</span><span>🍽️ '+st.teller+' serviert</span>'+(st.status==='setzen'?'<span class="sw">🤫 Redeverbot</span>':'')}
function brettHtml(){
  const sl=st.slots,navs=navItems(),fs=cur.r===0&&selDie!==null&&navs.length?navs[Math.min(cur.c,navs.length-1)]:null;
  const aktiv=selDie!==null&&ich&&ich.dran;
  const slot=(i,lab)=>{const x=sl[i];let c='sl';if(x)c+=' '+x.farbe.toLowerCase();else{c+=' frei';if(aktiv)c+=' aktiv';if(fs&&fs.k==='s'&&fs.i===i)c+=' f'}
    return '<div class="sw1">'+(lab?'<small>'+lab+'</small>':'')+'<div class="'+c+'" data-s="'+i+'">'+(x?x.v:'')+'</div></div>'};
  const karte=(t,r,inh)=>'<div class="st"><div class="tx"><h3>'+t+'</h3><p>'+r+'</p></div><div class="sls">'+inh+'</div></div>';
  return karte('🔥 Herd',st.tol===0?'beide Würfel gleich':'Unterschied höchstens '+st.tol,slot(0)+slot(1))
   +karte('🔪 Schneidebrett','Summe mindestens '+st.mise,slot(2)+slot(3))
   +karte('🍽️ Ausgabe','genau die Zahl der Bestellung',slot(4,'Bon '+st.bons[0])+slot(5,'Bon '+st.bons[1]))
   +karte('💶 Kasse','ab '+st.trinkgeld+' Trinkgeld',slot(6))
   +karte('🧽 Spüle','Platz für Übriges',slot(7))}
function trayHtml(){
  if(!ich||!ich.w.length)return '';
  const navs=navItems(),fw=cur.r===0&&selDie===null&&navs.length?navs[Math.min(cur.c,navs.length-1)]:null;
  return ich.w.map((d,i)=>'<div class="w '+ich.farbe.toLowerCase()+(d.u?' u':'')+(selDie===i?' sel':'')+(fw&&fw.k==='w'&&fw.i===i?' f':'')+'" data-w="'+i+'">'+(d.u?'':d.v)+'</div>').join('')}
function ueberHtml(){
  const s=st.status;
  if(s==='wartet'){const k=st.spieler;
    let h='<h2>🍳 Stille Küche</h2><div class="txt">Ihr seid zwei Köche und serviert ein Menü mit drei Gängen. Jeder würfelt heimlich vier Würfel, sichtbar nur auf dem eigenen Handy. Redeverbot! Abwechselnd legt ihr je einen Würfel auf ein freies Feld. Herd: beide Würfel nah beieinander. Schneidebrett: Summe hoch genug. Ausgabe: genau die Zahl der Bestellung. Kasse: ab 4 gibt es Trinkgeld. Spüle: Platz für Übriges. Es soll nichts anbrennen, und die Gäste sollen nicht gehen.</div>';
    h+=['Rot','Blau'].map(f=>{const x=k.find(q=>q.farbe===f);return '<div class="k '+f.toLowerCase()+'"><i></i><span>Koch '+f+': '+(x?esc(x.name):'frei')+'</span></div>'}).join('');
    const b=st.bilanz||bilanz;if(b&&b.spiele)h+='<div class="txt">Bisher '+(b.siege||0)+' von '+b.spiele+' Services geschafft'+(b.sterne?' · beste Wertung '+'★'.repeat(b.sterne):'')+'</div>';
    return h}
  if(s==='aus'){let h='<h2>'+st.emoji+' '+st.gangname+' · Runde '+st.runde+' von 3</h2>'+st.aus.map(z=>'<div class="z '+(z.ok===true?'ok':z.ok===false?'nok':'')+'"><b>'+(z.ok===true?'✓':z.ok===false?'✗':'·')+'</b><span>'+esc(z.t)+'</span></div>').join('');
    if(st.ausgang)h+='<h2>'+(st.ausgang==='gewonnen'?'🎉 ':'💥 ')+esc(st.grund)+'</h2>';
    return h+'<div class="txt">weiter in <span id="cd">'+Math.ceil(st.rest)+'</span> s</div>'}
  if(s==='ende'){let h='<h2>'+(st.ausgang==='gewonnen'?'🎉 Service geschafft!':'💥 Service verloren')+'</h2><div class="txt">'+esc(st.grund)+'</div>';
    if(st.ausgang==='gewonnen')h+='<div class="sterne">'+'★'.repeat(st.sterne)+'☆'.repeat(3-st.sterne)+'</div>';
    h+='<div class="txt">'+st.teller+' Teller serviert · bis Runde '+(st.rd+1)+' von '+st.runden+'</div>';
    return h}
  return ''}
function draw(){
  if(!st)return;
  const s=st.status;
  let info='';
  if(s==='wartet')info=me?(st.spieler.length<2?'Warte auf den zweiten Koch …':'Alles bereit'):(st.platz>0?'Frei: '+st.platz+' Plätze':'Beide Plätze besetzt');
  else if(s==='ende')info='Service vorbei';
  else info=st.emoji+' '+st.gangname+' · Runde '+st.runde+' von 3 · Gesamt '+(st.rd+1)+'/'+st.runden;
  $('#info').textContent=info;
  const nav=navItems();if(!nav.length&&cur.r===0)cur={r:1,c:0};
  if(cur.r===0)cur.c=Math.min(cur.c,Math.max(0,nav.length-1));
  const sg=JSON.stringify([s,st.rd,st.slots,st.bons,st.geduld,st.brand,st.teller,st.dran,st.spieler,st.aus.length,st.ausgang,st.bilanz,ich,selDie,cur,menuOpen,!!me]);
  const typing=document.activeElement&&document.activeElement.id==='nm';
  if(sg!==sig&&!typing){sig=sg;
    werte();
    $('#brett').innerHTML=brettHtml();
    $('#koeche').innerHTML=st.spieler.map(p=>'<div class="k '+p.farbe.toLowerCase()+(p.dran?' dran':'')+(me&&p.name===me.name?' ich':'')+'"><i></i><span>'+(p.bot?'🤖 ':'')+esc(p.name)+'</span><span style="flex:none;font-weight:600;color:var(--mut)">'+(p.dran?'am Zug':(s==='setzen'&&p.rest?p.rest+' Würfel':''))+'</span></div>').join('')||'<div class="txt">noch niemand</div>';
    let m='';
    if(s==='setzen'){if(ich&&ich.dran)m=selDie===null?'Du bist dran: Würfel wählen.':'Jetzt ein freies Feld wählen.';else if(me)m=st.dran+' ist dran – nicht reden!';else m=st.dran+' legt einen Würfel …'}
    $('#msg').textContent=m;
    const tr=$('#tray');tr.className=(me&&ich&&s==='setzen')?'an':'';tr.innerHTML=trayHtml();
    const u=$('#ueber');const uh=ueberHtml();u.style.display=uh?'flex':'none';u.innerHTML=uh;
    if(menuOpen)menuDraw()}
  const cd=$('#cd');if(cd)cd.textContent=Math.ceil(st.rest);
  const bl=buttons();if(cur.r===1)cur.c=Math.min(cur.c,Math.max(0,bl.length-1));
  const bsig=JSON.stringify(bl.map(b=>[b.t,!!b.dis]))+'|'+(cur.r===1?cur.c:-1);
  if(bsig!==btnSig&&!typing){btnSig=bsig;
    $('#tasten').innerHTML=bl.map((b,i)=>b.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur.r===1&&cur.c===i?'f':'')+'">':'<button class="b'+(cur.r===1&&cur.c===i?' f':'')+'" data-i="'+i+'"'+(b.dis?' disabled':'')+'>'+b.t+'</button>').join('');
    const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('stillekueche.nm')||localStorage.getItem('stillekueche.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('stillekueche.nm',nm.value)}catch(e){}}}}}
function ereignisse(prev,r){
  if(!prev)return;
  const n=(x)=>x.slots.filter(Boolean).length;
  if(r.status==='setzen'&&prev.status==='setzen'&&n(r)>n(prev))tock();
  if(r.status==='setzen'&&prev.rd!==r.rd&&me){pingTon()}
  if(r.status==='aus'&&prev.status!=='aus'){if(r.aus.some(z=>z.ok===false))schlechtTon();else gutTon()}
  if(r.status==='ende'&&prev.status!=='ende'){if(r.ausgang==='gewonnen')fanfare();else traurig()}
  if(me&&r.ich&&r.ich.dran&&!(ich&&ich.dran)){pingTon();try{navigator.vibrate&&navigator.vibrate(120)}catch(e){}}}
async function poll(once){
  try{let r;if(me){r=await post('tick',auth());if(r.error==='weg'){forget();r=null}}
    if(!r||!r.status){const x=await fetch('zustand');r=await x.json();if(!me)ich=null}
    if(r&&r.status){ereignisse(st,r);if(r.bilanz)bilanz=r.bilanz;ich=r.ich||null;
      if(st&&(st.status!==r.status||st.rd!==r.rd)){selDie=null;cur=(r.status==='setzen'&&ich&&ich.dran)?{r:0,c:0}:{r:1,c:0}}
      else if(ich&&ich.dran&&!(st&&st.ich&&st.ich.dran)&&r.status==='setzen'){cur={r:0,c:0}}
      st=r;st.ich=ich}}catch(e){}
  draw();if(!once)setTimeout(poll,me?600:900)}
window.SK={state:()=>({me,st,ich,selDie,cur})};
poll();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>
"""
