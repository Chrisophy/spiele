# -*- coding: utf-8 -*-
# Scoutbuzzer
# IT('s) Possible 
# 2026.12.09
import random
import threading
import time

EXT_ID = 'scoutbuzzer'
EXT_GUEST = True
EXT_NAME = 'Scoutbuzzer'
EXT_DESCRIPTION = 'Buzzer-Abend wie früher, zwei Spielarten: Film-Quiz (Fernseher zeigt Fragen, Handys sind Farbtasten, auch mit Computer-Mitspielern) und Moderator-Modus (ein Gerät stellt die Fragen und vergibt Punkte, wer zuerst buzzert, darf antworten). Bis zu 10 Spieler.'
EXT_LINKS = [('Scoutbuzzer öffnen', 'index')]
EXT_SETTINGS = [
    {'key': 'anzahl', 'label': 'Fragen pro Runde', 'type': 'number', 'default': 10, 'min': 3, 'max': 30},
    {'key': 'zeit', 'label': 'Sekunden pro Frage', 'type': 'number', 'default': 15, 'min': 5, 'max': 60},
    {'key': 'buzzer', 'label': 'Buzzer-Fragen (jede vierte Frage: Wer zuerst drückt, darf antworten)', 'type': 'bool', 'default': True},
    {'key': 'pause', 'label': 'Sekunden für die Auflösung', 'type': 'number', 'default': 6, 'min': 3, 'max': 15},
    {'key': 'f_richtig', 'label': 'Moderator-Modus: Punkte für eine richtige Antwort', 'type': 'number', 'default': 1, 'min': 1, 'max': 10},
    {'key': 'f_falsch', 'label': 'Moderator-Modus: Abzug bei falscher Antwort', 'type': 'number', 'default': 0, 'min': 0, 'max': 10},
    {'key': 'eigene', 'label': 'Eigene Fragen (eine pro Zeile)', 'type': 'textarea', 'default': '',
     'hint': 'Frage; richtige Antwort; falsch 1; falsch 2; falsch 3   - mindestens eine falsche Antwort.'},
    {'key': 'nur_eigene', 'label': 'Nur eigene Fragen', 'type': 'bool', 'default': False},
]

MAX_SPIELER = 10
WARTE_MS = 2000
MAX_BOTS = 3
TIMEOUT = 45.0
START_PAUSE = 3.0
ANTWORT_ZEIT = 8.0
BOT_KOENNEN = 0.6
BOT_NAMEN = ['Robo', 'Quiz-Bär', 'Eule Emma', 'Fuchs Felix']

FRAGEN = [
    ('Wer führte Regie bei „Der Pate“ (1972)?', 'Francis Ford Coppola', 'Martin Scorsese', 'Steven Spielberg', 'Brian De Palma'),
    ('In welchem Film sagt Darth Vader „Ich bin dein Vater“?', 'Das Imperium schlägt zurück', 'Eine neue Hoffnung', 'Die dunkle Bedrohung', 'Das Erwachen der Macht'),
    ('Wer führte Regie bei „Der weiße Hai“?', 'Steven Spielberg', 'George Lucas', 'James Cameron', 'Ridley Scott'),
    ('Wie viele Oscars gewann „Titanic“ (1997)?', '11', '7', '14', '5'),
    ('Wer spielt Captain Jack Sparrow in „Fluch der Karibik“?', 'Johnny Depp', 'Orlando Bloom', 'Brad Pitt', 'Geoffrey Rush'),
    ('Wie heißt der Junge mit der Blitznarbe?', 'Harry Potter', 'Percy Jackson', 'Frodo Beutlin', 'Peter Parker'),
    ('Welches Studio hat „Toy Story“ produziert?', 'Pixar', 'DreamWorks', 'Illumination', 'Studio Ghibli'),
    ('Wie viele Filme hat die Original-Trilogie „Der Herr der Ringe“?', '3', '2', '4', '5'),
    ('Wer spielt die Titelrolle in „Forrest Gump“?', 'Tom Hanks', 'Tom Cruise', 'Kevin Costner', 'Bill Murray'),
    ('Wer führte Regie bei „Pulp Fiction“?', 'Quentin Tarantino', 'Guy Ritchie', 'David Fincher', 'Robert Rodriguez'),
    ('Wie heißt die vergessliche blaue Fischdame in „Findet Nemo“?', 'Dorie', 'Marlin', 'Bruce', 'Gill'),
    ('Wer führte Regie bei „Inception“?', 'Christopher Nolan', 'Denis Villeneuve', 'Ridley Scott', 'Peter Jackson'),
    ('Welcher Schauspieler verkörpert Iron Man im Marvel-Universum?', 'Robert Downey Jr.', 'Chris Evans', 'Chris Hemsworth', 'Mark Ruffalo'),
    ('Wie heißt der graue Zauberer in „Der Herr der Ringe“?', 'Gandalf', 'Saruman', 'Dumbledore', 'Merlin'),
    ('Welches Tier ist Simba im „König der Löwen“?', 'Ein Löwe', 'Ein Tiger', 'Ein Gepard', 'Ein Leopard'),
    ('In welchem Film erlebt Bill Murray jeden Tag denselben Tag?', 'Und täglich grüßt das Murmeltier', 'Zurück in die Zukunft', 'Die Truman Show', 'Edge of Tomorrow'),
    ('In welchem Jahr kam der erste „Star Wars“-Film ins Kino?', '1977', '1969', '1983', '1991'),
    ('Welche Pille nimmt Neo in „Matrix“?', 'Die rote', 'Die blaue', 'Die grüne', 'Die weiße'),
    ('Wer führte Regie bei „Jurassic Park“ (1993)?', 'Steven Spielberg', 'Michael Crichton', 'Robert Zemeckis', 'Tim Burton'),
    ('Wie heißt der beste Freund von Harry Potter mit den roten Haaren?', 'Ron Weasley', 'Draco Malfoy', 'Neville Longbottom', 'Cedric Diggory'),
    ('Was will „E.T.“ am Ende?', 'Nach Hause telefonieren', 'Auf der Erde bleiben', 'Pizza essen', 'Den Präsidenten treffen'),
    ('In welchem Film singt Elsa „Lass jetzt los“?', 'Die Eiskönigin', 'Vaiana', 'Rapunzel', 'Die Schöne und das Biest'),
    ('Wer spielt die Hauptrolle in „Gladiator“ (2000)?', 'Russell Crowe', 'Mel Gibson', 'Brad Pitt', 'Gerard Butler'),
    ('Wer führte Regie bei „Psycho“?', 'Alfred Hitchcock', 'Stanley Kubrick', 'Orson Welles', 'Billy Wilder'),
    ('Wer führte Regie bei „Lola rennt“?', 'Tom Tykwer', 'Wim Wenders', 'Wolfgang Becker', 'Fatih Akin'),
    ('Wer führte Regie bei „Das Boot“?', 'Wolfgang Petersen', 'Roland Emmerich', 'Bernd Eichinger', 'Werner Herzog'),
    ('Wer führte Regie bei „Good Bye, Lenin!“?', 'Wolfgang Becker', 'Tom Tykwer', 'Dominik Graf', 'Caroline Link'),
    ('Welcher deutsche Film gewann 2007 den Auslands-Oscar?', 'Das Leben der Anderen', 'Die Fälscher', 'Nirgendwo in Afrika', 'Der Untergang'),
    ('Welches Auto ist die Zeitmaschine in „Zurück in die Zukunft“?', 'Ein DeLorean', 'Ein Ford Mustang', 'Ein Chevrolet Camaro', 'Ein Porsche 911'),
    ('Wer spielt Kevin in „Kevin - Allein zu Haus“?', 'Macaulay Culkin', 'Haley Joel Osment', 'Elijah Wood', 'Daniel Radcliffe'),
    ('Welchen Don spielt Marlon Brando in „Der Pate“?', 'Vito Corleone', 'Michael Corleone', 'Carlo Rizzi', 'Tom Hagen'),
    ('Wie heißt der Planet in „Avatar“ (2009)?', 'Pandora', 'Tatooine', 'Krypton', 'Arrakis'),
    ('Wie heißt die Heldin in „Die Schöne und das Biest“?', 'Belle', 'Aurora', 'Jasmin', 'Ariel'),
    ('Welche Sportart betreibt „Rocky“?', 'Boxen', 'Ringen', 'Eishockey', 'Football'),
    ('Wer drehte „Chihiros Reise ins Zauberland“?', 'Hayao Miyazaki', 'Makoto Shinkai', 'Mamoru Hosoda', 'Katsuhiro Otomo'),
    ('Wer spielte James Bond in „Casino Royale“ (2006)?', 'Daniel Craig', 'Pierce Brosnan', 'Roger Moore', 'Sean Connery'),
    ('Wer spielte in „Der Schuh des Manitu“ Abahachi und führte Regie?', 'Michael „Bully“ Herbig', 'Til Schweiger', 'Matthias Schweighöfer', 'Christian Ulmen'),
    ('Welches Ereignis steht im Mittelpunkt von „Das Wunder von Bern“?', 'Die Fußball-WM 1954', 'Der Mauerfall', 'Die Olympischen Spiele 1972', 'Die Wiedervereinigung'),
    ('Wer ist Schulleiter von Hogwarts in den ersten Harry-Potter-Filmen?', 'Albus Dumbledore', 'Gandalf', 'Severus Snape', 'Sirius Black'),
    ('Welcher Detektiv wohnt in der Baker Street 221B?', 'Sherlock Holmes', 'Hercule Poirot', 'Miss Marple', 'Philip Marlowe'),
]

FILM_WISSEN = [
('Der Pate','Francis Ford Coppola','Marlon Brando',1972,'Drama'),
('Der Pate II','Francis Ford Coppola','Al Pacino',1974,'Drama'),
('Apocalypse Now','Francis Ford Coppola','Martin Sheen',1979,'Kriegsfilm'),
('Taxi Driver','Martin Scorsese','Robert De Niro',1976,'Drama'),
('GoodFellas','Martin Scorsese','Ray Liotta',1990,'Krimi'),
('The Wolf of Wall Street','Martin Scorsese','Leonardo DiCaprio',2013,'Komödie'),
('Departed – Unter Feinden','Martin Scorsese','Leonardo DiCaprio',2006,'Thriller'),
('Pulp Fiction','Quentin Tarantino','John Travolta',1994,'Krimi'),
('Kill Bill','Quentin Tarantino','Uma Thurman',2003,'Action'),
('Django Unchained','Quentin Tarantino','Jamie Foxx',2012,'Western'),
('Inglourious Basterds','Quentin Tarantino','Christoph Waltz',2009,'Kriegsfilm'),
('Reservoir Dogs','Quentin Tarantino','Harvey Keitel',1992,'Krimi'),
('Der weiße Hai','Steven Spielberg','Roy Scheider',1975,'Thriller'),
('E.T. – Der Außerirdische','Steven Spielberg','Henry Thomas',1982,'Science-Fiction'),
('Schindlers Liste','Steven Spielberg','Liam Neeson',1993,'Drama'),
('Jurassic Park','Steven Spielberg','Sam Neill',1993,'Abenteuer'),
('Indiana Jones','Steven Spielberg','Harrison Ford',1981,'Abenteuer'),
('Der Soldat James Ryan','Steven Spielberg','Tom Hanks',1998,'Kriegsfilm'),
('Catch Me If You Can','Steven Spielberg','Leonardo DiCaprio',2002,'Krimi'),
('Zurück in die Zukunft','Robert Zemeckis','Michael J. Fox',1985,'Science-Fiction'),
('Forrest Gump','Robert Zemeckis','Tom Hanks',1994,'Drama'),
('Cast Away','Robert Zemeckis','Tom Hanks',2000,'Abenteuer'),
('Titanic','James Cameron','Leonardo DiCaprio',1997,'Drama'),
('Avatar – Aufbruch nach Pandora','James Cameron','Sam Worthington',2009,'Science-Fiction'),
('Terminator','James Cameron','Arnold Schwarzenegger',1984,'Science-Fiction'),
('Terminator 2','James Cameron','Arnold Schwarzenegger',1991,'Action'),
('Aliens – Die Rückkehr','James Cameron','Sigourney Weaver',1986,'Science-Fiction'),
('The Dark Knight','Christopher Nolan','Christian Bale',2008,'Action'),
('Inception','Christopher Nolan','Leonardo DiCaprio',2010,'Science-Fiction'),
('Interstellar','Christopher Nolan','Matthew McConaughey',2014,'Science-Fiction'),
('Oppenheimer','Christopher Nolan','Cillian Murphy',2023,'Drama'),
('Memento','Christopher Nolan','Guy Pearce',2000,'Thriller'),
('Dunkirk','Christopher Nolan','Fionn Whitehead',2017,'Kriegsfilm'),
('Gladiator','Ridley Scott','Russell Crowe',2000,'Action'),
('Alien','Ridley Scott','Sigourney Weaver',1979,'Science-Fiction'),
('Blade Runner','Ridley Scott','Harrison Ford',1982,'Science-Fiction'),
('Der Marsianer','Ridley Scott','Matt Damon',2015,'Science-Fiction'),
('Black Hawk Down','Ridley Scott','Josh Hartnett',2001,'Kriegsfilm'),
('Thelma & Louise','Ridley Scott','Geena Davis',1991,'Drama'),
('Mad Max','George Miller','Mel Gibson',1979,'Action'),
('Mad Max: Fury Road','George Miller','Tom Hardy',2015,'Action'),
('Matrix','Lana und Lilly Wachowski','Keanu Reeves',1999,'Science-Fiction'),
('Cloud Atlas','Lana und Lilly Wachowski','Tom Hanks',2012,'Science-Fiction'),
('V wie Vendetta','James McTeigue','Natalie Portman',2005,'Action'),
('Fight Club','David Fincher','Brad Pitt',1999,'Thriller'),
('Sieben','David Fincher','Morgan Freeman',1995,'Thriller'),
('The Social Network','David Fincher','Jesse Eisenberg',2010,'Drama'),
('Gone Girl','David Fincher','Ben Affleck',2014,'Thriller'),
('Zodiac','David Fincher','Jake Gyllenhaal',2007,'Krimi'),
('The Revenant','Alejandro González Iñárritu','Leonardo DiCaprio',2015,'Abenteuer'),
('Birdman','Alejandro González Iñárritu','Michael Keaton',2014,'Drama'),
('Babel','Alejandro González Iñárritu','Brad Pitt',2006,'Drama'),
('Gravity','Alfonso Cuarón','Sandra Bullock',2013,'Science-Fiction'),
('Harry Potter und der Stein der Weisen','Chris Columbus','Daniel Radcliffe',2001,'Fantasy'),
('Harry Potter und die Kammer des Schreckens','Chris Columbus','Daniel Radcliffe',2002,'Fantasy'),
('Harry Potter und der Gefangene von Askaban','Alfonso Cuarón','Daniel Radcliffe',2004,'Fantasy'),
('Harry Potter und der Feuerkelch','Mike Newell','Daniel Radcliffe',2005,'Fantasy'),
('Harry Potter und der Orden des Phönix','David Yates','Daniel Radcliffe',2007,'Fantasy'),
('Harry Potter und die Heiligtümer des Todes 2','David Yates','Daniel Radcliffe',2011,'Fantasy'),
('Der Herr der Ringe: Die Gefährten','Peter Jackson','Elijah Wood',2001,'Fantasy'),
('Der Herr der Ringe: Die zwei Türme','Peter Jackson','Elijah Wood',2002,'Fantasy'),
('Der Herr der Ringe: Die Rückkehr des Königs','Peter Jackson','Elijah Wood',2003,'Fantasy'),
('Der Hobbit: Eine unerwartete Reise','Peter Jackson','Martin Freeman',2012,'Fantasy'),
('King Kong','Peter Jackson','Naomi Watts',2005,'Abenteuer'),
('Braindead','Peter Jackson','Timothy Balme',1992,'Horror'),
('Fluch der Karibik','Gore Verbinski','Johnny Depp',2003,'Abenteuer'),
('Rango','Gore Verbinski','Johnny Depp',2011,'Animation'),
('The Ring','Gore Verbinski','Naomi Watts',2002,'Horror'),
('Pirates of the Caribbean 2','Gore Verbinski','Johnny Depp',2006,'Abenteuer'),
('Iron Man','Jon Favreau','Robert Downey Jr.',2008,'Action'),
('The Jungle Book','Jon Favreau','Neel Sethi',2016,'Abenteuer'),
('Avengers: Endgame','Anthony und Joe Russo','Robert Downey Jr.',2019,'Action'),
('Avengers: Infinity War','Anthony und Joe Russo','Robert Downey Jr.',2018,'Action'),
('Captain America: The Winter Soldier','Anthony und Joe Russo','Chris Evans',2014,'Action'),
('Guardians of the Galaxy','James Gunn','Chris Pratt',2014,'Science-Fiction'),
('The Suicide Squad','James Gunn','Margot Robbie',2021,'Action'),
('Superman','Richard Donner','Christopher Reeve',1978,'Action'),
('Batman','Tim Burton','Michael Keaton',1989,'Action'),
('Batman Begins','Christopher Nolan','Christian Bale',2005,'Action'),
('Joker','Todd Phillips','Joaquin Phoenix',2019,'Drama'),
('Wonder Woman','Patty Jenkins','Gal Gadot',2017,'Action'),
('Spider-Man','Sam Raimi','Tobey Maguire',2002,'Action'),
('Spider-Man: No Way Home','Jon Watts','Tom Holland',2021,'Action'),
('Deadpool','Tim Miller','Ryan Reynolds',2016,'Action'),
('Logan','James Mangold','Hugh Jackman',2017,'Action'),
('X-Men','Bryan Singer','Hugh Jackman',2000,'Science-Fiction'),
('The Sixth Sense','M. Night Shyamalan','Bruce Willis',1999,'Thriller'),
('Signs','M. Night Shyamalan','Mel Gibson',2002,'Science-Fiction'),
('The Village','M. Night Shyamalan','Bryce Dallas Howard',2004,'Thriller'),
('Unbreakable','M. Night Shyamalan','Bruce Willis',2000,'Thriller'),
('The Truman Show','Peter Weir','Jim Carrey',1998,'Drama'),
('Die Truman Show','Peter Weir','Jim Carrey',1998,'Drama'),
('Der Club der toten Dichter','Peter Weir','Robin Williams',1989,'Drama'),
('Rain Man','Barry Levinson','Dustin Hoffman',1988,'Drama'),
('Good Morning, Vietnam','Barry Levinson','Robin Williams',1987,'Komödie'),
('Mrs. Doubtfire','Chris Columbus','Robin Williams',1993,'Komödie'),
('Kevin – Allein zu Haus','Chris Columbus','Macaulay Culkin',1990,'Komödie'),
('Harry und Sally','Rob Reiner','Billy Crystal',1989,'Komödie'),
('Stand by Me','Rob Reiner','River Phoenix',1986,'Drama'),
('Eine Frage der Ehre','Rob Reiner','Tom Cruise',1992,'Drama'),
('Pretty Woman','Garry Marshall','Julia Roberts',1990,'Romanze'),
('Notting Hill','Roger Michell','Hugh Grant',1999,'Romanze'),
('Tatsächlich... Liebe','Richard Curtis','Hugh Grant',2003,'Romanze'),
('Vier Hochzeiten und ein Todesfall','Mike Newell','Hugh Grant',1994,'Komödie'),
('Bridget Jones – Schokolade zum Frühstück','Sharon Maguire','Renée Zellweger',2001,'Komödie'),
('Mamma Mia!','Phyllida Lloyd','Meryl Streep',2008,'Musical'),
('La La Land','Damien Chazelle','Ryan Gosling',2016,'Musical'),
('Whiplash','Damien Chazelle','Miles Teller',2014,'Drama'),
('The Greatest Showman','Michael Gracey','Hugh Jackman',2017,'Musical'),
('Bohemian Rhapsody','Bryan Singer','Rami Malek',2018,'Drama'),
('Elvis','Baz Luhrmann','Austin Butler',2022,'Drama'),
('Moulin Rouge!','Baz Luhrmann','Nicole Kidman',2001,'Musical'),
('Romeo + Julia','Baz Luhrmann','Leonardo DiCaprio',1996,'Romanze'),
('Der Schuh des Manitu','Michael Herbig','Michael Herbig',2001,'Komödie'),
('(T)Raumschiff Surprise','Michael Herbig','Michael Herbig',2004,'Komödie'),
('Keinohrhasen','Til Schweiger','Til Schweiger',2007,'Komödie'),
('Honig im Kopf','Til Schweiger','Dieter Hallervorden',2014,'Drama'),
('Fack ju Göhte','Bora Dagtekin','Elyas M Barek',2013,'Komödie'),
('Türkisch für Anfänger','Bora Dagtekin','Josefine Preuß',2012,'Komödie'),
('Das Leben der Anderen','Florian Henckel von Donnersmarck','Ulrich Mühe',2006,'Drama'),
('Der Untergang','Oliver Hirschbiegel','Bruno Ganz',2004,'Drama'),
('Lola rennt','Tom Tykwer','Franka Potente',1998,'Thriller'),
('Good Bye, Lenin!','Wolfgang Becker','Daniel Brühl',2003,'Komödie'),
('Das Boot','Wolfgang Petersen','Jürgen Prochnow',1981,'Kriegsfilm'),
('Die Welle','Dennis Gansel','Jürgen Vogel',2008,'Drama'),
('Who Am I – Kein System ist sicher','Baran bo Odar','Tom Schilling',2014,'Thriller'),
('Das Wunder von Bern','Sönke Wortmann','Louis Klamroth',2003,'Drama'),
('Metropolis','Fritz Lang','Brigitte Helm',1927,'Science-Fiction'),
('Nosferatu','F. W. Murnau','Max Schreck',1922,'Horror'),
('Das Cabinet des Dr. Caligari','Robert Wiene','Werner Krauss',1920,'Horror'),
('Die Feuerzangenbowle','Helmut Weiss','Heinz Rühmann',1944,'Komödie'),
('Pappa ante Portas','Vicco von Bülow','Loriot',1991,'Komödie'),
('Ödipussi','Vicco von Bülow','Loriot',1988,'Komödie'),
]

def _filmfragen():
    felder = [
        ('Wer führte bei „%s“ Regie?', 1),
        ('Wer spielt die Hauptrolle in „%s“?', 2),
        ('In welchem Jahr erschien „%s“?', 3),
        ('Welches Genre hat „%s“?', 4),
    ]
    pools = [
        sorted(set(x[1] for x in FILM_WISSEN)),
        sorted(set(x[2] for x in FILM_WISSEN)),
        sorted(set(str(x[3]) for x in FILM_WISSEN)),
        sorted(set(x[4] for x in FILM_WISSEN)),
    ]
    fragen = []
    for film in FILM_WISSEN:
        titel = film[0]
        for frage, feld in felder:
            richtig = str(film[feld])
            pool = [x for x in pools[feld - 1] if x != richtig]
            falsch = random.sample(pool, 3)
            fragen.append((frage % titel, richtig, falsch[0], falsch[1], falsch[2]))
    return fragen


FRAGEN.extend(_filmfragen())

_api = None
_lock = threading.RLock()
S = {}


def neu():
    return {'status': 'wartet', 'spieler': {}, 'fragen': [], 'i': -1, 'q': None, 'art': 'alle', 'frist': 0.0, 'bis': 0.0,
            'start': 0.0, 'dran': None, 'a_bis': 0.0, 'gezaehlt': True, 'zeit': 15.0, 'modus': 'quiz', 'host': None, 'f': None}


S.update(neu())


def eigene(text):
    out = []
    for line in str(text or '').splitlines():
        teile = [t.strip() for t in line.split(';')]
        if len(teile) < 3 or not all(teile[:3]):
            continue
        out.append(tuple(t[:160] for t in teile[:5] if t))
    return out


def runde(n, eig=(), nur_eigene=False, rnd=random):
    pool = list(eig) if (eig and nur_eigene) else list(FRAGEN) + list(eig)
    rnd.shuffle(pool)
    out = []
    for q in pool[:max(1, n)]:
        a = list(q[1:5])
        richtig = a[0]
        rnd.shuffle(a)
        out.append({'f': q[0], 'a': a, 'r': a.index(richtig)})
    return out


def neuer_spieler(name, bot=False):
    return {'name': name, 'token': '%016x' % random.getrandbits(64), 'bot': bot, 'punkte': 0, 'antwort': None, 't': 0.0,
            'versucht': False, 'delta': 0, 'wahl': None, 'zuletzt': time.time(), 'bot_at': None, 'bot_k': None}


def _zahl(key, default, lo, hi):
    try:
        return max(lo, min(hi, float(_api.get(key) or default))) if _api else float(default)
    except (TypeError, ValueError):
        return float(default)


def _buzzer_an():
    try:
        v = _api.get('buzzer') if _api else True
        return True if v is None else bool(v)
    except Exception:
        return True


def _sieg(name):
    try:
        d = _api.get('siege', {})
        d = d if isinstance(d, dict) else {}
        d[name] = int(d.get(name, 0)) + 1
        _api.set('siege', d)
    except Exception:
        pass


def alle_fertig(s):
    return all(p['antwort'] is not None for p in s['spieler'].values())


def aufloesen(s, jetzt, pause):
    q = s['q']
    zeit = s['zeit']
    if s['art'] == 'alle':
        for p in s['spieler'].values():
            if p['antwort'] is not None and p['antwort'] == q['r']:
                pts = 100 + int(round(100 * max(0.0, s['frist'] - p['t']) / zeit))
                p['punkte'] += pts
                p['delta'] = pts
    s['status'] = 'aufloesung'
    s['dran'] = None
    s['bis'] = jetzt + pause


def frage_beginnen(s, jetzt, zeit, buzzer_an):
    s['i'] += 1
    if s['i'] >= len(s['fragen']):
        s['status'] = 'ende'
        s['q'] = None
        s['gezaehlt'] = False
        return
    q = s['fragen'][s['i']]
    s['q'] = q
    s['zeit'] = zeit
    s['art'] = 'buzz' if (buzzer_an and s['i'] % 4 == 3) else 'alle'
    s['status'] = s['art']
    s['frist'] = jetzt + zeit
    s['dran'] = None
    for p in s['spieler'].values():
        p['antwort'] = None
        p['t'] = 0.0
        p['versucht'] = False
        p['delta'] = 0
        p['wahl'] = None
        if p['bot']:
            p['bot_at'] = jetzt + random.uniform(1.5, max(2.0, zeit * 0.7))
            falsch = [k for k in range(len(q['a'])) if k != q['r']]
            p['bot_k'] = q['r'] if random.random() < BOT_KOENNEN or not falsch else random.choice(falsch)


def buzzen(s, pid, jetzt):
    p = s['spieler'].get(pid)
    if p is None or s['status'] != 'buzz' or p['versucht'] or jetzt > s['frist']:
        return False
    s['dran'] = pid
    s['status'] = 'antwort'
    s['a_bis'] = jetzt + ANTWORT_ZEIT
    if p['bot']:
        p['bot_at'] = jetzt + random.uniform(1.0, 3.0)
    return True


def antworten(s, pid, k, jetzt, pause):
    p = s['spieler'].get(pid)
    q = s['q']
    if p is None or q is None:
        return 'nein'
    if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k < len(q['a']):
        return 'nein'
    if s['status'] == 'alle':
        if p['antwort'] is not None or jetzt > s['frist']:
            return 'nein'
        p['antwort'] = k
        p['wahl'] = k
        p['t'] = jetzt
        if alle_fertig(s):
            aufloesen(s, jetzt, pause)
        return 'ok'
    if s['status'] == 'antwort' and s['dran'] == pid:
        p['wahl'] = k
        p['versucht'] = True
        p['antwort'] = k
        if k == q['r']:
            p['punkte'] += 150
            p['delta'] += 150
            aufloesen(s, jetzt, pause)
            return 'richtig'
        abzug = min(50, p['punkte'])
        p['punkte'] -= abzug
        p['delta'] -= abzug
        s['dran'] = None
        if jetzt < s['frist'] and any(not x['versucht'] for x in s['spieler'].values()):
            s['status'] = 'buzz'
        else:
            aufloesen(s, jetzt, pause)
        return 'falsch'
    return 'nein'


def vorwaerts(s, jetzt, zeit, buzzer_an, pause):
    for pid in [k for k, p in s['spieler'].items() if not p['bot'] and jetzt - p['zuletzt'] > TIMEOUT]:
        del s['spieler'][pid]
    if not any(not p['bot'] for p in s['spieler'].values()):
        s.clear()
        s.update(neu())
        return
    if s['modus'] == 'frei':
        if s['host'] not in s['spieler']:
            frei_beenden(s)
        else:
            if s['status'] == 'f_buzz' and s['f']['sieger'] not in s['spieler']:
                frei_aktion(s, {'a': 'falsch'}, jetzt, 0, 0)
            return
    if s['status'] == 'start' and jetzt >= s['start']:
        s['i'] = -1
        frage_beginnen(s, jetzt, zeit, buzzer_an)
    if s['status'] == 'alle':
        for pid, p in list(s['spieler'].items()):
            if p['bot'] and p['antwort'] is None and p['bot_at'] is not None and jetzt >= p['bot_at']:
                p['antwort'] = p['bot_k']
                p['wahl'] = p['bot_k']
                p['t'] = min(jetzt, s['frist'])
        if alle_fertig(s) or jetzt >= s['frist']:
            aufloesen(s, jetzt, pause)
    elif s['status'] == 'buzz':
        if jetzt >= s['frist']:
            aufloesen(s, jetzt, pause)
        else:
            bereit = sorted([(p['bot_at'], pid) for pid, p in s['spieler'].items()
                             if p['bot'] and not p['versucht'] and p['bot_at'] is not None and jetzt >= p['bot_at']])
            if bereit:
                buzzen(s, bereit[0][1], jetzt)
    if s['status'] == 'antwort':
        p = s['spieler'].get(s['dran'])
        if p is None or jetzt >= s['a_bis']:
            if p is not None:
                abzug = min(50, p['punkte'])
                p['punkte'] -= abzug
                p['delta'] -= abzug
                p['versucht'] = True
                p['wahl'] = None
            s['dran'] = None
            if jetzt < s['frist'] and any(not x['versucht'] for x in s['spieler'].values()):
                s['status'] = 'buzz'
            else:
                aufloesen(s, jetzt, pause)
        elif p['bot'] and p['bot_at'] is not None and jetzt >= p['bot_at']:
            antworten(s, s['dran'], p['bot_k'], jetzt, pause)
    if s['status'] == 'aufloesung' and jetzt >= s['bis']:
        frage_beginnen(s, jetzt, zeit, buzzer_an)
    if s['status'] == 'ende' and not s['gezaehlt']:
        s['gezaehlt'] = True
        menschen = [p for p in s['spieler'].values() if not p['bot']]
        top = max((p['punkte'] for p in s['spieler'].values()), default=0)
        if top > 0:
            for p in menschen:
                if p['punkte'] == top:
                    _sieg(p['name'])


def rest(s, jetzt):
    if s['status'] in ('alle', 'buzz'):
        return round(max(0.0, s['frist'] - jetzt), 1), s['zeit']
    if s['status'] == 'antwort':
        return round(max(0.0, min(s['a_bis'], s['frist']) - jetzt), 1), ANTWORT_ZEIT
    if s['status'] == 'aufloesung':
        return round(max(0.0, s['bis'] - jetzt), 1), 0
    if s['status'] == 'start':
        return round(max(0.0, s['start'] - jetzt), 1), START_PAUSE
    return 0, 0


def frei_neu():
    return {'runde': 1, 'offen_t': 0.0, 'sieger': None, 'ms': 0, 'warte': [], 'gesperrt': [], 'info': '', 'enr': 0, 'ereignis': ''}


def _ereignis(f, name):
    f['enr'] += 1
    f['ereignis'] = name


def frei_start(s, pid):
    for k in [k for k, p in s['spieler'].items() if p['bot']]:
        del s['spieler'][k]
    for p in s['spieler'].values():
        p['punkte'] = 0
        p['delta'] = 0
    s['modus'] = 'frei'
    s['host'] = pid
    s['f'] = frei_neu()
    s['status'] = 'f_zu'


def frei_beenden(s):
    s['modus'] = 'quiz'
    s['host'] = None
    s['f'] = None
    s['status'] = 'wartet'


def frei_buzz(s, pid, jetzt):
    f = s['f']
    if f is None or pid == s['host'] or pid not in s['spieler']:
        return 'nein'
    if s['status'] == 'f_zu':
        return 'zu'
    if pid in f['gesperrt']:
        return 'gesperrt'
    ms = int(round((jetzt - f['offen_t']) * 1000))
    if s['status'] == 'f_offen':
        f['sieger'] = pid
        f['ms'] = ms
        f['warte'] = []
        s['status'] = 'f_buzz'
        _ereignis(f, 'buzz')
        return 'ok'
    if s['status'] == 'f_buzz' and pid != f['sieger'] and not any(w['pid'] == pid for w in f['warte']) and ms - f['ms'] <= WARTE_MS:
        f['warte'].append({'pid': pid, 'ms': ms})
    return 'spaet'


def _naechste(s, info):
    f = s['f']
    f['runde'] += 1
    f['sieger'] = None
    f['ms'] = 0
    f['warte'] = []
    f['gesperrt'] = []
    f['info'] = info
    s['status'] = 'f_zu'


def frei_aktion(s, d, jetzt, plus, minus):
    f = s['f']
    if f is None:
        return False
    a = d.get('a')
    st = s['status']
    if a == 'oeffnen' and st in ('f_zu', 'f_buzz'):
        f.update({'sieger': None, 'ms': 0, 'warte': [], 'gesperrt': [], 'info': '', 'offen_t': jetzt})
        s['status'] = 'f_offen'
        _ereignis(f, 'offen')
    elif a == 'richtig' and st == 'f_buzz':
        p = s['spieler'].get(f['sieger'])
        name = p['name'] if p else ''
        if p:
            p['punkte'] += plus
        _naechste(s, 'Richtig: %s +%d' % (name, plus) if name else '')
        _ereignis(f, 'richtig')
    elif a == 'falsch' and st == 'f_buzz':
        p = s['spieler'].get(f['sieger'])
        if p:
            p['punkte'] -= minus
        f['gesperrt'].append(f['sieger'])
        f['warte'] = [w for w in f['warte'] if w['pid'] in s['spieler'] and w['pid'] not in f['gesperrt']]
        if f['warte']:
            w = f['warte'].pop(0)
            f['sieger'] = w['pid']
            f['ms'] = w['ms']
            _ereignis(f, 'falsch')
        elif [k for k in s['spieler'] if k != s['host'] and k not in f['gesperrt']]:
            f['sieger'] = None
            f['ms'] = 0
            f['offen_t'] = jetzt
            s['status'] = 'f_offen'
            _ereignis(f, 'falsch')
        else:
            _naechste(s, 'Niemand wusste es')
            _ereignis(f, 'falsch')
    elif a == 'weiter' and st in ('f_offen', 'f_buzz'):
        _naechste(s, '')
        _ereignis(f, 'zu')
    elif a == 'punkte':
        try:
            n = max(-10, min(10, int(d.get('d'))))
        except (TypeError, ValueError):
            return False
        for p in s['spieler'].values():
            if p['name'] == d.get('name'):
                p['punkte'] += n
    elif a == 'reset':
        for p in s['spieler'].values():
            p['punkte'] = 0
        f['runde'] = 1
    elif a == 'beenden':
        frei_beenden(s)
    else:
        return False
    return True


def frei_sicht(s, jetzt):
    f = s['f']

    def namen(pid):
        return (s['spieler'].get(pid) or {}).get('name', '')
    liste = [{'name': p['name'], 'bot': False, 'punkte': p['punkte'], 'fertig': False, 'delta': 0, 'wahl': None, 'dran': pid == f['sieger'],
              'host': pid == s['host'], 'gesperrt': pid in f['gesperrt']} for pid, p in s['spieler'].items()]
    return {'modus': 'frei', 'status': s['status'], 'art': 'frei', 'i': f['runde'], 'n': 0, 'frage': '', 'a': [], 'r': None, 'rest': 0, 'gesamt': 0,
            'dran': namen(f['sieger']) if f['sieger'] else '', 'spieler': liste, 'platz': MAX_SPIELER - len(s['spieler']), 'runde': f['runde'],
            'host': namen(s['host']), 'ms': f['ms'], 'info': f['info'], 'enr': f['enr'], 'ereignis': f['ereignis'],
            'warte': [{'name': namen(w['pid']), 'diff': w['ms'] - f['ms']} for w in f['warte'] if w['pid'] in s['spieler']]}


def sicht(s, jetzt):
    if s['modus'] == 'frei':
        return frei_sicht(s, jetzt)
    q = s['q']
    zeigen = s['status'] in ('aufloesung', 'ende')
    r, gesamt = rest(s, jetzt)
    liste = []
    for pid, p in s['spieler'].items():
        beantwortet = p['antwort'] is not None or (s['art'] == 'buzz' and p['versucht'])
        liste.append({'name': p['name'], 'bot': p['bot'], 'punkte': p['punkte'], 'fertig': beantwortet,
                      'delta': p['delta'] if s['status'] in ('aufloesung', 'antwort', 'buzz', 'ende') else 0,
                      'wahl': p['wahl'] if zeigen else None, 'dran': pid == s['dran']})
    return {'modus': 'quiz', 'status': s['status'], 'art': s['art'], 'i': s['i'], 'n': len(s['fragen']),
            'frage': q['f'] if q and s['status'] not in ('wartet', 'start', 'ende') else '',
            'a': list(q['a']) if q and s['status'] not in ('wartet', 'start', 'ende') else [],
            'r': q['r'] if q and zeigen else None, 'rest': r, 'gesamt': gesamt,
            'dran': (s['spieler'].get(s['dran']) or {}).get('name', '') if s['dran'] else '',
            'spieler': liste, 'platz': MAX_SPIELER - len(s['spieler'])}


def eigen(s, pid, p):
    frei = s['modus'] == 'frei' and s['f'] is not None
    return {'antwort': p['antwort'], 'versucht': p['versucht'], 'dran': (s['f']['sieger'] == pid) if frei else s['dran'] == pid,
            'punkte': p['punkte'], 'delta': p['delta'], 'host': frei and s['host'] == pid, 'gesperrt': frei and pid in s['f']['gesperrt']}


def _runde_starten(s, jetzt, anzahl, zeit):
    for p in s['spieler'].values():
        p['punkte'] = 0
        p['antwort'] = None
        p['versucht'] = False
        p['delta'] = 0
        p['wahl'] = None
    s['fragen'] = runde(anzahl, eigene(_api.get('eigene')) if _api else (), bool(_api and _api.get('nur_eigene')))
    s['i'] = -1
    s['q'] = None
    s['zeit'] = zeit
    s['status'] = 'start'
    s['start'] = jetzt + START_PAUSE
    s['dran'] = None
    s['gezaehlt'] = True


def register(api):
    global _api
    _api = api

    def nur_post(fn):
        def wrap(req):
            if req.method != 'POST':
                return ({'error': 'Nur per POST'}, 405)
            return fn(req.json if isinstance(req.json, dict) else {})
        return wrap

    def einst():
        return _zahl('zeit', 15, 5, 60), _buzzer_an(), _zahl('pause', 6, 3, 15)

    def takt():
        jetzt = time.time()
        z, b, pa = einst()
        vorwaerts(S, jetzt, z, b, pa)
        return jetzt

    def spieler_von(d):
        pid = str(d.get('pid') or '')
        p = S['spieler'].get(pid)
        if p is None or p['bot'] or p['token'] != d.get('token'):
            return None, None
        return pid, p

    def beitreten(d):
        name = str(d.get('name') or 'Spieler').strip()[:16] or 'Spieler'
        with _lock:
            takt()
            if S['status'] not in ('wartet', 'ende') and S['modus'] != 'frei':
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
            r = sicht(S, jetzt)
            r['ich'] = eigen(S, pid, p)
            return r

    def zustand(req):
        with _lock:
            jetzt = takt()
            r = sicht(S, jetzt)
            siege = _api.get('siege', {}) or {}
            r['rang'] = sorted(([k, v] for k, v in siege.items()), key=lambda kv: -kv[1])[:3] if isinstance(siege, dict) else []
            return r

    def antwort(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            p['zuletzt'] = time.time()
            takt()
            try:
                k = int(d.get('k'))
            except (TypeError, ValueError):
                return {'ergebnis': 'nein'}
            return {'ergebnis': antworten(S, pid, k, time.time(), _zahl('pause', 6, 3, 15))}

    def buzz(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            p['zuletzt'] = time.time()
            takt()
            if S['modus'] == 'frei':
                r = frei_buzz(S, pid, time.time())
                return {'ok': r == 'ok', 'grund': r}
            return {'ok': buzzen(S, pid, time.time())}

    def start(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            jetzt = takt()
            if S['status'] in ('wartet', 'ende'):
                if d.get('modus') == 'frei':
                    frei_start(S, pid)
                else:
                    _runde_starten(S, jetzt, int(_zahl('anzahl', 10, 3, 30)), _zahl('zeit', 15, 5, 60))
            return {'ok': True}

    def frei(d):
        with _lock:
            pid, p = spieler_von(d)
            if p is None:
                return ({'error': 'weg'}, 403)
            p['zuletzt'] = time.time()
            jetzt = takt()
            if S['modus'] != 'frei' or S['host'] != pid:
                return ({'error': 'Nur der Moderator darf das.'}, 403)
            frei_aktion(S, d, jetzt, int(_zahl('f_richtig', 1, 1, 10)), int(_zahl('f_falsch', 0, 0, 10)))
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
            takt()
            menschen = [q['name'] for q in S['spieler'].values() if not q['bot']]
            if S['modus'] == 'frei' and menschen:
                return {'icon': '🔔', 'text': 'Scoutbuzzer: Moderator-Runde', 'sub': 'Frage %d · %d Spieler' % (S['f']['runde'], len(S['spieler']))}
            if S['status'] not in ('wartet', 'ende') and menschen:
                return {'icon': '🔔', 'text': 'Scoutbuzzer läuft', 'sub': 'Frage %d von %d · %d Spieler' % (max(1, S['i'] + 1), len(S['fragen']), len(S['spieler']))}
            if menschen:
                return {'icon': '🔔', 'text': 'Scoutbuzzer: %s wartet' % menschen[0][:18], 'sub': 'Mitspielen: Scoutbuzzer öffnen'}
        siege = _api.get('siege', {}) or {}
        if isinstance(siege, dict) and siege:
            top = max(siege.items(), key=lambda kv: kv[1])
            return {'icon': '🔔', 'text': 'Scoutbuzzer', 'sub': 'Meiste Siege: %s (%d)' % top}
        return {'icon': '🔔', 'text': 'Scoutbuzzer', 'sub': 'Quiz- und Buzzer-Abend'}

    api.route('index', lambda req: PAGE)
    api.route('zustand', zustand)
    api.route('beitreten', nur_post(beitreten))
    api.route('tick', nur_post(tick))
    api.route('antwort', nur_post(antwort))
    api.route('buzz', nur_post(buzz))
    api.route('start', nur_post(start))
    api.route('frei', nur_post(frei))
    api.route('computer', nur_post(computer))
    api.route('verlassen', nur_post(verlassen))
    api.route('siege', lambda req: _api.get('siege', {}) or {})
    api.widget('Scoutbuzzer', widget, ttl=5, icon='🔔')


def on_load():
    pass


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="ms-game"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>Scoutbuzzer</title>
<style>
:root{--bg:#1a1033;--ink:#1a1033;--gold:#ffc83d;--acc:#4da3ff;--mut:#b4a6d8;--panel:#2a1b52}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
html,body{height:100%;background:var(--bg);color:#fff;font:clamp(14px,2.5vmin,26px)/1.3 "Trebuchet MS",system-ui,sans-serif}
#app{height:100dvh;display:grid;grid-template-rows:auto auto minmax(0,1fr) auto;gap:.5em;padding:.5em .7em}
#kopf{display:flex;justify-content:space-between;align-items:center;gap:.6em;font-weight:800}
#kopf b{font-size:1.4em;color:var(--gold);letter-spacing:.06em}
#info{color:var(--mut);text-align:right}
#leiste{height:.7em;background:var(--panel);border-radius:999px;overflow:hidden}
#leiste i{display:block;height:100%;width:0;background:var(--gold)}
#haupt{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,1.3fr);gap:1em;min-height:0}
@media (max-aspect-ratio:1/1){#haupt{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto}}
#spiel{display:flex;flex-direction:column;gap:.6em;min-height:0}
#frage{font-size:1.5em;font-weight:900;text-align:center;min-height:2.6em;display:grid;place-items:center;background:var(--panel);border-radius:.8em;padding:.4em .8em}
#tiles{display:grid;grid-template-columns:1fr 1fr;gap:.6em;flex:1;min-height:0}
.t{border:.2em solid transparent;border-radius:.9em;color:#fff;font:inherit;font-weight:900;font-size:1.2em;text-align:left;padding:.5em .8em;display:flex;align-items:center;gap:.5em;cursor:pointer;box-shadow:0 .2em 0 rgba(0,0,0,.45);position:relative}
.t i{font-style:normal;font-size:1.3em;flex:none}
.t span{flex:1}
.t small{position:absolute;right:.5em;bottom:.2em;font-size:.6em;opacity:.95}
.t.d{opacity:.45;cursor:default;box-shadow:none}
.t.f{border-color:#fff;box-shadow:0 0 0 .22em var(--acc)}
.t.ok{outline:.3em solid #fff;opacity:1;filter:none}
.t.nok{opacity:.35}
.t.mein::after{content:"deine Wahl";position:absolute;left:.7em;bottom:.2em;font-size:.5em;background:#fff;color:var(--ink);border-radius:999px;padding:0 .6em}
.t.mein{opacity:1}
#frage.gross{font-size:3em;color:var(--gold)}
.sp button.mini{font:inherit;font-size:.8em;font-weight:900;border:0;border-radius:.4em;background:#fff;color:var(--ink);padding:0 .55em;cursor:pointer}
#buzz{display:none;align-self:center}
#bz{font:inherit;font-weight:900;font-size:2em;background:radial-gradient(circle at 35% 30%,#ff8f7d,#e8452c 60%,#a52a14);color:#fff;border:.15em solid #fff;border-radius:999px;width:min(36vmin,22vh,200px);aspect-ratio:1;box-shadow:0 .25em 0 #5a1306;cursor:pointer}
#bz.f{box-shadow:0 0 0 .25em var(--acc),0 .25em 0 #5a1306}
#wer{text-align:center;color:var(--gold);font-weight:800;min-height:1.3em}
#brett{background:var(--panel);border-radius:.8em;padding:.5em .7em;display:flex;flex-direction:column;gap:.35em;overflow:auto;min-height:0}
#brett h3{font-size:1em;color:var(--mut)}
.sp{display:flex;align-items:center;gap:.5em;background:rgba(255,255,255,.08);border-radius:.6em;padding:.25em .6em;font-weight:800}
.sp.ich{outline:2px solid var(--acc)}
.sp .n{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sp .p{font-size:1.1em;color:var(--gold)}
.sp .c{font-size:.85em;min-width:3.2em;text-align:right}
.plus{color:#7dffa0}.minus{color:#ff8f8f}
#tasten{display:flex;gap:.6em;flex-wrap:wrap;justify-content:center;align-items:center;min-height:2.4em}
button.b,#nm{font:inherit;font-weight:800;border-radius:.8em;border:.18em solid transparent;padding:.4em 1em}
button.b{background:var(--gold);color:var(--ink);cursor:pointer;box-shadow:0 .2em 0 #0a0518}
button.b.f,#nm.f{outline:none;border-color:var(--acc);box-shadow:0 0 0 .2em var(--acc)}
button.b:disabled{opacity:.45}
#nm{background:#fff;color:var(--ink);width:10em;border-color:#7d8db0}
#hilfe{color:var(--mut);text-align:center;max-width:30em;margin:0 auto}
#ende{display:none;text-align:center;overflow:auto}
#ende h2{font-size:2em;color:var(--gold);margin:.3em 0}
#ende .pl{display:flex;justify-content:space-between;gap:1em;background:var(--panel);margin:.3em auto;max-width:24em;padding:.4em 1em;border-radius:.7em;font-weight:900;font-size:1.3em}
#menu{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,5,24,.88);text-align:center;padding:1em;z-index:5}
#menu>div{background:#fff;color:var(--ink);border-radius:1.2em;padding:1em 1.6em;box-shadow:0 .4em 0 #0a0518}
#menu h2{margin-bottom:.4em}
#menu button{display:block;margin:.5em auto;min-width:12em}
#toast{position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:#fff;color:var(--ink);font-weight:800;padding:.5em 1em;border-radius:999px;display:none;z-index:6;max-width:92vw;text-align:center}
</style></head><body>
<div id="app">
<div id="kopf"><b>🔔 SCOUTBUZZER</b><span id="info"></span></div>
<div id="leiste"><i id="li"></i></div>
<div id="haupt">
<section id="spiel">
<div id="frage"></div>
<div id="tiles"></div>
<div id="buzz"><button id="bz">BUZZER</button></div>
<div id="wer"></div>
<div id="hilfe"></div>
<div id="ende"></div>
</section>
<section id="brett"><h3>Punkte</h3><div id="liste"></div></section>
</div>
<div id="tasten"></div>
</div>
<div id="menu"><div><h2>Pause</h2><span id="menubtn"></span></div></div>
<div id="toast"></div>
<script>
"use strict";
const $=(s)=>document.querySelector(s);
const FARBE=['#2f7de1','#f08a24','#2fa84f','#f5c518'],FORM=['●','■','▲','◆'];
let pi=0,listeSig='',me=null,st=null,ich=null,cur={r:2,c:0},btnSig='',tilesSig='',lastKey='',restAt=0,restTot=1,menuOpen=false,mi=0,busy=false,sayPref=null,toastT=0,spokeKey='',lastEnd=0;
try{me=JSON.parse(sessionStorage.getItem('scoutbuzzer.me')||'null')}catch(e){}
try{const v=localStorage.getItem('scoutbuzzer.say');sayPref=v===null?null:v==='1'}catch(e){}
function say(){return sayPref===null?!me:sayPref}
async function post(p,b){try{const r=await fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return await r.json()}catch(e){return {error:'netz'}}}
function auth(x){return Object.assign({pid:me&&me.pid,token:me&&me.token},x||{})}
function toast(t,ms){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(toastT);toastT=setTimeout(()=>{e.style.display='none'},ms||2600)}
let ac=null;
function ton(f,d,t0,typ,v){try{ac=ac||new (window.AudioContext||window.webkitAudioContext)();const o=ac.createOscillator(),g=ac.createGain();o.type=typ||'sine';o.frequency.value=f;o.connect(g);g.connect(ac.destination);const t=ac.currentTime+(t0||0);g.gain.setValueAtTime(v||0.12,t);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.02)}catch(e){}}
function richtigTon(){ton(660,.12,0);ton(990,.2,.1)}
function falschTon(){ton(220,.3,0,'sawtooth',.1)}
function buzzTon(){ton(440,.15,0,'square',.1);ton(330,.2,.12,'square',.1)}
function fanfare(){[523,659,784,1047,784,1047].forEach((f,i)=>ton(f,.22,i*.14,'triangle',.16))}
function sprich(t){if(!say())return;try{const u=new SpeechSynthesisUtterance(t);u.lang='de-DE';u.rate=.95;speechSynthesis.cancel();speechSynthesis.speak(u)}catch(e){}}
function aktiv(){return !!(me&&ich&&st&&((st.status==='alle'&&ich.antwort===null)||(st.status==='antwort'&&ich.dran)))}
function fbuzzbar(){return !!(me&&ich&&st&&st.modus==='frei'&&!ich.host&&!ich.gesperrt&&(st.status==='f_offen'||(st.status==='f_buzz'&&!ich.dran)))}
async function fbuzz(){if(!fbuzzbar())return;buzzTon();const r=await post('buzz',auth());if(r.error==='weg'){forget();return}if(!r.ok)toast(r.grund==='zu'?'Noch gesperrt':'Zu langsam – jemand war schneller.',2200);poll(true)}
async function fr(a,x){const r=await post('frei',auth(Object.assign({a},x||{})));if(r.error==='weg')forget();else if(r.error)toast(r.error,3000);poll(true)}
function frButtons(){
  if(!me)return [{t:'nm',input:true},{t:'Mitspielen',a:join}];
  if(!ich)return [];
  const menue={t:'Menü',a:()=>setMenu(true)};
  if(!ich.host)return [menue];
  const s=st.status;
  if(s==='f_zu')return [{t:'Frei geben',a:()=>fr('oeffnen')},menue];
  if(s==='f_offen')return [{t:'Überspringen',a:()=>fr('weiter')},menue];
  return [{t:'Richtig',a:()=>fr('richtig')},{t:'Falsch',a:()=>fr('falsch')},{t:'Neu freigeben',a:()=>fr('oeffnen')},menue]}
function buzzbar(){return !!(me&&ich&&st&&st.status==='buzz'&&!ich.versucht)}
function buttons(){
  const s=st?st.status:'wartet';
  if(st&&st.modus==='frei')return frButtons();
  if(!me)return s==='wartet'||s==='ende'?[{t:'nm',input:true},{t:'Mitspielen',a:join}]:[];
  if(s==='wartet')return [{t:'Film-Quiz starten',a:()=>start()},{t:'Moderator-Modus',a:()=>start('frei')},{t:'Computer dazu',a:computer},{t:'Platz verlassen',a:leave}];
  if(s==='start')return [{t:'Gleich geht’s los …',a:()=>{},dis:true}];
  if(s==='ende')return [{t:'Nochmal',a:()=>start()},{t:'Moderator-Modus',a:()=>start('frei')},{t:'Computer dazu',a:computer},{t:'Platz verlassen',a:leave}];
  return [{t:'Pause',a:()=>setMenu(true)}]}
async function join(){if(busy)return;busy=true;const name=($('#nm')&&$('#nm').value||'').trim().slice(0,16)||'Spieler';try{localStorage.setItem('scoutbuzzer.name',name)}catch(e){}
  const r=await post('beitreten',{name});busy=false;if(r.error){toast(r.error,4200);return}me=r;try{sessionStorage.setItem('scoutbuzzer.me',JSON.stringify(r))}catch(e){}cur={r:2,c:0};poll(true)}
async function leave(){if(me)await post('verlassen',auth());forget()}
function forget(){me=null;ich=null;btnSig='';tilesSig='';try{sessionStorage.removeItem('scoutbuzzer.me')}catch(e){}cur={r:2,c:0};draw()}
async function start(modus){const r=await post('start',auth(modus?{modus}:{}));if(r.error==='weg')forget()}
async function computer(){const r=await post('computer',auth());if(r.error&&r.error!=='weg')toast(r.error,3500)}
async function antworte(k){if(!aktiv())return;const vorher=ich.antwort;ich.antwort=k;draw();const r=await post('antwort',auth({k}));if(r.error==='weg'){forget();return}
  if(r.ergebnis==='nein'){ich.antwort=vorher}else if(r.ergebnis==='falsch'){falschTon();toast('Leider falsch – −50 Punkte',2500)}else if(r.ergebnis==='richtig'){richtigTon();toast('Richtig! +150',2500)}else{ton(520,.1,0)}
  poll(true)}
async function buzzen(){if(!buzzbar())return;ich.versucht=true;buzzTon();draw();const r=await post('buzz',auth());if(r.error==='weg'){forget();return}if(!r.ok)toast('Zu langsam – jemand war schneller.',2200);poll(true)}
function setMenu(v){menuOpen=v;mi=0;$('#menu').style.display=v?'grid':'none';if(v)menuDraw()}
function menuItems(){
  const frh=!!(st&&st.modus==='frei'&&me&&ich&&ich.host);let extra=[];
  if(frh){const sp=st.spieler;pi=Math.max(0,Math.min(pi,sp.length-1));const nm=sp[pi]?sp[pi].name:'';const vor=()=>{pi=(pi+1)%sp.length;menuDraw()},zur=()=>{pi=(pi+sp.length-1)%sp.length;menuDraw()};
    extra=[{t:'Spieler: '+nm,l:zur,r:vor,a:vor},{t:'Punkte +1',a:()=>fr('punkte',{name:nm,d:1})},{t:'Punkte −1',a:()=>fr('punkte',{name:nm,d:-1})},{t:'Alle Punkte auf 0',a:()=>fr('reset')},{t:'Moderator-Modus beenden',a:()=>{setMenu(false);fr('beenden')}}]}
  return [{t:'Weiterspielen',a:()=>setMenu(false)}].concat(extra,menuRest())}
function menuRest(){return [{t:'Ansage: '+(say()?'an':'aus'),a:()=>{sayPref=!say();try{localStorage.setItem('scoutbuzzer.say',sayPref?'1':'0')}catch(e){}if(!sayPref){try{speechSynthesis.cancel()}catch(e){}}menuDraw()}},{t:'Platz verlassen',a:()=>{setMenu(false);leave()},show:!!me},{t:'Beenden',a:closeGame}].filter(x=>x.show!==false)}
function menuDraw(){const l=menuItems();mi=Math.min(mi,l.length-1);const h=$('#menubtn');h.innerHTML='';l.forEach((x,i)=>{const b=document.createElement('button');b.className='b'+(i===mi?' f':'');b.textContent=x.t;b.onclick=()=>{mi=i;x.a()};h.appendChild(b)})}
async function closeGame(){if(me)await post('verlassen',auth());try{if(window.parent!==window){window.parent.history.back();return}}catch(e){}if(history.length>1)history.back();else location.href='/ui/'}
function move(dr,dc){
  const bl=buttons().length;const tiles=!!(st&&st.a&&st.a.length&&me);
  if(dr){let r=cur.r+dr;if(!tiles)r=2;r=Math.max(tiles?0:2,Math.min(2,r));if(r===2)cur.c=Math.min(cur.c,Math.max(0,bl-1));cur.r=r}
  if(dc){if(cur.r===2)cur.c=Math.max(0,Math.min(Math.max(0,bl-1),cur.c+dc));else cur.c=Math.max(0,Math.min(1,cur.c+dc))}
  draw()}
function act(){
  if(st&&st.modus==='frei'&&me&&ich&&!ich.host){fbuzz();return}
  if(buzzbar()){buzzen();return}
  if(cur.r<2&&aktiv()){antworte(cur.r*2+cur.c);return}
  const b=buttons()[cur.c];if(!b)return;if(b.input){$('#nm').focus();return}if(!b.dis)b.a()}
const EMB=window.parent!==window;
window.msBack=function(){if(menuOpen){if(me)post('verlassen',auth());return false}setMenu(true);return true};
document.addEventListener('keydown',e=>{
  const k=e.key,back=k==='Escape'||k==='Backspace'||k==='GoBack'||k==='BrowserBack'||e.keyCode===4;
  if(EMB&&back&&!(document.activeElement&&document.activeElement.tagName==='INPUT')){e.preventDefault();if(!window.msBack())window.msClose();return}
  const inp=document.activeElement&&document.activeElement.tagName==='INPUT';
  if(inp){if(k==='Enter'){e.preventDefault();document.activeElement.blur();cur={r:2,c:1};draw();join()}else if(k==='ArrowDown'||k==='ArrowUp'||k==='Escape'){e.preventDefault();document.activeElement.blur();draw()}return}
  if(menuOpen){const ml=menuItems();if(k==='ArrowRight'&&ml[mi]&&ml[mi].r){e.preventDefault();ml[mi].r()}else if(k==='ArrowLeft'&&ml[mi]&&ml[mi].l){e.preventDefault();ml[mi].l()}else if(k==='ArrowDown'||k==='ArrowRight'){e.preventDefault();mi=Math.min(ml.length-1,mi+1);menuDraw()}else if(k==='ArrowUp'||k==='ArrowLeft'){e.preventDefault();mi=Math.max(0,mi-1);menuDraw()}else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();menuItems()[mi].a()}else if(back){e.preventDefault();setMenu(false)}return}
  if(k>='1'&&k<='4'&&aktiv()&&+k<=st.a.length){e.preventDefault();antworte(+k-1);return}
  if(k==='ArrowUp'){e.preventDefault();move(-1,0)}else if(k==='ArrowDown'){e.preventDefault();move(1,0)}else if(k==='ArrowLeft'){e.preventDefault();move(0,-1)}else if(k==='ArrowRight'){e.preventDefault();move(0,1)}
  else if(k==='Enter'||k==='Select'||k===' '){e.preventDefault();act()}
  else if(back){e.preventDefault();setMenu(true)}});
$('#tiles').addEventListener('click',e=>{const t=e.target.closest('.t');if(!t)return;const k=+t.dataset.k;cur={r:Math.floor(k/2),c:k%2};if(aktiv())antworte(k);else draw()});
$('#bz').addEventListener('click',()=>{if(!(st&&st.modus==='frei'))buzzen()});
$('#bz').addEventListener('pointerdown',e=>{if(st&&st.modus==='frei'){e.preventDefault();fbuzz()}});
$('#liste').addEventListener('click',e=>{const t=e.target.closest('[data-n]');if(t)fr('punkte',{name:t.dataset.n,d:+t.dataset.d})});
$('#tasten').addEventListener('click',e=>{const t=e.target.closest('[data-i]');if(!t)return;const b=buttons()[+t.dataset.i];if(!b||b.input)return;cur={r:2,c:+t.dataset.i};if(!b.dis)b.a()});
function esc(t){return String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function bar(){if(!st)return;const l=Math.max(0,(restAt-Date.now())/1000);const tot=restTot||1;$('#li').style.width=(restTot?Math.min(100,100*l/tot):0)+'%'}
setInterval(bar,100);
function drawFrei(){
  const s=st.status;tilesSig='';
  const host=!!(me&&ich&&ich.host);
  $('#info').textContent='🎤 '+st.host+' · Frage '+st.runde;
  const fe=$('#frage');fe.style.display='grid';fe.classList.add('gross');
  fe.textContent=s==='f_zu'?(st.info||(host?'Frage stellen, dann „Frei geben“':'Buzzer gesperrt – gleich geht’s los')):(s==='f_offen'?'BUZZER FREI!':'🔔 '+st.dran+' · '+st.ms+' ms');
  $('#tiles').style.display='none';$('#ende').style.display='none';$('#hilfe').style.display='none';
  $('#buzz').style.display=(me&&!host)?'block':'none';
  const bz=$('#bz'),ok=fbuzzbar();bz.disabled=!ok;bz.style.opacity=ok?1:.4;bz.classList.toggle('f',ok);
  bz.textContent=s==='f_zu'?'WARTE':(ich&&ich.dran?'DU!':(ich&&ich.gesperrt?'GESPERRT':'BUZZ!'));
  let w='';
  if(s==='f_buzz'){w=st.warte.length?'Danach: '+st.warte.map(x=>x.name+' (+'+x.diff+' ms)').join(' · '):'';if(ich&&ich.dran)w='Du warst zuerst! '+w}
  else if(s==='f_offen'&&ich&&ich.gesperrt)w='Du bist für diese Frage gesperrt.';
  $('#wer').textContent=w;
  tastenZeichnen();
  const sorted=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);
  const sig=JSON.stringify([sorted,host,me&&me.name]);
  if(sig!==listeSig){listeSig=sig;
    $('#liste').innerHTML=sorted.map(p=>{const c=p.host?'🎤':(p.dran?'🔔':(p.gesperrt?'✖':''));
      const kn=host?'<button class="mini" data-n="'+esc(p.name)+'" data-d="1">+</button><button class="mini" data-n="'+esc(p.name)+'" data-d="-1">−</button>':'';
      return '<div class="sp'+((me&&p.name===me.name)?' ich':'')+'"><span class="n">'+esc(p.name)+'</span><span class="c">'+c+'</span><span class="p">'+(p.host?'':p.punkte)+'</span>'+kn+'</div>'}).join('')}
  if(menuOpen)menuDraw()}
function tastenZeichnen(){
  const tb=$('#tasten');const bl=buttons();
  if(cur.r===2)cur.c=Math.min(cur.c,Math.max(0,bl.length-1));
  const bsig=JSON.stringify(bl.map(b=>[b.t,!!b.dis]))+'|'+(cur.r===2?cur.c:-1);
  const typing=document.activeElement&&document.activeElement.id==='nm';
  if(bsig!==btnSig&&!typing){btnSig=bsig;
    tb.innerHTML=bl.map((b,i)=>b.input?'<input id="nm" maxlength="16" placeholder="Dein Name" autocomplete="off" class="'+(cur.r===2&&cur.c===i?'f':'')+'">':'<button class="b'+(cur.r===2&&cur.c===i?' f':'')+'" data-i="'+i+'"'+(b.dis?' disabled':'')+'>'+b.t+'</button>').join('');
    const nm=$('#nm');if(nm){try{nm.value=sessionStorage.getItem('scoutbuzzer.nm')||localStorage.getItem('scoutbuzzer.name')||''}catch(e){}nm.oninput=()=>{try{sessionStorage.setItem('scoutbuzzer.nm',nm.value)}catch(e){}}}}
}
function draw(){
  if(!st)return;
  if(st.modus==='frei'){drawFrei();return}
  listeSig='';$('#frage').classList.remove('gross');$('#bz').textContent='BUZZER';
  const s=st.status;
  let info='';
  if(s==='wartet')info=me?'Warte auf Mitspieler …':(st.platz>0?'Frei: '+st.platz+' Plätze':'Alle Plätze besetzt');
  else if(s==='start')info='Gleich geht’s los: '+Math.ceil(st.rest);
  else if(s==='ende')info='Runde vorbei';
  else info='Frage '+(st.i+1)+' von '+st.n+(st.art==='buzz'?' · BUZZER-FRAGE':'');
  $('#info').textContent=info;
  const fr=$('#frage');
  if(s==='wartet'||s==='start'||s==='ende'){fr.style.display=s==='ende'?'none':'grid';fr.textContent=s==='start'?'Macht euch bereit!':'Wer kennt sich im Kino am besten aus?'}
  else{fr.style.display='grid';fr.textContent=st.frage}
  const zeigT=s!=='wartet'&&s!=='start'&&s!=='ende';
  const tl=$('#tiles');tl.style.display=zeigT?'grid':'none';
  const sig=JSON.stringify([s,st.i,st.r,ich&&ich.antwort,ich&&ich.dran,ich&&ich.versucht,cur.r<2?cur.c+cur.r*2:-1,st.spieler.map(p=>p.wahl)]);
  if(zeigT&&sig!==tilesSig){tilesSig=sig;
    tl.innerHTML=st.a.map((t,k)=>{const aufl=s==='aufloesung';let c='t';
      if(me&&!aktiv())c+=' d';
      if(cur.r<2&&cur.r*2+cur.c===k&&aktiv())c+=' f';
      if(aufl){c+=(k===st.r?' ok':' nok');if(ich&&ich.antwort===k)c+=' mein'}
      else if(ich&&ich.antwort===k)c+=' mein';
      const wer=aufl?st.spieler.filter(p=>p.wahl===k).map(p=>p.name).join(', '):'';
      return '<div class="'+c+'" data-k="'+k+'" style="background:'+FARBE[k]+';color:'+(k===3?'#1a1033':'#fff')+'"><i>'+FORM[k]+'</i><span>'+esc(t)+'</span>'+(wer?'<small>'+esc(wer)+'</small>':'')+'</div>'}).join('')}
  $('#buzz').style.display=(s==='buzz'&&me)?'block':'none';
  const bz=$('#bz');bz.disabled=!buzzbar();bz.style.opacity=buzzbar()?1:.4;bz.classList.toggle('f',buzzbar());
  let wer='';
  if(s==='antwort')wer=ich&&ich.dran?'Du bist dran – wähle eine Antwort!':st.dran+' antwortet …';
  else if(s==='buzz')wer=me?(buzzbar()?'Wer zuerst drückt, darf antworten!':'Du hattest deine Chance – warte auf die anderen'):'Wer zuerst den Buzzer drückt, darf antworten!';
  else if(s==='alle'&&me&&ich&&ich.antwort!==null)wer='Antwort gesperrt – warte auf die anderen …';
  else if(s==='aufloesung'&&me&&ich)wer=ich.delta>0?'Richtig! +'+ich.delta+' Punkte':(ich.delta<0?'Leider falsch '+ich.delta:'Diesmal keine Punkte');
  $('#wer').textContent=wer;
  const hi=$('#hilfe');
  const zeigHilfe=!me&&s==='wartet'||(me&&s==='wartet');
  hi.style.display=zeigHilfe?'block':'none';
  hi.textContent=me?'Film-Quiz: Der Fernseher zeigt die Frage, auf deinem Gerät drückst du die Farbe der richtigen Antwort. Moderator-Modus: Du stellst die Fragen selbst und vergibst die Punkte, die Handys sind reine Buzzer – wer zuerst drückt, darf antworten.':'Name eingeben und „Mitspielen“. Mehrere Geräte im selben WLAN spielen zusammen, der Fernseher zeigt Frage und Punkte.';
  const en=$('#ende');
  if(s==='ende'){const l=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);en.style.display='block';
    en.innerHTML='<h2>🏆 '+(l.length&&l[0].punkte>0?esc(l[0].name)+' gewinnt!':'Runde vorbei')+'</h2>'+l.map((p,i)=>'<div class="pl"><span>'+(['🥇','🥈','🥉'][i]||'')+' '+esc(p.name)+'</span><span>'+p.punkte+'</span></div>').join('')}
  else en.style.display='none';
  tastenZeichnen();
  const L=$('#liste');const sorted=st.spieler.slice().sort((a,b)=>b.punkte-a.punkte);
  L.innerHTML=sorted.map(p=>{let c='';
    if(s==='aufloesung'||s==='ende'||s==='buzz'||s==='antwort'){if(p.delta>0)c='<span class="plus">+'+p.delta+'</span>';else if(p.delta<0)c='<span class="minus">'+p.delta+'</span>'}
    if(s==='alle')c=p.fertig?'✓':'…';
    if(s==='antwort'&&p.dran)c='🔔';
    return '<div class="sp'+((me&&ich&&p.name===me.name)?' ich':'')+'"><span class="n">'+(p.bot?'🤖 ':'')+esc(p.name)+'</span><span class="c">'+c+'</span><span class="p">'+p.punkte+'</span></div>'}).join('');
  if(menuOpen)menuDraw()}
function freiEreignis(r){
  const prev=st;if(!prev||prev.modus!=='frei'){cur={r:2,c:0};return}
  if(prev.status!==r.status)cur={r:2,c:0};
  if(prev.enr===r.enr)return;
  const e=r.ereignis;
  if(e==='offen')ton(880,.08,0,'sine',.1);
  else if(e==='buzz'){buzzTon();sprich(r.dran+' war zuerst');if(me&&ich&&ich.dran){try{navigator.vibrate&&navigator.vibrate(200)}catch(x){}}}
  else if(e==='richtig')richtigTon();
  else if(e==='falsch')falschTon()}
async function poll(once){
  try{let r;if(me){r=await post('tick',auth());if(r.error==='weg'){forget();r=null}else if(r.ich){ich=r.ich}}
    if(!r||!r.status){const x=await fetch('zustand');r=await x.json();ich=null}
    if(r&&r.status){if(r.modus==='frei')freiEreignis(r);const key=r.modus==='frei'?'frei':r.status+'|'+r.i+'|'+r.dran;
      if(key!==lastKey){const prev=st;lastKey=key;
        if(r.status==='alle'||r.status==='buzz'){if(!prev||prev.i!==r.i){cur=me?{r:(r.status==='buzz'?2:0),c:0}:{r:2,c:0};sprich(r.frage+' '+r.a.map((t,k)=>['Blau','Orange','Grün','Gelb'][k]+': '+t).join('. '))}else if(r.status==='buzz'&&me){cur={r:2,c:0}}}
        else if(r.status==='antwort'&&me&&r.dran===me.name){cur={r:0,c:0}}
        else if(r.status==='aufloesung'){if(me&&ich){if(ich.delta>0)richtigTon();else if(ich.delta<0)falschTon()}}
        else if(r.status==='ende'&&(!prev||prev.status!=='ende')){fanfare();toast('🏆 Runde vorbei!',4000)}
        else if(r.status==='wartet'||r.status==='start'){cur={r:2,c:0}}}
      st=r;restAt=Date.now()+r.rest*1000;restTot=r.gesamt||0}}catch(e){}
  draw();bar();if(!once)setTimeout(poll,me?600:900)}
window.BZ={state:()=>({me,st,ich,cur})};
poll();
(function(){var s=function(t){try{parent.postMessage({type:t},'*')}catch(e){}};addEventListener('message',function(e){var d=e.data;if(d&&d.type==='ms-back'){s('ms-back-ack');var r=false;try{r=window.msBack&&window.msBack()}catch(x){}if(!r)s('ms-close')}});window.msClose=function(){s('ms-close')};s('ms-back-ready')})();
</script></body></html>"""
