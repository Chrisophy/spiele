# -*- coding: utf-8 -*-
# Alchemie-Duell
# IT('s) Possible 
# 2026.12.09
import random
import threading
import time

EXT_ID = 'alchemie'
EXT_GUEST = True
EXT_NAME = 'Alchemie-Duell'
EXT_DESCRIPTION = 'Alchemie-Duell für 2 bis 4 Spieler im Heimnetz oder gegen Computer-Alchemisten (ca. 15–20 Min.): Zutaten sammeln, Elixiere brauen, Rezepte meistern. Wer das Ziel erreicht, löst die letzte Runde aus, danach gewinnt der Beste.'
EXT_LINKS = [('Alchemie-Duell', 'index')]
EXT_SETTINGS = [
    {'key': 'ziel_punkte', 'label': 'Siegpunkte zum Gewinnen', 'type': 'number', 'default': 15, 'min': 10, 'max': 30},
    {'key': 'zug_zeit', 'label': 'Sekunden pro Zug (0 = unbegrenzt)', 'type': 'number', 'default': 45, 'min': 0, 'max': 120},
]

MAX_SPIELER = 4
MAX_BOTS = 3
TIMEOUT = 60.0
START_PAUSE = 3.0
BEUTEL = 10
BOT_NAMEN = ['Meister Ignis', 'Hexe Morgana', 'Golem Chronos']

ZUTATEN = ['feuer', 'wasser', 'erde', 'luft', 'stern']
ZUTAT_INFO = {
    'feuer': {'name': 'Drachenglut', 'icon': '🔥', 'farbe': '#ff5a4a'},
    'wasser': {'name': 'Mondtau', 'icon': '💧', 'farbe': '#4da3ff'},
    'erde': {'name': 'Kristallwurz', 'icon': '🌿', 'farbe': '#34c759'},
    'luft': {'name': 'Ätherhauch', 'icon': '💨', 'farbe': '#a29bfe'},
    'stern': {'name': 'Sternenstaub', 'icon': '✨', 'farbe': '#ffc83d'},
}

REZEPTE_VORLAGE = [
    {'id': 'r1', 'name': 'Feuertrank', 'punkte': 2, 'kosten': {'feuer': 2, 'luft': 1}, 'effekt': 'ziehe_1', 'effekt_text': '+1 Zufallszutat'},
    {'id': 'r2', 'name': 'Heilquell-Elixier', 'punkte': 2, 'kosten': {'wasser': 2, 'erde': 1}, 'effekt': 'ziehe_1', 'effekt_text': '+1 Zufallszutat'},
    {'id': 'r3', 'name': 'Sturmwind-Essenz', 'punkte': 2, 'kosten': {'luft': 2, 'wasser': 1}, 'effekt': 'tausch', 'effekt_text': '+1 Sternenstaub'},
    {'id': 'r4', 'name': 'Golem-Tinktur', 'punkte': 3, 'kosten': {'erde': 2, 'feuer': 2}, 'effekt': 'klau', 'effekt_text': 'Stiehlt 1 Zutat vom Führenden'},
    {'id': 'r5', 'name': 'Nebelschleier', 'punkte': 3, 'kosten': {'wasser': 2, 'luft': 2}, 'effekt': 'ziehe_2', 'effekt_text': '+2 Zufallszutaten'},
    {'id': 'r6', 'name': 'Phönix-Asche', 'punkte': 4, 'kosten': {'feuer': 3, 'stern': 1}, 'effekt': 'klau', 'effekt_text': 'Stiehlt 1 Zutat vom Führenden'},
    {'id': 'r7', 'name': 'Sternenlicht-Nektar', 'punkte': 4, 'kosten': {'wasser': 2, 'stern': 1, 'luft': 1}, 'effekt': 'ziehe_1', 'effekt_text': '+1 Zufallszutat'},
    {'id': 'r8', 'name': 'Stein der Weisen', 'punkte': 6, 'kosten': {'feuer': 1, 'wasser': 1, 'erde': 1, 'luft': 1, 'stern': 2}, 'effekt': 'bonus_1', 'effekt_text': '+1 Extrapunkt'},
    {'id': 'r9', 'name': 'Magma-Kern', 'punkte': 3, 'kosten': {'feuer': 2, 'erde': 1, 'stern': 1}, 'effekt': 'ziehe_1', 'effekt_text': '+1 Zufallszutat'},
    {'id': 'r10', 'name': 'Sylphen-Gesang', 'punkte': 3, 'kosten': {'luft': 3, 'erde': 1}, 'effekt': 'tausch', 'effekt_text': '+1 Sternenstaub'},
    {'id': 'r11', 'name': 'Astral-Kristall', 'punkte': 5, 'kosten': {'erde': 2, 'stern': 2}, 'effekt': 'ziehe_2', 'effekt_text': '+2 Zufallszutaten'},
    {'id': 'r12', 'name': 'Drachenodem', 'punkte': 5, 'kosten': {'feuer': 2, 'luft': 2, 'stern': 1}, 'effekt': 'klau', 'effekt_text': 'Stiehlt 1 Zutat vom Führenden'},
]

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'spieler': {}, 'reihenfolge': [], 'am_zug': 0, 'zug_start': 0.0, 'markt': [], 'rezepte_deck': [], 'rezepte_auslage': [],
            'start': 0.0, 'sieger': '', 'runde': 0, 'zuege': 0, 'schluss': False, 'log': [], 'bot_timer': 0.0}


S.update(neu())


def _ziel_punkte():
    try:
        return max(10, min(30, int(_api.get('ziel_punkte') or 15))) if _api else 15
    except (TypeError, ValueError):
        return 15


def _zug_zeit():
    try:
        return max(0, min(120, int(_api.get('zug_zeit') if _api and _api.get('zug_zeit') is not None else 45)))
    except (TypeError, ValueError):
        return 45


def _log(s, msg):
    s['log'].append(msg)
    if len(s['log']) > 8:
        s['log'] = s['log'][-8:]


def sauberer_name(name, standard):
    ok = ''.join(c for c in str(name or '') if c not in '<>&"\'`\\' and c.isprintable())
    return ok.strip()[:16] or standard


def neue_zutat():
    return random.choices(ZUTATEN, weights=[24, 24, 24, 24, 10])[0]


def markt_auffuellen(s):
    while len(s['markt']) < 6:
        s['markt'].append(neue_zutat())


def auslage_auffuellen(s):
    while len(s['rezepte_auslage']) < 4:
        if not s['rezepte_deck']:
            deck = [dict(r, uid='%s_%d' % (r['id'], random.getrandbits(16))) for r in REZEPTE_VORLAGE]
            random.shuffle(deck)
            s['rezepte_deck'] = deck
        s['rezepte_auslage'].append(s['rezepte_deck'].pop())


def neuer_spieler(name, bot=False):
    hand = {z: 0 for z in ZUTATEN}
    for _ in range(3):
        hand[neue_zutat()] += 1
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'bot': bot, 'hand': hand, 'punkte': 0, 'gebraut': 0, 'zuletzt': time.time()}


def hand_summe(p):
    return sum(p['hand'].values())


def kann_brauen(p, rez):
    return all(p['hand'].get(z, 0) >= m for z, m in rez['kosten'].items())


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


def _runde_starten(s, jetzt):
    ids = list(s['spieler'].keys())
    random.shuffle(ids)
    s['reihenfolge'] = ids
    s['am_zug'] = 0
    s['markt'] = []
    s['rezepte_deck'] = []
    s['rezepte_auslage'] = []
    s['log'] = []
    s['sieger'] = ''
    s['schluss'] = False
    s['zuege'] = 0
    s['runde'] += 1
    for p in s['spieler'].values():
        p['hand'] = {z: 0 for z in ZUTATEN}
        for _ in range(3):
            p['hand'][neue_zutat()] += 1
        p['punkte'] = 0
        p['gebraut'] = 0
    markt_auffuellen(s)
    auslage_auffuellen(s)
    s['status'] = 'start'
    s['start'] = jetzt + START_PAUSE


def _beenden(s):
    kand = [s['spieler'][k] for k in s['reihenfolge'] if k in s['spieler']]
    if not kand:
        s['status'] = 'ende'
        return
    top = max((p['punkte'], p['gebraut']) for p in kand)
    sieger = [p for p in kand if (p['punkte'], p['gebraut']) == top]
    s['status'] = 'ende'
    s['sieger'] = ' & '.join(p['name'] for p in sieger)
    _log(s, '🏆 %s gewinnt das Alchemie-Duell mit %d Punkten!' % (s['sieger'], top[0]))
    for p in sieger:
        if not p['bot']:
            _sieg_speichern(p['name'])


def _naechster_zug(s, jetzt):
    if not s['reihenfolge']:
        return
    s['zuege'] += 1
    if not s['schluss']:
        ziel = _ziel_punkte()
        erster = next((s['spieler'][k] for k in s['reihenfolge'] if k in s['spieler'] and s['spieler'][k]['punkte'] >= ziel), None)
        if erster:
            s['schluss'] = True
            _log(s, '🏁 %s hat das Ziel erreicht – die Runde wird noch zu Ende gespielt.' % erster['name'])
    nxt = (s['am_zug'] + 1) % len(s['reihenfolge'])
    if s['schluss'] and nxt == 0:
        _beenden(s)
        return
    s['am_zug'] = nxt
    s['zug_start'] = jetzt
    s['bot_timer'] = jetzt + random.uniform(1.4, 2.6)
    markt_auffuellen(s)
    auslage_auffuellen(s)


def entfernen(s, pid, jetzt=None):
    if pid not in s['spieler']:
        return
    jetzt = time.time() if jetzt is None else jetzt
    del s['spieler'][pid]
    if pid in s['reihenfolge']:
        i = s['reihenfolge'].index(pid)
        s['reihenfolge'].remove(pid)
        n = len(s['reihenfolge'])
        if n:
            if i < s['am_zug']:
                s['am_zug'] -= 1
            elif i == s['am_zug']:
                s['zug_start'] = jetzt
                s['bot_timer'] = jetzt + random.uniform(1.4, 2.6)
                if s['am_zug'] >= n:
                    s['am_zug'] = 0
                    if s['schluss'] and s['status'] == 'laeuft':
                        _beenden(s)
            s['am_zug'] = min(s['am_zug'], n - 1)
        else:
            s['am_zug'] = 0


def _aktion_sammeln(s, pid, indizes, jetzt):
    p = s['spieler'][pid]
    if not isinstance(indizes, list) or not 1 <= len(indizes) <= 2:
        return False, 'Wähle 1 oder 2 Zutaten aus dem Markt.'
    try:
        if any(isinstance(i, bool) for i in indizes):
            return False, 'Ungültige Auswahl.'
        indizes = sorted(int(i) for i in indizes)
    except (TypeError, ValueError):
        return False, 'Ungültige Auswahl.'
    if len(indizes) != len(set(indizes)) or any(i < 0 or i >= len(s['markt']) for i in indizes):
        return False, 'Ungültige Auswahl.'
    if len(indizes) == 2 and s['markt'][indizes[0]] == s['markt'][indizes[1]]:
        return False, 'Du darfst nur 2 UNTERSCHIEDLICHE Zutaten nehmen (oder 1 einzelne).'
    if hand_summe(p) + len(indizes) > BEUTEL:
        return False, 'Dein Beutel fasst maximal %d Zutaten!' % BEUTEL
    genommen = []
    for i in reversed(indizes):
        z = s['markt'].pop(i)
        p['hand'][z] += 1
        genommen.append(ZUTAT_INFO[z]['icon'] + ' ' + ZUTAT_INFO[z]['name'])
    _log(s, '%s sammelt %s.' % (p['name'], ' & '.join(reversed(genommen))))
    _naechster_zug(s, jetzt)
    return True, 'Zutaten gesammelt.'


def _aktion_brauen(s, pid, uid, jetzt):
    p = s['spieler'][pid]
    rez = next((r for r in s['rezepte_auslage'] if r['uid'] == uid), None)
    if not rez:
        return False, 'Rezept nicht gefunden.'
    if not kann_brauen(p, rez):
        return False, 'Nicht genügend Zutaten für dieses Rezept.'
    for z, menge in rez['kosten'].items():
        p['hand'][z] -= menge
    s['rezepte_auslage'].remove(rez)
    p['punkte'] += rez['punkte']
    p['gebraut'] += 1
    extra = ''
    eff = rez.get('effekt')
    if eff == 'ziehe_1' and hand_summe(p) < BEUTEL:
        nz = neue_zutat()
        p['hand'][nz] += 1
        extra = ' (+%s)' % ZUTAT_INFO[nz]['icon']
    elif eff == 'ziehe_2':
        gez = []
        for _ in range(2):
            if hand_summe(p) < BEUTEL:
                nz = neue_zutat()
                p['hand'][nz] += 1
                gez.append(ZUTAT_INFO[nz]['icon'])
        if gez:
            extra = ' (+%s)' % ''.join(gez)
    elif eff == 'tausch' and hand_summe(p) < BEUTEL:
        p['hand']['stern'] += 1
        extra = ' (+✨)'
    elif eff == 'bonus_1':
        p['punkte'] += 1
        extra = ' (+1★)'
    elif eff == 'klau' and hand_summe(p) < BEUTEL:
        gegner = [q for k, q in s['spieler'].items() if k != pid and hand_summe(q) > 0]
        if gegner:
            ziel_p = max(gegner, key=lambda q: q['punkte'])
            verfuegbar = [z for z, m in ziel_p['hand'].items() if m > 0]
            if verfuegbar:
                klau_z = random.choice(verfuegbar)
                ziel_p['hand'][klau_z] -= 1
                p['hand'][klau_z] += 1
                extra = ' (stiehlt %s von %s)' % (ZUTAT_INFO[klau_z]['icon'], ziel_p['name'])
    _log(s, '⚗️ %s braut „%s“ (+%d Pkt.)%s!' % (p['name'], rez['name'], rez['punkte'], extra))
    _naechster_zug(s, jetzt)
    return True, 'Elixier gebraut!'


def _aktion_transmutieren(s, pid, z_abgabe, z_wunsch, jetzt):
    p = s['spieler'][pid]
    if z_abgabe not in ZUTATEN or z_wunsch not in ZUTATEN or z_abgabe == z_wunsch:
        return False, 'Ungültige Transmutation.'
    if p['hand'].get(z_abgabe, 0) < 2:
        return False, 'Du brauchst 2 gleiche Zutaten zum Transmutieren.'
    p['hand'][z_abgabe] -= 2
    p['hand'][z_wunsch] += 1
    _log(s, '🔮 %s transmutiert 2× %s zu 1× %s.' % (p['name'], ZUTAT_INFO[z_abgabe]['icon'], ZUTAT_INFO[z_wunsch]['icon']))
    _naechster_zug(s, jetzt)
    return True, 'Transmutation erfolgreich!'


def _aktion_aussetzen(s, pid, jetzt):
    _log(s, '💤 %s setzt aus.' % s['spieler'][pid]['name'])
    _naechster_zug(s, jetzt)
    return True, 'Zug ausgesetzt.'


def _bot_zug(s, pid, jetzt):
    p = s['spieler'][pid]
    braubare = [r for r in s['rezepte_auslage'] if kann_brauen(p, r)]
    if braubare:
        braubare.sort(key=lambda r: r['punkte'], reverse=True)
        if _aktion_brauen(s, pid, braubare[0]['uid'], jetzt)[0]:
            return
    wunsch = {z: 0 for z in ZUTATEN}
    for r in s['rezepte_auslage']:
        for z, m in r['kosten'].items():
            wunsch[z] += max(0, m - p['hand'].get(z, 0)) * r['punkte']
    if hand_summe(p) <= BEUTEL - 2 and s['markt']:
        kandidaten = sorted(range(len(s['markt'])), key=lambda i: wunsch.get(s['markt'][i], 0), reverse=True)
        wahl, gesehen = [], set()
        for idx in kandidaten:
            z = s['markt'][idx]
            if z not in gesehen:
                gesehen.add(z)
                wahl.append(idx)
            if len(wahl) == 2:
                break
        if wahl and _aktion_sammeln(s, pid, wahl, jetzt)[0]:
            return
    for z in ZUTATEN:
        if p['hand'][z] >= 2:
            ziel_z = max(ZUTATEN, key=lambda k: wunsch[k] if k != z else -1)
            if _aktion_transmutieren(s, pid, z, ziel_z, jetzt)[0]:
                return
    if s['markt'] and hand_summe(p) < BEUTEL and _aktion_sammeln(s, pid, [0], jetzt)[0]:
        return
    _aktion_aussetzen(s, pid, jetzt)


def vorwaerts(s, jetzt):
    for pid in [k for k, p in s['spieler'].items() if not p['bot'] and jetzt - p['zuletzt'] > TIMEOUT]:
        entfernen(s, pid, jetzt)
    if not any(not p['bot'] for p in s['spieler'].values()):
        s.clear()
        s.update(neu())
        return
    if s['status'] == 'start' and jetzt >= s['start']:
        s['status'] = 'laeuft'
        s['zug_start'] = jetzt
        s['bot_timer'] = jetzt + 1.5
        _log(s, '✨ Die Kessel brodeln! Ziel: %d Siegpunkte.' % _ziel_punkte())
    if s['status'] == 'laeuft':
        if len(s['reihenfolge']) < 2:
            s['status'] = 'ende'
            s['sieger'] = s['spieler'][s['reihenfolge'][0]]['name'] if s['reihenfolge'] and s['reihenfolge'][0] in s['spieler'] else ''
            _log(s, 'Spiel beendet – zu wenige Alchemisten am Tisch.')
            return
        s['am_zug'] = min(s['am_zug'], len(s['reihenfolge']) - 1)
        akt_pid = s['reihenfolge'][s['am_zug']]
        akt_p = s['spieler'].get(akt_pid)
        if not akt_p:
            entfernen(s, akt_pid, jetzt)
            return
        if akt_p['bot']:
            if jetzt >= s['bot_timer']:
                _bot_zug(s, akt_pid, jetzt)
        else:
            zz = _zug_zeit()
            if zz > 0 and jetzt - s['zug_start'] >= zz:
                _log(s, '⏳ Zeit abgelaufen für %s!' % akt_p['name'])
                if s['markt'] and hand_summe(akt_p) < BEUTEL:
                    _aktion_sammeln(s, akt_pid, [0], jetzt)
                else:
                    _aktion_aussetzen(s, akt_pid, jetzt)


def sicht(s, jetzt):
    laeuft = s['status'] == 'laeuft' and bool(s['reihenfolge'])
    akt_pid = s['reihenfolge'][min(s['am_zug'], len(s['reihenfolge']) - 1)] if laeuft else ''
    ordnung = [k for k in s['reihenfolge'] if k in s['spieler']] + [k for k in s['spieler'] if k not in s['reihenfolge']]
    spieler_liste = []
    for pid in ordnung:
        p = s['spieler'][pid]
        spieler_liste.append({'pid': pid, 'name': p['name'], 'bot': p['bot'], 'punkte': p['punkte'], 'gebraut': p['gebraut'], 'hand': dict(p['hand']),
                              'hand_total': hand_summe(p), 'dran': pid == akt_pid})
    zz = _zug_zeit()
    rest = max(0.0, zz - (jetzt - s['zug_start'])) if (laeuft and zz > 0) else 0
    n = max(1, len(s['reihenfolge']))
    return {'status': s['status'], 'spieler': spieler_liste, 'am_zug_pid': akt_pid, 'markt': list(s['markt']), 'auslage': list(s['rezepte_auslage']),
            'zutaten': ZUTAT_INFO, 'zutaten_keys': ZUTATEN, 'ziel_punkte': _ziel_punkte(), 'zug_rest': round(rest, 1), 'zug_limit': zz,
            'countdown': round(max(0.0, s['start'] - jetzt), 1) if s['status'] == 'start' else 0, 'sieger': s['sieger'], 'runde': s['runde'],
            'zuege': s['zuege'], 'zug_runde': s['zuege'] // n + 1, 'schluss': s['schluss'], 'beutel': BEUTEL, 'platz': MAX_SPIELER - len(s['spieler']),
            'log': list(s['log'])}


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

    def ist_dran(pid):
        return S['status'] == 'laeuft' and bool(S['reihenfolge']) and S['reihenfolge'][min(S['am_zug'], len(S['reihenfolge']) - 1)] == pid

    def beitreten(d):
        name = sauberer_name(d.get('name'), 'Alchemist')
        with _lock:
            takt()
            if S['status'] in ('start', 'laeuft'):
                return ({'error': 'Das Duell läuft bereits – schau zu und steig in der nächsten Runde ein!'}, 409)
            if len(S['spieler']) >= MAX_SPIELER:
                return ({'error': 'Der Alchemietisch ist voll (max. %d Spieler).' % MAX_SPIELER}, 409)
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
            r = sicht(S, jetzt)
            r['ich_pid'] = pid
            siege = _api.get('siege', {}) or {}
            r['rang'] = sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []
            return r

    def zustand(req):
        with _lock:
            jetzt = takt()
            r = sicht(S, jetzt)
            siege = _api.get('siege', {}) or {}
            r['rang'] = sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []
            return r

    def start(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] not in ('wartet', 'ende'):
                return {'ok': False}
            if len(S['spieler']) < 2:
                S['spieler']['b%d' % random.getrandbits(24)] = neuer_spieler(BOT_NAMEN[0], True)
            _runde_starten(S, jetzt)
            return {'ok': True}

    def computer(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            takt()
            if S['status'] not in ('wartet', 'ende'):
                return ({'error': 'Computer-Gegner können nur vor dem Start dazukommen.'}, 409)
            bots = [k for k, q in S['spieler'].items() if q['bot']]
            if len(bots) >= MAX_BOTS or len(S['spieler']) >= MAX_SPIELER:
                return ({'error': 'Der Tisch ist bereits voll (max. %d Spieler).' % MAX_SPIELER}, 409)
            frei = [n for n in BOT_NAMEN if n not in [q['name'] for q in S['spieler'].values()]]
            name = frei[0] if frei else 'Alchemie-Bot %d' % (len(bots) + 1)
            S['spieler']['b%d' % random.getrandbits(24)] = neuer_spieler(name, True)
            return {'ok': True}

    def aktion(fn):
        def run(d):
            with _lock:
                pid, p = spieler_von(d)
                if p is None:
                    return ({'error': 'weg'}, 403)
                p['zuletzt'] = time.time()
                jetzt = takt()
                if not ist_dran(pid):
                    return ({'error': 'Du bist gerade nicht am Zug.'}, 409)
                ok, msg = fn(pid, d, jetzt)
                return {'ok': ok, 'error': '' if ok else msg}
        return run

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
            menschen = [q['name'] for q in S['spieler'].values() if not q['bot']]
            if S['status'] in ('start', 'laeuft') and menschen:
                top = max(S['spieler'].values(), key=lambda q: q['punkte'])
                return {'icon': '⚗️', 'text': 'Alchemie-Duell läuft', 'sub': '%d Spieler · %s führt (%d Pkt.)' % (len(S['spieler']), top['name'], top['punkte'])}
            if menschen:
                return {'icon': '⚗️', 'text': 'Alchemie: %s wartet' % menschen[0][:16], 'sub': 'Mitspielen: Alchemie-Duell öffnen'}
        siege = _api.get('siege', {}) or {}
        if isinstance(siege, dict) and siege:
            top = max(siege.items(), key=lambda kv: kv[1])
            return {'icon': '⚗️', 'text': 'Alchemie-Duell', 'sub': 'Großmeister: %s (%d Siege)' % top}
        return {'icon': '⚗️', 'text': 'Alchemie-Duell', 'sub': '2–4 Spieler · 15–20 Min.'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('start', nur_post(start))
    api.route('computer', nur_post(computer))
    api.route('sammeln', nur_post(aktion(lambda pid, d, j: _aktion_sammeln(S, pid, d.get('indizes', []), j))))
    api.route('brauen', nur_post(aktion(lambda pid, d, j: _aktion_brauen(S, pid, str(d.get('uid', '')), j))))
    api.route('transmutieren', nur_post(aktion(lambda pid, d, j: _aktion_transmutieren(S, pid, d.get('abgabe', ''), d.get('wunsch', ''), j))))
    api.route('aussetzen', nur_post(aktion(lambda pid, d, j: _aktion_aussetzen(S, pid, j))))
    api.route('verlassen', nur_post(verlassen))
    api.route('siege', lambda req: _api.get('siege', {}) or {})
    api.widget('Alchemie-Duell', widget, ttl=5, icon='⚗️')


def on_load():
    pass


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Alchemie-Duell</title>
<style>
:root{--bg:#161124;--ink:#161124;--panel:#221b38;--card:#2d244a;--gold:#ffc83d;--acc:#b388ff;--mut:#c9bfe6;--ok:#7dffa0;--bad:#ff8f8f}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.3vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif}
#app{height:100dvh;display:grid;grid-template-rows:auto auto minmax(0,1fr) auto auto auto;gap:.4em;padding:.4em .6em}
#kopf{display:flex;justify-content:space-between;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.4em;color:var(--gold);letter-spacing:.05em}
#info{color:var(--mut);text-align:right}
#banner{display:none;text-align:center;font-weight:800;background:#7a3d12;color:#ffe2b8;border-radius:.7em;padding:.15em .6em}
#spieler{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.4em}
.sp{background:var(--panel);border-radius:.8em;padding:.3em .5em;border:.15em solid transparent;min-width:0}
.sp.dran{border-color:var(--gold);background:var(--card)}
.sp.ich .nm{color:var(--gold)}
.sp .nm{font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sp .pk{float:right;color:var(--gold);font-weight:900}
.sp .hd{display:flex;flex-wrap:wrap;gap:.1em .5em;font-size:.85em;min-height:1.2em;color:var(--mut)}
.sp .hd b{color:#fff}
#haupt{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:.6em;min-height:0}
#haupt h3{font-size:.9em;color:var(--mut);margin-bottom:.2em}
#links,#rechts{background:var(--panel);border-radius:.9em;padding:.4em .6em;min-height:0;overflow:auto}
#markt{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.4em}
.mz{background:var(--card);border-radius:.8em;border:.18em solid transparent;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:.4em 0;cursor:pointer;min-height:3.6em}
.mz i{font-style:normal;font-size:1.9em;line-height:1}
.mz small{font-size:.7em;color:var(--mut)}
.mz.sel{border-color:var(--gold);background:#4a3a78;transform:translateY(-.15em)}
.mz.f,.rz.f{box-shadow:0 0 0 .2em var(--acc)}
#auslage{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.4em}
.rz{background:var(--card);border-radius:.8em;padding:.35em .5em;border:.18em solid transparent;cursor:pointer;display:flex;flex-direction:column;gap:.1em;min-width:0}
.rz .t{display:flex;justify-content:space-between;gap:.4em;font-weight:800}
.rz .t span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rz .t b{color:var(--gold);flex:none}
.rz .k{display:flex;flex-wrap:wrap;gap:.1em .5em;font-size:.95em}
.rz .k s{text-decoration:none;color:#7f759e}
.rz .k s.ok{color:var(--ok);font-weight:800}
.rz .e{font-size:.72em;color:var(--mut)}
.rz.geht{border-color:#3d8a55;background:#2b3a4a}
#msg{font-weight:800;color:var(--gold);min-height:1.4em;text-align:center}
#log{font-size:.8em;color:var(--mut);text-align:center;min-height:1.3em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#tasten{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;align-items:center;min-height:2.4em}
button.b,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button.b{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #0a0518}
button.b.f,#nm.f{outline:none;border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
button.b:disabled{opacity:.4}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#7d8db0}
#ueber{position:fixed;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;gap:.5em;background:rgba(14,9,26,.95);padding:1em;text-align:center;overflow:auto;z-index:3}
#ueber h2{font-size:1.8em;color:var(--gold)}
#ueber .txt{color:var(--mut);max-width:36em}
#ueber .z{display:flex;gap:.6em;text-align:left;background:var(--panel);border-radius:.6em;padding:.25em .9em;width:min(100%,26em);font-weight:800}
#ueber .z span{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#ueber .z b{color:var(--gold)}
#ueber .gold{outline:.15em solid var(--gold)}
#ueber .gross{font-size:3em;font-weight:900;color:var(--gold)}
#modal{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,5,24,.88);text-align:center;padding:1em;z-index:5;overflow:auto}
#modal>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #0a0518;max-width:30em}
#modal h2{margin-bottom:.3em}
#modal p{font-size:.8em;margin-bottom:.4em;color:#443a66}
#modal button{display:block;margin:.4em auto;min-width:13em}
#modal .zr{display:flex;gap:.4em;justify-content:center;flex-wrap:wrap}
#modal .zr button{min-width:0;margin:.2em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
@media (min-aspect-ratio:1/1){.mz{min-height:6em}.mz i{font-size:2.8em}.mz small{font-size:.85em}.rz{padding:.6em .7em;gap:.3em}.rz .k{font-size:1.15em}.rz .e{font-size:.85em}#markt,#auslage{gap:.6em}.sp{padding:.45em .7em}}
@media (max-aspect-ratio:1/1){
#spieler{grid-template-columns:repeat(2,minmax(0,1fr))}
#haupt{grid-template-columns:minmax(0,1fr);overflow:auto;align-content:start}
#links,#rechts{overflow:visible}
.mz{min-height:3em}}
</style></head><body>
<div id="app">
<div id="kopf"><b>⚗️ ALCHEMIE-DUELL</b><span id="info"></span></div>
<div id="banner"></div>
<div id="spieler"></div>
<div id="haupt"><section id="links"><h3>Zutaten-Markt</h3><div id="markt"></div></section><section id="rechts"><h3>Rezepte</h3><div id="auslage"></div></section></div>
<div id="msg"></div>
<div id="log"></div>
<div id="tasten"></div>
</div>
<div id="ueber"></div>
<div id="modal"><div><h2 id="mt"></h2><p id="mp"></p><span id="mb"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
let me=null,st=null,sel=[],cur={a:0,c:0},mod=null,mi=0,busy=false,toastT=0,sigs={},selKey='',zuletztZug=-1;
try{me=JSON.parse(sessionStorage.getItem('alchemie.me')||'null')}catch(e){}
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2600)}
function esc(t){return String(t).replace(/[&<>"'`]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]))}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.1,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function pingTon(){ton(880,.07,0,'sine',.08);ton(1175,.1,.08,'sine',.08)}
function sammelTon(){ton(520,.08,0,'triangle',.12);ton(700,.1,.07,'triangle',.12)}
function brauTon(){[392,523,659,784].forEach((f,i)=>ton(f,.16,i*.08,'triangle',.14))}
function wandelTon(){ton(300,.2,0,'sine',.12);ton(600,.25,.12,'sine',.12)}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function ichSp(){return st&&me?st.spieler.find(p=>p.pid===me.pid)||null:null}
function meinZug(){const p=ichSp();return !!(p&&p.dran&&st.status==='laeuft')}
function gleich(){return sel.length===2&&st.markt[sel[0]]===st.markt[sel[1]]}
function sammelnOk(){const p=ichSp();return meinZug()&&sel.length>0&&sel.length<=2&&!gleich()&&p.hand_total+sel.length<=st.beutel}
function paare(){const p=ichSp();return p?st.zutaten_keys.filter(z=>p.hand[z]>=2):[]}
function brauOk(r){const p=ichSp();return !!p&&Object.keys(r.kosten).every(z=>(p.hand[z]||0)>=r.kosten[z])}
function items(a){
  if(!st)return [];
  if(a===0)return meinZug()?st.markt.map((z,i)=>i):[];
  if(a===1)return meinZug()?st.auslage.map((r,i)=>i):[];
  return buttons().map((b,i)=>i)}
function buttons(){
  const s=st?st.status:'wartet';
  if(!me)return (s==='wartet'||s==='ende')?[]:[{t:'Pause',a:()=>modal('menu')}];
  if(s==='wartet'||s==='ende')return [];
  if(s==='laeuft'){
    const l=[];
    if(meinZug()){
      l.push({t:sel.length?'Sammeln ('+sel.length+')':'Sammeln',a:sammeln,dis:!sammelnOk()});
      l.push({t:'Transmutieren',a:transOeffnen,dis:!paare().length});
      l.push({t:'Aussetzen',a:aussetzen})}
    l.push({t:'Pause',a:()=>modal('menu')});return l}
  return [{t:'Pause',a:()=>modal('menu')}]}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Alchemist';try{localStorage.setItem('alchemie.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('alchemie.me',JSON.stringify(r))}catch(e){}cur={a:2,c:0};poll(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;sel=[];sigs={};try{sessionStorage.removeItem('alchemie.me')}catch(e){}cur={a:2,c:0};draw()}
async function start(){const r=await post('start',auth());if(r.error==='weg')forget();else if(r.error)toast(r.error,4200);else poll(true)}
async function computer(){const r=await post('computer',auth());if(r.error&&r.error!=='weg')toast(r.error,3500);poll(true)}
async function aktion(name,body,ton1){
  if(busy)return;busy=true;const r=await post(name,auth(body));busy=false;
  if(r.error==='weg'){forget();return}
  if(r.error&&r.error!=='netz'){toast(r.error,3200);poll(true);return}
  if(r.ok===false){toast(r.error||'Das ging nicht.',3200);poll(true);return}
  if(ton1)ton1();sel=[];cur={a:2,c:0};poll(true)}
function sammeln(){if(!sammelnOk()){toast(gleich()?'Zwei Zutaten müssen verschieden sein.':'Erst Zutaten im Markt wählen.',2200);return}aktion('sammeln',{indizes:sel.slice()},sammelTon)}
function brauen(i){const r=st.auslage[i];if(!r)return;if(!meinZug())return;if(!brauOk(r)){toast('Dafür fehlen dir Zutaten.',2200);return}aktion('brauen',{uid:r.uid},brauTon)}
function aussetzen(){aktion('aussetzen',{},null)}
function transOeffnen(){if(!paare().length){toast('Du brauchst 2 gleiche Zutaten.',2200);return}modal('von')}
function modal(art,von){
  mod={art,von};mi=0;modDraw()}
function modZu(){mod=null;$('#modal').style.display='none';sigs.rest=null;draw()}
function zi(z){return st.zutaten[z].icon+' '+st.zutaten[z].name}
function modItems(){
  if(!mod)return [];
  if(mod.art==='von')return paare().map(z=>({t:zi(z),a:()=>modal('nach',z)})).concat([{t:'Abbrechen',a:modZu}]);
  if(mod.art==='nach')return st.zutaten_keys.filter(z=>z!==mod.von).map(z=>({t:zi(z),a:()=>{const v=mod.von;modZu();aktion('transmutieren',{abgabe:v,wunsch:z},wandelTon)}})).concat([{t:'Zurück',a:()=>modal('von')}]);
  const l=[{t:'Weiterspielen',a:modZu}];
  if(me)l.push({t:'Tisch verlassen',a:()=>{modZu();leave()}});
  l.push({t:'Beenden',a:closeGame});return l}
function modDraw(){
  const l=modItems();mi=Math.max(0,Math.min(mi,l.length-1));
  const m=$('#modal');m.style.display='grid';
  $('#mt').textContent=mod.art==='von'?'Transmutieren':mod.art==='nach'?'Zu welcher Zutat?':'Pause';
  $('#mp').textContent=mod.art==='von'?'2 gleiche Zutaten abgeben. Welche?':mod.art==='nach'?'2× '+zi(mod.von)+' werden zu 1× …':'Sammeln: 1 oder 2 verschiedene Zutaten. Brauen: Rezept mit passenden Zutaten, Punkte und Effekt. Transmutieren: 2 gleiche zu 1 beliebigen anderen. Wer '+st.ziel_punkte+' Punkte erreicht, löst die letzte Runde aus. Beutel: höchstens '+st.beutel+' Zutaten.';
  const h=$('#mb');h.innerHTML='';
  const zr=mod.art!=='menu';
  const wrap=document.createElement('div');if(zr)wrap.className='zr';
  l.forEach((x,i)=>{const b=document.createElement('button');b.className='b'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;x.a()};wrap.appendChild(b)});
  h.appendChild(wrap)}
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
function move(da,dc){
  if(da){let a=cur.a;for(let k=0;k<3;k++){a+=da;if(a<0||a>2){a=cur.a;break}if(items(a).length)break}cur.a=a}
  const n=items(cur.a).length;
  if(dc){if(cur.a===0){const w=3;if(dc===-1||dc===1)cur.c+=dc}cur.c=Math.max(0,Math.min(Math.max(0,n-1),cur.c))}
  cur.c=Math.max(0,Math.min(Math.max(0,n-1),cur.c));sigs.markt=sigs.ausl=sigs.tasten=null;draw()}
function vertikal(d){
  if(cur.a===0&&items(0).length){const n=items(0).length;const c=cur.c+d*3;if(c>=0&&c<n){cur.c=c;sigs.markt=null;draw();return}}
  move(d,0)}
function act(){
  const n=items(cur.a).length;if(!n)return;cur.c=Math.min(cur.c,n-1);
  if(cur.a===0){const i=cur.c;toggleMarkt(i);return}
  if(cur.a===1){brauen(cur.c);return}
  const b=buttons()[cur.c];if(!b)return;if(b.input){$('#nm').focus();return}if(!b.dis)b.a();else if(b.t.indexOf('Sammeln')===0)sammeln()}
function toggleMarkt(i){
  if(!meinZug())return;
  const k=sel.indexOf(i);
  if(k>=0)sel.splice(k,1);else{if(sel.length>=2)sel.shift();sel.push(i)}
  sigs.markt=sigs.tasten=null;draw()}
const EMB=window.parent!==window;
window.msBack=function(){if(mod){if(me)post('verlassen',auth());return false}modal('menu');return true};
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const inp=document.activeElement&&document.activeElement.tagName==='INPUT';
  if(inp){if(k==='Enter'){e.preventDefault();document.activeElement.blur();join()}else if(k==='ArrowDown'||k==='ArrowUp'||k==='Escape'){e.preventDefault();document.activeElement.blur();sigs.tasten=null;draw()}return}
  if(mod){
    if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();mi=Math.min(modItems().length-1,mi+1);modDraw()}
    else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();mi=Math.max(0,mi-1);modDraw()}
    else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();const x=modItems()[mi];if(x)x.a()}
    else if(back){e.preventDefault();if(mod.art==='nach')modal('von');else modZu()}
    return}
  const u=$('#ueber');
  if(u.style.display==='flex'){
    if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();cur.c=Math.min(Math.max(0,ueberBtns().length-1),cur.c+1);sigs.ueber=null;draw()}
    else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();cur.c=Math.max(0,cur.c-1);sigs.ueber=null;draw()}
    else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();const b=ueberBtns()[Math.min(cur.c,ueberBtns().length-1)];if(b&&b.input)$('#nm').focus();else if(b)b.a()}
    else if(back){e.preventDefault();modal('menu')}
    return}
  if(k==='ArrowUp'){e.preventDefault();vertikal(-1)}else if(k==='ArrowDown'){e.preventDefault();vertikal(1)}
  else if(k==='ArrowLeft'){e.preventDefault();move(0,-1)}else if(k==='ArrowRight'){e.preventDefault();move(0,1)}
  else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();act()}
  else if(back){e.preventDefault();modal('menu')}});
$('#markt').addEventListener('click',e=>{const t=e.target.closest('[data-m]');if(!t)return;if(!meinZug()){toast(me?'Du bist nicht am Zug.':'Du schaust nur zu.',1800);return}cur={a:0,c:+t.dataset.m};toggleMarkt(+t.dataset.m)});
$('#auslage').addEventListener('click',e=>{const t=e.target.closest('[data-r]');if(!t)return;if(!meinZug()){toast(me?'Du bist nicht am Zug.':'Du schaust nur zu.',1800);return}cur={a:1,c:+t.dataset.r};brauen(+t.dataset.r)});
$('#tasten').addEventListener('click',e=>{const t=e.target.closest('[data-i]');if(!t)return;const b=buttons()[+t.dataset.i];if(!b||b.input)return;cur={a:2,c:+t.dataset.i};if(!b.dis)b.a();else if(b.t.indexOf('Sammeln')===0)sammeln()});
$('#ueber').addEventListener('click',e=>{const t=e.target.closest('[data-u]');if(!t)return;const b=ueberBtns()[+t.dataset.u];if(!b||b.input)return;cur.c=+t.dataset.u;b.a()});
function ueberBtns(){
  if(!st)return [];
  const s=st.status;
  if(s==='wartet'||s==='ende'){
    if(!me)return st.platz>0?[{t:'nm',input:true},{t:'Mitspielen',a:join},{t:'Pause',a:()=>modal('menu')}]:[{t:'Pause',a:()=>modal('menu')}];
    const l=[{t:s==='ende'?'Nochmal':'Duell starten',a:start,dis:st.spieler.length<2&&false}];
    if(st.spieler.length<st.max_spieler)l.push({t:'Computer-Gegner dazu',a:computer});
    l.push({t:'Tisch verlassen',a:leave});l.push({t:'Pause',a:()=>modal('menu')});return l}
  return []}
function handHtml(p){return st.zutaten_keys.filter(z=>p.hand[z]>0).map(z=>'<span>'+st.zutaten[z].icon+'<b>'+p.hand[z]+'</b></span>').join('')||'<span>leer</span>'}
function spielerHtml(){
  return st.spieler.map(p=>'<div class="sp'+(p.dran?' dran':'')+(me&&p.pid===me.pid?' ich':'')+'"><span class="pk">'+p.punkte+' ★</span><div class="nm">'+(p.bot?'🤖 ':'')+esc(p.name)+'</div><div class="hd">'+handHtml(p)+'<span>('+p.hand_total+'/'+st.beutel+')</span></div></div>').join('')}
function marktHtml(){
  const n=items(0),f=cur.a===0&&n.length?Math.min(cur.c,n.length-1):-1;
  return st.markt.map((z,i)=>'<div class="mz'+(sel.indexOf(i)>=0?' sel':'')+(f===i?' f':'')+'" data-m="'+i+'" style="color:'+st.zutaten[z].farbe+'"><i>'+st.zutaten[z].icon+'</i><small>'+st.zutaten[z].name+'</small></div>').join('')}
function auslageHtml(){
  const n=items(1),f=cur.a===1&&n.length?Math.min(cur.c,n.length-1):-1,p=ichSp();
  return st.auslage.map((r,i)=>{
    const k=Object.keys(r.kosten).map(z=>{const h=p?(p.hand[z]||0):0;return '<s class="'+(h>=r.kosten[z]?'ok':'')+'">'+r.kosten[z]+'×'+st.zutaten[z].icon+'</s>'}).join('');
    return '<div class="rz'+(p&&brauOk(r)?' geht':'')+(f===i?' f':'')+'" data-r="'+i+'"><div class="t"><span>'+esc(r.name)+'</span><b>'+r.punkte+' ★</b></div><div class="k">'+k+'</div><div class="e">'+esc(r.effekt_text)+'</div></div>'}).join('')}
function ueberHtml(){
  const s=st.status;
  if(s==='start')return '<h2>⚗️ Die Kessel werden entzündet …</h2><div class="gross">'+Math.max(1,Math.ceil(st.countdown))+'</div><div class="txt">Ziel: '+st.ziel_punkte+' Siegpunkte</div>';
  if(s==='wartet'){
    let h='<h2>⚗️ Alchemie-Duell</h2><div class="txt">2 bis 4 Alchemisten sammeln Zutaten, brauen Elixiere und sammeln Punkte. Wer '+st.ziel_punkte+' Punkte erreicht, löst die letzte Runde aus, danach gewinnt der Beste.</div>';
    h+=st.spieler.map(p=>'<div class="z"><span>'+(p.bot?'🤖 ':'')+esc(p.name)+'</span></div>').join('')||'<div class="txt">noch niemand am Tisch</div>';
    if(st.rang&&st.rang.length)h+='<div class="txt">Großmeister: '+st.rang.map(x=>esc(x[0])+' ('+x[1]+')').join(' · ')+'</div>';
    if(!me)h+='<div class="txt">'+(st.platz>0?'Noch '+st.platz+' Plätze frei':'Der Tisch ist voll')+'</div>';
    return h+'<div id="ub"></div>'}
  if(s==='ende'){
    const l=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte||b.gebraut-a.gebraut);
    let h='<h2>🏆 '+esc(st.sieger||'Unentschieden')+'</h2><div class="txt">gewinnt das Alchemie-Duell</div>';
    h+=l.map((p,i)=>'<div class="z'+(st.sieger.split(' & ').indexOf(p.name)>=0?' gold':'')+'"><b>'+(['🥇','🥈','🥉'][i]||(i+1)+'.')+'</b><span>'+esc(p.name)+'</span><b>'+p.punkte+' ★</b><span style="flex:none;color:var(--mut)">'+p.gebraut+' Elixiere</span></div>').join('');
    return h+'<div id="ub"></div>'}
  return ''}
function msgText(){
  if(st.status!=='laeuft')return '';
  const p=ichSp(),dr=st.spieler.find(x=>x.pid===st.am_zug_pid);
  const z=st.zug_limit>0?' · ⏳ '+Math.ceil(st.zug_rest)+' s':'';
  if(p&&p.dran){if(sel.length&&gleich())return 'Zwei gleiche Zutaten gehen nicht – wähle verschiedene.';return 'Du bist dran: Zutaten wählen, Rezept brauen oder transmutieren'+z}
  return dr?(me?'':'👀 ')+esc(dr.name)+' ist am Zug …'+z:''}
function draw(){
  if(!st)return;
  const s=st.status,typing=document.activeElement&&document.activeElement.id==='nm';
  const key=st.zuege+'|'+st.markt.join('')+'|'+s;
  if(key!==selKey){selKey=key;sel=[];sigs={}}
  if(!meinZug()&&sel.length)sel=[];
  let info='';
  if(s==='laeuft')info='Runde '+st.zug_runde+' · Ziel '+st.ziel_punkte+' ★';else if(s==='ende')info='Duell vorbei';else if(s==='start')info='Gleich geht es los';else info=me?(st.spieler.length<2?'Warte auf Mitspieler …':'Alles bereit'):'Zuschauer';
  $('#info').textContent=info;
  const b=$('#banner');b.style.display=st.schluss&&s==='laeuft'?'block':'none';if(st.schluss)b.textContent='🏁 Letzte Runde! Das Ziel ist erreicht – alle spielen noch zu Ende.';
  const nav=items(cur.a);if(!nav.length&&cur.a<2){cur.a=2;cur.c=0}
  cur.c=Math.max(0,Math.min(cur.c,Math.max(0,items(cur.a).length-1)));
  const g=(k,v,f)=>{if(sigs[k]!==v){sigs[k]=v;f()}};
  const eigen=ichSp();
  g('sp',JSON.stringify([st.spieler,me&&me.pid]),()=>{$('#spieler').innerHTML=spielerHtml()});
  g('markt',JSON.stringify([st.markt,sel,cur.a===0?cur.c:-1,meinZug()]),()=>{$('#markt').innerHTML=marktHtml()});
  g('ausl',JSON.stringify([st.auslage,eigen&&eigen.hand,cur.a===1?cur.c:-1,meinZug()]),()=>{$('#auslage').innerHTML=auslageHtml()});
  $('#msg').innerHTML=msgText();
  $('#log').textContent=st.log.length?st.log[st.log.length-1]:'';
  const ub=ueberBtns();const uh=ueberHtml();
  const bl=buttons();
  const ueberOffen=!!uh;
  g('ueber',JSON.stringify([uh,ub.map(x=>[x.t,!!x.dis]),cur.a===3?cur.c:cur.c,!!me,ueberOffen,Math.ceil(st.countdown)]),()=>{
    if(typing)return;
    const u=$('#ueber');u.style.display=uh?'flex':'none';
    if(!uh){u.innerHTML='';return}
    u.innerHTML=uh;const box=$('#ub');
    if(box){box.style.cssText='display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;margin-top:.4em';
      box.innerHTML=ub.map((x,i)=>x.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur.c===i?'f':'')+'">':'<button class="b'+(cur.c===i?' f':'')+'" data-u="'+i+'"'+(x.dis?' disabled':'')+'>'+x.t+'</button>').join('');
      const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('alchemie.nm')||localStorage.getItem('alchemie.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('alchemie.nm',nm.value)}catch(e){}}}}});
  if(ueberOffen){$('#tasten').innerHTML='';sigs.tasten=null}
  else g('tasten',JSON.stringify([bl.map(x=>[x.t,!!x.dis]),cur.a===2?cur.c:-1]),()=>{
    $('#tasten').innerHTML=bl.map((x,i)=>x.input?'':'<button class="b'+(cur.a===2&&cur.c===i?' f':'')+'" data-i="'+i+'"'+(x.dis&&x.t.indexOf('Sammeln')!==0?' disabled':'')+(x.dis?' style="opacity:.5"':'')+'>'+x.t+'</button>').join('')});
  if(mod&&st)modDraw()}
function ereignisse(prev,r){
  if(!prev)return;
  const ich=me?r.spieler.find(p=>p.pid===me.pid):null,vor=me?prev.spieler.find(p=>p.pid===me.pid):null;
  if(r.status==='laeuft'&&prev.zuege!==r.zuege&&!(ich&&ich.dran)){ton(300,.08,0,'triangle',.1)}
  if(ich&&ich.dran&&!(vor&&vor.dran)&&r.status==='laeuft'){pingTon();try{navigator.vibrate&&navigator.vibrate(120)}catch(e){}}
  if(r.status==='ende'&&prev.status!=='ende')fanfare()}
async function poll(once){
  try{let r;if(me){r=await post('tick',auth());if(r.error==='weg'){forget();r=null}}
    if(!r||!r.status){const x=await fetch('zustand');r=await x.json()}
    if(r&&r.status){
      const neuerZug=r.spieler.find(p=>p.dran&&me&&p.pid===me.pid);
      ereignisse(st,r);
      if(st&&st.status!==r.status){sigs={};cur={a:2,c:0}}
      if(neuerZug&&!(st&&st.spieler.some(p=>p.dran&&me&&p.pid===me.pid))){cur={a:0,c:0}}
      st=r;st.max_spieler=4}}catch(e){}
  draw();if(!once)setTimeout(poll,me?600:900)}
window.AL={state:()=>({me,st,sel,cur,mod})};
poll();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>
"""
