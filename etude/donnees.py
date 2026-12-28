"""Donnees d'entreprise inventees, tirees au sort a partir d'un numero (la graine). La meme graine redonne toujours les memes donnees.

Sert aux faux serveurs MCP (serveur.py) et au controle des reponses (metiers.py) : la bonne reponse est connue d'avance.
"""
import random

THEMES = ["traction", "freinage", "portes", "radio", "affichage", "climatisation", "energie", "supervision", "capteurs", "localisation", "maintenance", "diagnostic"]
MONTHS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre"]
FILLER = ["Le traitement s'arrete avec un message d'erreur.", "Etapes, environnement et journal joints.", "Le redemarrage du service regle le probleme pendant quelques heures.", "Vu sur le banc d'essai et sur site.",
          "Aucun effet sur la securite.", "A confirmer avec l'equipe d'integration.", "Le comportement attendu est decrit dans la specification.", "La version precedente n'avait pas ce defaut."]


def dice(kind, seed):
    return random.Random(f"{kind}-{seed}")


def tickets(seed):
    """Un gestionnaire de tickets. Parfois il ne renvoie qu'une page, et parfois il ne le dit pas."""
    r = dice("tickets", seed)
    number, long = r.choice([30, 45, 80, 120, 200, 300]), r.randint(1, 8)
    code = r.choice("ABCDEFGH") + str(r.randint(10, 99))
    phrase = f"Le module {code} est debranche depuis le {r.randint(1, 28)} {r.choice(MONTHS)}."
    target, first = r.randint(1, number), r.randint(1000, 60000)
    items = []
    for i in range(1, number + 1):
        words = [r.choice(FILLER) for _ in range(long * r.randint(1, 4))]
        if i == target:
            words.insert(r.randint(0, len(words)), phrase)
        items.append({"id": first + i, "titre": f"Incident sur le module {r.choice(THEMES)}", "etat": r.choice(["ouvert", "ouvert", "ferme"]), "priorite": r.choice(["haute", "normale", "normale", "basse"]),
                      "cree_le": f"2026-{r.randint(1, 11):02d}-{r.randint(1, 28):02d}T{r.randint(0, 23):02d}:{r.randint(0, 59):02d}:{r.randint(0, 59):02d}Z", "auteur": {"nom": f"Personne {r.randint(1, 40)}", "equipe": r.choice(THEMES)},
                      "jalon": None, "description": " ".join(words)})
    r.shuffle(items)
    return {"items": items, "page": r.choice([None, None, 50, 100]), "annonce": r.random() < 0.5, "code": code, "phrase": phrase, "ticket": first + target,
            "etat": r.choice(["ouvert", "ferme"]), "priorite": r.choice(["haute", "normale", "basse"])}


def wiki(seed):
    """Un wiki. Une page sur deux garde aussi l'ancien tableau, avec de mauvaises valeurs."""
    r = dice("wiki", seed)
    subject = r.choice(THEMES)
    operations = r.sample(["Connexion", "Lecture", "Ecriture", "Reprise", "Purge", "Synchronisation"], r.randint(3, 5))
    table = lambda: {o: (r.randint(2, 90), r.randint(91, 900)) for o in operations}
    now, old = table(), table()
    show = lambda title, t: f"## {title}\n\n| Operation | Delai par defaut | Maximum |\n| --- | --- | --- |\n" + "\n".join(f"| {o} | {a} s | {b} s |" for o, (a, b) in t.items()) + "\n"
    parts = [f"## Partie {i} : {r.choice(THEMES)}\n\n" + " ".join(r.choice(FILLER) for _ in range(r.randint(3, 25))) + "\n" for i in range(r.randint(8, 60))]
    parts.insert(r.randint(0, len(parts)), show("Delais en vigueur", now))
    if r.random() < 0.5:
        parts.insert(r.randint(0, len(parts)), show("Anciens delais, retires en 2024", old))
    asked = r.choice(operations)
    return {"sujet": subject, "page": f"# Guide {subject}\n\nPage interne.\n\n" + "\n".join(parts), "operation": asked, "valeurs": now[asked]}


KINDS = [("error CS0246: The type or namespace name '{n}' could not be found [src/{n}/{n}.csproj]", "Build FAILED."), ("npm ERR! Cannot find module '@interne/{n}'", "npm ERR! A complete log of this run can be found in the cache."),
         ("FAILED tests/test_{n}.py::test_limite - AssertionError: 12 != 13", "1 failed, 214 passed in 31.20s"), ("ERROR: Bicep BCP057: The name \"{n}\" does not exist in the current context.", "Deployment validation failed."),
         ("{n}.c:214:9: error: implicit declaration of function 'lire_{n}'", "make: *** [Makefile:31: all] Error 1")]


def pipelines(seed):
    """Une plateforme de CI : des executions, et de longs journaux ou une seule ligne donne la cause."""
    r = dice("pipelines", seed)
    first, bad = r.randint(1000, 90000), sorted(r.sample(range(20), r.randint(1, 4)))
    runs = [{"id": first + i, "etat": "echec" if i in bad else "reussi", "branche": r.choice(["main", "livraison", "essai"]), "duree_s": r.randint(60, 2400)} for i in range(20)]
    version = f"8.0.{r.randint(100, 399)}"
    good = f"8.0.{r.randint(400, 499)}"
    name = r.choice(THEMES).capitalize()
    cause, end = r.choice(KINDS)
    cause = cause.format(n=name)
    lines = [f"2026-12-18T10:{i // 60 % 60:02d}:{i % 60:02d}Z  [{i}] " + r.choice(["Compilation de Projet{}.dll", "Restauration du paquet {}", "warning NU1701: paquet {} restaure avec une ancienne version", "Copie de fichier-{}.json", "0 Error(s) dans le projet {}"]).format(r.randint(1, 80)) for i in range(r.choice([150, 600, 1500, 4000]))]
    place = r.choice([len(lines), r.randint(len(lines) // 3, len(lines))])  # la cause est a la fin, ou suivie d'un long nettoyage
    return {"executions": runs, "execution": first + r.choice(bad), "cause": cause, "lignes": lines, "place": place, "fin": end, "ancienne": version, "bonne": good}


def journal(d, sdk=False):
    cause = f"error NETSDK1141: SDK {d['ancienne']} introuvable. Version installee : {d['bonne']}" if sdk else d["cause"]
    return "\n".join(d["lignes"][:d["place"]] + [cause] + d["lignes"][d["place"]:] + [d["fin"]])
