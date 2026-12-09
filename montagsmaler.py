# -*- coding: utf-8 -*-
# Montagsmaler
# IT('s) Possible 
# 2026.12.09
import random
import threading
import time

EXT_ID = 'montagsmaler'
EXT_GUEST = True
EXT_NAME = 'Montagsmaler'
EXT_DESCRIPTION = 'Zeichen- und Ratespiel für 2 bis 8 Spieler: Einer malt ein Wort auf dem Handy, alle anderen sehen es live auf dem Fernseher und raten per Handy. Je schneller erraten, desto mehr Punkte.'
EXT_LINKS = [('Montagsmaler', 'index')]
EXT_SETTINGS = [
    {'key': 'zeit', 'label': 'Sekunden pro Bild', 'type': 'number', 'default': 80, 'min': 30, 'max': 180},
    {'key': 'runden', 'label': 'Durchgänge (jeder malt so oft)', 'type': 'number', 'default': 2, 'min': 1, 'max': 3},
]

MAX_SPIELER = 8
TIMEOUT = 45.0
WAHL_ZEIT = 15.0
AUFLOESUNG_ZEIT = 6.0
MAX_PUNKTE_BILD = 30000
MAX_STRICHE = 500
BREITE = 1000
HOEHE = 750
FARBEN = 9
STAERKEN = 3

WOERTER = [
    'Haus', 'Baum', 'Sonne', 'Mond', 'Stern', 'Auto', 'Fahrrad', 'Schiff', 'Flugzeug', 'Zug', 'Traktor', 'Rakete', 'Hubschrauber', 'Motorrad',
    'Katze', 'Hund', 'Pferd', 'Kuh', 'Schwein', 'Schaf', 'Huhn', 'Ente', 'Fisch', 'Hai', 'Wal', 'Krebs', 'Schnecke', 'Schmetterling', 'Biene',
    'Spinne', 'Ameise', 'Frosch', 'Schlange', 'Krokodil', 'Elefant', 'Giraffe', 'Löwe', 'Affe', 'Pinguin', 'Eule', 'Hase', 'Igel', 'Fuchs', 'Bär',
    'Apfel', 'Banane', 'Erdbeere', 'Kirsche', 'Birne', 'Traube', 'Ananas', 'Zitrone', 'Karotte', 'Tomate', 'Pilz', 'Brot', 'Käse', 'Pizza',
    'Eis', 'Kuchen', 'Torte', 'Ei', 'Wurst', 'Brezel', 'Kaffee', 'Suppe', 'Hamburger', 'Spaghetti',
    'Tisch', 'Stuhl', 'Bett', 'Sofa', 'Lampe', 'Schrank', 'Fenster', 'Tür', 'Treppe', 'Spiegel', 'Uhr', 'Wecker', 'Teppich', 'Vorhang', 'Kerze',
    'Brille', 'Hut', 'Schuh', 'Socke', 'Mütze', 'Schal', 'Handschuh', 'Krone', 'Ring', 'Regenschirm', 'Rucksack', 'Hose', 'Jacke', 'Krawatte',
    'Telefon', 'Computer', 'Fernseher', 'Kamera', 'Gitarre', 'Klavier', 'Trommel', 'Trompete', 'Geige', 'Mikrofon', 'Kopfhörer', 'Taschenlampe',
    'Schere', 'Hammer', 'Säge', 'Schraube', 'Leiter', 'Eimer', 'Besen', 'Gießkanne', 'Schaufel', 'Schlüssel', 'Schloss', 'Anker', 'Kompass',
    'Burg', 'Brücke', 'Leuchtturm', 'Windmühle', 'Zelt', 'Iglu', 'Kirche', 'Turm', 'Berg', 'Vulkan', 'Insel', 'Wasserfall', 'Regenbogen', 'Wolke',
    'Blitz', 'Schneemann', 'Blume', 'Kaktus', 'Palme', 'Tannenbaum', 'Geschenk', 'Luftballon', 'Drache', 'Roboter', 'Gespenst', 'Pirat', 'Ritter',
    'Zauberer', 'Meerjungfrau', 'Astronaut', 'Feuerwehr', 'Polizist', 'Koch', 'Tisch­tennis', 'Fußball', 'Basketball', 'Schach', 'Würfel', 'Dart',
    'Zahnbürste', 'Seife', 'Badewanne', 'Dusche', 'Toilette', 'Handtuch', 'Kühlschrank', 'Herd', 'Toaster', 'Löffel', 'Gabel', 'Messer', 'Tasse',
    'Flasche', 'Pfanne', 'Buch', 'Brief', 'Stift', 'Lineal', 'Globus', 'Karte', 'Zeitung', 'Schatzkarte', 'Zirkus', 'Feuerwerk', 'Skateboard',
    'Schlittschuh', 'Ski', 'Surfbrett', 'Angel', 'Hängematte', 'Fallschirm', 'Staubsauger', 'Waschmaschine', 'Glühbirne', 'Batterie', 'Magnet',
]
WOERTER = [w.replace('­', '') for w in WOERTER]
WOERTER = [w for i, w in enumerate(WOERTER) if w not in WOERTER[:i]]

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'spieler': {}, 'folge': [], 'zug': 0, 'maler': '', 'wort': '', 'optionen': [], 'phase_ende': 0.0, 'zeit_start': 0.0,
            'zeit': 80, 'strokes': [], 'npunkte': 0, 'ver': 0, 'feed': [], 'sieger': '', 'benutzt': [], 'hinweis': [], 'runde_pkt': {}, 'spiel': 0}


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


def falten(t):
    t = str(t or '').lower().strip()
    for a, b in (('ä', 'a'), ('ö', 'o'), ('ü', 'u'), ('ß', 'ss'), ('ae', 'a'), ('oe', 'o'), ('ue', 'u')):
        t = t.replace(a, b)
    return ''.join(c for c in t if c.isalnum())


def abstand(a, b):
    if abs(len(a) - len(b)) > 1:
        return 2
    vor = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        akt = [i]
        for j, cb in enumerate(b, 1):
            akt.append(min(vor[j] + 1, akt[j - 1] + 1, vor[j - 1] + (ca != cb)))
        vor = akt
    return vor[-1]


def _feed(s, name, text, art):
    s['feed'].append({'n': name, 't': text, 'k': art})
    if len(s['feed']) > 30:
        s['feed'] = s['feed'][-30:]


def neuer_spieler(name):
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'punkte': 0, 'erraten': False, 'zuletzt': time.time()}


def _woerter(s, n):
    frei = [w for w in WOERTER if w not in s['benutzt']]
    if len(frei) < n:
        s['benutzt'] = []
        frei = list(WOERTER)
    return random.sample(frei, n)


def _beenden(s):
    s['status'] = 'ende'
    s['maler'] = ''
    s['wort'] = ''
    if s['spieler']:
        top = max(p['punkte'] for p in s['spieler'].values())
        sieger = [p['name'] for p in s['spieler'].values() if p['punkte'] == top]
        s['sieger'] = ' & '.join(sieger)
        _feed(s, '', '🏆 %s gewinnt mit %d Punkten!' % (s['sieger'], top), 's')
        if top > 0:
            _sieg_speichern(sieger)


def _sieg_speichern(namen):
    if not _api:
        return
    try:
        d = _api.get('siege', {})
        d = d if isinstance(d, dict) else {}
        for n in namen:
            d[n] = int(d.get(n, 0)) + 1
        _api.set('siege', d)
    except Exception:
        pass


def _neuer_zug(s, jetzt):
    while s['zug'] < len(s['folge']) and s['folge'][s['zug']] not in s['spieler']:
        s['zug'] += 1
    if s['zug'] >= len(s['folge']) or len(s['spieler']) < 2:
        _beenden(s)
        return
    s['maler'] = s['folge'][s['zug']]
    s['strokes'] = []
    s['npunkte'] = 0
    s['ver'] += 1
    s['runde_pkt'] = {}
    for p in s['spieler'].values():
        p['erraten'] = False
    s['optionen'] = _woerter(s, 3)
    s['wort'] = ''
    s['status'] = 'wahl'
    s['phase_ende'] = jetzt + WAHL_ZEIT
    _feed(s, '', '✏️ %s malt als Nächstes.' % s['spieler'][s['maler']]['name'], 's')


def _malen_start(s, wort, jetzt):
    s['wort'] = wort
    s['benutzt'].append(wort)
    s['optionen'] = []
    s['status'] = 'malen'
    s['zeit'] = _einst('zeit', 80, 30, 180)
    s['zeit_start'] = jetzt
    s['phase_ende'] = jetzt + s['zeit']
    pos = [i for i, c in enumerate(wort) if c.isalpha()]
    random.shuffle(pos)
    s['hinweis'] = pos


def _aufloesen(s, jetzt, grund=''):
    s['status'] = 'aufloesung'
    s['phase_ende'] = jetzt + AUFLOESUNG_ZEIT
    ratende = [p for k, p in s['spieler'].items() if k != s['maler']]
    if ratende and all(p['erraten'] for p in ratende) and s['maler'] in s['spieler']:
        s['spieler'][s['maler']]['punkte'] += 20
        s['runde_pkt'][s['maler']] = s['runde_pkt'].get(s['maler'], 0) + 20
    _feed(s, '', '🔎 Das Wort war: %s%s' % (s['wort'], grund), 's')


def muster(s, jetzt):
    wort = s['wort']
    if not wort:
        return ''
    anteil = (jetzt - s['zeit_start']) / max(1, s['zeit'])
    n = 0 if anteil < 0.5 else 1 if anteil < 0.75 else 2
    n = min(n, len([c for c in wort if c.isalpha()]) // 3)
    offen = set(s['hinweis'][:n])
    return ' '.join(c if (not c.isalpha() or i in offen) else '_' for i, c in enumerate(wort))


def starten(s, jetzt):
    if len(s['spieler']) < 2:
        return False
    runden = _einst('runden', 2, 1, 3)
    folge = []
    for _ in range(runden):
        ids = list(s['spieler'].keys())
        random.shuffle(ids)
        folge.extend(ids)
    s['folge'] = folge
    s['zug'] = 0
    s['sieger'] = ''
    s['spiel'] += 1
    s['feed'] = []
    s['benutzt'] = s['benutzt'][-60:]
    for p in s['spieler'].values():
        p['punkte'] = 0
        p['erraten'] = False
    _neuer_zug(s, jetzt)
    return True


def entfernen(s, pid, jetzt=None):
    if pid not in s['spieler']:
        return
    jetzt = time.time() if jetzt is None else jetzt
    name = s['spieler'][pid]['name']
    del s['spieler'][pid]
    if s['status'] in ('wahl', 'malen', 'aufloesung'):
        _feed(s, '', '👋 %s hat den Tisch verlassen.' % name, 's')
        if len(s['spieler']) < 2:
            _beenden(s)
        elif pid == s['maler'] and s['status'] in ('wahl', 'malen'):
            if s['status'] == 'wahl':
                s['zug'] += 1
                _neuer_zug(s, jetzt)
            else:
                _aufloesen(s, jetzt, ' (Maler weg)')
    elif s['status'] == 'wartet' or s['status'] == 'ende':
        pass


def vorwaerts(s, jetzt):
    for pid in [k for k, p in s['spieler'].items() if jetzt - p['zuletzt'] > TIMEOUT]:
        entfernen(s, pid, jetzt)
    if not s['spieler']:
        s.clear()
        s.update(neu())
        return
    st = s['status']
    if st == 'wahl' and jetzt >= s['phase_ende']:
        _malen_start(s, s['optionen'][0], jetzt)
    elif st == 'malen':
        ratende = [p for k, p in s['spieler'].items() if k != s['maler']]
        if jetzt >= s['phase_ende']:
            _aufloesen(s, jetzt, ' – Zeit um')
        elif ratende and all(p['erraten'] for p in ratende):
            _aufloesen(s, jetzt)
    elif st == 'aufloesung' and jetzt >= s['phase_ende']:
        s['zug'] += 1
        _neuer_zug(s, jetzt)


def waehlen(s, pid, idx, jetzt):
    if s['status'] != 'wahl' or pid != s['maler']:
        return False
    try:
        idx = int(idx)
    except (TypeError, ValueError):
        return False
    if not 0 <= idx < len(s['optionen']):
        return False
    _malen_start(s, s['optionen'][idx], jetzt)
    return True


def zeichnen(s, pid, d):
    if s['status'] != 'malen' or pid != s['maler'] or not isinstance(d, dict):
        return False
    roh = d.get('pts')
    if not isinstance(roh, list) or not roh or len(roh) > 150:
        return False
    pts = []
    for q in roh:
        if not isinstance(q, (list, tuple)) or len(q) != 2:
            return False
        try:
            x, y = float(q[0]), float(q[1])
        except (TypeError, ValueError):
            return False
        if x != x or y != y:
            return False
        pts.append([max(0, min(BREITE, int(x))), max(0, min(HOEHE, int(y)))])
    if s['npunkte'] + len(pts) > MAX_PUNKTE_BILD:
        return False
    try:
        c = max(0, min(FARBEN - 1, int(d.get('c', 0))))
        w = max(0, min(STAERKEN - 1, int(d.get('w', 1))))
    except (TypeError, ValueError):
        return False
    if d.get('neu') or not s['strokes']:
        if len(s['strokes']) >= MAX_STRICHE:
            return False
        s['strokes'].append({'c': c, 'w': w, 'p': []})
    s['strokes'][-1]['p'].extend(pts)
    s['npunkte'] += len(pts)
    return True


def rueckgaengig(s, pid):
    if s['status'] != 'malen' or pid != s['maler'] or not s['strokes']:
        return False
    s['strokes'].pop()
    s['ver'] += 1
    return True


def loeschen(s, pid):
    if s['status'] != 'malen' or pid != s['maler']:
        return False
    s['strokes'] = []
    s['npunkte'] = 0
    s['ver'] += 1
    return True


def raten(s, pid, text, jetzt):
    p = s['spieler'].get(pid)
    if not p or s['status'] != 'malen' or pid == s['maler'] or p['erraten']:
        return 'nein'
    roh = ''.join(c for c in str(text or '') if c not in '<>&"\'`\\' and c.isprintable()).strip()[:30]
    if not roh:
        return 'nein'
    a, b = falten(roh), falten(s['wort'])
    if a == b:
        rest = max(0.0, s['phase_ende'] - jetzt)
        pkt = 40 + int(110 * rest / max(1, s['zeit']))
        p['punkte'] += pkt
        p['erraten'] = True
        s['runde_pkt'][pid] = pkt
        m = s['maler']
        if m in s['spieler']:
            s['spieler'][m]['punkte'] += 30
            s['runde_pkt'][m] = s['runde_pkt'].get(m, 0) + 30
        _feed(s, p['name'], '✔ hat es erraten! (+%d)' % pkt, 'r')
        return 'richtig'
    if len(b) >= 4 and a and abstand(a, b) == 1:
        _feed(s, p['name'], roh, 'g')
        return 'nah'
    _feed(s, p['name'], roh, 'g')
    return 'falsch'


def delta(s, ver, sa, pa):
    reset = False
    try:
        ver, sa, pa = int(ver), max(0, int(sa)), max(0, int(pa))
    except (TypeError, ValueError):
        ver, sa, pa = -1, 0, 0
    if ver != s['ver']:
        reset = True
        sa = pa = 0
    out = []
    for i in range(sa, len(s['strokes'])):
        st = s['strokes'][i]
        fr = pa if i == sa else 0
        if len(st['p']) > fr:
            out.append({'i': i, 'c': st['c'], 'w': st['w'], 'f': fr, 'p': st['p'][fr:]})
    return {'reset': reset, 'ver': s['ver'], 'd': out}


def sicht(s, jetzt, pid=''):
    st = s['status']
    maler = s['spieler'].get(s['maler'])
    zeig = pid == s['maler'] and pid != '' or st == 'aufloesung' or (pid in s['spieler'] and s['spieler'][pid]['erraten'])
    rest = max(0.0, s['phase_ende'] - jetzt) if st in ('wahl', 'malen', 'aufloesung') else 0
    liste = [{'pid': k, 'name': p['name'], 'punkte': p['punkte'], 'erraten': p['erraten'], 'maler': k == s['maler'] and st in ('wahl', 'malen', 'aufloesung'),
              'rp': s['runde_pkt'].get(k, 0) if st == 'aufloesung' else 0} for k, p in s['spieler'].items()]
    r = {'status': st, 'spieler': liste, 'maler_pid': s['maler'] if st in ('wahl', 'malen', 'aufloesung') else '', 'maler_name': maler['name'] if maler else '',
         'rest': round(rest, 1), 'zeit': s['zeit'], 'muster': muster(s, jetzt) if st == 'malen' else '', 'feed': list(s['feed'][-14:]), 'sieger': s['sieger'],
         'nr': min(s['zug'] + 1, max(1, len(s['folge']))), 'gesamt': len(s['folge']), 'platz': MAX_SPIELER - len(s['spieler']), 'ver': s['ver'], 'spiel': s['spiel'],
         'wort': s['wort'] if zeig and st in ('malen', 'aufloesung') else '', 'optionen': list(s['optionen']) if pid == s['maler'] and st == 'wahl' else [],
         'farben': FARBEN, 'max_spieler': MAX_SPIELER}
    if st == 'aufloesung':
        r['wort'] = s['wort']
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
        if p is None or p['token'] != d.get('token'):
            return None, None
        return pid, p

    def rang():
        siege = _api.get('siege', {}) or {}
        return sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []

    def beitreten(d):
        name = sauberer_name(d.get('name'), 'Maler')
        with _lock:
            takt()
            if len(S['spieler']) >= MAX_SPIELER:
                return ({'error': 'Der Tisch ist voll (max. %d Spieler).' % MAX_SPIELER}, 409)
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
            if S['status'] in ('malen', 'wahl', 'aufloesung'):
                _feed(S, '', '👋 %s ist dazugekommen.' % name, 's')
            return {'pid': pid, 'token': p['token'], 'name': name}

    def antwort(pid, q, mit_delta):
        jetzt = takt()
        r = sicht(S, jetzt, pid)
        r['rang'] = rang()
        if mit_delta:
            r['delta'] = delta(S, q.get('ver', -1), q.get('sa', 0), q.get('pa', 0))
        return r

    def tick(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                takt()
                return {'error': 'weg'}
            p['zuletzt'] = time.time()
            if pid not in S['spieler']:
                return {'error': 'weg'}
            r = antwort(pid, d, bool(d.get('d')))
            r['ich_pid'] = pid
            return r

    def zustand(req):
        q = req.query if isinstance(req.query, dict) else {}
        q = {k: (v[0] if isinstance(v, list) and v else v) for k, v in q.items()}
        with _lock:
            return antwort('', q, str(q.get('d', '')) == '1')

    def start(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] not in ('wartet', 'ende'):
                return {'ok': False}
            if len(S['spieler']) < 2:
                return ({'error': 'Zum Malen braucht ihr mindestens 2 Spieler.'}, 409)
            return {'ok': starten(S, jetzt)}

    def maler_aktion(fn):
        def run(d):
            with _lock:
                pid, p = spieler_von(d)
                if p is None:
                    return ({'error': 'weg'}, 403)
                p['zuletzt'] = time.time()
                jetzt = takt()
                return {'ok': bool(fn(pid, d, jetzt))}
        return run

    def raten_route(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            p['zuletzt'] = time.time()
            jetzt = takt()
            return {'ergebnis': raten(S, pid, d.get('text'), jetzt)}

    def verlassen(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is not None:
                entfernen(S, pid)
                takt()
            return {'ok': True}

    def widget():
        with _lock:
            takt()
            if S['status'] in ('wahl', 'malen', 'aufloesung') and S['spieler']:
                m = S['spieler'].get(S['maler'])
                return {'icon': '🎨', 'text': 'Montagsmaler läuft', 'sub': '%d Spieler · %s malt' % (len(S['spieler']), m['name'] if m else '?')}
            if S['spieler']:
                return {'icon': '🎨', 'text': 'Montagsmaler: %d am Tisch' % len(S['spieler']), 'sub': 'Mitspielen: Montagsmaler öffnen'}
        siege = _api.get('siege', {}) or {}
        if isinstance(siege, dict) and siege:
            top = max(siege.items(), key=lambda kv: kv[1])
            return {'icon': '🎨', 'text': 'Montagsmaler', 'sub': 'Meistermaler: %s (%d Siege)' % top}
        return {'icon': '🎨', 'text': 'Montagsmaler', 'sub': '2–8 Spieler · Handy malt, Fernseher zeigt'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('start', nur_post(start))
    api.route('waehlen', nur_post(maler_aktion(lambda pid, d, j: waehlen(S, pid, d.get('idx'), j))))
    api.route('zeichnen', nur_post(maler_aktion(lambda pid, d, j: zeichnen(S, pid, d))))
    api.route('zurueck', nur_post(maler_aktion(lambda pid, d, j: rueckgaengig(S, pid))))
    api.route('loeschen', nur_post(maler_aktion(lambda pid, d, j: loeschen(S, pid))))
    api.route('raten', nur_post(raten_route))
    api.route('verlassen', nur_post(verlassen))
    api.route('siege', lambda req: _api.get('siege', {}) or {})
    api.widget('Montagsmaler', widget, ttl=5, icon='🎨')


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Montagsmaler</title>
<style>
:root{--bg:#10201f;--ink:#10201f;--panel:#1a3331;--card:#244744;--gold:#ffc83d;--acc:#5eead4;--mut:#b5d6d1;--ok:#7dffa0;--bad:#ff8f8f}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.3vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif;overflow:hidden}
#app{height:100dvh;display:grid;grid-template-rows:auto auto minmax(0,1fr) auto auto;gap:.35em;padding:.4em .6em}
#kopf{display:flex;justify-content:space-between;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.4em;color:var(--gold);letter-spacing:.05em}
#info{color:var(--mut);text-align:right;flex:1}
#mb{font:inherit;font-weight:900;background:var(--card);color:#fff;border:.15em solid transparent;border-radius:.6em;padding:.1em .6em;cursor:pointer}
#mb.f{border-color:var(--acc)}
#bar{position:relative;text-align:center;font-weight:800;background:var(--panel);border-radius:.8em;padding:.25em .8em;min-height:2.2em;overflow:hidden}
#zb{position:absolute;left:0;bottom:0;height:.25em;background:var(--gold);width:0}
#bt{position:relative;display:flex;justify-content:center;align-items:center;gap:.8em;flex-wrap:wrap}
#bt .mu{font-size:1.5em;letter-spacing:.12em;white-space:pre;color:var(--gold)}
#bt .wo{font-size:1.4em;color:var(--ok)}
#bt .zt{color:var(--mut)}
#haupt{display:grid;grid-template-columns:minmax(0,1fr) minmax(12em,19em);gap:.6em;min-height:0}
#buehne{display:flex;align-items:center;justify-content:center;min-height:0;min-width:0}
#cv{background:#fff;border-radius:.6em;touch-action:none;display:block;box-shadow:0 .2em 0 #050e0d}
#seite{background:var(--panel);border-radius:.9em;padding:.4em .6em;display:flex;flex-direction:column;gap:.4em;min-height:0;overflow:hidden}
#sp{display:flex;flex-direction:column;gap:.25em}
.sp{display:flex;align-items:center;gap:.4em;background:rgba(255,255,255,.07);border-radius:.6em;padding:.15em .5em;font-weight:800}
.sp.maler{outline:.12em solid var(--gold)}
.sp.ich .n{color:var(--gold)}
.sp .n{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sp .p{color:var(--gold)}
.sp .rp{color:var(--ok);font-size:.85em}
#feed{flex:1;min-height:0;overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end;gap:.1em;font-size:.82em}
#feed div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#feed .s{color:var(--mut)}#feed .r{color:var(--ok);font-weight:800}#feed .g b{color:var(--acc)}
#werkzeug{display:none;gap:.5em;flex-wrap:wrap;justify-content:center;align-items:center}
.fb{width:2.1em;height:2.1em;border-radius:50%;border:.18em solid #fff;cursor:pointer;flex:none}
.fb.sel{box-shadow:0 0 0 .2em var(--gold);transform:scale(1.12)}
.fb.rad{background:#fff;display:grid;place-items:center;font-size:.9em;color:#000;font-weight:900}
.sb{width:2.1em;height:2.1em;border-radius:.6em;background:var(--card);border:.18em solid transparent;display:grid;place-items:center;cursor:pointer;flex:none}
.sb i{display:block;border-radius:50%;background:#fff}
.sb.sel{border-color:var(--gold)}
.ab{font:inherit;font-weight:800;background:var(--card);color:#fff;border:.18em solid transparent;border-radius:.6em;padding:.1em .7em;cursor:pointer}
#raten{display:none;gap:.5em;justify-content:center;align-items:center}
#rt{font:inherit;font-weight:700;border-radius:.7em;border:.18em solid #7aa;padding:.35em .8em;width:min(70vw,18em);background:#fff;color:var(--ink);-webkit-user-select:text;user-select:text}
button.b,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button.b{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #050e0d}
button.b.f,#nm.f{outline:none;border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
button.b:disabled{opacity:.4}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#7d8db0;-webkit-user-select:text;user-select:text}
#ueber{position:fixed;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:.5em;background:rgba(8,18,17,.95);padding:1em;text-align:center;overflow:auto;z-index:3}
#ueber h2{font-size:1.8em;color:var(--gold)}
#ueber .txt{color:var(--mut);max-width:36em}
#ueber .z{display:flex;gap:.6em;text-align:left;background:var(--panel);border-radius:.6em;padding:.25em .9em;width:min(100%,26em);font-weight:800}
#ueber .z span{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ueber .z b{color:var(--gold)}
#ueber .gold{outline:.15em solid var(--gold)}
#ub{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;margin-top:.4em}
#modal{position:fixed;inset:0;display:none;place-items:center;background:rgba(5,14,13,.88);text-align:center;padding:1em;z-index:5;overflow:auto}
#modal>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #050e0d;max-width:30em}
#modal h2{margin-bottom:.3em}
#modal p{font-size:.8em;margin-bottom:.4em;color:#2a4a47}
#modal button{display:block;margin:.4em auto;min-width:13em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
@media (max-aspect-ratio:1/1){
#haupt{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto}
#seite{max-height:24vh;flex-direction:row;gap:.5em}
#sp{flex:1;overflow:auto;min-width:0}
#feed{flex:1;min-width:0}
.sp{padding:.05em .4em;font-size:.85em}}
</style></head><body>
<div id="app">
<div id="kopf"><b>🎨 MONTAGSMALER</b><span id="info"></span><button id="mb">☰</button></div>
<div id="bar"><div id="bt"></div><div id="zb"></div></div>
<div id="haupt"><section id="buehne"><canvas id="cv" width="1000" height="750"></canvas></section><section id="seite"><div id="sp"></div><div id="feed"></div></section></div>
<div id="werkzeug"></div>
<div id="raten"><input id="rt" maxlength="30" placeholder="Dein Tipp …" autocomplete="off" autocapitalize="off"><button class="b" id="rb">Raten</button></div>
</div>
<div id="ueber"></div>
<div id="modal"><div><h2 id="mt"></h2><p id="mp"></p><span id="mbx"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
const FARBE=['#161124','#e53935','#fb8c00','#fdd835','#43a047','#1e88e5','#8e24aa','#6d4c41','#ffffff'];
const LW=[5,12,26],LWR=[16,34,64];
let me=null,st=null,lokal=[],lokalVer=-1,turnKey='',needSync=true,werk={c:0,w:1},queue=[],curMsg=null,zeichnet=false,pumpt=false,cur=0,mod=null,mi=0,toastT=0,busy=false,sigs={},restAt=0,restZeit=1,letzterTon=0;
try{me=JSON.parse(sessionStorage.getItem('montagsmaler.me')||'null')}catch(e){}
const cv=$('#cv'),ctx=cv.getContext('2d');ctx.lineCap='round';ctx.lineJoin='round';
function wipe(){ctx.fillStyle='#fff';ctx.fillRect(0,0,1000,750)}wipe();
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2400)}
function esc(t){return String(t).replace(/[&<>"'`]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]))}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.1,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function pingTon(){ton(880,.07,0,'sine',.08);ton(1175,.1,.08,'sine',.08)}
function richtigTon(){ton(660,.12,0,'triangle',.14);ton(990,.2,.1,'triangle',.14)}
function tickTon(){ton(500,.05,0,'square',.05)}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function ichSp(){return st&&me?st.spieler.find(p=>p.pid===me.pid)||null:null}
function istMaler(){return !!(st&&me&&st.maler_pid===me.pid)}
function lw(c,w){return c===8?LWR[w]:LW[w]}
function seg(c,w,a,b){
  ctx.strokeStyle=ctx.fillStyle=FARBE[c];ctx.lineWidth=lw(c,w);
  if(!a||(a[0]===b[0]&&a[1]===b[1])){ctx.beginPath();ctx.arc(b[0],b[1],lw(c,w)/2,0,7);ctx.fill()}
  else{ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);ctx.stroke()}}
function neuzeichnen(){wipe();for(const s of lokal){let v=null;for(const p of s.p){seg(s.c,s.w,v,p);v=p}}}
function leeren(){lokal=[];wipe()}
function deltaAnwenden(dl){
  if(!dl)return;
  if(dl.reset){leeren()}
  lokalVer=dl.ver;
  for(const x of dl.d){
    while(lokal.length<=x.i)lokal.push({c:x.c,w:x.w,p:[]});
    const s=lokal[x.i];
    if(s.p.length<x.f){lokalVer=-1;return}
    const neu=x.p.slice(s.p.length-x.f);
    for(const p of neu){const v=s.p.length?s.p[s.p.length-1]:null;s.p.push(p);seg(s.c,s.w,v,p)}}}
function punkt(e){const r=cv.getBoundingClientRect();return [Math.max(0,Math.min(1000,Math.round((e.clientX-r.left)/r.width*1000))),Math.max(0,Math.min(750,Math.round((e.clientY-r.top)/r.height*750)))]}
function darfMalen(){return !!(st&&st.status==='malen'&&istMaler())}
cv.addEventListener('pointerdown',e=>{
  if(!darfMalen())return;e.preventDefault();try{cv.setPointerCapture(e.pointerId)}catch(x){}
  flush();zeichnet=true;const p=punkt(e);
  lokal.push({c:werk.c,w:werk.w,p:[p]});seg(werk.c,werk.w,null,p);
  curMsg={neu:true,c:werk.c,w:werk.w,pts:[p]}});
cv.addEventListener('pointermove',e=>{
  if(!zeichnet||!darfMalen())return;e.preventDefault();
  const evs=e.getCoalescedEvents?e.getCoalescedEvents():[e];
  for(const ev of (evs.length?evs:[e])){
    const p=punkt(ev),s=lokal[lokal.length-1];if(!s)return;const v=s.p[s.p.length-1];
    if(v&&v[0]===p[0]&&v[1]===p[1])continue;
    s.p.push(p);seg(s.c,s.w,v,p);curMsg.pts.push(p);if(curMsg.pts.length>=120)flush(true)}});
function ende(e){if(!zeichnet)return;zeichnet=false;flush();curMsg=null}
cv.addEventListener('pointerup',ende);cv.addEventListener('pointercancel',ende);cv.addEventListener('pointerleave',()=>{});
function flush(weiter){
  if(curMsg&&curMsg.pts.length){queue.push(curMsg);curMsg=weiter&&zeichnet?{neu:false,c:curMsg.c,w:curMsg.w,pts:[]}:null}
  pump()}
async function pump(){
  if(pumpt)return;pumpt=true;
  while(queue.length){const m=queue.shift();
    if(m.op){await post(m.op,auth())}
    else{const r=await post('zeichnen',auth({neu:m.neu,c:m.c,w:m.w,pts:m.pts}));if(r.error==='weg'){forget();break}}}
  pumpt=false}
setInterval(()=>{if(zeichnet&&curMsg&&curMsg.pts.length)flush(true)},110);
function rueck(){if(!darfMalen())return;flush();curMsg=null;lokal.pop();neuzeichnen();queue.push({op:'zurueck'});pump()}
function allesWeg(){if(!darfMalen())return;flush();curMsg=null;leeren();queue.push({op:'loeschen'});pump()}
function werkzeugHtml(){
  let h='';
  for(let i=0;i<8;i++)h+='<div class="fb'+(werk.c===i?' sel':'')+'" data-c="'+i+'" style="background:'+FARBE[i]+'"></div>';
  h+='<div class="fb rad'+(werk.c===8?' sel':'')+'" data-c="8">⌫</div>';
  [0,1,2].forEach(i=>{h+='<div class="sb'+(werk.w===i?' sel':'')+'" data-w="'+i+'"><i style="width:'+(.4+i*.35)+'em;height:'+(.4+i*.35)+'em"></i></div>'});
  return h+'<button class="ab" data-a="z">↶ Zurück</button><button class="ab" data-a="l">🗑 Leeren</button>'}
$('#werkzeug').addEventListener('click',e=>{
  const c=e.target.closest('[data-c]'),w=e.target.closest('[data-w]'),a=e.target.closest('[data-a]');
  if(c)werk.c=+c.dataset.c;else if(w)werk.w=+w.dataset.w;else if(a){if(a.dataset.a==='z')rueck();else allesWeg()}
  sigs.werk=null;draw()});
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Maler';try{localStorage.setItem('montagsmaler.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('montagsmaler.me',JSON.stringify(r))}catch(e){}cur=0;needSync=true;poll(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;sigs={};cur=0;try{sessionStorage.removeItem('montagsmaler.me')}catch(e){}draw()}
async function start(){const r=await post('start',auth());if(r.error==='weg')forget();else if(r.error)toast(r.error,4200);else poll(true)}
async function waehle(i){const r=await post('waehlen',auth({idx:i}));if(r.error==='weg')forget();else poll(true)}
async function rate(){
  const inp=$('#rt'),t=inp.value.trim();if(!t||!me)return;inp.value='';
  const r=await post('raten',auth({text:t}));
  if(r.error==='weg'){forget();return}
  if(r.ergebnis==='nah')toast('Fast! Das ist ganz nah dran.',2200);else if(r.ergebnis==='richtig')richtigTon();
  poll(true)}
$('#rb').addEventListener('click',rate);
$('#mb').addEventListener('click',()=>modal('menu'));
function modal(art){mod={art};mi=0;modDraw()}
function modZu(){mod=null;$('#modal').style.display='none'}
function modItems(){const l=[{t:'Weiterspielen',a:modZu}];if(me)l.push({t:'Tisch verlassen',a:()=>{modZu();leave()}});l.push({t:'Beenden',a:closeGame});return l}
function modDraw(){
  const l=modItems();mi=Math.max(0,Math.min(mi,l.length-1));
  $('#modal').style.display='grid';$('#mt').textContent='Pause';
  $('#mp').textContent='Einer malt das Wort auf seinem Handy, alle anderen raten. Je schneller erraten, desto mehr Punkte. Der Maler bekommt Punkte für jeden, der es errät.';
  const h=$('#mbx');h.innerHTML='';
  l.forEach((x,i)=>{const b=document.createElement('button');b.className='b'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;x.a()};h.appendChild(b)})}
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
function ueberBtns(){
  if(!st)return [];
  const s=st.status;
  if(s==='wahl'&&istMaler())return st.optionen.map((w,i)=>({t:w,a:()=>waehle(i)}));
  if(s==='wartet'||s==='ende'){
    if(!me)return st.platz>0?[{t:'nm',input:true},{t:'Mitspielen',a:join}]:[];
    return [{t:s==='ende'?'Nochmal':'Spiel starten',a:start,dis:st.spieler.length<2},{t:'Tisch verlassen',a:leave}]}
  return []}
function ueberHtml(){
  const s=st.status;
  if(s==='wahl'&&istMaler())return '<h2>✏️ Du malst!</h2><div class="txt">Wähle ein Wort. Die anderen sehen nur dein Bild.</div><div id="ub"></div><div class="txt">⏳ <span id="wz">'+Math.ceil(st.rest)+'</span> s – sonst wird das erste genommen</div>';
  if(s==='wartet'){
    let h='<h2>🎨 Montagsmaler</h2><div class="txt">2 bis 8 Spieler. Einer malt auf dem Handy, alle anderen sehen es auf dem Fernseher und raten per Handy. Je schneller erraten, desto mehr Punkte.</div>';
    h+=st.spieler.map(p=>'<div class="z"><span>'+esc(p.name)+'</span></div>').join('')||'<div class="txt">noch niemand am Tisch</div>';
    if(st.rang&&st.rang.length)h+='<div class="txt">Meistermaler: '+st.rang.map(x=>esc(x[0])+' ('+x[1]+')').join(' · ')+'</div>';
    if(me&&st.spieler.length<2)h+='<div class="txt">Warte auf einen zweiten Spieler …</div>';
    return h+'<div id="ub"></div>'}
  if(s==='ende'){
    const l=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);
    let h='<h2>🏆 '+esc(st.sieger||'Unentschieden')+'</h2><div class="txt">gewinnt das Montagsmaler</div>';
    h+=l.map((p,i)=>'<div class="z'+(st.sieger.split(' & ').indexOf(p.name)>=0?' gold':'')+'"><b>'+(['🥇','🥈','🥉'][i]||(i+1)+'.')+'</b><span>'+esc(p.name)+'</span><b>'+p.punkte+'</b></div>').join('');
    return h+'<div id="ub"></div>'}
  return ''}
$('#ueber').addEventListener('click',e=>{const t=e.target.closest('[data-u]');if(!t)return;const b=ueberBtns()[+t.dataset.u];if(!b||b.input||b.dis)return;cur=+t.dataset.u;b.a()});
const EMB=window.parent!==window;
window.msBack=function(){if(mod){if(me)post('verlassen',auth());return false}modal('menu');return true};
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const ae=document.activeElement,inp=ae&&ae.tagName==='INPUT';
  if(inp){
    if(k==='Enter'){e.preventDefault();if(ae.id==='rt')rate();else{ae.blur();join()}}
    else if(k==='Escape'||(ae.id==='nm'&&(k==='ArrowDown'||k==='ArrowUp'))){e.preventDefault();ae.blur();sigs.ueber=null;draw()}
    return}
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
    else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();const b=l[Math.min(cur,l.length-1)];if(b&&b.input){$('#nm').focus()}else if(b&&!b.dis)b.a()}
    else if(back){e.preventDefault();modal('menu')}
    return}
  if(back){e.preventDefault();modal('menu')}});
function fit(){
  const b=$('#buehne'),w=b.clientWidth,h=b.clientHeight;if(!w||!h)return;
  let cw=w,ch=w*3/4;if(ch>h){ch=h;cw=h*4/3}
  cw=Math.floor(cw);ch=Math.floor(ch);
  if(cv.style.width!==cw+'px'||cv.style.height!==ch+'px'){cv.style.width=cw+'px';cv.style.height=ch+'px'}}
window.addEventListener('resize',()=>{fit()});
function barHtml(){
  const s=st.status,ich=ichSp();
  if(s==='wartet')return '<span>Warte auf den Start …</span>';
  if(s==='ende')return '<span>Spiel vorbei</span>';
  const zt='<span class="zt">⏳ <span id="zs">'+Math.ceil(st.rest)+'</span> s</span>';
  if(s==='wahl')return '<span>✏️ '+esc(st.maler_name)+' wählt ein Wort</span>'+zt;
  if(s==='aufloesung')return '<span>🔎 Das Wort war:</span><span class="wo">'+esc(st.wort)+'</span>';
  if(istMaler())return '<span>Male:</span><span class="wo">'+esc(st.wort)+'</span>'+zt;
  if(ich&&ich.erraten)return '<span>✔ Erraten!</span><span class="wo">'+esc(st.wort)+'</span>'+zt;
  return '<span>'+esc(st.maler_name)+' malt:</span><span class="mu">'+esc(st.muster)+'</span>'+zt}
function spHtml(){
  const l=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);
  return l.map(p=>'<div class="sp'+(p.maler?' maler':'')+(me&&p.pid===me.pid?' ich':'')+'"><span>'+(p.maler?'✏️':p.erraten&&st.status==='malen'?'✔':'')+'</span><span class="n">'+esc(p.name)+'</span>'+(p.rp?'<span class="rp">+'+p.rp+'</span>':'')+'<span class="p">'+p.punkte+'</span></div>').join('')}
function feedHtml(){return st.feed.map(f=>f.k==='g'?'<div class="g"><b>'+esc(f.n)+':</b> '+esc(f.t)+'</div>':f.k==='r'?'<div class="r">'+esc(f.n)+' '+esc(f.t)+'</div>':'<div class="s">'+esc(f.t)+'</div>').join('')}
function draw(){
  if(!st)return;
  const s=st.status,typing=document.activeElement&&document.activeElement.tagName==='INPUT';
  const g=(k,v,f)=>{if(sigs[k]!==v){sigs[k]=v;f()}};
  $('#info').textContent=s==='malen'||s==='wahl'||s==='aufloesung'?'Bild '+st.nr+' von '+st.gesamt:s==='ende'?'':me?'':'Zuschauer';
  const ich=ichSp();
  g('bar',JSON.stringify([s,st.maler_name,st.muster,st.wort,istMaler(),ich&&ich.erraten]),()=>{$('#bt').innerHTML=barHtml()});
  g('sp',JSON.stringify([st.spieler,me&&me.pid,s]),()=>{$('#sp').innerHTML=spHtml()});
  g('feed',JSON.stringify(st.feed),()=>{$('#feed').innerHTML=feedHtml()});
  const wz=darfMalen()||(s==='malen'&&istMaler());
  const rz=!!(me&&s==='malen'&&!istMaler()&&ich&&!ich.erraten);
  g('werk',JSON.stringify([wz,werk]),()=>{const w=$('#werkzeug');w.style.display=wz?'flex':'none';if(wz)w.innerHTML=werkzeugHtml()});
  $('#raten').style.display=rz?'flex':'none';
  const ub=ueberBtns(),uh=ueberHtml();
  g('ueber',JSON.stringify([uh,ub.map(x=>[x.t,!!x.dis]),cur,!!me,typing&&1]),()=>{
    if(typing&&document.activeElement.id==='nm')return;
    const u=$('#ueber');u.style.display=uh?'flex':'none';
    if(!uh){u.innerHTML='';return}
    u.innerHTML=uh;const box=$('#ub');
    if(box){box.innerHTML=ub.map((x,i)=>x.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur===i?'f':'')+'">':'<button class="b'+(cur===i?' f':'')+'" data-u="'+i+'"'+(x.dis?' disabled':'')+'>'+esc(x.t)+'</button>').join('');
      const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('montagsmaler.nm')||localStorage.getItem('montagsmaler.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('montagsmaler.nm',nm.value)}catch(e){}}}}});
  fit();
  if(mod)modDraw()}
function ereignisse(prev,r){
  if(!prev)return;
  if(r.status==='malen'&&prev.status==='malen'&&r.feed.length&&prev.feed.length&&r.feed[r.feed.length-1].k==='r'&&JSON.stringify(r.feed[r.feed.length-1])!==JSON.stringify(prev.feed[prev.feed.length-1]))richtigTon();
  if(r.status==='wahl'&&prev.status!=='wahl'&&me&&r.maler_pid===me.pid){pingTon();try{navigator.vibrate&&navigator.vibrate(150)}catch(e){}}
  if(r.status==='ende'&&prev.status!=='ende')fanfare()}
setInterval(()=>{
  if(!st)return;
  const rest=Math.max(0,(restAt-performance.now())/1000);
  const z=document.getElementById('zs')||document.getElementById('wz');if(z)z.textContent=Math.ceil(rest);
  const zb=$('#zb');zb.style.width=(st.status==='malen'?Math.max(0,Math.min(100,rest/restZeit*100)):0)+'%';
  if(st.status==='malen'&&rest<=10&&rest>0&&Math.ceil(rest)!==letzterTon){letzterTon=Math.ceil(rest);tickTon()}},250);
async function poll(once){
  try{
    const key=st?st.spiel+'-'+st.nr+'-'+st.status:'';
    const ver=needSync?-1:lokalVer,sa=Math.max(0,lokal.length-1),pa=lokal.length?lokal[lokal.length-1].p.length:0;
    const dwant=istMaler()?needSync:true;
    let r;
    if(me){r=await post('tick',auth({ver,sa,pa,d:dwant?1:0}));if(r.error==='weg'){forget();r=null}}
    if(!r||!r.status){const x=await fetch('zustand?ver='+ver+'&sa='+sa+'&pa='+pa+'&d=1');r=await x.json()}
    if(r&&r.status){
      ereignisse(st,r);
      const tk=r.spiel+'-'+r.nr;
      if(turnKey!==tk){turnKey=tk;leeren();needSync=true;lokalVer=-1;queue=[];curMsg=null;zeichnet=false}
      if(r.delta&&(dwant)){deltaAnwenden(r.delta);if(needSync&&r.delta.ver===r.ver){needSync=false}}
      if(!st||st.status!==r.status){sigs={};cur=0;restZeit=r.zeit||restZeit}
      restAt=performance.now()+r.rest*1000;if(r.status==='malen')restZeit=r.zeit;
      st=r}}catch(e){}
  draw();if(!once)setTimeout(poll,st&&st.status==='malen'?(istMaler()?600:350):800)}
window.MM={state:()=>({me,st,lokal,werk,cur,mod,needSync}),post};
poll();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>
"""
