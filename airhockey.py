# -*- coding: utf-8 -*-
# Air-Hockey
# IT('s) Possible
# 2026.12.09
import math
import random
import threading
import time

EXT_ID = 'airhockey'
EXT_GUEST = True
EXT_NAME = 'Air-Hockey'
EXT_DESCRIPTION = 'Air-Hockey für 2 Spieler: Jeder schiebt seinen Schläger mit dem Finger auf dem Handy oder mit den Pfeiltasten der Fernbedienung, der Fernseher zeigt den Tisch. Wer zuerst die Zieltore schießt, gewinnt. Ohne Mitspieler gibt es einen Computer-Gegner.'
EXT_LINKS = [('Air-Hockey', 'index')]
EXT_SETTINGS = [
    {'key': 'tore', 'label': 'Tore zum Sieg', 'type': 'number', 'default': 7, 'min': 3, 'max': 15},
    {'key': 'bot_tempo', 'label': 'Stärke des Computer-Gegners (Prozent)', 'type': 'number', 'default': 60, 'min': 30, 'max': 100},
]

W = 1200.0
H = 600.0
R_PUCK = 30.0
R_PAD = 52.0
GY0 = 185.0
GY1 = 415.0
POST_R = 14.0
MAX_V = 2000.0
PAD_V = 6000.0
SCHRITT = 1.0 / 240.0
TIMEOUT = 20.0
START_PAUSE = 3.0
TOR_PAUSE = 1.8
BOT_NAMEN = ['Robo-Rudi', 'Turbo-Tina']

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'sitz': [None, None], 'tore': [0, 0], 'puck': [W / 2, H / 2, 0.0, 0.0], 'pad': [[120.0, H / 2], [W - 120.0, H / 2]],
            'ziel_pos': [[120.0, H / 2], [W - 120.0, H / 2]], 'padv': [[0.0, 0.0], [0.0, 0.0]], 'zeit': 0.0, 'phase_ende': 0.0, 'hits': 0, 'waende': 0,
            'tor_von': -1, 'sieger': '', 'grund': '', 'spiel': 0, 'lahm': 0.0, 'tore_gesamt': 0, 'bot_mem': [None, None]}


S.update(neu())


def _einst(key, std, lo, hi):
    try:
        v = _api.get(key) if _api else None
        return max(lo, min(hi, int(std if v is None else v)))
    except (TypeError, ValueError):
        return std


def sauberer_name(name, standard):
    ok = ''.join(c for c in str(name or '') if c not in '<>&"\'`\\' and c.isprintable())
    return ok.strip()[:16] or standard


def neuer_spieler(name, bot=False):
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'bot': bot, 'zuletzt': time.time()}


def sitz_von(s, pid):
    for i, p in enumerate(s['sitz']):
        if p and p['pid'] == pid:
            return i
    return -1


def _aufstellen(s, aufschlag):
    s['pad'] = [[120.0, H / 2], [W - 120.0, H / 2]]
    s['ziel_pos'] = [list(s['pad'][0]), list(s['pad'][1])]
    s['padv'] = [[0.0, 0.0], [0.0, 0.0]]
    x = 300.0 if aufschlag == 0 else W - 300.0
    s['puck'] = [x, H / 2 + random.uniform(-60, 60), 0.0, 0.0]
    s['lahm'] = 0.0


def starten(s, jetzt):
    if not (s['sitz'][0] and s['sitz'][1]):
        return False
    s['tore'] = [0, 0]
    s['sieger'] = ''
    s['grund'] = ''
    s['spiel'] += 1
    s['tore_gesamt'] = 0
    _aufstellen(s, random.randint(0, 1))
    s['status'] = 'start'
    s['phase_ende'] = jetzt + START_PAUSE
    s['zeit'] = jetzt
    return True


def _sieg_speichern(name):
    if not _api:
        return
    try:
        d = _api.get('siege', {})
        d = d if isinstance(d, dict) else {}
        d[name] = int(d.get(name, 0)) + 1
        _api.set('siege', d)
    except Exception:
        pass


def _beenden(s, gewinner, grund=''):
    s['status'] = 'ende'
    p = s['sitz'][gewinner]
    s['sieger'] = p['name'] if p else ''
    s['grund'] = grund
    s['puck'][2] = s['puck'][3] = 0.0
    if p and not p['bot'] and not grund:
        _sieg_speichern(p['name'])


def entfernen(s, pid, jetzt=None):
    i = sitz_von(s, pid)
    if i < 0:
        return
    jetzt = time.time() if jetzt is None else jetzt
    s['sitz'][i] = None
    if s['status'] in ('start', 'laeuft', 'tor'):
        rest = s['sitz'][1 - i]
        if rest and not rest['bot']:
            _beenden(s, 1 - i, 'Der Gegner hat den Tisch verlassen.')
        else:
            s['status'] = 'wartet'
    elif s['status'] == 'ende':
        pass


def _bot_ziel(s, i, jetzt):
    tempo = _einst('bot_tempo', 60, 30, 100) / 100.0
    px, py, vx, vy = s['puck']
    ax, ay = s['pad'][i]
    mein = (i == 0)
    seite_x = (lambda x: x) if mein else (lambda x: W - x)
    pxs = seite_x(px)
    vxs = vx if mein else -vx
    hinten = 120.0
    if pxs < W / 2 - R_PUCK and (vxs < 150 or abs(vxs) < 300):
        axs = seite_x(ax)
        if axs < pxs - 30 and abs(ay - py) < 90:
            zx, zy = pxs + 90.0, py
        else:
            zx, zy = max(R_PAD, pxs - 95.0), py
            if axs > pxs - 20:
                zy = py + (150 if py < H / 2 else -150) * 0.6
    else:
        if vxs < -200:
            mem = s['bot_mem'][i]
            if mem is None or jetzt - mem[0] > 0.14:
                t = max(0.0, (pxs - hinten) / max(1.0, -vxs))
                yy = py + vy * t + random.gauss(0.0, 30.0 + (1.1 - tempo) * 110.0 + abs(vxs) * 0.035)
                yy = max(R_PUCK, min(H - R_PUCK, yy))
                s['bot_mem'][i] = (jetzt, hinten + 30, yy)
            zx, zy = s['bot_mem'][i][1], s['bot_mem'][i][2]
        else:
            zx, zy = 200.0, H / 2 + (py - H / 2) * 0.35
    zx = seite_x(zx)
    zx = max(R_PAD, min(W / 2 - R_PAD, zx)) if mein else max(W / 2 + R_PAD, min(W - R_PAD, zx))
    zy = max(R_PAD, min(H - R_PAD, zy))
    vmax = (900.0 + 2100.0 * tempo)
    dx, dy = zx - ax, zy - ay
    d = math.hypot(dx, dy)
    schritt = vmax / 60.0
    if d > schritt:
        dx, dy = dx / d * schritt, dy / d * schritt
    s['ziel_pos'][i] = [ax + dx, ay + dy]


def bewegen(s, i, x, y):
    try:
        x, y = float(x), float(y)
    except (TypeError, ValueError):
        return False
    if x != x or y != y:
        return False
    if i == 0:
        x = max(R_PAD, min(W / 2 - R_PAD, x))
    else:
        x = max(W / 2 + R_PAD, min(W - R_PAD, x))
    y = max(R_PAD, min(H - R_PAD, y))
    s['ziel_pos'][i] = [x, y]
    return True


def _tor(s, seite_getroffen, jetzt):
    gewinner = 1 - seite_getroffen
    s['tore'][gewinner] += 1
    s['tore_gesamt'] += 1
    s['tor_von'] = gewinner
    if s['tore'][gewinner] >= _einst('tore', 7, 3, 15):
        _beenden(s, gewinner)
        return
    s['status'] = 'tor'
    s['phase_ende'] = jetzt + TOR_PAUSE
    s['puck'][2] = s['puck'][3] = 0.0
    s['pending'] = seite_getroffen


def _stoss(s, i, h):
    px, py = s['pad'][i]
    qx, qy, qvx, qvy = s['puck']
    dx, dy = qx - px, qy - py
    d = math.hypot(dx, dy)
    mind = R_PAD + R_PUCK
    if d >= mind:
        return
    if d < 1e-6:
        dx, dy, d = (1.0 if i == 0 else -1.0), 0.0, 1.0
    nx, ny = dx / d, dy / d
    qx = px + nx * mind
    qy = py + ny * mind
    pvx, pvy = s['padv'][i]
    rvx, rvy = qvx - pvx, qvy - pvy
    vn = rvx * nx + rvy * ny
    if vn < 0:
        rvx -= 1.92 * vn * nx
        rvy -= 1.92 * vn * ny
        qvx, qvy = rvx + pvx, rvy + pvy
        s['hits'] += 1
    v = math.hypot(qvx, qvy)
    if v > MAX_V:
        qvx, qvy = qvx / v * MAX_V, qvy / v * MAX_V
    s['puck'] = [qx, qy, qvx, qvy]


def _posten(p, h):
    x, y, vx, vy = p
    for cx in (0.0, W):
        for cy in (GY0, GY1):
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            mind = R_PUCK + POST_R
            if d < mind:
                if d < 1e-6:
                    dx, dy, d = 1.0, 0.0, 1.0
                nx, ny = dx / d, dy / d
                x, y = cx + nx * mind, cy + ny * mind
                vn = vx * nx + vy * ny
                if vn < 0:
                    vx -= 1.9 * vn * nx
                    vy -= 1.9 * vn * ny
    p[0], p[1], p[2], p[3] = x, y, vx, vy


def _waende(s, p):
    if p[1] < R_PUCK:
        p[1] = R_PUCK
        if p[3] < 0:
            p[3] = -p[3] * 0.97
            s['waende'] += 1
    elif p[1] > H - R_PUCK:
        p[1] = H - R_PUCK
        if p[3] > 0:
            p[3] = -p[3] * 0.97
            s['waende'] += 1
    offen = GY0 + 4 < p[1] < GY1 - 4
    if p[0] < R_PUCK and not offen:
        p[0] = R_PUCK
        if p[2] < 0:
            p[2] = -p[2] * 0.97
            s['waende'] += 1
    elif p[0] > W - R_PUCK and not offen:
        p[0] = W - R_PUCK
        if p[2] > 0:
            p[2] = -p[2] * 0.97
            s['waende'] += 1


def schritt(s, h, jetzt):
    for i in (0, 1):
        px, py = s['pad'][i]
        tx, ty = s['ziel_pos'][i]
        dx, dy = tx - px, ty - py
        d = math.hypot(dx, dy)
        vmax = PAD_V * h
        if d > vmax:
            dx, dy = dx * vmax / d, dy * vmax / d
        s['pad'][i] = [px + dx, py + dy]
        s['padv'][i] = [dx / h, dy / h]
    p = s['puck']
    p[0] += p[2] * h
    p[1] += p[3] * h
    f = 1.0 - 0.12 * h
    p[2] *= f
    p[3] *= f
    _waende(s, p)
    _posten(p, h)
    for i in (0, 1):
        _stoss(s, i, h)
    p = s['puck']
    _waende(s, p)
    if p[0] < -R_PUCK * 0.7:
        _tor(s, 0, jetzt)
    elif p[0] > W + R_PUCK * 0.7:
        _tor(s, 1, jetzt)
    v = math.hypot(p[2], p[3])
    if s['status'] == 'laeuft':
        if v < 40:
            s['lahm'] += h
            if s['lahm'] > 5.0:
                seite = 0 if p[0] < W / 2 else 1
                p[2] = (-1 if seite == 0 else 1) * 700.0
                p[3] = random.uniform(-150, 150)
                s['lahm'] = 0.0
        else:
            s['lahm'] = 0.0


def vorwaerts(s, jetzt):
    for i in (0, 1):
        p = s['sitz'][i]
        if p and not p['bot'] and jetzt - p['zuletzt'] > TIMEOUT:
            entfernen(s, p['pid'], jetzt)
    if not any(p and not p['bot'] for p in s['sitz']):
        s.clear()
        s.update(neu())
        return
    st = s['status']
    if st == 'start':
        if jetzt >= s['phase_ende']:
            s['status'] = 'laeuft'
            s['zeit'] = jetzt
            p = s['puck']
            p[2] = random.choice((-1, 1)) * 520.0
            p[3] = random.uniform(-220, 220)
        else:
            s['zeit'] = jetzt
        for i in (0, 1):
            if s['sitz'][i] and s['sitz'][i]['bot']:
                _bot_ziel(s, i, jetzt)
        _bewegen_nur(s)
    elif st == 'tor':
        if jetzt >= s['phase_ende']:
            _aufstellen(s, s['pending'])
            s['status'] = 'laeuft'
            s['tor_von'] = -1
        s['zeit'] = jetzt
    elif st == 'laeuft':
        dt = min(0.12, max(0.0, jetzt - s['zeit']))
        s['zeit'] = jetzt
        n = max(1, int(dt / SCHRITT))
        h = dt / n if dt > 0 else SCHRITT
        for k in range(n):
            if k % 4 == 0:
                for i in (0, 1):
                    if s['sitz'][i] and s['sitz'][i]['bot']:
                        _bot_ziel(s, i, jetzt)
            schritt(s, h, jetzt)
            if s['status'] != 'laeuft':
                break
    else:
        s['zeit'] = jetzt


def _bewegen_nur(s):
    for i in (0, 1):
        s['pad'][i] = list(s['ziel_pos'][i])


def sicht(s, jetzt, ich=-1):
    r = {'status': s['status'], 'namen': [p['name'] if p else '' for p in s['sitz']], 'bots': [bool(p and p['bot']) for p in s['sitz']], 'tore': list(s['tore']),
         'ziel': _einst('tore', 7, 3, 15), 'puck': [round(v, 1) for v in s['puck']], 'pad': [[round(v, 1) for v in q] for q in s['pad']], 'hits': s['hits'],
         'waende': s['waende'], 'cd': round(max(0.0, s['phase_ende'] - jetzt), 2) if s['status'] in ('start', 'tor') else 0, 'tor_von': s['tor_von'],
         'sieger': s['sieger'], 'grund': s['grund'], 'spiel': s['spiel'], 'frei': [p is None for p in s['sitz']], 'ich': ich, 'ts': round(jetzt, 3)}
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
        i = sitz_von(S, pid)
        if i < 0 or S['sitz'][i]['token'] != d.get('token'):
            return -1
        return i

    def rang():
        siege = _api.get('siege', {}) or {}
        return sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []

    def antwort(i, mit_rang=False):
        jetzt = takt()
        r = sicht(S, jetzt, i)
        if mit_rang:
            r['rang'] = rang()
        return r

    def beitreten(d):
        name = sauberer_name(d.get('name'), 'Spieler')
        with _lock:
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Das Spiel läuft schon – schau zu und spiel danach mit!'}, 409)
            if S['status'] == 'ende':
                for k in (0, 1):
                    if S['sitz'][k] and S['sitz'][k]['bot']:
                        S['sitz'][k] = None
            frei = [k for k in (0, 1) if S['sitz'][k] is None]
            if not frei:
                return ({'error': 'Beide Plätze sind besetzt.'}, 409)
            namen = [p['name'] for p in S['sitz'] if p]
            basis, n = name[:13], 2
            while name in namen:
                name = '%s %d' % (basis, n)
                n += 1
            pid = '%08x' % random.getrandbits(32)
            p = neuer_spieler(name)
            p['pid'] = pid
            S['sitz'][frei[0]] = p
            if S['status'] == 'ende':
                S['status'] = 'wartet'
            return {'pid': pid, 'token': p['token'], 'name': name, 'sitz': frei[0]}

    def tick(d):
        with _lock:
            i = spieler_von(d)
            if i < 0:
                takt()
                return {'error': 'weg'}
            S['sitz'][i]['zuletzt'] = time.time()
            if 'x' in d and 'y' in d:
                bewegen(S, i, d.get('x'), d.get('y'))
            r = antwort(i, S['status'] in ('wartet', 'ende'))
            if sitz_von(S, S['sitz'][i]['pid'] if S['sitz'][i] else '') < 0:
                return {'error': 'weg'}
            return r

    def zustand(req):
        with _lock:
            return antwort(-1, True)

    def start(d):
        with _lock:
            i = spieler_von(d)
            if i < 0:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] not in ('wartet', 'ende'):
                return {'ok': False}
            if S['status'] == 'ende':
                for k in (0, 1):
                    if S['sitz'][k] and S['sitz'][k]['bot'] and not S['sitz'][1 - k]:
                        pass
            if not (S['sitz'][0] and S['sitz'][1]):
                return ({'error': 'Es fehlt ein zweiter Spieler – oder ein Computer-Gegner.'}, 409)
            return {'ok': starten(S, jetzt)}

    def computer(d):
        with _lock:
            i = spieler_von(d)
            if i < 0:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Der Computer kann nur vor dem Start dazukommen.'}, 409)
            k = 1 - i
            if S['sitz'][k] is not None:
                return ({'error': 'Der Platz ist schon besetzt.'}, 409)
            p = neuer_spieler(random.choice(BOT_NAMEN), True)
            p['pid'] = 'bot%d' % k
            S['sitz'][k] = p
            S['status'] = 'wartet'
            return {'ok': True}

    def verlassen(d):
        with _lock:
            i = spieler_von(d)
            if i >= 0:
                entfernen(S, S['sitz'][i]['pid'])
                takt()
            return {'ok': True}

    def widget():
        with _lock:
            takt()
            if S['status'] in ('start', 'laeuft', 'tor'):
                n = [p['name'] if p else '?' for p in S['sitz']]
                return {'icon': '🏒', 'text': 'Air-Hockey läuft', 'sub': '%s %d : %d %s' % (n[0], S['tore'][0], S['tore'][1], n[1])}
            if any(S['sitz']):
                return {'icon': '🏒', 'text': 'Air-Hockey: Spieler wartet', 'sub': 'Mitspielen: Air-Hockey öffnen'}
        siege = _api.get('siege', {}) or {}
        if isinstance(siege, dict) and siege:
            top = max(siege.items(), key=lambda kv: kv[1])
            return {'icon': '🏒', 'text': 'Air-Hockey', 'sub': 'Meister: %s (%d Siege)' % top}
        return {'icon': '🏒', 'text': 'Air-Hockey', 'sub': '2 Spieler · Finger am Handy oder Fernbedienung, Tisch am Fernseher'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('start', nur_post(start))
    api.route('computer', nur_post(computer))
    api.route('verlassen', nur_post(verlassen))
    api.route('siege', lambda req: _api.get('siege', {}) or {})
    api.widget('Air-Hockey', widget, ttl=5, icon='🏒')


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Air-Hockey</title>
<style>
:root{--bg:#07111f;--ink:#07111f;--panel:#10233d;--card:#18355a;--gold:#ffc83d;--l:#ff7a45;--r:#4da3ff;--mut:#a9c3e6}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.3vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif;overflow:hidden;overscroll-behavior:none}
#app{height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr);gap:.35em;padding:.4em .6em}
#kopf{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.2em;color:var(--gold);letter-spacing:.04em;white-space:nowrap}
#stand{display:flex;justify-content:center;align-items:center;gap:.7em;font-size:1.5em;font-weight:900}
#stand .n{font-size:.6em;max-width:6em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#stand .z{background:var(--panel);border-radius:.4em;padding:0 .5em;min-width:1.6em;text-align:center}
#stand .l{color:var(--l)}#stand .r{color:var(--r)}
#mb{font:inherit;font-weight:900;background:var(--card);color:#fff;border:.15em solid transparent;border-radius:.6em;padding:.1em .6em;cursor:pointer}
#buehne{display:flex;align-items:center;justify-content:center;min-height:0;min-width:0}
#cv{border-radius:.8em;touch-action:none;display:block;box-shadow:0 .2em 0 #02060d;background:#0b1e3a}
#ueber{position:fixed;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:.5em;background:rgba(4,10,20,.94);padding:1em;text-align:center;overflow:auto;z-index:3}
#ueber h2{font-size:1.8em;color:var(--gold)}
#ueber .txt{color:var(--mut);max-width:36em}
#ueber .z{display:flex;gap:.6em;text-align:left;background:var(--panel);border-radius:.6em;padding:.25em .9em;width:min(100%,26em);font-weight:800}
#ueber .z span{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ueber .z b{color:var(--gold)}
#ub{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;margin-top:.4em}
button.b,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button.b{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #02060d}
button.b.f,#nm.f{outline:none;border-color:#5eead4;box-shadow:0 0 0 .2em #5eead4}
button.b:disabled{opacity:.4}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#7d8db0;-webkit-user-select:text;user-select:text}
#modal{position:fixed;inset:0;display:none;place-items:center;background:rgba(2,6,13,.88);text-align:center;padding:1em;z-index:5;overflow:auto}
#modal>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #02060d;max-width:30em}
#modal h2{margin-bottom:.3em}
#modal p{font-size:.8em;margin-bottom:.4em;color:#334a6b}
#modal button{display:block;margin:.4em auto;min-width:13em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
@media (max-aspect-ratio:1/1){#kopf b{display:none}#kopf{grid-template-columns:1fr auto}}
</style></head><body>
<div id="app">
<div id="kopf"><b>🏒 AIR-HOCKEY</b><div id="stand"></div><button id="mb">☰</button></div>
<section id="buehne"><canvas id="cv" width="1200" height="600"></canvas></section>
</div>
<div id="ueber"></div>
<div id="modal"><div><h2 id="mt"></h2><p id="mp"></p><span id="mbx"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
const W=1200,H=600,RP=30,RS=52,GY0=185,GY1=415;
const FL='#ff7a45',FR='#4da3ff';
let me=null,snap=null,snapAt=0,mine={x:120,y:300},opp=null,cur=0,mod=null,mi=0,busy=false,toastT=0,sigs={},ori='tv',mat=[1,0,0,1,0,0],cw=1200,ch=600,aktiv=false,lastHits=-1,lastWaende=-1,lastTore=-1,lastStatus='',lastCd=-1,trail=[],schuss=0;
try{me=JSON.parse(sessionStorage.getItem('airhockey.me')||'null')}catch(e){}
const cv=$('#cv'),ctx=cv.getContext('2d');
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2400)}
function esc(t){return String(t).replace(/[&<>"'`]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]))}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.1,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function hitTon(){ton(420,.05,0,'triangle',.16)}
function wandTon(){ton(240,.04,0,'sine',.09)}
function torTon(gut){if(gut)[523,659,784,1047].forEach((f,i)=>ton(f,.18,i*.09,'triangle',.15));else[330,262,196].forEach((f,i)=>ton(f,.25,i*.14,'sawtooth',.08))}
function pieps(h){ton(h?1100:700,.12,0,'square',.07)}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function sitz(){return me?me.sitz:-1}
function wunschOri(){
  if(sitz()<0||fern)return 'tv';
  return window.innerHeight>window.innerWidth*1.05?'v':'h'}
function setzeMatrix(){
  const o=wunschOri(),s=sitz();
  let m;
  if(o==='tv'||(o==='h'&&s===0))m=[1,0,0,1,0,0];
  else if(o==='h')m=[-1,0,0,-1,W,H];
  else m=s===0?[0,-1,1,0,0,W]:[0,1,-1,0,H,0];
  const dw=o==='v'?H:W,dh=o==='v'?W:H;
  ori=o;mat=m;
  if(cw!==dw||ch!==dh){cw=dw;ch=dh;cv.width=cw;cv.height=ch}}
function fit(){
  const b=$('#buehne'),w=b.clientWidth,h=b.clientHeight;if(!w||!h)return;
  let pw=w,ph=w*ch/cw;if(ph>h){ph=h;pw=h*cw/ch}
  pw=Math.floor(pw);ph=Math.floor(ph);
  if(cv.style.width!==pw+'px'||cv.style.height!==ph+'px'){cv.style.width=pw+'px';cv.style.height=ph+'px'}}
function inv(u,v){const[a,b,c,d,e,f]=mat,det=a*d-b*c;return [(d*(u-e)-c*(v-f))/det,(-b*(u-e)+a*(v-f))/det]}
function ziel(e){const r=cv.getBoundingClientRect(),u=(e.clientX-r.left)/r.width*cw,v=(e.clientY-r.top)/r.height*ch;const p=inv(u,v);setMine(p[0],p[1])}
function setMine(x,y){
  const s=sitz();if(s<0)return;
  x=s===0?Math.max(RS,Math.min(W/2-RS,x)):Math.max(W/2+RS,Math.min(W-RS,x));
  y=Math.max(RS,Math.min(H-RS,y));mine={x,y}}
cv.addEventListener('pointerdown',e=>{if(sitz()<0)return;fern=false;e.preventDefault();aktiv=true;try{cv.setPointerCapture(e.pointerId)}catch(x){}ziel(e)});
cv.addEventListener('pointermove',e=>{if(sitz()<0)return;if(aktiv||e.pointerType==='mouse'&&e.buttons)ziel(e)});
const ab=()=>{aktiv=false};
const EMB=window.parent!==window,PF={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};let kd={},kt=0,kv=0,fern=false;
function pfeile(){return Object.keys(kd).length>0}
function schiebe(){
  const t=performance.now(),dt=Math.min(.05,(t-(kt||t))/1000);kt=t;
  if(!pfeile()||sitz()<0||!spielt()||mod){kv=0;return}
  let sx=0,sy=0;for(const k in kd){sx+=PF[k][0];sy+=PF[k][1]}
  if(!sx&&!sy){kv=0;return}
  kv=Math.min(1,kv+dt*3.2);const sp=(380+620*kv)*dt,l=Math.hypot(sx,sy),a=inv(sx/l,sy/l),o=inv(0,0);
  setMine(mine.x+(a[0]-o[0])*sp,mine.y+(a[1]-o[1])*sp)}
cv.addEventListener('pointerup',ab);cv.addEventListener('pointercancel',ab);
function spielt(){return snap&&(snap.status==='start'||snap.status==='laeuft'||snap.status==='tor')}
function pucke(){
  if(!snap)return [W/2,H/2];
  let [x,y,vx,vy]=snap.puck;
  if(snap.status==='laeuft'){const dt=Math.min(.12,(performance.now()-snapAt)/1000);x+=vx*dt;y+=vy*dt;
    if(y<RP){y=2*RP-y}if(y>H-RP){y=2*(H-RP)-y}
    const off=y>GY0&&y<GY1;if(!off){if(x<RP)x=2*RP-x;if(x>W-RP)x=2*(W-RP)-x}}
  return [x,y]}
function rund(x,y,w,h,r){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath()}
function schlaeger(x,y,farbe,ich){
  const g=ctx.createRadialGradient(x-14,y-14,6,x,y,RS);g.addColorStop(0,'#fff');g.addColorStop(.25,farbe);g.addColorStop(1,'#101a2a');
  ctx.shadowColor=farbe;ctx.shadowBlur=ich?28:16;ctx.fillStyle=g;ctx.beginPath();ctx.arc(x,y,RS,0,7);ctx.fill();ctx.shadowBlur=0;
  ctx.strokeStyle='rgba(255,255,255,.55)';ctx.lineWidth=4;ctx.beginPath();ctx.arc(x,y,RS*.55,0,7);ctx.stroke()}
function zeichne(){
  setzeMatrix();fit();schiebe();
  ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle='#0b1e3a';ctx.fillRect(0,0,cw,ch);
  ctx.setTransform(mat[0],mat[1],mat[2],mat[3],mat[4],mat[5]);
  const t=performance.now()/1000;
  const gr=ctx.createLinearGradient(0,0,W,0);gr.addColorStop(0,'#13294a');gr.addColorStop(.5,'#183560');gr.addColorStop(1,'#13294a');ctx.fillStyle=gr;ctx.fillRect(0,0,W,H);
  ctx.fillStyle='rgba(255,122,69,.10)';ctx.fillRect(0,0,W/2,H);ctx.fillStyle='rgba(77,163,255,.10)';ctx.fillRect(W/2,0,W/2,H);
  ctx.strokeStyle='rgba(120,200,255,.55)';ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(W/2,0);ctx.lineTo(W/2,H);ctx.stroke();
  ctx.beginPath();ctx.arc(W/2,H/2,90,0,7);ctx.stroke();
  ctx.lineWidth=3;ctx.beginPath();ctx.arc(0,H/2,150,-1.57,1.57);ctx.stroke();ctx.beginPath();ctx.arc(W,H/2,150,1.57,4.71);ctx.stroke();
  ctx.lineWidth=14;ctx.strokeStyle='#cfe8ff';rund(7,7,W-14,H-14,40);ctx.stroke();
  ctx.fillStyle='#07111f';ctx.fillRect(0,GY0,12,GY1-GY0);ctx.fillRect(W-12,GY0,12,GY1-GY0);
  ctx.lineWidth=10;ctx.strokeStyle=FL;ctx.beginPath();ctx.moveTo(4,GY0);ctx.lineTo(4,GY1);ctx.stroke();ctx.strokeStyle=FR;ctx.beginPath();ctx.moveTo(W-4,GY0);ctx.lineTo(W-4,GY1);ctx.stroke();
  if(snap&&snap.status!=='wartet'){
    const s=sitz(),p=snap.pad;
    let a=p[0],b=p[1];
    if(s===0&&spielt())a=[mine.x,mine.y];if(s===1&&spielt())b=[mine.x,mine.y];
    if(!opp)opp=[a.slice(),b.slice()];
    const o=s===0?1:0,own=s<0?null:s;
    const tgt=[a,b];
    for(const i of [0,1]){if(i===own){opp[i]=tgt[i].slice()}else{opp[i][0]+=(tgt[i][0]-opp[i][0])*.45;opp[i][1]+=(tgt[i][1]-opp[i][1])*.45}}
    schlaeger(opp[0][0],opp[0][1],FL,own===0);schlaeger(opp[1][0],opp[1][1],FR,own===1);
    const q=pucke();
    if(snap.status==='laeuft'){trail.push([q[0],q[1]]);if(trail.length>9)trail.shift()}else trail=[];
    for(let i=0;i<trail.length-1;i++){ctx.fillStyle='rgba(255,230,120,'+(i/trail.length*.28)+')';ctx.beginPath();ctx.arc(trail[i][0],trail[i][1],RP*(.5+i/trail.length*.5),0,7);ctx.fill()}
    ctx.shadowColor='#ffe27a';ctx.shadowBlur=24;ctx.fillStyle='#fff6cf';ctx.beginPath();ctx.arc(q[0],q[1],RP,0,7);ctx.fill();ctx.shadowBlur=0;
    ctx.strokeStyle='#e0a800';ctx.lineWidth=5;ctx.beginPath();ctx.arc(q[0],q[1],RP*.62,0,7);ctx.stroke();
    if(own!==null&&spielt()){ctx.strokeStyle='rgba(255,255,255,'+(.25+.15*Math.sin(t*5))+')';ctx.lineWidth=4;ctx.setLineDash([14,12]);ctx.beginPath();ctx.arc(mine.x,mine.y,RS+14,0,7);ctx.stroke();ctx.setLineDash([])}
  }
  if(snap){
    let txt='',sub='',col='#fff';
    if(snap.status==='start'){txt=String(Math.max(1,Math.ceil(snap.cd-(performance.now()-snapAt)/1000)));sub='Gleich geht es los'}
    else if(snap.status==='tor'){txt='TOR!';sub=esc0(snap.namen[snap.tor_von]||'');col=snap.tor_von===0?FL:FR}
    if(txt){
      ctx.save();ctx.setTransform(1,0,0,1,0,0);ctx.textAlign='center';ctx.textBaseline='middle';
      ctx.font='900 '+Math.round(ch*.28)+'px Trebuchet MS,sans-serif';ctx.fillStyle=col;ctx.strokeStyle='rgba(0,0,0,.6)';ctx.lineWidth=10;ctx.strokeText(txt,cw/2,ch/2);ctx.fillText(txt,cw/2,ch/2);
      ctx.font='800 '+Math.round(ch*.06)+'px Trebuchet MS,sans-serif';ctx.fillStyle='#fff';ctx.fillText(sub,cw/2,ch/2+ch*.2);ctx.restore()}}
  requestAnimationFrame(zeichne)}
function esc0(t){return String(t)}
function standHtml(){
  const n=snap.namen,t=snap.tore;
  return '<span class="n l">'+esc(n[0]||'…')+'</span><span class="z l">'+t[0]+'</span><span style="font-size:.7em">:</span><span class="z r">'+t[1]+'</span><span class="n r">'+esc(n[1]||'…')+'</span>'}
function modal(){mod=true;mi=0;modDraw()}
function modZu(){mod=null;$('#modal').style.display='none'}
function modItems(){const l=[{t:'Weiterspielen',a:modZu}];if(me)l.push({t:'Tisch verlassen',a:()=>{modZu();leave()}});l.push({t:'Beenden',a:closeGame});return l}
function modDraw(){
  const l=modItems();mi=Math.max(0,Math.min(mi,l.length-1));
  $('#modal').style.display='grid';$('#mt').textContent='Pause';
  $('#mp').textContent='Schiebe deinen Schläger mit dem Finger oder den Pfeiltasten und schieße die Scheibe ins Tor des Gegners. Wer zuerst die Zieltore hat, gewinnt.';
  const h=$('#mbx');h.innerHTML='';
  l.forEach((x,i)=>{const b=document.createElement('button');b.className='b'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;x.a()};h.appendChild(b)})}
$('#mb').addEventListener('click',modal);
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Spieler';try{localStorage.setItem('airhockey.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('airhockey.me',JSON.stringify(r))}catch(e){}cur=0;opp=null;mine=r.sitz===0?{x:120,y:300}:{x:W-120,y:300};loop(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;fern=false;kd={};sigs={};cur=0;opp=null;try{sessionStorage.removeItem('airhockey.me')}catch(e){}draw()}
async function start(){const r=await post('start',auth());if(r.error==='weg')forget();else if(r.error)toast(r.error,4200);else loop(true)}
async function computer(){const r=await post('computer',auth());if(r.error&&r.error!=='weg')toast(r.error,3500);loop(true)}
function ueberBtns(){
  if(!snap)return [];
  const s=snap.status,voll=!snap.frei[0]&&!snap.frei[1];
  if(s==='wartet'||s==='ende'){
    if(!me)return voll?[]:[{t:'nm',input:true},{t:'Mitspielen',a:join}];
    const l=[{t:s==='ende'?'Nochmal':'Spiel starten',a:start,dis:voll===false}];
    if(snap.frei[1-me.sitz])l.push({t:'Computer-Gegner',a:computer});
    l.push({t:'Tisch verlassen',a:leave});return l}
  return []}
function ueberHtml(){
  const s=snap.status,n=snap.namen;
  if(s==='wartet'){
    let h='<h2>🏒 Air-Hockey</h2><div class="txt">2 Spieler. Finger aufs Handy oder Pfeiltasten der Fernbedienung, Schläger bewegen, Scheibe ins gegnerische Tor schießen. Der Fernseher zeigt den ganzen Tisch.</div>';
    h+='<div class="z"><b style="color:#ff7a45">Links</b><span>'+esc(n[0]||'frei')+'</span></div><div class="z"><b style="color:#4da3ff">Rechts</b><span>'+esc(n[1]||'frei')+'</span></div>';
    if(snap.rang&&snap.rang.length)h+='<div class="txt">Meister: '+snap.rang.map(x=>esc(x[0])+' ('+x[1]+')').join(' · ')+'</div>';
    if(me&&snap.frei[1-me.sitz])h+='<div class="txt">Warte auf einen Mitspieler – oder nimm den Computer.</div>';
    return h+'<div id="ub"></div>'}
  if(s==='ende'){
    let h='<h2>🏆 '+esc(snap.sieger||'Spiel beendet')+'</h2><div class="txt">'+(snap.grund?esc(snap.grund):'gewinnt mit '+Math.max(snap.tore[0],snap.tore[1])+' : '+Math.min(snap.tore[0],snap.tore[1]))+'</div>';
    return h+'<div id="ub"></div>'}
  return ''}
$('#ueber').addEventListener('click',e=>{const t=e.target.closest('[data-u]');if(!t)return;const b=ueberBtns()[+t.dataset.u];if(!b||b.input||b.dis)return;cur=+t.dataset.u;b.a()});
function ende(){if(me)post('verlassen',auth());me=null;try{sessionStorage.removeItem('airhockey.me')}catch(e){}}
function zurueck(){
  if(!EMB){if(mod)modZu();else modal();return true}
  if(mod){ende();return false}
  modal();return true}
window.msBack=function(){return zurueck()};
document.addEventListener('keyup',e=>{delete kd[e.key]});
window.addEventListener('blur',()=>{kd={}});
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  const ae=document.activeElement,inp=ae&&ae.tagName==='INPUT';
  if(!inp&&!mod&&PF[k]&&sitz()>=0&&spielt()){e.preventDefault();fern=true;kd[k]=true;return}
  if(!inp&&back&&EMB){e.preventDefault();if(!zurueck())window.msClose();return}
  if(inp){if(k==='Enter'){e.preventDefault();ae.blur();join()}else if(k==='Escape'||k==='ArrowDown'||k==='ArrowUp'){e.preventDefault();ae.blur();sigs.ueber=null;draw()}return}
  if(mod){
    if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();mi=Math.min(modItems().length-1,mi+1);modDraw()}
    else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();mi=Math.max(0,mi-1);modDraw()}
    else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();const x=modItems()[mi];if(x)x.a()}
    else if(back){e.preventDefault();modZu()}
    return}
  const u=$('#ueber');
  if(u.style.display==='flex'){
    const l=ueberBtns();
    if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();cur=Math.min(Math.max(0,l.length-1),cur+1);sigs.ueber=null;draw()}
    else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();cur=Math.max(0,cur-1);sigs.ueber=null;draw()}
    else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();const b=l[Math.min(cur,l.length-1)];if(b&&b.input)$('#nm').focus();else if(b&&!b.dis)b.a()}
    else if(back){e.preventDefault();modal()}
    return}
  if(back){e.preventDefault();modal()}});
function draw(){
  if(!snap)return;
  const typing=document.activeElement&&document.activeElement.tagName==='INPUT';
  const g=(k,v,f)=>{if(sigs[k]!==v){sigs[k]=v;f()}};
  g('stand',JSON.stringify([snap.namen,snap.tore]),()=>{$('#stand').innerHTML=standHtml()});
  const ub=ueberBtns(),uh=ueberHtml();
  g('ueber',JSON.stringify([uh,ub.map(x=>[x.t,!!x.dis]),cur,!!me]),()=>{
    if(typing&&document.activeElement.id==='nm')return;
    const u=$('#ueber');u.style.display=uh?'flex':'none';
    if(!uh){u.innerHTML='';return}
    u.innerHTML=uh;const box=$('#ub');
    if(box){box.innerHTML=ub.map((x,i)=>x.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur===i?'f':'')+'">':'<button class="b'+(cur===i?' f':'')+'" data-u="'+i+'"'+(x.dis?' disabled':'')+'>'+esc(x.t)+'</button>').join('');
      const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('airhockey.nm')||localStorage.getItem('airhockey.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('airhockey.nm',nm.value)}catch(e){}}}}});
}
function ereignisse(r){
  if(lastStatus&&r.spiel!==undefined){
    if(r.hits!==lastHits&&lastHits>=0)hitTon();
    if(r.waende!==lastWaende&&lastWaende>=0)wandTon();
    const t=r.tore[0]+r.tore[1];
    if(t>lastTore&&lastTore>=0&&r.status!=='ende'){torTon(me?r.tor_von===me.sitz:true)}
    if(r.status==='ende'&&lastStatus!=='ende')fanfare();
    if(r.status==='start'){const c=Math.ceil(r.cd);if(c!==lastCd){lastCd=c;pieps(false)}}else lastCd=-1;
    if(r.status==='laeuft'&&lastStatus==='start')pieps(true);
  }
  lastHits=r.hits;lastWaende=r.waende;lastTore=r.tore[0]+r.tore[1];lastStatus=r.status}
async function loop(einmal){
  const t0=performance.now();
  try{
    let r=null;
    if(me){r=await post('tick',auth(spielt()?{x:Math.round(mine.x*10)/10,y:Math.round(mine.y*10)/10}:{}));if(r.error==='weg'){forget();r=null}}
    if(!r||!r.status){const x=await fetch('zustand');r=await x.json()}
    if(r&&r.status){
      if(snap&&snap.spiel!==r.spiel){opp=null;trail=[]}
      if(!spielt()&&r.status==='start'&&me){mine=me.sitz===0?{x:120,y:300}:{x:W-120,y:300}}
      ereignisse(r);
      snap=r;snapAt=performance.now()}}catch(e){}
  draw();
  if(!einmal)setTimeout(loop,Math.max(0,(spielt()?35:600)-(performance.now()-t0)))}
window.AH={state:()=>({me,snap,mine,cur,mod,ori}),post};
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
requestAnimationFrame(zeichne);
loop();
</script></body></html>
"""
