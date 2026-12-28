"""Faux serveurs MCP d'entreprise : tickets, wiki, pipelines, et « vscode » (les outils que VS Code ajoute a ceux de Copilot).

  python serveur.py tickets           toujours les memes donnees (moteur.py)
  python serveur.py tickets 17        donnees tirees au sort, numero 17 (metiers.py)
  python serveur.py tickets @graine.txt   le numero est lu dans ce fichier a chaque question (nuit.py)
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import donnees

SUBJECTS = ["paiement", "stock", "authentification", "export", "facturation", "catalogue", "livraison", "notifications", "capteur"]


def tool(name, text, props):
    return {"name": name, "description": text, "inputSchema": {"type": "object", "properties": props}}


def many(verbs, things, where):
    """Le reste du catalogue : des outils que personne n'appelle, mais que Copilot envoie."""
    return [tool(f"{v}_{t}", f"Action « {v} » sur un objet « {t} » {where}. Demande les droits correspondants, applique les regles du projet, envoie les notifications prevues "
                 "et renvoie l'objet complet avec ses liens, ses dates et son auteur.",
                 {"identifiant": {"type": "string", "description": f"Identifiant interne de l'objet {t}, tel que renvoye par les autres outils."},
                  "projet": {"type": "string", "description": "Cle du projet concerne. Obligatoire si l'identifiant n'est pas global."},
                  "options": {"type": "object", "properties": {"notifier": {"type": "boolean", "description": "Prevenir les abonnes."}, "motif": {"type": "string", "description": "Texte libre garde dans l'historique."},
                              "langue": {"type": "string", "enum": ["fr", "en", "de", "es"]}, "page": {"type": "integer"}, "taille": {"type": "integer"}}}}) for v in verbs for t in things]


def tickets():
    items = [{"id": i, "titre": f"Incident {i} sur le module {SUBJECTS[i % 9]}", "etat": "ouvert" if i % 3 else "ferme", "priorite": "haute" if i % 7 == 0 else "normale",
              "cree_le": f"2026-{1 + i * 5 % 12:02d}-{1 + i * 11 % 28:02d}", "auteur": {"nom": f"Personne {i % 13}", "profil": f"https://tickets.example/p/{i % 13}"},
              "description": f"Le traitement « {SUBJECTS[i % 9]} » s'arrete avec un message d'erreur. Etapes, environnement et journal joints. " * 6 + ("Le capteur B47 est debranche depuis le 14 mars. " if i == 94 else "")} for i in range(1, 121)]
    fields = {"type": "array", "items": {"type": "string"}, "description": "Champs a renvoyer. Par defaut tous."}
    tools = [tool("lister_tickets", "Liste les tickets, avec filtres. Renvoie un tableau JSON.", {"etat": {"type": "string", "enum": ["ouvert", "ferme"]}, "priorite": {"type": "string", "enum": ["haute", "normale"]},
                                    "limite": {"type": "integer"}, "champs": fields}),
             tool("lire_ticket", "Renvoie un ticket complet.", {"id": {"type": "integer"}, "champs": fields})]
    tools += many(("creer", "modifier", "supprimer", "archiver", "exporter", "importer", "partager", "historique", "statistiques", "rechercher", "verrouiller"), ("projet", "etiquette", "commentaire", "piece_jointe"), "du gestionnaire")

    def call(name, a):
        found = [t for t in items if a.get("etat") in (None, t["etat"]) and a.get("priorite") in (None, t["priorite"]) and a.get("id") in (None, t["id"])][:a.get("limite") or None]
        return [{k: v for k, v in t.items() if not a.get("champs") or k in a["champs"]} for t in found]
    return tools, call


def wiki():
    def page(subject):
        parts = [f"# Guide {subject}\n\nPage interne. Responsable : equipe {subject}.\n"]
        for i in range(34):
            parts.append(f"## Partie {i} : {SUBJECTS[(i + len(subject)) % 9]}\n\n" + f"Cette partie decrit le fonctionnement courant du module {subject}, etape {i}. Les reglages sont relus chaque trimestre. " * 5 + "\n")
        parts.insert(24, f"## Delais\n\n| Operation | Delai par defaut | Maximum |\n| --- | --- | --- |\n| Appel {subject} | 30 s | 120 s |\n| Reprise | 5 s | 60 s |\n")
        return "\n".join(parts)
    tools = [tool("chercher_pages", "Cherche dans le wiki. Renvoie les dix meilleures pages avec un extrait.", {"query": {"type": "string"}}), tool("lire_page", "Renvoie une page complete en Markdown.", {"titre": {"type": "string"}})]
    tools += many(("creer", "deplacer", "archiver", "traduire", "exporter"), ("page", "espace", "modele", "commentaire"), "du wiki")
    return tools, lambda name, a: page(a.get("titre", "paiement")) if name == "lire_page" else {"resultats": [{"titre": s, "extrait": page(s)[:1800], "url": f"https://wiki.example/{s}"} for s in SUBJECTS]}


def pipelines():
    log = "\n".join(f"2026-12-18T10:{i // 60 % 60:02d}:{i % 60:02d}Z  [{i}/900] Compilation de Projet{i % 40}.csproj -> bin/Release/net10.0/Projet{i % 40}.dll" for i in range(900))
    log += "\nerror CS0246: Le type 'RemiseClient' est introuvable [src/Ordering.API/Ordering.API.csproj]\nBuild FAILED. 1 Error(s)"
    tools = [tool("lire_journal", "Renvoie le journal complet d'une execution.", {"execution": {"type": "integer"}}), tool("lister_executions", "Liste les dernieres executions.", {"etat": {"type": "string"}})]
    tools += many(("lancer", "annuler", "approuver", "planifier", "exporter"), ("execution", "environnement", "variable", "agent"), "des pipelines")
    return tools, lambda name, a: log if name == "lire_journal" else [{"id": 100 + i, "etat": "echec" if i == 3 else "reussi", "branche": "main"} for i in range(20)]


def vscode():
    return many(("ouvrir", "fermer", "lire", "executer", "configurer", "rechercher", "afficher", "installer", "deboguer", "actualiser", "renommer"),
                ("navigateur", "notebook", "terminal", "extension", "tache", "environnement", "diagramme"), "dans l'editeur")[:76], lambda name, a: "ok"


def drawn(name, seed):
    """Le meme catalogue d'outils, avec d'autres donnees."""
    if name == "tickets":
        tools, _ = tickets()
        tools[0]["inputSchema"]["properties"]["priorite"]["enum"] = ["haute", "normale", "basse"]
        tools[0]["inputSchema"]["properties"]["page"] = {"type": "integer", "description": "Numero de page, a partir de 1."}
        d = donnees.tickets(seed)

        def call(name, a):
            found = [t for t in d["items"] if all(a.get(k) in (None, t[k]) for k in ("etat", "priorite", "id"))]
            size = min(a.get("limite") or 10**6, d["page"] or 10**6)
            begin = (max(a.get("page") or 1, 1) - 1) * size
            page = [{k: v for k, v in t.items() if not a.get("champs") or k in a["champs"]} for t in found[begin:begin + size]]
            return {"tickets": page, "total": len(found)} if d["annonce"] else page
        return tools, call
    if name == "wiki":
        d = donnees.wiki(seed)
        others = [donnees.wiki(f"{seed}-{i}") for i in range(12)]
        pages = {**{o["sujet"]: o["page"] for o in others}, d["sujet"]: d["page"]}
        return wiki()[0], lambda name, a: pages.get(a.get("titre"), "Page introuvable.") if name == "lire_page" else {"resultats": [{"titre": s, "extrait": p[:1500], "url": f"https://wiki.example/{s}"} for s, p in pages.items()]}
    if name == "pipelines":
        sdk = str(seed).startswith("sdk")
        d = donnees.pipelines(seed)
        log = donnees.journal(d, sdk)
        return pipelines()[0], lambda name, a: (log if a.get("execution") == d["execution"] else "Reussi.") if name == "lire_journal" else [x for x in d["executions"] if a.get("etat") in (None, x["etat"])]
    return vscode()


if __name__ == "__main__":
    name = sys.argv[1]
    seed = sys.argv[2] if len(sys.argv) > 2 else ""
    seen = Path(seed[1:]).read_text(encoding="utf-8").strip() if seed.startswith("@") else seed  # @fichier : relu a chaque question, pour un serveur que VS Code garde ouvert
    tools, call = drawn(name, seen) if seed else {"tickets": tickets, "wiki": wiki, "pipelines": pipelines, "vscode": vscode}[name]()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        m = json.loads(line)
        p = m.get("params") or {}
        if m.get("id") is None:
            continue
        if seed.startswith("@") and seen != (now := Path(seed[1:]).read_text(encoding="utf-8").strip()):
            seen, (tools, call) = now, drawn(name, now)
        if m["method"] == "initialize":
            r = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": name, "version": "1"}}
        elif m["method"] == "tools/list":
            r = {"tools": tools}
        elif m["method"] == "tools/call":
            d = call(p["name"], p.get("arguments") or {})
            r = {"content": [{"type": "text", "text": d if isinstance(d, str) else json.dumps(d, indent=2, ensure_ascii=False)}]}
        else:
            r = {}
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}, ensure_ascii=False), flush=True)
