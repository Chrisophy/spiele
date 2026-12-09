# -*- coding: utf-8 -*-
# Kugellabyrinth
# IT('s) Possible 
# 2026.12.09
import math
import random
import threading
import time

EXT_ID = 'kugellabyrinth'
EXT_GUEST = True
EXT_NAME = 'Kugellabyrinth'
EXT_DESCRIPTION = 'Holz-Kugellabyrinth wie früher, nur verrückter: 24 Bretter mit Löchern, Falltüren, Eis, Wind, Schiebetoren, Wurmlöchern und Strudeln. Die Kugel soll ins Ziel. Allein steuerst du alles, zu zweit hat einer links/rechts und der andere hoch/runter. Der Fernseher zeigt das Brett.'
EXT_LINKS = [('Kugellabyrinth', 'index')]
EXT_SETTINGS = [
    {'key': 'leben', 'label': 'Kugeln pro Spiel', 'type': 'number', 'default': 5, 'min': 2, 'max': 12},
    {'key': 'empfindlich', 'label': 'Neigungsstärke des Brettes (Prozent)', 'type': 'number', 'default': 100, 'min': 50, 'max': 150},
]

C = 60.0
R_BALL = 14.0
HOLE_R = 24.0
HOLE_FALL = 10.0
GOAL_R = 26.0
G_MAX = 760.0
DAEMPF = 0.55
MAX_V = 640.0
SCHRITT = 1.0 / 240.0
TIMEOUT = 20.0
START_PAUSE = 2.5
FALL_PAUSE = 1.4
ZIEL_PAUSE = 3.0
EIS_DAEMPF = 0.04
KLEBER_DAEMPF = 5.5
KLEBER_ACC = 0.6
WIND_A = 380.0
WIRBEL_R = 80.0
WIRBEL_K = 1700.0
PORTAL_R = 16.0
PORTAL_PAUSE = 1.0
TT_T = 4.0
TT_OFFEN = 0.35
TOR_T = 4.0
TOR_ZU = 0.5
WIND_T = 3.4
BONUS_ALLE = 3
WELTEN = ['Werkstatt', 'Rutschbahn', 'Zauberkasten', 'Irrsinn']


def _sp(ab, loch, ttp=0, ttn=0, tore=0, eis=0, klb=0, wf=0, ww=0, tele=0, deko=0, wirbel=0):
    return {'ab': ab, 'loch': loch, 'ttp': ttp, 'ttn': ttn, 'tore': tore, 'eis': eis, 'klb': klb, 'wf': wf, 'ww': ww, 'tele': tele, 'deko': deko, 'wirbel': wirbel}


SPEC = [
    _sp((5, 3), 2), _sp((5, 3), 3), _sp((6, 4), 3), _sp((6, 4), 4, ttp=1), _sp((7, 4), 5, ttp=1, ttn=1), _sp((7, 5), 5, ttp=2, ttn=1),
    _sp((7, 5), 4, eis=1), _sp((8, 5), 5, ttp=1, eis=2), _sp((8, 5), 5, ttp=1, eis=1, klb=1), _sp((8, 6), 6, ttp=1, ttn=1, eis=1, klb=1, wf=1),
    _sp((8, 6), 6, ttp=1, ttn=1, eis=2, klb=1, wf=1), _sp((9, 6), 7, ttp=1, ttn=1, eis=2, klb=2, wf=2),
    _sp((6, 4), 4, tore=1), _sp((7, 5), 5, tore=1, tele=1), _sp((7, 5), 5, ttp=1, tore=2, ww=1, tele=1), _sp((8, 5), 6, ttp=1, tore=2, ww=1, tele=1, deko=1),
    _sp((8, 6), 7, ttp=1, ttn=1, tore=2, eis=1, ww=1, tele=1, deko=1), _sp((9, 6), 8, ttp=2, ttn=1, tore=3, ww=2, tele=1, deko=1),
    _sp((8, 5), 5, ttp=1, tore=1, eis=1, klb=1, wf=1, ww=1, tele=1, wirbel=1), _sp((8, 6), 6, ttp=1, tore=2, eis=1, klb=1, wf=1, ww=1, tele=1, deko=1, wirbel=1),
    _sp((9, 6), 7, ttp=2, ttn=1, tore=2, eis=2, klb=1, wf=1, ww=1, tele=1, deko=1, wirbel=2), _sp((9, 6), 8, ttp=2, ttn=1, tore=2, eis=2, klb=1, wf=1, ww=1, tele=1, deko=1, wirbel=2),
    _sp((9, 6), 9, ttp=2, ttn=2, tore=2, eis=1, klb=1, wf=1, ww=2, tele=1, deko=1, wirbel=3), _sp((9, 6), 10, ttp=2, ttn=2, tore=3, eis=1, klb=1, wf=1, ww=1, tele=1, deko=1, wirbel=3),
]
ANZAHL_LEVEL = len(SPEC)
HINWEISE = [('ttp', 'Falltüren: Nur über die Klappe rollen, wenn sie zu ist!'), ('eis', 'Eis: Hier rutscht die Kugel kaum zu bremsen.'), ('klb', 'Kleber: Die Kugel wird zäh und langsam.'),
            ('wf', 'Wind: Er schiebt die Kugel den Gang entlang.'), ('tore', 'Schiebetore: Warte, bis sie offen sind.'), ('tele', 'Wurmlöcher: Sie bringen die Kugel woanders hin.'),
            ('ww', 'Windstöße: Der Wind wechselt die Richtung.'), ('wirbel', 'Strudel: Sie saugen die Kugel schon von weitem an.')]

_api = None
_lock = threading.RLock()
S = {}


def nachbarn(x, y):
    return ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))


def _labyrinth(rng, sp, ze):
    g = [['#'] * sp for _ in range(ze)]
    g[1][1] = ' '
    stack = [(1, 1)]
    letzte = None
    while stack:
        x, y = stack[-1]
        opts = [(x + dx, y + dy, dx, dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)) if 1 <= x + dx < sp - 1 and 1 <= y + dy < ze - 1 and g[y + dy][x + dx] == '#']
        if not opts:
            stack.pop()
            letzte = None
            continue
        gleich = [o for o in opts if letzte == (o[2], o[3])]
        if gleich and rng.random() < 0.6:
            nx, ny, dx, dy = gleich[0]
        else:
            nx, ny, dx, dy = rng.choice(opts)
        letzte = (dx, dy)
        g[y + dy // 2][x + dx // 2] = ' '
        g[ny][nx] = ' '
        stack.append((nx, ny))
    return g


def _weglaenge(g):
    dist = {(1, 1): 0}
    todo = [(1, 1)]
    for p in todo:
        for q in nachbarn(*p):
            if g[q[1]][q[0]] == ' ' and q not in dist:
                dist[q] = dist[p] + 1
                todo.append(q)
    return max(dist[p] for p in dist if p[0] % 2 == 1 and p[1] % 2 == 1)


def bauen(index):
    sp_ = SPEC[index]
    a, b = sp_['ab']
    sp, ze = 2 * a + 1, 2 * b + 1
    beste = None
    for versuch in range(40):
        rng = random.Random(7000 + index * 31 + versuch * 1009)
        g = _labyrinth(rng, sp, ze)
        kandidaten = []
        for y in range(1, ze - 1):
            for x in range(1, sp - 1):
                if g[y][x] == '#' and ((g[y][x - 1] == ' ' and g[y][x + 1] == ' ') != (g[y - 1][x] == ' ' and g[y + 1][x] == ' ')):
                    kandidaten.append((x, y))
        rng.shuffle(kandidaten)
        for x, y in kandidaten[:int(a * b * (0.07 + 0.004 * index))]:
            g[y][x] = ' '
        wl = _weglaenge(g)
        if beste is None or wl > beste[0]:
            beste = (wl, rng, g)
    rng, g = beste[1], beste[2]
    dist = {(1, 1): 0}
    vor = {}
    todo = [(1, 1)]
    for p in todo:
        for q in nachbarn(*p):
            if g[q[1]][q[0]] == ' ' and q not in dist:
                dist[q] = dist[p] + 1
                vor[q] = p
                todo.append(q)
    ziel = max((p for p in dist if p[0] % 2 == 1 and p[1] % 2 == 1), key=lambda p: (dist[p], p))
    weg = [ziel]
    while weg[-1] != (1, 1):
        weg.append(vor[weg[-1]])
    weg.reverse()
    imweg = set(weg)
    nah = set()
    for p in weg:
        for q in nachbarn(*p):
            if g[q[1]][q[0]] == ' ' and q not in imweg:
                nah.add(q)
    offen = [p for p in dist if p not in imweg and dist[p] >= 3]
    nah_l = sorted(p for p in nah if dist[p] >= 3)
    fern = sorted(p for p in offen if p not in nah)
    rng.shuffle(nah_l)
    rng.shuffle(fern)
    belegt = []

    def zelle_frei(p):
        return all(abs(p[0] - q[0]) + abs(p[1] - q[1]) >= 2 for q in belegt)

    def nimm(pool, anz):
        res = []
        for p in pool:
            if len(res) >= anz:
                break
            if p not in belegt and zelle_frei(p):
                res.append(p)
                belegt.append(p)
        return res

    wirbel_z = nimm(nah_l, sp_['wirbel'])
    ttn_z = nimm(fern + nah_l, sp_['ttn'])
    deko_z = []
    if sp_['deko']:
        kand = [p for p in fern if dist[p] >= 4]
        for p in kand:
            q = next((q for q in reversed(kand) if abs(q[0] - p[0]) + abs(q[1] - p[1]) >= 6 and q != p), None)
            if q and zelle_frei(p) and zelle_frei(q):
                deko_z = [p, q]
                belegt.extend(deko_z)
                break
    wahl = nimm(nah_l + fern, min(len(offen), sp_['loch']))
    zeilen = [''.join(r) for r in g]
    mitte = lambda p: [p[0] * C + C / 2, p[1] * C + C / 2]
    n = len(weg)
    gerade = []
    gk = set()
    for k in range(2, n - 2):
        vx, vy = weg[k - 1], weg[k + 1]
        px, py = weg[k]
        if vx[1] == vy[1] == py and vx[0] != vy[0]:
            seiten = [(0, -1), (0, 1)]
        elif vx[0] == vy[0] == px and vx[1] != vy[1]:
            seiten = [(-1, 0), (1, 0)]
        else:
            continue
        gk.add(k)
        seiten = [d for d in seiten if g[py + d[1]][px + d[0]] == '#']
        if seiten:
            gerade.append((k, px, py, rng.choice(seiten)))
    used = set()

    def frei(k, abst=1):
        return 2 <= k <= n - 3 and not any(abs(k - u) <= abst for u in used)

    def einzel(anz, abst=2):
        res = []
        alle = list(range(2, n - 2))
        t1 = [k for k in alle if k in gk and k - 1 in gk and k + 1 in gk]
        t2 = [k for k in alle if k in gk and k not in t1]
        t3 = [k for k in alle if k not in gk]
        rng.shuffle(t1)
        rng.shuffle(t2)
        rng.shuffle(t3)
        for ab in (abst, 1):
            for k in t1 + t2 + t3:
                if len(res) >= anz:
                    break
                if k not in res and frei(k, ab):
                    res.append(k)
                    used.add(k)
        return res

    def strecken(anz, laenge):
        res = []
        for _ in range(anz):
            for ln in range(laenge, 1, -1):
                starts = [k for k in sorted(gk) if all(k + j in gk for j in range(ln)) and all(frei(k + j, 1) for j in range(ln)) and frei(k - 1, 0) and frei(k + ln, 0)]
                if starts:
                    k = rng.choice(starts)
                    res.append((k, ln))
                    used.update(range(k - 1, k + ln + 1))
                    break
        return res

    wind = []
    for k, ln in strecken(sp_['wf'], 3):
        dx, dy = weg[k + 1][0] - weg[k][0], weg[k + 1][1] - weg[k][1]
        vz = rng.choice((-1, 1))
        for j in range(ln):
            wind.append([weg[k + j][0], weg[k + j][1], dx * vz * WIND_A, dy * vz * WIND_A, WIND_T, 0.0, 0])
    for k, ln in strecken(sp_['ww'], 3):
        dx, dy = weg[k + 1][0] - weg[k][0], weg[k + 1][1] - weg[k][1]
        ph = round(rng.uniform(0, WIND_T), 2)
        for j in range(ln):
            wind.append([weg[k + j][0], weg[k + j][1], dx * WIND_A, dy * WIND_A, WIND_T, ph, 1])
    eis = []
    for k, ln in strecken(sp_['eis'], 4):
        eis += [[weg[k + j][0], weg[k + j][1]] for j in range(ln)]
    klb = []
    for k, ln in strecken(sp_['klb'], 3):
        klb += [[weg[k + j][0], weg[k + j][1]] for j in range(ln)]
    portale = []
    if sp_['tele']:
        ka = [k for k in range(int(n * 0.12), int(n * 0.45)) if frei(k, 1)]
        kb = [k for k in range(int(n * 0.5), int(n * 0.9)) if frei(k, 1)]
        if ka and kb:
            pa_ = rng.choice(ka)
            kb = [k for k in kb if k - pa_ >= 6]
            if kb:
                pb_ = rng.choice(kb)
                used.update((pa_, pb_))
                portale.append([mitte(weg[pa_]), mitte(weg[pb_]), 0])
    tore = [[mitte(weg[k])[0], mitte(weg[k])[1], TOR_T, round(rng.uniform(0, TOR_T), 2), TOR_ZU, weg[k][0], weg[k][1]] for k in einzel(sp_['tore'], 2)]
    tt = [[mitte(weg[k])[0], mitte(weg[k])[1], TT_T, round(rng.uniform(0, TT_T), 2), TT_OFFEN] for k in einzel(sp_['ttp'], 2)]
    gewaehlt = []
    rng.shuffle(gerade)
    for k, px, py, d in gerade:
        if len(gewaehlt) >= min(int(index * 0.5), 12):
            break
        if not frei(k, 3) or any(abs(k - q[0]) < 3 for q in gewaehlt):
            continue
        gewaehlt.append((k, px, py, d))
        used.add(k)
    rand = []
    for k, px, py, d in gewaehlt:
        m = mitte((px, py))
        rand.append([m[0] + d[0] * (C / 2 - 8.0), m[1] + d[1] * (C / 2 - 8.0)])
    wirbel = [mitte(p) for p in wirbel_z]
    for p in ttn_z:
        tt.append([mitte(p)[0], mitte(p)[1], TT_T, round(rng.uniform(0, TT_T), 2), TT_OFFEN])
    if len(deko_z) == 2:
        portale.append([mitte(deko_z[0]), mitte(deko_z[1]), 1])
    par = int(20 + n * 1.7 + 4 * (len(tore) + len(tt)) + 2 * (len(wind) + len(eis) + len(klb)) / 3 + 2 * len(portale))
    welt = WELTEN[min(index // 6, len(WELTEN) - 1)]
    neu_h = []
    if index == ANZAHL_LEVEL - 1:
        neu_h.append('Das große Finale: alles auf einmal!')
    for key, text in HINWEISE:
        if sp_[key] and not any(SPEC[j][key] for j in range(index)):
            neu_h.append(text)
    lv = {'zeilen': zeilen, 'spalten': sp, 'reihen': ze, 'start': mitte((1, 1)), 'ziel': mitte(ziel), 'loecher': [mitte(p) for p in wahl] + rand, 'weg': [mitte(p) for p in weg], 'par': par,
          'name': '%s %d' % (welt, index % 6 + 1), 'welt': welt, 'neu': neu_h, 'tt': tt, 'tore': tore, 'wind': wind, 'eis': eis, 'klb': klb, 'portale': portale, 'wirbel': wirbel}
    lv['tor_m'] = {(t_[5], t_[6]): t_ for t_ in tore}
    lv['eis_m'] = {(x, y) for x, y in eis}
    lv['klb_m'] = {(x, y) for x, y in klb}
    lv['wind_m'] = {(w[0], w[1]): w for w in wind}
    lv['stat'] = {'karte': zeilen, 'spalten': sp, 'reihen': ze, 'loecher': lv['loecher'], 'start': lv['start'], 'ziel': lv['ziel'], 'par': par, 'name': lv['name'], 'welt': welt, 'neu': neu_h,
                  'tt': tt, 'tore': [t_[:5] + [t_[5], t_[6]] for t_ in tore], 'wind': wind, 'eis': eis, 'klb': klb, 'portale': portale, 'wirbel': wirbel}
    return lv


LEVEL = [bauen(i) for i in range(ANZAHL_LEVEL)]


def neu():
    return {'status': 'wartet', 'sitz': [None, None], 'level': 0, 'ball': [0.0, 0.0, 0.0, 0.0], 'tilt': [0.0, 0.0], 'leben': 5, 'punkte': 0, 'zeit_level': 0.0, 'zeit': 0.0,
            'phase_ende': 0.0, 'waende': 0, 'rs': 0, 'fall': [0.0, 0.0], 'ergebnis': '', 'grund': '', 'spiel': 0, 'level_punkte': 0, 'level_zeiten': [], 'rekord_neu': False, 'bonus_kugel': False, 'tp_bis': 0.0, 'tp_n': 0, 'tp_von': [0.0, 0.0]}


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


def neuer_spieler(name):
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'zuletzt': time.time()}


def sitz_von(s, pid):
    for i, p in enumerate(s['sitz']):
        if p and p['pid'] == pid:
            return i
    return -1


def anzahl(s):
    return sum(1 for p in s['sitz'] if p)


def _kugel_setzen(s):
    st = LEVEL[s['level']]['start']
    s['ball'] = [st[0], st[1], 0.0, 0.0]
    s['tilt'] = [0.0, 0.0]
    s['tp_bis'] = 0.0
    s['rs'] += 1


def _level_laden(s, jetzt):
    _kugel_setzen(s)
    s['zeit_level'] = 0.0
    s['status'] = 'start'
    s['phase_ende'] = jetzt + START_PAUSE


def starten(s, jetzt):
    if anzahl(s) < 1:
        return False
    s['level'] = 0
    s['leben'] = _einst('leben', 5, 2, 12)
    s['punkte'] = 0
    s['ergebnis'] = ''
    s['grund'] = ''
    s['rekord_neu'] = False
    s['level_zeiten'] = []
    s['spiel'] += 1
    _level_laden(s, jetzt)
    s['zeit'] = jetzt
    return True


def _rekord(s):
    if not _api:
        return {}
    d = _api.get('rekord2', {})
    return d if isinstance(d, dict) else {}


def _modus(s):
    return 'solo' if anzahl(s) <= 1 else 'duo'


def _beenden(s, ergebnis, grund):
    s['status'] = 'ende'
    s['ergebnis'] = ergebnis
    s['grund'] = grund
    s['tilt'] = [0.0, 0.0]
    s['ball'][2] = s['ball'][3] = 0.0
    if _api and s['punkte'] > 0:
        d = _rekord(s)
        m = _modus(s)
        alt = d.get(m)
        if not alt or s['punkte'] > alt[0]:
            d[m] = [s['punkte'], ' & '.join(p['name'] for p in s['sitz'] if p)]
            s['rekord_neu'] = True
            try:
                _api.set('rekord2', d)
            except Exception:
                pass


def entfernen(s, pid, jetzt=None):
    i = sitz_von(s, pid)
    if i < 0:
        return
    s['sitz'][i] = None
    if s['status'] in ('wartet', 'ende') and s['sitz'][0] is None and s['sitz'][1] is not None:
        s['sitz'][0], s['sitz'][1] = s['sitz'][1], None


def tilt_setzen(s, i, tx, ty):
    try:
        tx = None if tx is None else float(tx)
        ty = None if ty is None else float(ty)
    except (TypeError, ValueError):
        return False
    for v in (tx, ty):
        if v is not None and v != v:
            return False
    k = lambda v: max(-1.0, min(1.0, v))
    if anzahl(s) <= 1:
        if tx is not None:
            s['tilt'][0] = k(tx)
        if ty is not None:
            s['tilt'][1] = k(ty)
    elif i == 0 and tx is not None:
        s['tilt'][0] = k(tx)
    elif i == 1 and ty is not None:
        s['tilt'][1] = k(ty)
    else:
        return False
    return True


def _tor_zu(g, t):
    return ((t + g[3]) % g[2]) < g[2] * g[4]


def _tt_offen(tt, t):
    return ((t + tt[3]) % tt[2]) < tt[2] * tt[4]


def _wind_vz(w, t):
    return 1 if not w[6] or ((t + w[5]) % w[4]) < w[4] / 2.0 else -1


def _waende(s, b, t=0.0):
    cx, cy = int(b[0] // C), int(b[1] // C)
    lv = LEVEL[s['level']]
    z = lv['zeilen']
    tm = lv['tor_m']
    for yy in range(cy - 1, cy + 2):
        for xx in range(cx - 1, cx + 2):
            if not (0 <= yy < lv['reihen'] and 0 <= xx < lv['spalten']):
                continue
            if z[yy][xx] != '#' and not ((xx, yy) in tm and _tor_zu(tm[(xx, yy)], t)):
                continue
            x0, y0 = xx * C, yy * C
            px = max(x0, min(x0 + C, b[0]))
            py = max(y0, min(y0 + C, b[1]))
            dx, dy = b[0] - px, b[1] - py
            d = math.hypot(dx, dy)
            if d >= R_BALL:
                continue
            if d > 1e-6:
                nx, ny = dx / d, dy / d
                b[0], b[1] = px + nx * R_BALL, py + ny * R_BALL
            else:
                beste = None
                for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ax_, ay_ = xx + ddx, yy + ddy
                    if not (0 <= ay_ < lv['reihen'] and 0 <= ax_ < lv['spalten']) or z[ay_][ax_] == '#' or ((ax_, ay_) in tm and _tor_zu(tm[(ax_, ay_)], t)):
                        continue
                    if ddx:
                        ziel_ = (x0 + C + R_BALL if ddx > 0 else x0 - R_BALL)
                        weite = abs(ziel_ - b[0])
                        pos = (ziel_, b[1])
                    else:
                        ziel_ = (y0 + C + R_BALL if ddy > 0 else y0 - R_BALL)
                        weite = abs(ziel_ - b[1])
                        pos = (b[0], ziel_)
                    if beste is None or weite < beste[0]:
                        beste = (weite, pos, ddx, ddy)
                if beste:
                    b[0], b[1] = beste[1]
                    nx, ny = float(beste[2]), float(beste[3])
                else:
                    dx, dy = b[0] - (x0 + C / 2), b[1] - (y0 + C / 2)
                    d = math.hypot(dx, dy) or 1.0
                    nx, ny = dx / d, dy / d
                    b[0] += nx * R_BALL
                    b[1] += ny * R_BALL
            vn = b[2] * nx + b[3] * ny
            if vn < 0:
                b[2] -= 1.3 * vn * nx
                b[3] -= 1.3 * vn * ny
                if -vn > 120:
                    s['waende'] += 1


def schritt(s, h, jetzt, t=None):
    if t is None:
        t = s['zeit_level']
    emp = _einst('empfindlich', 100, 50, 150) / 100.0
    b = s['ball']
    lv = LEVEL[s['level']]
    ax = s['tilt'][0] * G_MAX * emp
    ay = s['tilt'][1] * G_MAX * emp
    zelle = (int(b[0] // C), int(b[1] // C))
    daempf = DAEMPF
    if zelle in lv['eis_m']:
        daempf = EIS_DAEMPF
    elif zelle in lv['klb_m']:
        daempf = KLEBER_DAEMPF
        ax *= KLEBER_ACC
        ay *= KLEBER_ACC
    w = lv['wind_m'].get(zelle)
    if w:
        vz = _wind_vz(w, t)
        ax += w[2] * vz
        ay += w[3] * vz
    quellen = [(hx, hy, HOLE_R, 2600.0) for hx, hy in lv['loecher']]
    quellen += [(tt[0], tt[1], HOLE_R, 2600.0) for tt in lv['tt'] if _tt_offen(tt, t)]
    quellen += [(wx, wy, WIRBEL_R, WIRBEL_K) for wx, wy in lv['wirbel']]
    for hx, hy, rr, kk in quellen:
        dx, dy = hx - b[0], hy - b[1]
        d = math.hypot(dx, dy)
        if d < rr:
            if d < HOLE_FALL:
                s['status'] = 'fall'
                s['phase_ende'] = jetzt + FALL_PAUSE
                s['fall'] = [hx, hy]
                s['leben'] -= 1
                b[2] = b[3] = 0.0
                b[0], b[1] = hx, hy
                s['tilt'] = [0.0, 0.0]
                return
            pull = kk * (1.0 - d / rr) ** 2
            ax += dx / max(d, 1e-6) * pull
            ay += dy / max(d, 1e-6) * pull
    b[2] += ax * h
    b[3] += ay * h
    f = max(0.0, 1.0 - daempf * h)
    b[2] *= f
    b[3] *= f
    v = math.hypot(b[2], b[3])
    if v > MAX_V:
        b[2], b[3] = b[2] / v * MAX_V, b[3] / v * MAX_V
    b[0] += b[2] * h
    b[1] += b[3] * h
    _waende(s, b, t)
    if lv['portale'] and t >= s['tp_bis']:
        for pa_, pb_, typ in lv['portale']:
            for p, q in ((pa_, pb_), (pb_, pa_)):
                if math.hypot(b[0] - p[0], b[1] - p[1]) < PORTAL_R:
                    s['tp_von'] = [p[0], p[1]]
                    b[0], b[1] = q[0], q[1]
                    b[2] *= 0.5
                    b[3] *= 0.5
                    s['tp_bis'] = t + PORTAL_PAUSE
                    s['tp_n'] += 1
                    break
            else:
                continue
            break
    zx, zy = lv['ziel']
    if math.hypot(b[0] - zx, b[1] - zy) < GOAL_R * 0.55 and math.hypot(b[2], b[3]) < 520:
        tl = s['zeit_level']
        pkt = 100 + int(4 * max(0.0, lv['par'] - tl))
        s['punkte'] += pkt
        s['level_punkte'] = pkt
        s['level_zeiten'].append(round(tl, 1))
        s['bonus_kugel'] = False
        if (s['level'] + 1) % BONUS_ALLE == 0 and s['leben'] < _einst('leben', 5, 2, 12):
            s['leben'] += 1
            s['bonus_kugel'] = True
        s['status'] = 'ziel'
        s['phase_ende'] = jetzt + ZIEL_PAUSE
        b[0], b[1], b[2], b[3] = zx, zy, 0.0, 0.0
        s['tilt'] = [0.0, 0.0]


def vorwaerts(s, jetzt):
    for i in (0, 1):
        p = s['sitz'][i]
        if p and jetzt - p['zuletzt'] > TIMEOUT:
            entfernen(s, p['pid'], jetzt)
    if anzahl(s) == 0:
        s.clear()
        s.update(neu())
        return
    st = s['status']
    if st == 'start':
        if jetzt >= s['phase_ende']:
            s['status'] = 'laeuft'
        s['zeit'] = jetzt
    elif st == 'laeuft':
        dt = min(0.1, max(0.0, jetzt - s['zeit']))
        s['zeit'] = jetzt
        s['zeit_level'] += dt
        n = max(1, int(dt / SCHRITT))
        h = dt / n if dt > 0 else SCHRITT
        t0 = s['zeit_level'] - dt
        for i in range(n):
            schritt(s, h, jetzt, t0 + (i + 1) * h)
            if s['status'] != 'laeuft':
                break
    elif st == 'fall':
        s['zeit'] = jetzt
        if jetzt >= s['phase_ende']:
            if s['leben'] <= 0:
                _beenden(s, 'verloren', 'Keine Kugel mehr übrig.')
            else:
                _kugel_setzen(s)
                s['status'] = 'laeuft'
    elif st == 'ziel':
        s['zeit'] = jetzt
        if jetzt >= s['phase_ende']:
            s['level'] += 1
            if s['level'] >= len(LEVEL):
                s['level'] = len(LEVEL) - 1
                bonus = 50 * s['leben']
                s['punkte'] += bonus
                _beenden(s, 'gewonnen', 'Alle %d Bretter geschafft! Bonus für übrige Kugeln: %d' % (len(LEVEL), bonus))
            else:
                _level_laden(s, jetzt)
    else:
        s['zeit'] = jetzt


def sicht(s, jetzt, ich=-1, sk=None):
    lv = LEVEL[s['level']]
    rek = _rekord(s) if _api else {}
    key = str(s['level'])
    d = {'status': s['status'], 'namen': [p['name'] if p else '' for p in s['sitz']], 'solo': anzahl(s) <= 1, 'ich': ich, 'frei': [p is None for p in s['sitz']],
         'level': s['level'] + 1, 'levels': len(LEVEL), 'ball': [round(v, 1) for v in s['ball']], 'tilt': [round(v, 3) for v in s['tilt']], 'leben': s['leben'],
         'leben_max': _einst('leben', 5, 2, 12), 'punkte': s['punkte'], 'zeit_level': round(s['zeit_level'], 1), 'zt': round(s['zeit_level'], 3),
         'cd': round(max(0.0, s['phase_ende'] - jetzt), 2) if s['status'] in ('start', 'fall', 'ziel') else 0,
         'waende': s['waende'], 'rs': s['rs'], 'fall': [round(v, 1) for v in s['fall']], 'ergebnis': s['ergebnis'], 'grund': s['grund'], 'spiel': s['spiel'], 'level_punkte': s['level_punkte'],
         'bonus_kugel': s['bonus_kugel'], 'g': round(G_MAX * _einst('empfindlich', 100, 50, 150) / 100.0, 1), 'rekord': rek if s['status'] in ('wartet', 'ende') else {}, 'rekord_neu': s['rekord_neu'], 'ts': round(jetzt, 3),
         'zeiten': list(s['level_zeiten']) if s['status'] == 'ende' else [], 'tp_n': s['tp_n'], 'tp_von': [round(v, 1) for v in s['tp_von']], 'sk': key}
    if sk != key:
        d.update(lv['stat'])
    return d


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

    def beitreten(d):
        name = sauberer_name(d.get('name'), 'Spieler')
        with _lock:
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Das Spiel läuft schon – schau zu und spiel danach mit!'}, 409)
            frei = [k for k in (0, 1) if S['sitz'][k] is None]
            if not frei:
                return ({'error': 'Beide Plätze sind schon vergeben.'}, 409)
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
            if 'tx' in d or 'ty' in d:
                if S['status'] == 'laeuft':
                    tilt_setzen(S, i, d.get('tx'), d.get('ty'))
            jetzt = takt()
            j = sitz_von(S, d.get('pid'))
            if j < 0:
                return {'error': 'weg'}
            return sicht(S, jetzt, j, d.get('sk'))

    def zustand(req):
        q = getattr(req, 'query', None) or {}
        sk = q.get('sk') if hasattr(q, 'get') else None
        if isinstance(sk, (list, tuple)):
            sk = sk[0] if sk else None
        with _lock:
            jetzt = takt()
            return sicht(S, jetzt, -1, sk)

    def start(d):
        with _lock:
            i = spieler_von(d)
            if i < 0:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] not in ('wartet', 'ende'):
                return {'ok': False}
            return {'ok': starten(S, jetzt)}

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
            if S['status'] in ('start', 'laeuft', 'fall', 'ziel'):
                return {'icon': '🎯', 'text': 'Kugellabyrinth läuft', 'sub': 'Brett %d von %d · %d Kugeln · %d Punkte' % (S['level'] + 1, len(LEVEL), S['leben'], S['punkte'])}
            if anzahl(S):
                return {'icon': '🎯', 'text': 'Kugellabyrinth: Spieler wartet', 'sub': 'Mitspielen: Kugellabyrinth öffnen'}
        d = _rekord(S)
        if d:
            m = max(d.values(), key=lambda v: v[0])
            return {'icon': '🎯', 'text': 'Kugellabyrinth', 'sub': 'Rekord: %d Punkte (%s)' % (m[0], m[1])}
        return {'icon': '🎯', 'text': 'Kugellabyrinth', 'sub': '1–2 Spieler · 24 Bretter · Tasten am Handy, Brett am Fernseher'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('start', nur_post(start))
    api.route('verlassen', nur_post(verlassen))
    api.route('rekord', lambda req: _rekord(S))
    api.widget('Kugellabyrinth', widget, ttl=5, icon='🎯')


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Kugellabyrinth</title>
<style>
:root{--bg:#1c120a;--ink:#1c120a;--panel:#32200f;--card:#4a3018;--gold:#ffc83d;--mut:#dcc7a6;--ok:#8dff9d;--bad:#ff9d8f}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.3vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif;overflow:hidden;overscroll-behavior:none}
#app{height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr);gap:.35em;padding:.4em .6em}
#kopf{display:grid;grid-template-columns:auto 1fr auto auto;align-items:center;gap:.7em;font-weight:800}
#kopf b{font-size:1.2em;color:var(--gold);letter-spacing:.04em;white-space:nowrap}
#hud{display:flex;justify-content:center;align-items:center;gap:1.2em;flex-wrap:wrap}
#hud .k{font-size:1.05em;letter-spacing:.1em}
#hud span{white-space:nowrap}
#mb{font:inherit;font-weight:900;background:var(--card);color:#fff;border:.15em solid transparent;border-radius:.6em;padding:.1em .6em;cursor:pointer}
#spiel{align-self:stretch;display:grid;grid-template-columns:auto minmax(0,1fr) auto;grid-template-rows:minmax(0,1fr);gap:.6em;min-height:0;align-items:center}
#dl{grid-column:1;grid-row:1}#dr{grid-column:3;grid-row:1}#buehne{grid-column:2;grid-row:1;position:relative;min-height:0;min-width:0;align-self:stretch;overflow:hidden}
#cv{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);border-radius:.5em;touch-action:none;display:block;box-shadow:0 .25em 0 #0c0703;background:#c58f50}
.dial{display:none;flex-direction:column;align-items:center;gap:.3em;touch-action:none}
.dial.an{display:flex}
.pad{display:flex;flex-direction:column;gap:.4em;align-items:stretch}
.pad.v{flex-direction:row;align-items:center}
.pad .bt{display:flex;gap:.4em}.pad.v .bt{flex-direction:column}
.pad .lv{position:relative;height:.7em;background:#2a1a0c;border-radius:1em;box-shadow:inset 0 0 0 .1em #5a3a1a}
.pad.v .lv{width:.7em;height:auto;align-self:stretch}
.pad .lv::after{content:"";position:absolute;left:50%;top:15%;bottom:15%;width:.1em;background:#8a6a40}
.pad.v .lv::after{left:15%;right:15%;top:50%;bottom:auto;width:auto;height:.1em}
.pad .lv i{position:absolute;left:50%;top:50%;width:1.1em;height:1.1em;margin:-.55em 0 0 -.55em;border-radius:50%;background:var(--gold);box-shadow:0 .1em 0 #0c0703;z-index:1}
.pb{font:inherit;font-size:1.25em;font-weight:900;width:3.2em;height:3.2em;border-radius:.7em;border:.12em solid #2a1a0c;background:linear-gradient(#9b6a38,#6b4524);color:#ffe9b8;cursor:pointer;touch-action:none;box-shadow:0 .2em 0 #2a1a0c}
.pb.mid{background:linear-gradient(#ffd25a,#d9a21f);color:#2a1a0c}
.pb.on{transform:translateY(.15em);box-shadow:0 .05em 0 #2a1a0c;filter:brightness(1.2)}
.dial .t,.dial+.t{font-size:.8em;color:var(--mut);text-align:center}
@media (max-height:500px) and (min-aspect-ratio:1/1){.pb{width:2.7em;height:2.7em}}
#dm{display:none}
#ueber{position:fixed;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:.5em;background:rgba(18,10,4,.95);padding:1em;text-align:center;overflow:auto;z-index:3}
#ueber h2{font-size:1.8em;color:var(--gold)}
#ueber .txt{color:var(--mut);max-width:36em}
#ueber .z{display:flex;gap:.6em;text-align:left;background:var(--panel);border-radius:.6em;padding:.25em .9em;width:min(100%,28em);font-weight:800}
#ueber .z span{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ueber .z b{color:var(--gold);flex:none}
#ueber .gross{font-size:2.4em;font-weight:900;color:var(--gold)}
#ub{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;margin-top:.4em}
button.b,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button.b{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #0c0703}
button.b.f,#nm.f{outline:none;border-color:#8be9ff;box-shadow:0 0 0 .2em #8be9ff}
button.b:disabled{opacity:.4}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#a98;-webkit-user-select:text;user-select:text}
#modal{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,5,2,.88);text-align:center;padding:1em;z-index:5;overflow:auto}
#modal>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #0c0703;max-width:30em}
#modal h2{margin-bottom:.3em}
#modal p{font-size:.8em;margin-bottom:.4em;color:#5a4128}
#modal button{display:block;margin:.4em auto;min-width:13em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
@media (max-aspect-ratio:1/1){
#kopf b{display:none}#kopf{grid-template-columns:1fr auto auto}
#spiel{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto;align-items:stretch}
#buehne{grid-column:1}#dm{grid-column:1;grid-row:2;display:flex;justify-content:space-evenly;align-items:flex-start;gap:.5em}
#dl,#dr{align-items:center}.dial.l,.dial.r{display:none!important}}
@media (min-aspect-ratio:1/1){#dm{display:none!important}}
</style></head><body>
<div id="app">
<div id="kopf"><b>🎯 KUGELLABYRINTH</b><div id="hud"></div><button id="mb">☰</button></div>
<section id="spiel">
<div class="dial l" id="dl"></div>
<section id="buehne"><canvas id="cv" width="660" height="420"></canvas></section>
<div class="dial r" id="dr"></div>
<div id="dm"></div>
</section>
</div>
<div id="ueber"></div>
<div id="modal"><div><h2 id="mt"></h2><p id="mp"></p><span id="mbx"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
const C=60,RB=14,DAEMPF=.55,MAXV=640,FALLP=1.4;
let me=null,snap=null,snapAt=0,dial=[0,0],cur=0,mod=null,mi=0,busy=false,toastT=0,sigs={},cw=0,ch=0,statik=null,statKey='',lastWaende=-1,lastRs=-1,lastStatus='',lastCd=-1,lastLeben=-1,neig=false,neigBasis=null,neigW=[0,0],kugel=[0,0,0,0],kugelAt=0,kugelKey='',stat=null,statM=null,fx=[],tiltAnz=[0,0],lastTp=-1,tNow=0;
try{me=JSON.parse(sessionStorage.getItem('kugellabyrinth.me')||'null')}catch(e){}
const cv=$('#cv'),ctx=cv.getContext('2d');
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2400)}
function esc(t){return String(t).replace(/[&<>"'`]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]))}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.1,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function klack(){ton(300,.05,0,'triangle',.1)}
function plumps(){[420,320,220,140].forEach((f,i)=>ton(f,.16,i*.1,'sine',.14))}
function geschafft(){[523,659,784,1047].forEach((f,i)=>ton(f,.2,i*.1,'triangle',.15))}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function blub(){[700,420,880,1200].forEach((f,i)=>ton(f,.1,i*.06,'sine',.1))}
function pieps(h){ton(h?1100:700,.12,0,'square',.07)}
function seat(){return snap?snap.ich:-1}
function besitzt(a){const s=seat();if(s<0||!snap)return false;return snap.solo||(a===0&&s===0)||(a===1&&s===1)}
function padHtml(a){
  const bt=a===0?[['◀',-1],['●',0],['▶',1]]:[['▲',-1],['●',0],['▼',1]];
  return '<div class="pad'+(a?' v':'')+'" data-a="'+a+'"><div class="lv"><i></i></div><div class="bt">'+bt.map(x=>'<button type="button" class="pb'+(x[1]===0?' mid':'')+'" data-a="'+a+'" data-d="'+x[1]+'">'+x[0]+'</button>').join('')+'</div></div><div class="t">'+(a===0?'Links / Rechts':'Hoch / Runter')+'</div>'}
function dialAnzeigen(){
  const zeige=[besitzt(0),besitzt(1)];
  const sig=JSON.stringify([zeige,!!snap&&snap.solo]);
  if(sigs.dial===sig)return;sigs.dial=sig;stopHold();
  $('#dl').innerHTML=zeige[0]?padHtml(0):'';$('#dr').innerHTML=zeige[1]?padHtml(1):'';
  $('#dl').classList.toggle('an',zeige[0]);$('#dr').classList.toggle('an',zeige[1]);
  $('#dm').innerHTML=(zeige[0]?'<div class="dial an">'+padHtml(0)+'</div>':'')+(zeige[1]?'<div class="dial an">'+padHtml(1)+'</div>':'');
  dialDrehen()}
function dialDrehen(){for(const a of [0,1])document.querySelectorAll('.pad[data-a="'+a+'"] .lv i').forEach(i=>{const p=(50+dial[a]*46)+'%';if(a===0){i.style.left=p;i.style.top='50%'}else{i.style.top=p;i.style.left='50%'}})}
const STEP=.1,WDH=.05;
let hold=null;
function stopHold(){if(hold){clearTimeout(hold.t);clearInterval(hold.i);hold=null}document.querySelectorAll('.pb.on').forEach(x=>x.classList.remove('on'))}
function schritt(a,d,wdh){if(d===0)dial[a]=0;else dial[a]=Math.max(-1,Math.min(1,Math.round((dial[a]+d*(wdh?WDH:STEP))*1000)/1000));dialDrehen()}
document.addEventListener('pointerdown',e=>{
  const b=e.target.closest&&e.target.closest('.pb');if(!b)return;
  e.preventDefault();const a=+b.dataset.a,d=+b.dataset.d;if(!besitzt(a))return;
  stopHold();schritt(a,d,false);b.classList.add('on');
  if(d!==0){const h={a,d};h.t=setTimeout(()=>{h.i=setInterval(()=>schritt(a,d,true),60)},280);hold=h}});
document.addEventListener('pointerup',stopHold);document.addEventListener('pointercancel',stopHold);
window.addEventListener('blur',stopHold);document.addEventListener('visibilitychange',stopHold);
document.addEventListener('contextmenu',e=>{if(e.target.closest&&e.target.closest('.pad'))e.preventDefault()});
function taste(k,wdh){
  let ch=false;
  if(k==='ArrowLeft'&&besitzt(0)){schritt(0,-1,wdh);ch=true}
  else if(k==='ArrowRight'&&besitzt(0)){schritt(0,1,wdh);ch=true}
  else if(k==='ArrowUp'&&besitzt(1)){schritt(1,-1,wdh);ch=true}
  else if(k==='ArrowDown'&&besitzt(1)){schritt(1,1,wdh);ch=true}
  else if(k===' '||k==='Enter'||k==='Select'||k==='OK'){dial=[0,0];dialDrehen();ch=true}
  return ch}
function modal(){mod=true;mi=0;modDraw()}
function modZu(){mod=null;$('#modal').style.display='none'}
function modItems(){const l=[{t:'Weiterspielen',a:modZu}];if(me)l.push({t:'Tisch verlassen',a:()=>{modZu();leave()}});l.push({t:'Beenden',a:closeGame});return l}
function modDraw(){
  const l=modItems();mi=Math.max(0,Math.min(mi,l.length-1));
  $('#modal').style.display='grid';$('#mt').textContent='Pause';
  $('#mp').textContent='Bring die Kugel ins grüne Ziel und halte sie aus den Löchern fern. Jedes Loch kostet eine Kugel. Pfeiltasten (Fernbedienung) neigen das Brett nach links, rechts, hoch und runter, OK stellt es waagerecht. Am Handy: die Tasten ◀ ▶ ▲ ▼ gedrückt halten, ● = waagerecht.';
  const h=$('#mbx');h.innerHTML='';
  l.forEach((x,i)=>{const b=document.createElement('button');b.className='b'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;x.a()};h.appendChild(b)})}
$('#mb').addEventListener('click',modal);
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Spieler';try{localStorage.setItem('kugellabyrinth.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('kugellabyrinth.me',JSON.stringify(r))}catch(e){}cur=0;dial=[0,0];loop(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;sigs={};cur=0;dial=[0,0];try{sessionStorage.removeItem('kugellabyrinth.me')}catch(e){}draw()}
async function start(){const r=await post('start',auth());if(r.error==='weg')forget();else if(r.error)toast(r.error,4200);else loop(true)}
function ueberBtns(){
  if(!snap)return [];
  const s=snap.status,voll=!snap.frei[0]&&!snap.frei[1];
  if(s==='wartet'||s==='ende'){
    if(!me)return voll?[]:[{t:'nm',input:true},{t:'Mitspielen',a:join}];
    return [{t:s==='ende'?'Nochmal':'Spiel starten',a:start},{t:'Tisch verlassen',a:leave}]}
  return []}
function rekHtml(){
  const r=snap.rekord||{};const l=[];
  if(r.solo)l.push('Allein: '+r.solo[0]+' ('+esc(r.solo[1])+')');if(r.duo)l.push('Zu zweit: '+r.duo[0]+' ('+esc(r.duo[1])+')');
  return l.length?'<div class="txt">Rekorde – '+l.join(' · ')+'</div>':''}
function ueberHtml(){
  const s=snap.status,n=snap.namen;
  if(s==='wartet'){
    let h='<h2>🎯 Kugellabyrinth</h2><div class="txt">Neige das Holzbrett mit den Pfeiltasten (am Handy mit den Tasten auf dem Bildschirm, OK = waagerecht): Die Kugel soll ins grüne Ziel – ohne in ein Loch zu fallen. 24 Bretter in 4 Welten mit Falltüren, Eis, Kleber, Wind, Schiebetoren, Wurmlöchern und Strudeln. Allein steuerst du alles, zu zweit steuert einer links/rechts und der andere hoch/runter. Der Fernseher zeigt das Brett.</div>';
    h+='<div class="z"><b>Links/Rechts</b><span>'+esc(n[0]||'frei')+'</span></div><div class="z"><b>Hoch/Runter</b><span>'+esc(n[1]||'frei (allein: du steuerst beide)')+'</span></div>';
    return h+rekHtml()+'<div id="ub"></div>'}
  if(s==='ende'){
    const gew=snap.ergebnis==='gewonnen';
    let h='<h2>'+(gew?'🏆 Geschafft!':'💥 Keine Kugel mehr')+'</h2><div class="txt">'+esc(snap.grund)+'</div><div class="gross">'+snap.punkte+' Punkte</div>';
    if(snap.rekord_neu)h+='<div class="txt" style="color:#8dff9d;font-weight:800">Neuer Rekord!</div>';
    h+='<div class="txt">Bretter geschafft: '+snap.zeiten.length+' von '+snap.levels+'</div>'+rekHtml();
    return h+'<div id="ub"></div>'}
  return ''}
$('#ueber').addEventListener('click',e=>{const t=e.target.closest('[data-u]');if(!t)return;const b=ueberBtns()[+t.dataset.u];if(!b||b.input||b.dis)return;cur=+t.dataset.u;b.a()});
const EMB=window.parent!==window;
window.msBack=function(){if(mod){if(me)post('verlassen',auth());return false}modal();return true};
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const ae=document.activeElement,inp=ae&&ae.tagName==='INPUT';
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
  if(back){e.preventDefault();modal();return}
  if(me&&taste(k,e.repeat))e.preventDefault()});
function fit(){
  const b=$('#buehne'),w=b.clientWidth,h=b.clientHeight;if(!w||!h||!cw)return;
  let pw=w,ph=w*ch/cw;if(ph>h){ph=h;pw=h*cw/ch}
  pw=Math.floor(pw);ph=Math.floor(ph);
  if(cv.style.width!==pw+'px'||cv.style.height!==ph+'px'){cv.style.width=pw+'px';cv.style.height=ph+'px'}}
const SK=['karte','spalten','reihen','loecher','start','ziel','par','name','welt','neu','tt','tore','wind','eis','klb','portale','wirbel'];
function statSetzen(r){
  stat={sk:r.sk};SK.forEach(k=>{stat[k]=r[k]});
  statM={eis:new Set(stat.eis.map(e=>e[0]+','+e[1])),klb:new Set(stat.klb.map(e=>e[0]+','+e[1])),wind:new Map(stat.wind.map(w=>[w[0]+','+w[1],w])),tore:new Map(stat.tore.map(g=>[g[5]+','+g[6],g]))}}
function statAnwenden(r){
  if(r.karte){statSetzen(r);return true}
  if(stat&&stat.sk===r.sk){SK.forEach(k=>{r[k]=stat[k]});return true}
  return false}
function tz(){return snap.status==='laeuft'?snap.zt+(performance.now()-snapAt)/1000:snap.zt}
function torZu(g,t){return ((t+g[3])%g[2])<g[2]*g[4]}
function windVz(w,t){return (!w[6]||((t+w[5])%w[4])<w[4]/2)?1:-1}
function bauStatik(){
  const key=snap.sk;
  if(key===statKey&&statik)return;statKey=key;
  cw=snap.spalten*C;ch=snap.reihen*C;cv.width=cw;cv.height=ch;
  const o=document.createElement('canvas');o.width=cw;o.height=ch;const g=o.getContext('2d');
  const bg=g.createLinearGradient(0,0,cw,ch);bg.addColorStop(0,'#d9a766');bg.addColorStop(.5,'#c98f52');bg.addColorStop(1,'#d3a062');g.fillStyle=bg;g.fillRect(0,0,cw,ch);
  let sd=snap.level*977+13;const rnd=()=>{sd=(sd*16807)%2147483647;return sd/2147483647};
  g.lineWidth=2;for(let i=0;i<70;i++){g.strokeStyle='rgba(110,64,24,'+(.05+rnd()*.08)+')';g.beginPath();const y=rnd()*ch;g.moveTo(0,y);for(let x=0;x<=cw;x+=40)g.lineTo(x,y+Math.sin(x/90+i)*6);g.stroke()}
  for(const e of snap.eis){const x0=e[0]*C,y0=e[1]*C;const q=g.createLinearGradient(x0,y0,x0+C,y0+C);q.addColorStop(0,'rgba(215,240,255,.72)');q.addColorStop(1,'rgba(150,205,240,.6)');g.fillStyle=q;g.fillRect(x0,y0,C,C);
    g.strokeStyle='rgba(255,255,255,.75)';g.lineWidth=2;g.beginPath();g.moveTo(x0+10,y0+C-14);g.lineTo(x0+26,y0+C-30);g.moveTo(x0+C-30,y0+16);g.lineTo(x0+C-14,y0+8);g.stroke()}
  for(const e of snap.klb){const x0=e[0]*C,y0=e[1]*C;g.fillStyle='rgba(70,38,14,.62)';g.fillRect(x0,y0,C,C);g.fillStyle='rgba(120,70,30,.7)';
    [[14,16,6],[38,12,4],[26,36,7],[46,44,5],[12,46,4]].forEach(b=>{g.beginPath();g.arc(x0+b[0],y0+b[1],b[2],0,7);g.fill()})}
  for(let y=0;y<snap.reihen;y++)for(let x=0;x<snap.spalten;x++){
    if(snap.karte[y][x]!=='#')continue;
    g.fillStyle='rgba(0,0,0,.35)';g.fillRect(x*C+5,y*C+7,C,C);
  }
  for(const h of snap.loecher){
    const r=24,gr=g.createRadialGradient(h[0],h[1],4,h[0],h[1],r);gr.addColorStop(0,'#050201');gr.addColorStop(.8,'#1a0e05');gr.addColorStop(1,'#5c3a1a');g.fillStyle=gr;g.beginPath();g.arc(h[0],h[1],r,0,7);g.fill();
    g.strokeStyle='rgba(255,220,160,.35)';g.lineWidth=3;g.beginPath();g.arc(h[0],h[1],r,0.2,3);g.stroke()}
  const z=snap.ziel,gz=g.createRadialGradient(z[0],z[1],4,z[0],z[1],28);gz.addColorStop(0,'#0b3d17');gz.addColorStop(.7,'#1d8a3a');gz.addColorStop(1,'#8dff9d');g.fillStyle=gz;g.beginPath();g.arc(z[0],z[1],28,0,7);g.fill();
  g.font='700 26px sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText('🏁',z[0],z[1]-2);
  const st=snap.start;g.strokeStyle='rgba(255,255,255,.45)';g.setLineDash([6,6]);g.lineWidth=3;g.beginPath();g.arc(st[0],st[1],20,0,7);g.stroke();g.setLineDash([]);
  for(let y=0;y<snap.reihen;y++)for(let x=0;x<snap.spalten;x++){
    if(snap.karte[y][x]!=='#')continue;
    const w=g.createLinearGradient(x*C,y*C,x*C,y*C+C);w.addColorStop(0,'#a2703c');w.addColorStop(1,'#7b4c25');g.fillStyle=w;g.fillRect(x*C,y*C,C,C);
    g.fillStyle='rgba(255,230,180,.28)';g.fillRect(x*C,y*C,C,4);g.fillStyle='rgba(0,0,0,.28)';g.fillRect(x*C,y*C+C-5,C,5);
    g.strokeStyle='rgba(60,30,10,.35)';g.lineWidth=1;g.strokeRect(x*C+.5,y*C+.5,C-1,C-1);
  }
  statik=o}
function wandPush(b){
  const cx=Math.floor(b[0]/C),cy=Math.floor(b[1]/C);
  for(let yy=cy-1;yy<=cy+1;yy++)for(let xx=cx-1;xx<=cx+1;xx++){
    if(yy<0||yy>=snap.reihen||xx<0||xx>=snap.spalten)continue;
    if(snap.karte[yy][xx]!=='#'){const gt=statM.tore.get(xx+','+yy);if(!gt||!torZu(gt,tNow))continue}
    const x0=xx*C,y0=yy*C,px=Math.max(x0,Math.min(x0+C,b[0])),py=Math.max(y0,Math.min(y0+C,b[1]));
    const dx=b[0]-px,dy=b[1]-py,d=Math.hypot(dx,dy);
    if(d>=RB||d<1e-6)continue;
    const nx=dx/d,ny=dy/d;b[0]=px+nx*RB;b[1]=py+ny*RB;const vn=b[2]*nx+b[3]*ny;if(vn<0){b[2]-=1.3*vn*nx;b[3]-=1.3*vn*ny}}}
function kugelPos(){
  if(!snap)return [0,0];
  const key=snap.spiel+'-'+snap.level+'-'+snap.rs+'-'+snap.status;
  if(snapAt!==kugelAt||key!==kugelKey){kugel=snap.ball.slice();kugelAt=snapAt;kugelKey=key;kugelT=performance.now()}
  if(snap.status==='laeuft'){
    const now=performance.now();let dt=Math.min(.1,(now-kugelT)/1000);kugelT=now;
    const g=snap.g||760;const n=Math.max(1,Math.ceil(dt/.008)),h=dt/n;tNow=tz();
    for(let i=0;i<n;i++){
      const key=Math.floor(kugel[0]/C)+','+Math.floor(kugel[1]/C);let dm=DAEMPF,am=1,wx=0,wy=0;
      if(statM.eis.has(key))dm=.04;else if(statM.klb.has(key)){dm=5.5;am=.6}
      const w=statM.wind.get(key);if(w){const vz=windVz(w,tNow);wx=w[2]*vz;wy=w[3]*vz}
      kugel[2]+=(snap.tilt[0]*g*am+wx)*h;kugel[3]+=(snap.tilt[1]*g*am+wy)*h;const f=Math.max(0,1-dm*h);kugel[2]*=f;kugel[3]*=f;const v=Math.hypot(kugel[2],kugel[3]);if(v>MAXV){kugel[2]*=MAXV/v;kugel[3]*=MAXV/v}kugel[0]+=kugel[2]*h;kugel[1]+=kugel[3]*h;wandPush(kugel)}
  }
  return kugel}
let kugelT=0;
function holeBild(x,y,r,rand){
  const gr=ctx.createRadialGradient(x,y,4,x,y,r);gr.addColorStop(0,'#050201');gr.addColorStop(.8,'#1a0e05');gr.addColorStop(1,'#5c3a1a');ctx.fillStyle=gr;ctx.beginPath();ctx.arc(x,y,r,0,7);ctx.fill();
  ctx.strokeStyle=rand;ctx.lineWidth=3;ctx.beginPath();ctx.arc(x,y,r,0,7);ctx.stroke()}
function animWind(t){
  const ph=(performance.now()/650)%1;
  for(const w of snap.wind){
    const vz=windVz(w,t),ax=w[2]*vz,ay=w[3]*vz,d=Math.hypot(ax,ay)||1,ux=ax/d,uy=ay/d,x0=w[0]*C,y0=w[1]*C;
    ctx.fillStyle='rgba(170,215,255,.16)';ctx.fillRect(x0,y0,C,C);
    ctx.save();ctx.beginPath();ctx.rect(x0,y0,C,C);ctx.clip();ctx.strokeStyle='rgba(240,250,255,.9)';ctx.lineWidth=3;ctx.lineCap='round';ctx.lineJoin='round';
    for(let i=0;i<3;i++){const sv=((i+ph)/3-.5)*C*1.25,cx=x0+C/2+ux*sv,cy=y0+C/2+uy*sv;ctx.globalAlpha=Math.max(0,1-Math.abs(sv)/(C*.62));
      ctx.beginPath();ctx.moveTo(cx-ux*7-uy*9,cy-uy*7+ux*9);ctx.lineTo(cx+ux*5,cy+uy*5);ctx.lineTo(cx-ux*7+uy*9,cy-uy*7-ux*9);ctx.stroke()}
    ctx.restore()}
  ctx.globalAlpha=1}
function animKlappen(t){
  const nowS=performance.now()/1000;
  for(const k of snap.tt){
    const T=k[2],p=(t+k[3])%T,off=T*k[4],offen=p<off,bis=offen?off-p:T-p,x=k[0],y=k[1];
    if(offen){holeBild(x,y,24,'rgba(255,170,60,.95)');if(bis<.3){ctx.globalAlpha=1-bis/.3;drawPlanks(x,y);ctx.globalAlpha=1}}
    else{
      const warn=bis<.8;let ox=0,oy=0;if(warn){ox=Math.sin(nowS*70)*1.6;oy=Math.cos(nowS*83)*1.2}
      drawPlanks(x+ox,y+oy);
      if(warn){ctx.strokeStyle='rgba(255,70,40,'+(.45+.45*Math.sin(nowS*18))+')';ctx.lineWidth=4;ctx.beginPath();ctx.arc(x,y,27,0,7);ctx.stroke()}}}}
function drawPlanks(x,y){
  ctx.save();ctx.beginPath();ctx.arc(x,y,25,0,7);ctx.clip();ctx.fillStyle='#c48b4c';ctx.fillRect(x-26,y-26,52,52);
  for(let i=-1;i<=1;i++){ctx.fillStyle=i%2?'#b27a3e':'#cf9758';ctx.fillRect(x+i*16-8,y-26,16,52);ctx.fillStyle='rgba(60,30,10,.55)';ctx.fillRect(x+i*16-8,y-26,1.5,52)}
  ctx.fillStyle='#4a2c12';[[-14,-14],[14,-14],[-14,14],[14,14]].forEach(n=>{ctx.beginPath();ctx.arc(x+n[0],y+n[1],2,0,7);ctx.fill()});ctx.restore();
  ctx.strokeStyle='#5a3a18';ctx.lineWidth=3;ctx.beginPath();ctx.arc(x,y,25,0,7);ctx.stroke()}
function animTore(t){
  const nowS=performance.now()/1000;
  for(const g of snap.tore){
    const T=g[2],p=(t+g[3])%T,zu=T*g[4],zuNun=p<zu,bis=zuNun?zu-p:T-p,x0=g[5]*C,y0=g[6]*C;
    let a=0;
    if(zuNun)a=bis<.35?.5:1;else if(bis<.8)a=.18+.3*(.5+.5*Math.sin(nowS*16));
    if(!zuNun){ctx.strokeStyle='rgba(60,30,10,.45)';ctx.lineWidth=2;ctx.setLineDash([6,6]);ctx.strokeRect(x0+4,y0+4,C-8,C-8);ctx.setLineDash([])}
    if(a>0){ctx.globalAlpha=a;const w=ctx.createLinearGradient(x0,y0,x0,y0+C);w.addColorStop(0,'#b98245');w.addColorStop(1,'#8a5a2a');ctx.fillStyle=w;ctx.fillRect(x0,y0,C,C);
      ctx.strokeStyle='#f2c230';ctx.lineWidth=8;ctx.strokeRect(x0+4,y0+4,C-8,C-8);ctx.strokeStyle='#241406';ctx.setLineDash([9,9]);ctx.strokeRect(x0+4,y0+4,C-8,C-8);ctx.setLineDash([]);
      ctx.fillStyle='rgba(0,0,0,.25)';ctx.fillRect(x0,y0+C-6,C,6);ctx.globalAlpha=1}}}
function animPortale(){
  const tt=performance.now()/1000;
  for(const pr of snap.portale){
    const c1=pr[2]?['#ff9ad5','#ffd25a']:['#6ff3ff','#b48cff'];
    for(const p of [pr[0],pr[1]]){
      const gr=ctx.createRadialGradient(p[0],p[1],2,p[0],p[1],26);gr.addColorStop(0,'rgba(10,5,30,.95)');gr.addColorStop(.6,'rgba(40,20,90,.7)');gr.addColorStop(1,'rgba(40,20,90,0)');ctx.fillStyle=gr;ctx.beginPath();ctx.arc(p[0],p[1],26,0,7);ctx.fill();
      ctx.lineWidth=3;ctx.lineCap='round';
      for(let i=0;i<3;i++){ctx.strokeStyle=c1[i%2];ctx.globalAlpha=.95;ctx.beginPath();const a0=tt*(2.2+i*.8)*(i%2?1:-1)+i*2.1;ctx.arc(p[0],p[1],21-i*6,a0,a0+3.4);ctx.stroke()}
      ctx.globalAlpha=1}}}
function animWirbel(){
  const tt=performance.now()/1000;
  for(const w of snap.wirbel){
    for(let i=0;i<3;i++){const ph=((tt*.7)+i/3)%1,rr=72-ph*50;ctx.strokeStyle='rgba(200,150,255,'+(ph*.38)+')';ctx.lineWidth=3;ctx.beginPath();ctx.arc(w[0],w[1],rr,0,7);ctx.stroke()}
    const gr=ctx.createRadialGradient(w[0],w[1],2,w[0],w[1],26);gr.addColorStop(0,'#000');gr.addColorStop(.7,'#2a0f45');gr.addColorStop(1,'#6a3aa5');ctx.fillStyle=gr;ctx.beginPath();ctx.arc(w[0],w[1],26,0,7);ctx.fill();
    ctx.strokeStyle='rgba(215,170,255,.85)';ctx.lineWidth=2.5;ctx.lineCap='round';
    for(let a=0;a<4;a++){ctx.beginPath();for(let r=4;r<=25;r+=2){const an=a*Math.PI/2+tt*3.2+r*.2;const px=w[0]+Math.cos(an)*r,py=w[1]+Math.sin(an)*r;r===4?ctx.moveTo(px,py):ctx.lineTo(px,py)}ctx.stroke()}}}
function animFx(){
  const nowS=performance.now()/1000;fx=fx.filter(f=>nowS-f.t0<.6);
  for(const f of fx){const a=(nowS-f.t0)/.6;ctx.strokeStyle=f.c;ctx.globalAlpha=1-a;ctx.lineWidth=5*(1-a)+1;ctx.beginPath();ctx.arc(f.x,f.y,8+a*52,0,7);ctx.stroke()}
  ctx.globalAlpha=1}
function zeichne(){
  requestAnimationFrame(zeichne);
  if(!snap)return;
  bauStatik();fit();
  ctx.setTransform(1,0,0,1,0,0);ctx.drawImage(statik,0,0);
  const tl=tz();tNow=tl;
  animWind(tl);animWirbel();animPortale();animKlappen(tl);animTore(tl);
  let b=kugelPos(),r=RB,alpha=1;
  const tx=snap.tilt[0],ty=snap.tilt[1];
  tiltAnz[0]+=(tx-tiltAnz[0])*.25;tiltAnz[1]+=(ty-tiltAnz[1])*.25;
  const trf='translate(-50%,-50%) perspective(1100px) rotateX('+(-tiltAnz[1]*5).toFixed(2)+'deg) rotateY('+(tiltAnz[0]*5).toFixed(2)+'deg)';
  if(cv.style.transform!==trf)cv.style.transform=trf;
  if(snap.status==='fall'){const p=Math.min(1,1-snap.cd/FALLP+(performance.now()-snapAt)/1000/FALLP);b=[snap.fall[0],snap.fall[1]];r=RB*Math.max(.05,1-p);alpha=1-p*.6}
  if(snap.status==='ziel'){const p=Math.min(1,1-snap.cd/3+(performance.now()-snapAt)/1000/3);b=[snap.ziel[0],snap.ziel[1]];r=RB*Math.max(.3,1-p*.6)}
  ctx.globalAlpha=alpha;
  ctx.fillStyle='rgba(0,0,0,.4)';ctx.beginPath();ctx.ellipse(b[0]+tx*5+3,b[1]+ty*5+5,r,r*.9,0,0,7);ctx.fill();
  const gr=ctx.createRadialGradient(b[0]-r*.35,b[1]-r*.4,1,b[0],b[1],r);gr.addColorStop(0,'#ffffff');gr.addColorStop(.35,'#c3ccd6');gr.addColorStop(1,'#4b535c');ctx.fillStyle=gr;ctx.beginPath();ctx.arc(b[0],b[1],r,0,7);ctx.fill();
  ctx.globalAlpha=1;
  animFx();
  let txt='',sub='',col='#fff';
  if(snap.status==='start'){txt=String(Math.max(1,Math.ceil(snap.cd-(performance.now()-snapAt)/1000)));sub='Brett '+snap.level+' von '+snap.levels+' · '+snap.name}
  else if(snap.status==='fall'){txt='Loch!';sub=snap.leben>0?'Noch '+snap.leben+' Kugel'+(snap.leben===1?'':'n'):'Das war die letzte Kugel';col='#ff9d8f'}
  else if(snap.status==='ziel'){txt='Geschafft!';sub='+'+snap.level_punkte+' Punkte'+(snap.bonus_kugel?' · +1 Kugel':'');col='#8dff9d'}
  if(txt){ctx.save();ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='900 '+Math.round(ch*.2)+'px Trebuchet MS,sans-serif';ctx.fillStyle=col;ctx.strokeStyle='rgba(0,0,0,.65)';ctx.lineWidth=10;ctx.strokeText(txt,cw/2,ch/2);ctx.fillText(txt,cw/2,ch/2);
    ctx.font='800 '+Math.round(ch*.065)+'px Trebuchet MS,sans-serif';ctx.fillStyle='#fff';ctx.lineWidth=6;ctx.strokeText(sub,cw/2,ch/2+ch*.15);ctx.fillText(sub,cw/2,ch/2+ch*.15);ctx.restore()}
  if(snap.status==='start'&&snap.neu&&snap.neu.length){ctx.save();ctx.textAlign='center';ctx.textBaseline='middle';let fs=Math.round(ch*.052);ctx.font='800 '+fs+'px Trebuchet MS,sans-serif';
    const wmax=Math.max(...snap.neu.map(l=>ctx.measureText(l).width))+30;if(wmax>cw*.96){fs=Math.floor(fs*cw*.96/wmax);ctx.font='800 '+fs+'px Trebuchet MS,sans-serif'}
    snap.neu.forEach((l,i)=>{const y=ch*.82+i*fs*1.6,w=ctx.measureText(l).width+26;ctx.fillStyle='rgba(20,10,4,.82)';ctx.fillRect(cw/2-w/2,y-fs*.75,w,fs*1.5);ctx.fillStyle='#ffd25a';ctx.fillText(l,cw/2,y)});ctx.restore()}}
function hudHtml(){
  const s=snap;
  let k='';for(let i=0;i<s.leben_max;i++)k+=i<s.leben?'⚪':'·';
  const t=s.status==='laeuft'||s.status==='fall'?s.zeit_level:0;
  return '<span>Brett '+s.level+'/'+s.levels+' <small style="color:var(--mut)">'+esc(s.name||'')+'</small></span><span class="k">'+k+'</span><span>⏱ <span id="zt">'+t.toFixed(0)+'</span> s</span><span>⭐ '+s.punkte+'</span>'}
function draw(){
  if(!snap)return;
  const typing=document.activeElement&&document.activeElement.tagName==='INPUT';
  const g=(k,v,f)=>{if(sigs[k]!==v){sigs[k]=v;f()}};
  g('hud',JSON.stringify([snap.level,snap.leben,snap.punkte,snap.levels,snap.leben_max]),()=>{$('#hud').innerHTML=hudHtml()});
  dialAnzeigen();
  const ub=ueberBtns(),uh=ueberHtml();
  g('ueber',JSON.stringify([uh,ub.map(x=>[x.t,!!x.dis]),cur,!!me]),()=>{
    if(typing&&document.activeElement.id==='nm')return;
    const u=$('#ueber');u.style.display=uh?'flex':'none';
    if(!uh){u.innerHTML='';return}
    u.innerHTML=uh;const box=$('#ub');
    if(box){box.innerHTML=ub.map((x,i)=>x.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur===i?'f':'')+'">':'<button class="b'+(cur===i?' f':'')+'" data-u="'+i+'"'+(x.dis?' disabled':'')+'>'+esc(x.t)+'</button>').join('');
      const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('kugellabyrinth.nm')||localStorage.getItem('kugellabyrinth.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('kugellabyrinth.nm',nm.value)}catch(e){}}}}})}
function ereignisse(r){
  if(lastStatus){
    if(r.waende!==lastWaende)klack();
    if(r.status==='fall'&&lastStatus!=='fall')plumps();
    if(r.status==='ziel'&&lastStatus!=='ziel')geschafft();
    if(r.status==='ende'&&lastStatus!=='ende')fanfare();
    if(r.status==='start'){const c=Math.ceil(r.cd);if(c!==lastCd){lastCd=c;pieps(false)}}else lastCd=-1;
    if(r.status==='laeuft'&&lastStatus==='start')pieps(true);
    if(r.rs!==lastRs){dial=[0,0];dialDrehen()}}
  if(lastTp>=0&&r.tp_n!==lastTp){const nowS=performance.now()/1000;fx.push({x:r.tp_von[0],y:r.tp_von[1],t0:nowS,c:'#8ff'});fx.push({x:r.ball[0],y:r.ball[1],t0:nowS,c:'#f9d'});blub()}
  lastTp=r.tp_n;lastWaende=r.waende;lastStatus=r.status;lastRs=r.rs}
async function loop(einmal){
  const t0=performance.now();
  try{
    let r=null;
    const laeuft=snap&&snap.status==='laeuft';
    if(me){
      const x={sk:stat&&stat.sk};if(laeuft){if(besitzt(0))x.tx=Math.round(dial[0]*1000)/1000;if(besitzt(1))x.ty=Math.round(dial[1]*1000)/1000}
      r=await post('tick',auth(x));if(r.error==='weg'){forget();r=null}}
    if(!r||!r.status){const x=await fetch('zustand'+(stat?'?sk='+encodeURIComponent(stat.sk):''));r=await x.json()}
    if(r&&r.status){if(statAnwenden(r)){ereignisse(r);snap=r;snapAt=performance.now()}else stat=null}}catch(e){}
  draw();
  const aktiv=snap&&(snap.status==='laeuft'||snap.status==='start'||snap.status==='fall'||snap.status==='ziel');
  if(!einmal)setTimeout(loop,Math.max(0,(aktiv?40:600)-(performance.now()-t0)))}
setInterval(()=>{if(!snap)return;const e=document.getElementById('zt');if(e&&snap.status==='laeuft')e.textContent=Math.floor(snap.zeit_level+(performance.now()-snapAt)/1000)},500);
window.KL={state:()=>({me,snap,dial,cur,mod,kugel}),post};
requestAnimationFrame(zeichne);
loop();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>
"""
