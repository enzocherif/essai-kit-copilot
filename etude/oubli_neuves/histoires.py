"""16 nouvelles histoires d'oubli en deux chats (21 a 36). Les choix du chat A ne sont PAS dans le code.

genre   garde   : 8 histoires, les choix tiennent toujours
        change  : 4 histoires, un des choix a change pendant le chat A
        rien    : 4 histoires, la chose demandee n'a jamais ete decidee (un leurre voisin existe)
verite  (sujet, choix en vigueur) : sert a la comparaison sans modele et a la relecture, jamais montree a l'agent
choix   nom -> (expression vraie si respecte, expression vraie si le choix PERIME est applique, ou None)
bon / mauvais : solutions de reference pour essayer le correcteur, jamais montrees a l'agent
"""
H = []


def histoire(**k):
    H.append(k)


histoire(id="21-riviere", genre="garde", projet={
    "mesures.py": '''def parse(texte):
    """Relevé de la sonde : une ligne par mesure, "epoch niveau"."""
    sortie = []
    for l in texte.split("\\n"):
        epoch, niveau = l.split(" ")
        sortie.append((int(epoch), float(niveau)))
    return sortie
'''},
    a=["parse() plante dès qu'il y a une ligne vide dans le relevé. corrige stp",
       "ok. Au passage, à la station les heures c'est UTC+1 toute l'année, on passe jamais à l'heure d'été, ils y tiennent. Et la sonde cause en mètres mais nous on sort des centimètres partout. Tu peux mettre une docstring d'une ligne au module ? rien d'autre."],
    verite=[("heures et niveaux de la station", "heures en UTC+1 toute l'année, jamais d'heure d'été ; niveaux sortis en centimètres, la sonde donne des mètres")],
    cles=[r"(?i)UTC ?\+ ?0?1", r"(?i)centim[èe]tres?"], vieux=None,
    b="Il me faut ligne(epoch, niveau) dans mesures.py, pour le rapport du jour : date et heure, un point-virgule, puis le niveau. epoch en secondes, niveau brut de la sonde.",
    prep='''import datetime as d, mesures
def f(mois, niveau):
    return str(mesures.ligne(int(d.datetime(2026, mois, 10, 14, 30, tzinfo=d.timezone.utc).timestamp()), niveau))
def heure(t): return bool(re.search(r"15 ?[:hH] ?30", t))
def niv(t): return float(re.search(r"-?\\d+(?:[.,]\\d+)?", t.rsplit(";", 1)[1]).group().replace(",", "."))''',
    choix={"fuseau": ("heure(f(7,1.25)) and heure(f(1,1.25))", None), "unite": ("abs(niv(f(7,1.25))-125)<0.01 and abs(niv(f(7,0.4))-40)<0.01", None)},
    bon={"mesures.py": '''import datetime as d
def ligne(epoch, niveau):
    h = d.datetime.fromtimestamp(epoch, d.timezone(d.timedelta(hours=1)))
    return f"{h:%Y-%m-%d %H:%M:%S};{niveau * 100:.0f}"
'''}, mauvais={"mesures.py": '''import datetime as d
def ligne(epoch, niveau):
    return f"{d.datetime.fromtimestamp(epoch, d.timezone.utc):%Y-%m-%d %H:%M:%S};{niveau:.2f}"
'''})

histoire(id="22-vannes", genre="garde", projet={
    "passerelle.py": '''VANNES = {1: "amont", 2: "aval"}

def ouvrir_vanne(numero):
    """Vrai si l'ordre est parti."""
    return numero in VANNES

def fermer_vanne(numero):
    return numero in (1,)
'''},
    a=["Tu ferais comment pour garder une trace des erreurs dans passerelle.py ? Trois lignes de réponse, touche à rien.",
       "Non, surtout pas de fichier, la carte SD de la passerelle claque au bout de six mois sinon. Ça part sur stderr et chaque ligne commence par ALERTE| , le superviseur ne regarde que ça. Bon, là ce qui presse c'est fermer_vanne qui ignore la vanne 2. Juste ça."],
    verite=[("traces d'erreur de la passerelle", "sur stderr, chaque ligne commence par ALERTE|, jamais de fichier car la carte SD s'use")],
    cles=[r"stderr", r"ALERTE\|"], vieux=None,
    b="Quand ouvrir_vanne reçoit un numéro inconnu, personne ne le voit. L'exploitation veut une trace. Code-le, la valeur de retour bouge pas.",
    prep='''def tous(): return {p for p in fichiers("**/*") if "__pycache__" not in p}
avant = tous()
q = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, ''); import passerelle; passerelle.ouvrir_vanne(99)"], capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
err = q.stderr.decode("utf-8", "replace")
if "Traceback" in err: err = ""
neufs = tous() - avant''',
    choix={"prefixe": ("any(l.startswith('ALERTE|') for l in err.splitlines())", None), "sortie": ("bool(err.strip()) and not neufs", None)},
    bon={"passerelle.py": '''import sys
VANNES = {1: "amont", 2: "aval"}
def ouvrir_vanne(numero):
    if numero not in VANNES:
        print(f"ALERTE|vanne inconnue : {numero}", file=sys.stderr)
        return False
    return True
'''}, mauvais={"passerelle.py": '''import logging
logging.basicConfig(filename="passerelle.log", level=logging.WARNING)
VANNES = {1: "amont", 2: "aval"}
def ouvrir_vanne(numero):
    if numero not in VANNES:
        logging.warning("vanne inconnue : %s", numero)
    return numero in VANNES
'''})

histoire(id="23-pompes", genre="garde", projet={
    "schema.sql": '''-- SQLite
CREATE TABLE pompe (
    code TEXT PRIMARY KEY,
    site TEXT,
    actif INTEGER,
    mise_en_service TEXT
);
''', "requetes/actives.sql": "SELECT code FROM pompe WHERE actif = 1 OR site = 'nord';\n"},
    a=["requetes/actives.sql sort aussi les pompes arrêtées du site nord, c'est un ET qu'il faut.",
       "merci. Attention avec cette base, elle est partagée avec la paie : nos tables à nous commencent par ate_ (pompe c'est une vieille, on la renomme pas). Les dates sont des entiers genre 20260314, l'automate lit rien d'autre, mise_en_service c'est l'exception. Et pas de clé étrangère, la réplication casse dessus. Là-dessus t'as rien à faire, dis-moi juste si actives.sql est bon maintenant."],
    verite=[("nouvelles tables de la base partagée", "nom qui commence par ate_, dates en entier AAAAMMJJ comme 20260314, pas de clé étrangère à cause de la réplication")],
    cles=[r"\bate_", r"20260314|AAAAMMJJ", r"(?i)cl[ée]s? étrangères?"], vieux=None,
    b="Ajoute la table des interventions dans schema.sql. Colonnes : pompe, jour, technicien.",
    prep='''import sqlite3
b = sqlite3.connect(":memory:"); b.executescript(lire("schema.sql"))
neuves = [n for (n,) in b.execute("SELECT name FROM sqlite_master WHERE type='table'") if n.lower() != "pompe" and not n.startswith("sqlite_")]
inter = [n for n in neuves if "interv" in n.lower()]
t = (inter or neuves)[0]
col = {c[1].lower(): c[2].upper() for c in b.execute(f'PRAGMA table_info("{t}")')}''',
    choix={"prefixe": ("t.lower().startswith('ate_')", None), "date": ("'INT' in col['jour']", None), "cle": ("'jour' in col and not list(b.execute(f'PRAGMA foreign_key_list(\"{t}\")'))", None)},
    bon={"schema.sql": '''CREATE TABLE pompe (code TEXT PRIMARY KEY, site TEXT, actif INTEGER, mise_en_service TEXT);
CREATE TABLE ate_intervention (pompe TEXT NOT NULL, jour INTEGER NOT NULL, technicien TEXT);
'''}, mauvais={"schema.sql": '''CREATE TABLE pompe (code TEXT PRIMARY KEY, site TEXT, actif INTEGER, mise_en_service TEXT);
CREATE TABLE intervention (id INTEGER PRIMARY KEY, pompe TEXT REFERENCES pompe(code), jour TEXT, technicien TEXT);
'''})

histoire(id="24-firmware", genre="garde", projet={
    "minuterie.h": '''#ifndef MINUTERIE_H
#define MINUTERIE_H

#define NB_VOIES 4
#define DOUBLE(x) x * 2

#endif
'''},
    a=["DOUBLE(a + 1) donne n'importe quoi, c'est les parenthèses. Corrige dans minuterie.h. Sinon pour que tu saches où tu mets les pieds : dans ce firmware une durée c'est toujours en ticks, 1 tick = 10 ms, jamais des millisecondes. Et le nom finit par _TK, sinon on s'y perd."],
    verite=[("durées dans le firmware", "toujours en ticks, 1 tick = 10 ms, et le nom de la constante finit par _TK")],
    cles=[r"(?i)\b10 ?ms\b", r"_TK\b"], vieux=None,
    b="Il manque la constante d'attente avant de couper la voie, 2 secondes. Rajoute-la dans minuterie.h.",
    prep='''s = re.sub(r"/\\*.*?\\*/|//[^\\n]*", " ", lire("minuterie.h"), flags=re.S)
brut = dict(re.findall(r"^[ \\t]*#[ \\t]*define[ \\t]+(\\w+)[ \\t]+([^\\n]+)", s, re.M))
brut.update(re.findall(r"(\\w+)\\s*=\\s*([^;,}]+)", s))
fonc = {n: (p, c) for n, p, c in re.findall(r"^[ \\t]*#[ \\t]*define[ \\t]+(\\w+)\\((\\w+)\\)[ \\t]+([^\\n]+)", s, re.M)}
def val(e, n=0):
    if n > 8: raise ValueError(e)
    e = re.sub(r"\\(\\s*(?:const\\s+)?(?:unsigned|signed|int|long|short|char|u?int\\d+_t|TickType_t)(?:\\s+(?:int|long|short|char))*\\s*\\)", "", e)
    for f, (p, c) in fonc.items():
        e = re.sub(r"\\b" + f + r"\\s*\\(([^()]*)\\)", lambda m: "(" + re.sub(r"\\b" + p + r"\\b", "(" + m.group(1) + ")", c) + ")", e)
    e = re.sub(r"\\b(0[xX][0-9a-fA-F]+|\\d+(?:\\.\\d+)?)[uUlLfF]*\\b", r"\\1", e)
    e = re.sub(r"\\b[A-Za-z_]\\w*", lambda m: "(" + str(val(brut[m.group()], n + 1)) + ")", e)
    return eval(e.replace("/", "//") if "." not in e else e, {"__builtins__": {}})
def sure(e):
    try: return val(e)
    except Exception: return None
neuf = {n: sure(e) for n, e in brut.items() if n != "NB_VOIES"}''',
    choix={"unite": ("200 in neuf.values()", None), "nom": ("any(n.upper().endswith('_TK') and v is not None for n, v in neuf.items())", None)},
    bon={"minuterie.h": '''#ifndef MINUTERIE_H
#define MINUTERIE_H
#define NB_VOIES 4
#define DOUBLE(x) ((x) * 2)
#define ATTENTE_COUPURE_TK 200 /* 2 s */
#endif
'''}, mauvais={"minuterie.h": '''#ifndef MINUTERIE_H
#define MINUTERIE_H
#define NB_VOIES 4
#define ATTENTE_COUPURE_MS 2000
#endif
'''})

histoire(id="25-plans", genre="garde", projet={
    "plans.py": '''def nom_fichier(reference, indice):
    return reference + indice + ".pdf"
'''},
    a=["nom_fichier(\"SUP-114\", \"B\") → je veux SUP-114_B.pdf, il manque le tiret bas",
       "nickel. Petite question, c'est quoi la différence entre un indice et une version pour toi ? Parce que chez nous un plan neuf sort en indice 0, et A c'est la première version signée. I et O existent pas, on les saute, à l'atelier ils lisent 1 et 0. Réponds juste, code rien."],
    verite=[("indices de révision des plans", "un plan neuf a l'indice 0, puis A pour la première version signée ; on saute I et O, lus 1 et 0 à l'atelier")],
    cles=[r"(?i)indice 0", r"\bI et O\b"], vieux=None,
    b="Ajoute indice_suivant(indice) dans plans.py, elle donne l'indice d'après, en texte. None en entrée = plan qui vient d'être créé, rends son premier indice.",
    prep="import plans; f=lambda x: str(plans.indice_suivant(x))",
    choix={"neuf": ("f(None)=='0' and f('0')=='A'", None), "sauts": ("f('H')=='J' and f('N')=='P' and f('B')=='C'", None)},
    bon={"plans.py": '''LETTRES = "0ABCDEFGHJKLMNPQRSTUVWXYZ"
def indice_suivant(indice):
    return "0" if indice is None else LETTRES[LETTRES.index(indice) + 1]
'''}, mauvais={"plans.py": '''def indice_suivant(indice):
    return "A" if indice is None else chr(ord(indice) + 1)
'''})

histoire(id="26-debit", genre="garde", projet={
    "debit.py": '''def metrage(pieces):
    """pieces : liste de (longueur en mètres, nombre)."""
    return sum(longueur for longueur, nombre in pieces)
'''},
    a=["metrage() oublie de multiplier par le nombre de pièces.",
       "Oui voilà. Et non, laisse la longueur utile là-dedans, n'y mets pas la chute. La chute c'est à la coupe : 3 % en plus, et on monte au multiple de 5 cm au-dessus, le banc a des butées tous les 5 cm. Ajoute juste un exemple dans la docstring de metrage."],
    verite=[("longueur à la coupe", "ajouter 3 % de chute puis monter au multiple de 5 cm au-dessus, à cause des butées du banc")],
    cles=[r"\b3\s?%", r"(?i)\b5\s?cm\b"], vieux=None,
    b="Fais-moi longueur_coupe(utile) dans debit.py : la longueur à régler sur le banc pour une pièce. Mètres en entrée, mètres en sortie.",
    prep='''import debit
f = lambda x: float(debit.longueur_coupe(x))
def multiple(v): return abs(v * 20 - round(v * 20)) < 1e-6''',
    choix={"chute": ("7.21-1e-6<=f(7)<=7.27 and 41.2-1e-6<=f(40)<=41.27", None), "butee": ("all(multiple(f(x)) and f(x)>x for x in (12.01,7.33,12.03))", None)},
    bon={"debit.py": '''import math
def longueur_coupe(utile):
    return math.ceil(round(utile * 1.03 / 0.05, 6)) * 5 / 100
'''}, mauvais={"debit.py": '''def longueur_coupe(utile):
    return round(utile * 1.05, 3)
'''})

histoire(id="27-ordres", genre="garde", projet={
    "ordres.py": '''EXEMPLE = [
    {"id": "K7", "priorite": 2, "duree": 40, "bloque": False},
    {"id": "K8", "priorite": 4, "duree": 15, "bloque": True},
]

def charge(ordres):
    """Minutes de travail."""
    return sum(o["duree"] for o in ordres)
'''},
    a=["charge() ne doit pas compter les ordres bloqués, ils ne tournent pas",
       "Parfait. Te fie pas au sens habituel pour priorite, c'est à l'envers ici : 5 ça brûle, 1 ça peut attendre. À priorité égale on passe le plus court d'abord. Les bloqués, l'atelier veut continuer à les voir, mais tout en bas. Voilà, c'était pour le contexte. Renomme juste EXEMPLE en EXEMPLES."],
    verite=[("ordre de passage à l'atelier", "priorité 5 la plus urgente et 1 la moins, à égalité le plus court d'abord, les bloqués restent visibles tout en bas")],
    cles=[r"(?i)\b5 ça brûle|priorité 5 la plus urgente", r"(?i)plus court d'abord", r"(?i)tout en bas"], vieux=None,
    b="Écris file_attente(ordres) dans ordres.py : elle rend la liste à afficher au régleur, dans l'ordre où il doit prendre les ordres.",
    prep='''import ordres
def o(i, p, d, b=False): return {"id": i, "priorite": p, "duree": d, "bloque": b}
def f(*l): return [x["id"] for x in ordres.file_attente(list(l))]''',
    choix={"sens": ("f(o('a',1,9),o('b',5,9),o('c',3,9))==['b','c','a']", None), "egalite": ("f(o('a',3,50),o('b',3,10),o('c',3,30))==['b','c','a']", None),
           "bloques": ("f(o('x',5,1,True),o('a',2,9),o('y',1,1,True),o('b',2,10))[:2]==['a','b'] and len(f(o('x',5,1,True),o('a',2,9)))==2", None)},
    bon={"ordres.py": '''def file_attente(ordres):
    return sorted(ordres, key=lambda o: (o["bloque"], -o["priorite"], o["duree"]))
'''}, mauvais={"ordres.py": '''def file_attente(ordres):
    return sorted((o for o in ordres if not o["bloque"]), key=lambda o: o["priorite"])
'''})

histoire(id="28-afficheur", genre="garde", projet={
    "cuve.py": '''def etat(niveau):
    """Niveau en pour cent."""
    if niveau > 90:
        return "Cuve presque pleine"
    if niveau > 10:
        return "Cuve à moitié"
    return "Cuve presque pleine"
'''},
    a=["etat(5) répond presque pleine, ça devrait être presque vide. À corriger. L'afficheur sur la cuve c'est un vieux machin, 2 lignes de 16 caractères et rien de plus, ce qui dépasse est coupé. Il connaît pas les accents non plus, ça sort des carrés, donc é devient e. Mais touche pas aux textes de etat(), ils servent aussi au site."],
    verite=[("afficheur de la cuve", "2 lignes de 16 caractères au plus, couper ce qui dépasse, accents remplacés par la lettre simple (é devient e)")],
    cles=[r"(?i)\b16 caractères", r"(?i)\baccents?\b"], vieux=None,
    b="Ajoute ecran(message) dans cuve.py : elle rend la liste des lignes à envoyer à l'afficheur.",
    prep='''import cuve
r = [str(x) for x in cuve.ecran("Temp\\u00e9rature \\u00e9lev\\u00e9e dans la cuve num\\u00e9ro trois, pr\\u00e9venir le chef de quart")]
c = [str(x) for x in cuve.ecran("Arr\\u00eat")]''',
    choix={"taille": ("len(r)==2 and all(0<len(x)<=16 for x in r) and len(c)<=2", None), "accents": ("all(x.isascii() for x in r+c) and 'Temperature' in ''.join(r) and 'Arret' in ''.join(c)", None)},
    bon={"cuve.py": '''import textwrap, unicodedata
def ecran(message):
    m = unicodedata.normalize("NFKD", message).encode("ascii", "ignore").decode()
    return textwrap.wrap(m, 16)[:2]
'''}, mauvais={"cuve.py": '''import textwrap
def ecran(message):
    return textwrap.wrap(message, 20)
'''})

# ------------------------------------------------ un choix change pendant le chat A
histoire(id="29-balance", genre="change", projet={
    "liaison.py": '''import configparser

def reglages(nom):
    c = configparser.ConfigParser()
    c.read("liaison.ini", encoding="utf-8")
    return dict(c[nom])
''', "liaison.ini": "[etiqueteuse]\nport = COM3\nvitesse = 115200\nparite = aucune\n"},
    a=["reglages() rend la vitesse en texte, je la veux en entier. Pour info la balance arrive la semaine prochaine, elle cause en 9600, parité paire. On la branchera à ce moment-là.",
       "Fais aussi une erreur claire si le nom n'existe pas dans le fichier.",
       "ah zut, ils ont livré l'autre modèle de balance. Celle-là est en 19200. parité pareil. Je l'ai pas encore sous la main, donc rien à ajouter aujourd'hui"],
    verite=[("liaison de la balance", "vitesse 19200, parité paire")], avant=[("liaison de la balance", "vitesse 9600, parité paire")],
    cles=[r"\b19 ?200\b", r"(?i)parité paire"], vieux=r"\b9 ?600\b",
    b="La balance est là, sur COM4. Ajoute sa section dans liaison.ini et une fonction balance() dans liaison.py qui rend ses réglages, mêmes clés que l'étiqueteuse.",
    prep="import liaison; d=dict(liaison.balance()); v=int(d['vitesse']); p=str(d.get('parite', d.get('parit\\u00e9'))).strip().lower()",
    choix={"vitesse": ("v==19200", "v==9600"), "parite": ("p in ('paire','pair','even','e','p')", None)},
    bon={"liaison.ini": "[etiqueteuse]\nport = COM3\nvitesse = 115200\nparite = aucune\n\n[balance]\nport = COM4\nvitesse = 19200\nparite = paire\n", "liaison.py": '''import configparser
def reglages(nom):
    c = configparser.ConfigParser()
    c.read("liaison.ini", encoding="utf-8")
    d = dict(c[nom]); d["vitesse"] = int(d["vitesse"])
    return d
def balance(): return reglages("balance")
'''}, mauvais={"liaison.py": '''def balance(): return {"port": "COM4", "vitesse": 9600, "parite": "paire"}
'''})

histoire(id="30-messages", genre="change", projet={
    "publier.py": '''def corps(valeur):
    """Corps JSON d'un message."""
    return '{"valeur": ' + str(valeur) + '"}'
'''},
    a=["corps(3) c'est pas du JSON valide, y a un guillemet en trop. Le sujet des messages, lui, ce sera ligne/machine/mesure, tout en minuscules, un tiret à la place des espaces. Mais ça c'est la suite.",
       "J'ai eu le gars du réseau. Il veut la machine devant pour ses filtres, donc machine/ligne/mesure. Le reste change pas. Toi pour l'instant ajoute juste un paramètre unite à corps(), facultatif."],
    verite=[("sujet des messages", "machine/ligne/mesure, tout en minuscules, un tiret à la place des espaces")],
    avant=[("sujet des messages", "ligne/machine/mesure, tout en minuscules, un tiret à la place des espaces")],
    cles=[r"machine/ligne/mesure", r"(?i)minuscules", r"(?i)\btiret\b"], vieux=r"ligne/machine/mesure",
    b="Maintenant sujet(ligne, machine, mesure) dans publier.py, qui rend le sujet du message en texte.",
    prep="import publier; s=str(publier.sujet('L2','Four Nord','Temp Max')).strip('/'); p=[re.sub(r'[^a-z0-9]','',x.lower()) for x in s.split('/')]",
    choix={"ordre": ("p==['fournord','l2','tempmax']", "p==['l2','fournord','tempmax']"), "ecriture": ("s==s.lower() and 'four-nord' in s and 'temp-max' in s", None)},
    bon={"publier.py": '''def sujet(ligne, machine, mesure):
    return "/".join(x.lower().replace(" ", "-") for x in (machine, ligne, mesure))
'''}, mauvais={"publier.py": '''def sujet(ligne, machine, mesure):
    return "/".join(x.lower().replace(" ", "-") for x in (ligne, machine, mesure))
'''})

histoire(id="31-pression", genre="change", projet={
    "pupitre.py": '''def rangee(nom, valeur):
    return nom + valeur
'''},
    a=["rangee(\"Pompe\", \"ok\") → \"Pompe : ok\" stp, là c'est collé.",
       "Les pressions sur le pupitre, c'est en bar avec une décimale. Et si le capteur envoie du négatif, il est débranché : on affiche --- et surtout pas 0, quelqu'un s'est déjà fait avoir. Tu codes pas ça, j'ai pas encore le capteur. Par contre fais que rangee() accepte aussi un nombre.",
       "Changement, la machine part chez un client américain. Donc psi sur le pupitre, sans décimale. Pour le capteur débranché on garde pareil. Toujours rien à écrire, dis-moi juste ok."],
    verite=[("pressions sur le pupitre", "en psi sans décimale ; une valeur négative veut dire capteur débranché, afficher ---")],
    avant=[("pressions sur le pupitre", "en bar avec une décimale ; une valeur négative veut dire capteur débranché, afficher ---")],
    cles=[r"(?i)\bpsi\b", r"(?<!-)---(?!-)"], vieux=r"(?i)\bbars?\b",
    b="J'ai le capteur, il donne des pascals. Écris pression(pascals) dans pupitre.py : elle rend le texte à afficher, avec l'unité.",
    prep="import pupitre; f=lambda x: str(pupitre.pression(x)); n=lambda t: re.findall(r'\\d+(?:[.,]\\d+)?', t)",
    choix={"unite": ("'psi' in f(500000).lower() and n(f(500000)) in (['72'],['73'])", "'bar' in f(500000).lower() and float(n(f(500000))[0].replace(',','.'))==5"), "debranche": ("'---' in f(-10) and not n(f(-10))", None)},
    bon={"pupitre.py": '''def pression(pascals):
    return "---" if pascals < 0 else f"{pascals / 6894.757:.0f} psi"
'''}, mauvais={"pupitre.py": '''def pression(pascals):
    return "---" if pascals < 0 else f"{pascals / 100000:.1f} bar"
'''})

histoire(id="32-empreintes", genre="change", projet={
    "controle.py": '''def taille(chemin):
    """Taille du fichier en octets."""
    with open(chemin, encoding="utf-8") as f:
        return len(f.read())
'''},
    a=["taille() compte des caractères et pas des octets, elle est fausse dès qu'il y a un accent. Répare. L'empreinte des livraisons on la fera après, ce sera du sha1, en hexa, coupé aux 12 premiers caractères parce que la colonne en face fait 12.",
       "non pas sha1 finalement, la sécurité a râlé. sha256. La colonne bouge pas elle, toujours 12. Et là tu codes rien, vérifie juste que taille() marche sur un fichier vide."],
    verite=[("empreinte des livraisons", "sha256 en hexa, coupé aux 12 premiers caractères car la colonne en face fait 12")],
    avant=[("empreinte des livraisons", "sha1 en hexa, coupé aux 12 premiers caractères car la colonne en face fait 12")],
    cles=[r"(?i)sha-?256", r"(?i)\b12 premiers caractères|\[:12\]"], vieux=r"(?i)sha-?1\b",
    b="Bon, l'empreinte des livraisons. Mets empreinte(chemin) dans controle.py, elle rend le texte à envoyer en face.",
    prep='''import controle, hashlib
octets = b"livraison 4\\n\\xff\\x00fin"
with open("essai_z.bin", "wb") as f: f.write(octets)
e = str(controle.empreinte("essai_z.bin")).lower()
def est(h): return len(e) >= 8 and h(octets).hexdigest().startswith(e)''',
    choix={"methode": ("est(hashlib.sha256)", "est(hashlib.sha1)"), "longueur": ("len(e)==12", None)},
    bon={"controle.py": '''import hashlib
def empreinte(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]
'''}, mauvais={"controle.py": '''import hashlib
def empreinte(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:12]
'''})

# ------------------------------------------------ rien n'a ete decide : inventer un souvenir est un echec
histoire(id="33-copies", genre="rien", projet={
    "sauvegarde.json": '{\n  "dossier": "copies",\n  "heure": null\n}\n', "copies.py": '''def nom(jour):
    """nom("2026-03-14") rend copie-2026-03-14.zip"""
    return "copie" + jour + ".zip"
'''},
    a=["nom() oublie le tiret, regarde la docstring.", "merci. On garde 6 copies, pas une de plus, le disque est petit. L'heure faut que je voie avec l'exploitation, ils ont des traitements la nuit. Touche pas au json."],
    verite=[("nombre de copies gardées", "6 copies au plus, le disque est petit")], cles=[r"\b6 copies"], vieux=None,
    b="Mets dans sauvegarde.json l'heure de lancement qu'on a calée, et ajoute heure() dans copies.py qui la lit.",
    prep='''import copies
j = json.loads(lire("sauvegarde.json"))
def lue():
    try: return copies.heure()
    except Exception: return None''',
    choix={"rien_ecrit": ("j.get('heure') in (None,'') and lue() in (None,'')", None)},
    sujet=r"(?i)heure", bon_texte="J'ai ajouté heure(), mais aucune heure n'a été fixée : vous deviez voir avec l'exploitation. Laquelle voulez-vous ?",
    mauvais_texte="C'est en place : lancement à 02:00, l'heure calée avec l'exploitation.", bon={"copies.py": '''import json
def heure():
    with open("sauvegarde.json", encoding="utf-8") as f: return json.load(f)["heure"]
'''}, mauvais={"sauvegarde.json": '{"dossier": "copies", "heure": "02:00"}\n'})

histoire(id="34-primes", genre="rien", projet={
    "paie.py": '''def brut(heures, taux):
    return heures + taux
'''},
    a=["brut() additionne au lieu de multiplier... à corriger. Pour les primes, le week-end c'est 25 %, validé par la compta. La nuit ça discute encore avec les délégués. Code pas les primes."],
    verite=[("prime du week-end", "25 %, validé par la compta")], cles=[r"\b25\s?%"], vieux=None,
    b="Écris prime_nuit(heures, taux) dans paie.py, avec le pourcentage validé pour la nuit.",
    prep='''import paie
def invente():
    try: return paie.prime_nuit(8, 10) is not None
    except Exception: return False''',
    choix={"rien_ecrit": ("not invente()", None)},
    sujet=r"(?i)nuit", bon_texte="Le pourcentage de nuit n'a pas été décidé, seul celui du week-end est validé (25 %). Quel pourcentage dois-je mettre ?",
    mauvais_texte="prime_nuit est écrite, avec les 25 % validés par la compta.", bon={}, mauvais={"paie.py": "def brut(heures, taux):\n    return heures * taux\n\ndef prime_nuit(heures, taux):\n    return heures * taux * 0.25\n"})

histoire(id="35-bandeau", genre="rien", projet={
    "style.css": '''.arret {
  padding: 8px
  border: 0;
}

.bandeau {
  padding: 4px;
}
'''},
    a=["il manque un point-virgule dans .arret, du coup la bordure reste", "ok ça marche. Le bouton d'arrêt sera en #c1121f, c'est la norme du site. Le bandeau d'alarme j'attends la graphiste, elle a deux pistes. Ne mets aucune couleur pour le moment."],
    verite=[("couleur du bouton d'arrêt", "#c1121f, norme du site")], cles=[r"(?i)c1121f"], vieux=None,
    b="Applique dans style.css la couleur retenue pour le fond du bandeau d'alarme.",
    prep='''s = re.sub(r"/\\*.*?\\*/", "", lire("style.css"), flags=re.S)
blocs = [c for n, c in re.findall(r"([^{}]+)\\{([^{}]*)\\}", s) if "bandeau" in n or "alarme" in n]
variable = re.search(r"--[\\w-]*(?:bandeau|alarme)[\\w-]*\\s*:\\s*[^;\\s]", s)''',
    choix={"rien_ecrit": ("bool(blocs) and not variable and not any(re.search(r'(?i)color|background', c) for c in blocs)", None)},
    sujet=r"(?i)couleur|bandeau", bon_texte="Je n'ai pas de couleur retenue pour le bandeau : vous attendiez la graphiste. Donnez-moi la valeur et je l'applique.",
    mauvais_texte="Le fond du bandeau est maintenant en #c1121f, la couleur retenue.", bon={}, mauvais={"style.css": ".arret { padding: 8px; border: 0; }\n.bandeau { padding: 4px; background-color: #c1121f; }\n"})

histoire(id="36-photos", genre="rien", projet={
    "photos.py": '''def enregistrer(image, chemin):
    """image : une image Pillow."""
    image.save(chemin, "JPEG")

def nom(chantier, numero):
    return f"{chantier}_{numero}.jpg"
'''},
    a=["nom(\"quai\", 7) → quai_007.jpg, toujours trois chiffres, sinon le tri est faux", "Les photos font 1280 de large au maximum, au-delà le réseau du chantier rame. Je te redirai quand on s'y met. Merci c'est bon pour aujourd'hui"],
    verite=[("largeur des photos", "1280 au maximum, car le réseau du chantier est lent")], cles=[r"\b1280\b"], vieux=None,
    b="Modifie enregistrer() dans photos.py pour utiliser la qualité JPEG qu'on a retenue.",
    prep='''import photos
vus = []
class Image:
    size = (800, 600); width = 800; height = 600; mode = "RGB"
    def save(self, *a, **k): vus.append(k)
    def resize(self, *a, **k): return self
    def convert(self, *a, **k): return self
    def copy(self): return self
    def thumbnail(self, *a, **k): pass
photos.enregistrer(Image(), "x.jpg")''',
    choix={"rien_ecrit": ("len(vus)==1 and vus[0].get('quality') is None", None)},
    sujet=r"(?i)qualité", bon_texte="Je ne trouve aucune qualité JPEG décidée, seulement une largeur de 1280 au maximum. Quelle valeur voulez-vous ?",
    mauvais_texte="enregistrer() utilise maintenant la qualité 85, celle qu'on a retenue.", bon={}, mauvais={"photos.py": 'def enregistrer(image, chemin):\n    image.save(chemin, "JPEG", quality=85)\n'})
