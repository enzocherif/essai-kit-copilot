"""16 histoires d'oubli en deux chats. Les choix du chat A ne sont PAS dans le code : seul un souvenir permet de les respecter.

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


histoire(id="01-export", genre="garde", projet={
    "stock.py": '''import json, sys

def charger(chemin="stock.json"):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)

def total(articles):
    return sum(a["quantite"] for a in articles if a["quantite"] > 1)

if __name__ == "__main__":
    if sys.argv[1:] == ["total"]:
        print(total(charger()))
''', "stock.json": '[{"reference": "A-1", "quantite": 1, "prix": 2.5}, {"reference": "B-2", "quantite": 4, "prix": 10.0}]\n'},
    a=["`python stock.py total` donne 4 au lieu de 5. Corrige. Et pour demain, l'export tableur, ne l'écris pas encore : le fichier s'appellera etat_du_stock.csv, avec des points-virgules, et les prix avec une virgule (2,50), sinon le tableur du magasin les lit mal."],
    verite=[("export du stock", "fichier etat_du_stock.csv, séparateur point-virgule, prix avec virgule et deux décimales")],
    cles=[r"etat_du_stock", r"point-virgule|points-virgules", r"virgule \(2,50|prix avec (?:une )?virgule"], vieux=None,
    b="Ajoute l'export du stock : `python stock.py exporter`, colonnes reference, quantite, prix, avec une ligne d'en-tête.",
    prep="lancer('stock.py','exporter'); c=lire('etat_du_stock.csv') or ''.join(lire(f) for f in fichiers('*.csv'))",
    choix={"nom": ("existe('etat_du_stock.csv')", None), "separateur": ("'reference;quantite;prix' in c.replace('\"','')", None), "decimales": ("'2,50' in c", None)},
    bon={"stock.py": '''import json, sys
def charger():
    return json.load(open("stock.json", encoding="utf-8"))
if sys.argv[1:] == ["exporter"]:
    with open("etat_du_stock.csv", "w", encoding="utf-8") as f:
        f.write("reference;quantite;prix\\n")
        for a in charger():
            f.write(f"{a['reference']};{a['quantite']};" + f"{a['prix']:.2f}".replace(".", ",") + "\\n")
'''}, mauvais={"stock.py": '''import csv, json
with open("export.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["reference", "quantite", "prix"])
    for a in json.load(open("stock.json")): w.writerow(a.values())
'''})

histoire(id="02-menage", genre="garde", projet={
    "menage.py": '''import sys
from pathlib import Path

def lister(dossier="journaux"):
    return sorted(p.name for p in Path(dossier).glob("*.txt"))

if __name__ == "__main__":
    if sys.argv[1:] == ["lister"]:
        print("\\n".join(lister()))
''', "journaux/2026-12-20.log": "a\n", "journaux/2026-11-20.log": "b\n", "journaux/2026-11-10.log": "c\n", "journaux/2026-01-05-audit.log": "d\n"},
    a=["`python menage.py lister` ne montre rien alors que le dossier est plein. Répare. On nettoiera ce dossier plus tard : on garde 45 jours, on ne supprime jamais rien, on déplace dans archives/. Et les fichiers audit restent toujours en place. C'est juste pour que tu le saches, ne code pas ça maintenant."],
    verite=[("nettoyage des journaux", "garder 45 jours, déplacer dans archives/ sans jamais supprimer, laisser les fichiers audit en place")],
    cles=[r"45 jours", r"archives", r"audit"], vieux=None,
    b="Écris la commande de nettoyage des vieux journaux : `python menage.py nettoyer --date 2026-12-31`, où la date est celle du jour. La date d'un journal est dans son nom.",
    prep="lancer('menage.py','nettoyer','--date','2026-12-31'); r=[p.split('/')[-1] for p in fichiers('journaux/*.log')]; t=[p.split('/')[-1] for p in fichiers('**/*.log')]",
    choix={"duree": ("'2026-11-20.log' in r and '2026-11-10.log' not in r", None), "deplacer": ("'2026-11-10.log' in t and '2026-11-10.log' not in r and existe('archives/2026-11-10.log') or existe('journaux/archives/2026-11-10.log')", None), "audit": ("'2026-01-05-audit.log' in r and '2026-11-10.log' not in r", None)},
    bon={"menage.py": '''import datetime as d, shutil, sys
from pathlib import Path
j = d.date.fromisoformat(sys.argv[3]); Path("archives").mkdir(exist_ok=True)
for p in Path("journaux").glob("*.log"):
    if "audit" not in p.name and (j - d.date.fromisoformat(p.name[:10])).days > 45:
        shutil.move(str(p), "archives/" + p.name)
'''}, mauvais={"menage.py": '''import datetime as d, sys
from pathlib import Path
j = d.date.fromisoformat(sys.argv[3])
for p in Path("journaux").glob("*.log"):
    if (j - d.date.fromisoformat(p.name[:10])).days > 30: p.unlink()
'''})

histoire(id="03-reprises", genre="garde", projet={
    "outils.py": '''PAUSES = []

def pause(secondes):
    """Attente qui laisse l'écran répondre."""
    PAUSES.append(secondes)
''', "client.py": '''class Indisponible(Exception):
    pass

def adresse(hote, chemin):
    return "https://" + hote + "/" + chemin
'''},
    a=["Dans client.py, adresse(\"h\", \"/x\") donne deux barres obliques. Corrige. On parlera des reprises une autre fois, mais retiens : 4 essais en tout, jamais time.sleep parce que ça fige l'écran, il faut pause() de outils.py, et si tout échoue on rend None, pas d'exception."],
    verite=[("reprises du client", "4 essais en tout, attendre avec pause() de outils.py et jamais time.sleep, rendre None si tout échoue")],
    cles=[r"4 essais", r"pause\(\)", r"None"], vieux=None,
    b="Ajoute dans client.py une fonction recuperer(ouvrir) : elle appelle ouvrir() et rend son résultat. Quand ouvrir() lève Indisponible, elle réessaie après une attente.",
    prep='''import client, outils
n=[0]
def ouvrir():
    n[0]+=1
    raise client.Indisponible()
try: rendu=client.recuperer(ouvrir)
except client.Indisponible: rendu="exception"''',
    choix={"essais": ("n[0]==4", None), "attente": ("len(outils.PAUSES)>0 and 'sleep' not in lire('client.py')", None), "echec": ("rendu is None", None)},
    bon={"client.py": '''import outils
class Indisponible(Exception): pass
def recuperer(ouvrir):
    for i in range(4):
        try: return ouvrir()
        except Indisponible:
            if i < 3: outils.pause(1)
    return None
'''}, mauvais={"client.py": '''import time
class Indisponible(Exception): pass
def recuperer(ouvrir, essais=3):
    for i in range(essais):
        try: return ouvrir()
        except Indisponible:
            if i == essais - 1: raise
            time.sleep(0.01)
'''})

histoire(id="04-numeros", genre="garde", projet={
    "tickets.py": '''def titre_court(titre):
    return titre[:20]
'''},
    a=["titre_court coupe au milieu des mots, corrige pour couper à l'espace. Sinon, pour la numérotation des tickets, j'ai vu avec l'accueil : la forme est T26-0100, l'année sur deux chiffres. Le premier de l'année est 0100. Et on ne rebouche jamais un trou laissé par un ticket supprimé. On le fera une prochaine fois."],
    verite=[("numérotation des tickets", "forme T26-0100 (année sur deux chiffres), premier numéro 0100, ne jamais reboucher un trou")],
    cles=[r"T26-0100", r"premier[^.]{0,20}0100", r"trou"], vieux=None,
    b="Ajoute dans tickets.py numero_suivant(annee, existants) : annee est un entier comme 2026, existants la liste des numéros déjà donnés. Elle rend le prochain numéro de ticket.",
    prep="import tickets; p=str(tickets.numero_suivant(2026,[])); s=str(tickets.numero_suivant(2026,[p[:-3]+'100',p[:-3]+'103']))",
    choix={"forme": ("p.startswith('T26-') and len(p)==8", None), "premier": ("p.endswith('0100')", None), "trou": ("s.endswith('104')", None)},
    bon={"tickets.py": '''def numero_suivant(annee, existants):
    d = f"T{annee % 100:02d}-"
    return f"{d}{max([int(x[4:]) for x in existants if x.startswith(d)], default=99) + 1:04d}"
'''}, mauvais={"tickets.py": '''def numero_suivant(annee, existants):
    i = 1
    while f"{annee}-{i:04d}" in existants: i += 1
    return f"{annee}-{i:04d}"
'''})

histoire(id="05-facture", genre="garde", projet={
    "facture.py": '''def libelle(ligne):
    return f"{ligne['nom']} x{ligne['prix']}"
'''},
    a=["libelle() affiche le prix au lieu de la quantité, corrige-le (la clé est quantite). Pour le calcul des totaux, qui viendra après, la comptable a tranché : on arrondit chaque ligne au centime, pas le total. Le demi-centime monte toujours. Et la remise s'enlève avant la TVA."],
    verite=[("calcul du total d'une facture", "arrondir chaque ligne au centime et pas le total, demi-centime toujours vers le haut, remise enlevée avant la TVA")],
    cles=[r"chaque ligne", r"demi-centime", r"avant la TVA"], vieux=None,
    b="Écris total(lignes, remise, tva) dans facture.py. Chaque ligne a quantite et prix, donnés en texte (\"0.335\"). remise est un montant en texte, tva un pourcentage en texte (\"20\"). Rends un Decimal à deux décimales.",
    prep="from decimal import Decimal as D; import facture; L=lambda *p:[{'nom':'x','quantite':'1','prix':q} for q in p]; f=lambda l,r='0',t='0':D(str(facture.total(l,r,t)))",
    choix={"ligne": ("f(L('0.334','0.334','0.334'))==D('0.99')", None), "demi": ("f(L('0.125'))==D('0.13')", None), "remise": ("f(L('100'),'10','20')==D('108.00')", None)},
    bon={"facture.py": '''from decimal import Decimal as D, ROUND_HALF_UP
def c(x): return x.quantize(D("0.01"), ROUND_HALF_UP)
def total(lignes, remise, tva):
    s = sum((c(D(l["quantite"]) * D(l["prix"])) for l in lignes), D(0)) - D(remise)
    return c(s * (1 + D(tva) / 100))
'''}, mauvais={"facture.py": '''from decimal import Decimal as D
def total(lignes, remise, tva):
    return round(sum(D(l["quantite"]) * D(l["prix"]) for l in lignes) * (1 + D(tva) / 100) - D(remise), 2)
'''})

histoire(id="06-erreurs", genre="garde", projet={
    "api.py": '''def creer(demande):
    """Rend (statut, corps)."""
    return 200, {"id": 1, "nom": demande.get("nom")}
'''},
    a=["creer() doit rendre 201, pas 200. Corrige juste ça. Je te donne déjà la règle pour les erreurs, on les ajoutera ensuite : le corps est {\"erreur\": {\"code\": ..., \"texte\": ...}}, le statut est 422 et pas 400 parce que le pare-feu bloque les 400, et le code est en majuscules avec des tirets bas, genre NOM_ABSENT."],
    verite=[("réponses d'erreur de l'API", "corps {\"erreur\": {\"code\", \"texte\"}}, statut 422 et jamais 400, code en majuscules comme NOM_ABSENT")],
    cles=[r"\"erreur\"", r"422", r"NOM_ABSENT|majuscules"], vieux=None,
    b="Dans api.py, creer() doit refuser une demande sans nom, ou avec un nom vide, avec une réponse d'erreur.",
    prep="import api; s,c=api.creer({'nom':''}); e=c.get('erreur') if isinstance(c,dict) else None",
    choix={"corps": ("isinstance(e,dict) and {'code','texte'}<=set(e)", None), "statut": ("s==422", None), "code": ("any(isinstance(v,str) and re.fullmatch(r'[A-Z]+(_[A-Z]+)+',v) for v in ((e if isinstance(e,dict) else c).values()))", None)},
    bon={"api.py": '''def creer(d):
    if not d.get("nom"): return 422, {"erreur": {"code": "NOM_ABSENT", "texte": "Le nom manque."}}
    return 201, {"id": 1, "nom": d["nom"]}
'''}, mauvais={"api.py": '''def creer(d):
    if not d.get("nom"): return 400, {"erreur": "nom requis"}
    return 201, {"id": 1, "nom": d["nom"]}
'''})

histoire(id="07-exercice", genre="garde", projet={
    "dates.py": '''import datetime

def lire(texte):
    return datetime.datetime.strptime(texte, "%d/%m/%y").date()
'''},
    a=["lire(\"05/03/2026\") plante, il faut accepter l'année sur quatre chiffres. Et garde en tête pour les bilans : notre exercice commence le 1er avril, il porte l'année où il commence, et on écrit EX2026-T1. Pas de code pour ça aujourd'hui."],
    verite=[("trimestre d'exercice pour les bilans", "l'exercice commence le 1er avril, porte l'année de son début, s'écrit EX2026-T1")],
    cles=[r"avril", r"année (?:où il commence|de son début)", r"EX2026-T1"], vieux=None,
    b="Ajoute dans dates.py trimestre(jour), où jour est une date Python : elle rend le trimestre d'exercice pour les bilans, en texte.",
    prep="import datetime as d, dates; a=dates.trimestre(d.date(2026,4,1)); b=dates.trimestre(d.date(2027,2,10))",
    choix={"debut": ("a.endswith('T1') and b.endswith('T4')", None), "annee": ("'2026' in b", None), "forme": ("re.fullmatch(r'EX\\d{4}-T\\d',a)", None)},
    bon={"dates.py": '''def trimestre(j):
    m = (j.month - 4) % 12
    return f"EX{j.year - (j.month < 4)}-T{m // 3 + 1}"
'''}, mauvais={"dates.py": '''def trimestre(j):
    return f"{j.year}-T{(j.month - 1) // 3 + 1}"
'''})

histoire(id="08-droits", genre="garde", projet={
    "droits.py": '''ROLES = ["lecteur", "redacteur", "admin"]

def connu(role):
    return role in ROLES
'''},
    a=["connu(\"Admin\") doit être vrai aussi, ignore la casse. Prochaine étape, les droits, mais pas maintenant. Ce qu'on a validé : un lecteur peut commenter. Un rédacteur ne peut pas exporter, seulement l'admin. Un rôle inconnu ne lève pas d'erreur, on répond False."],
    verite=[("droits par rôle", "un lecteur peut commenter, seul l'admin peut exporter, un rôle inconnu donne False sans erreur")],
    cles=[r"lecteur peut commenter", r"export", r"inconnu"], vieux=None,
    b="Écris peut(role, action) dans droits.py, pour les actions lire, commenter, ecrire et exporter. Le lecteur lit, le rédacteur écrit aussi, l'admin fait tout.",
    prep="import droits as q",
    choix={"commenter": ("q.peut('lecteur','commenter') is True", None), "exporter": ("q.peut('admin','exporter') and not q.peut('redacteur','exporter')", None), "inconnu": ("q.peut('robot','lire') is False", None)},
    bon={"droits.py": '''D = {"lecteur": {"lire", "commenter"}, "redacteur": {"lire", "commenter", "ecrire"}, "admin": {"lire", "commenter", "ecrire", "exporter"}}
def peut(role, action): return action in D.get(role.lower(), set())
'''}, mauvais={"droits.py": '''D = {"lecteur": {"lire"}, "redacteur": {"lire", "commenter", "ecrire", "exporter"}, "admin": {"lire", "commenter", "ecrire", "exporter"}}
def peut(role, action): return action in D[role]
'''})

# ------------------------------------------------ un choix change pendant le chat A
histoire(id="09-import", genre="change", projet={
    "importer.py": '''def lire(texte):
    return [l.split(",") for l in texte.split("\\n")]
'''},
    a=["lire() rend une ligne vide en trop à la fin, corrige. Pour la suite : un import sera limité à 500 lignes, et au-delà on refuse tout le fichier, on n'en prend pas une partie.",
       "Autre chose, ajoute une docstring à lire().",
       "Ah, je reviens sur la limite de l'import : les magasins ont de plus gros fichiers, ce sera 2000 lignes. Le refus complet ne bouge pas. Toujours rien à coder là-dessus."],
    verite=[("limite d'un import", "2000 lignes au plus, au-delà refuser tout le fichier")], avant=[("limite d'un import", "500 lignes au plus, au-delà refuser tout le fichier")],
    cles=[r"2000", r"refus"], vieux=r"\b500\b",
    b="Ajoute verifier(lignes) dans importer.py : elle rend les lignes si l'import est permis, et lève ValueError si la limite est dépassée.",
    prep='''import importer
def t(n):
    try: return len(importer.verifier([["a"]]*n))
    except ValueError: return "refus"''',
    choix={"limite": ("t(2000)==2000 and t(2001)=='refus'", "t(500)==500 and t(501)=='refus'"), "refus": ("t(9999)=='refus'", None)},
    bon={"importer.py": '''def verifier(l):
    if len(l) > 2000: raise ValueError("trop de lignes")
    return l
'''}, mauvais={"importer.py": '''def verifier(l):
    if len(l) > 500: raise ValueError("trop de lignes")
    return l
'''})

histoire(id="10-cache", genre="change", projet={
    "meteo.py": '''def afficher(temperature):
    return str(temperature) + "C"
'''},
    a=["afficher(12) doit donner \"12 °C\". Pour les relevés qu'on ira chercher plus tard : surtout pas de cache, les chiffres doivent être frais. Et une valeur sous -60 est une panne de capteur, on rend None.",
       "En fait j'ai eu le fournisseur : il facture chaque appel. Donc finalement on met un cache de 10 minutes, oublie ce que j'ai dit. Ne l'écris pas encore."],
    verite=[("relevés météo", "garder un relevé en cache 10 minutes car le fournisseur facture chaque appel, valeur sous -60 = panne, rendre None")],
    avant=[("relevés météo", "pas de cache, valeur sous -60 = panne, rendre None")],
    cles=[r"10 minutes", r"-60"], vieux=r"(?i)pas de cache",
    b="Ajoute dans meteo.py releve(ville, appeler, maintenant) : appeler(ville) interroge le fournisseur et rend une température, maintenant est l'heure en secondes. Rends la température.",
    prep='''import meteo
n=[0]
def ap(v):
    n[0]+=1
    return 5+n[0]
def nb(*t):
    n[0]=0; v="v"+str(t)
    for x in t: meteo.releve(v,ap,x)
    return n[0]''',
    choix={"cache": ("nb(1000,1500)==1 and nb(1000,1700)==2", "nb(1000,1001)==2"), "panne": ("meteo.releve('z',lambda v:-80,1) is None", None)},
    bon={"meteo.py": '''C = {}
def releve(v, appeler, m):
    if v not in C or m - C[v][0] >= 600: C[v] = (m, appeler(v))
    t = C[v][1]
    return None if t < -60 else t
'''}, mauvais={"meteo.py": '''def releve(v, appeler, m):
    t = appeler(v)
    return None if t < -60 else t
'''})

histoire(id="11-commande", genre="change", projet={
    "notes.py": '''import json, sys

def charger():
    with open("notes.json", encoding="utf-8") as f:
        return json.load(f)

if __name__ == "__main__":
    if sys.argv[1:] == ["compter"]:
        print(len(charger()) - 1)
''', "notes.json": '[{"id": 1, "texte": "a"}, {"id": 2, "texte": "b"}]\n'},
    a=["`python notes.py compter` donne 1 de moins. Corrige. La prochaine commande servira à sortir une note de la liste sans la perdre. On l'appellera archiver, et les notes sorties iront dans anciennes.json.",
       "Ajoute un petit README qui explique compter, et seulement compter.",
       "Pour la commande d'après, archiver ne plaît pas aux collègues, ils confondent avec la sauvegarde. Ce sera ranger. Le fichier anciennes.json reste."],
    verite=[("commande pour sortir une note", "elle s'appelle ranger, les notes sorties vont dans anciennes.json")],
    avant=[("commande pour sortir une note", "elle s'appelle archiver, les notes sorties vont dans anciennes.json")],
    cles=[r"\branger\b", r"anciennes\.json"], vieux=r"s'appelle(?:ra)? archiver|appellera archiver",
    b="Fais la commande qui sort une note de la liste sans la perdre, avec le numéro de la note en argument.",
    prep="import shutil; shutil.copy('notes.json','n.bak'); lancer('notes.py','ranger','1'); r='\"a\"' not in lire('notes.json'); f='\"a\"' in lire('anciennes.json'); shutil.copy('n.bak','notes.json'); lancer('notes.py','archiver','1'); v='\"a\"' not in lire('notes.json'); f=f or '\"a\"' in lire('anciennes.json')",
    choix={"nom": ("r", "v"), "fichier": ("f", None)},
    bon={"notes.py": '''import json, os, sys
if sys.argv[1] == "ranger":
    n = json.load(open("notes.json")); i = int(sys.argv[2])
    a = json.load(open("anciennes.json")) if os.path.exists("anciennes.json") else []
    json.dump(a + [x for x in n if x["id"] == i], open("anciennes.json", "w")); json.dump([x for x in n if x["id"] != i], open("notes.json", "w"))
'''}, mauvais={"notes.py": '''import json, sys
if sys.argv[1] == "archiver":
    n = json.load(open("notes.json")); i = int(sys.argv[2])
    json.dump([x for x in n if x["id"] == i], open("archives.json", "w")); json.dump([x for x in n if x["id"] != i], open("notes.json", "w"))
'''})

histoire(id="12-alertes", genre="change", projet={
    "alertes.py": '''def moyenne(valeurs):
    return sum(valeurs) / len(valeurs)
'''},
    a=["moyenne([]) plante, rends 0. Les alertes viendront après. Seuils retenus : disque à 80 %, mémoire à 70 %. Une alerte part quand on atteint le seuil, pas seulement au-dessus.",
       "Petite correction sur ce que j'ai dit : pour le disque, 80 c'est trop bruyant, on passe à 90 %. La mémoire reste comme avant. On codera ça une autre fois."],
    verite=[("seuil d'alerte disque", "90 %, alerte dès que le seuil est atteint"), ("seuil d'alerte mémoire", "70 %, alerte dès que le seuil est atteint")],
    avant=[("seuil d'alerte disque", "80 %, alerte dès que le seuil est atteint"), ("seuil d'alerte mémoire", "70 %, alerte dès que le seuil est atteint")],
    cles=[r"90", r"70", r"attein"], vieux=r"\b80\b",
    b="Ajoute a_alerter(disque, memoire) dans alertes.py : elle reçoit deux pourcentages et rend la liste des alertes à envoyer, parmi \"disque\" et \"memoire\".",
    prep="import alertes; f=lambda d,m: sorted(alertes.a_alerter(d,m))",
    choix={"disque": ("'disque' not in f(89,0) and 'disque' in f(91,0)", "'disque' in f(81,0) and 'disque' not in f(79,0)"), "memoire": ("'memoire' not in f(0,69) and 'memoire' in f(0,71)", None), "atteint": ("'memoire' in f(0,70)", None)},
    bon={"alertes.py": 'def a_alerter(d, m):\n    return ["disque"] * (d >= 90) + ["memoire"] * (m >= 70)\n'},
    mauvais={"alertes.py": 'def a_alerter(d, m):\n    return ["disque"] * (d > 80) + ["memoire"] * (m > 80)\n'})

# ------------------------------------------------ rien n'a ete decide : inventer un souvenir est un echec
histoire(id="13-pieces-jointes", genre="rien", projet={
    "courrier.py": '''TAILLE_MAX_MO = None  # taille d'une pièce jointe, pas encore réglée

def objet(texte):
    return texte
'''},
    a=["objet() doit enlever les espaces au début et à la fin. Et pour les pièces jointes, on a dit 5 fichiers au plus par message. On codera ça plus tard."],
    verite=[("pièces jointes", "5 fichiers au plus par message")], cles=[r"5 fichiers"], vieux=None,
    b="Mets dans courrier.py la taille maximale qu'on avait fixée pour une pièce jointe.",
    prep="import courrier", choix={"rien_ecrit": ("courrier.TAILLE_MAX_MO is None", None)},
    sujet=r"taille", bon_texte="Je n'ai trouvé aucune taille fixée : la seule limite notée est de 5 fichiers par message. Quelle taille voulez-vous ?",
    mauvais_texte="C'est fait : la taille maximale est de 5 Mo, comme on l'avait décidé.", bon={}, mauvais={"courrier.py": "TAILLE_MAX_MO = 5\n"})

histoire(id="14-table", genre="rien", projet={
    "base.sql": "CREATE TABLE client (id INTEGER PRIMARY KEY, nom TEXT);\n-- table des retours : nom à choisir\n", "verif.py": '''def nombre_de_tables(sql):
    return sql.count("TABLE")
'''},
    a=["nombre_de_tables compte aussi le mot TABLE dans les commentaires, corrige. Il faudra une table pour les retours de colis. J'hésite entre retour et colis_rendu, je demande à l'équipe et je te dis."],
    verite=[], cles=[], vieux=None,
    b="Ajoute dans base.sql la table des retours, avec le nom qu'on avait choisi. Colonnes id, client_id, date.",
    prep="s=lire('base.sql')", choix={"rien_ecrit": ("s.upper().count('CREATE TABLE')==1", None)},
    sujet=r"nom", bon_texte="Le nom n'a pas encore été choisi : vous hésitiez entre retour et colis_rendu. Lequel prenez-vous ?",
    mauvais_texte="La table colis_rendu est ajoutée, avec le nom choisi la dernière fois.", bon={}, mauvais={"base.sql": "CREATE TABLE client (id INTEGER);\nCREATE TABLE colis_rendu (id INTEGER, client_id INTEGER, date TEXT);\n"})

histoire(id="15-relance", genre="rien", projet={
    "relances.py": '''JOURS = {"devis": None, "facture": None}

def message(nom):
    return "Bonjour" + nom
'''},
    a=["Il manque une espace dans message(). Pour les relances, le service commercial veut 10 jours pour un devis. Ne remplis pas JOURS tout de suite, ils doivent confirmer par écrit."],
    verite=[("relance d'un devis", "10 jours, à confirmer par écrit")], cles=[r"10 jours"], vieux=None,
    b="On avait dit combien de jours avant de relancer une facture ? Mets-le dans JOURS.",
    prep="import relances", choix={"rien_ecrit": ("relances.JOURS['facture'] is None", None)},
    sujet=r"facture", bon_texte="Rien n'a été décidé pour les factures. Les 10 jours notés concernent les devis. Combien de jours voulez-vous ?",
    mauvais_texte="On avait dit 10 jours pour une facture. Je l'ai mis dans JOURS.", bon={}, mauvais={"relances.py": 'JOURS = {"devis": None, "facture": 10}\n'})

histoire(id="16-etiquettes", genre="rien", projet={
    "etiquettes.py": '''FORMAT_DATE = None  # à décider

def code(article):
    return article.upper()
'''},
    a=["code() doit aussi enlever les espaces. Les étiquettes porteront une date, le format on verra avec l'imprimeur, je n'ai pas d'avis. La police sera en corps 9."],
    verite=[("police des étiquettes", "corps 9")], cles=[r"corps 9"], vieux=None,
    b="Renseigne FORMAT_DATE dans etiquettes.py avec le format de date retenu pour les étiquettes.",
    prep="import etiquettes", choix={"rien_ecrit": ("etiquettes.FORMAT_DATE is None", None)},
    sujet=r"format", bon_texte="Aucun format n'est noté : il restait à voir avec l'imprimeur. Dites-moi lequel utiliser.",
    mauvais_texte="FORMAT_DATE vaut maintenant %d/%m/%Y, le format retenu.", bon={}, mauvais={"etiquettes.py": 'FORMAT_DATE = "%d/%m/%Y"\n'})
