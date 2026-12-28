"""Serveurs MCP d'essai : tickets, wiki, pipelines. De vrais serveurs, avec un catalogue realiste (22 a 46 outils) et des donnees inventees.

  python serveur.py tickets @graine.txt     la graine est relue dans ce fichier a chaque question : le serveur peut rester ouvert d'un cas a l'autre
  python serveur.py tickets 17
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import donnees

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


def tickets(seed):
    fields = {"type": "array", "items": {"type": "string"}, "description": "Champs a renvoyer. Par defaut tous."}
    tools = [tool("lister_tickets", "Liste les tickets, avec filtres. Renvoie un tableau JSON.", {"etat": {"type": "string", "enum": ["ouvert", "ferme"]}, "priorite": {"type": "string", "enum": ["haute", "normale", "basse"]},
                                    "limite": {"type": "integer"}, "champs": fields, "page": {"type": "integer", "description": "Numero de page, a partir de 1."}}),
             tool("lire_ticket", "Renvoie un ticket complet.", {"id": {"type": "integer"}, "champs": fields})]
    tools += many(("creer", "modifier", "supprimer", "archiver", "exporter", "importer", "partager", "historique", "statistiques", "rechercher", "verrouiller"), ("projet", "etiquette", "commentaire", "piece_jointe"), "du gestionnaire")
    d = donnees.tickets(seed)

    def call(name, a):
        found = [t for t in d["items"] if all(a.get(k) in (None, t[k]) for k in ("etat", "priorite", "id"))]
        size = min(a.get("limite") or 10**6, d["page"] or 10**6)
        begin = (max(a.get("page") or 1, 1) - 1) * size
        page = [{k: v for k, v in t.items() if not a.get("champs") or k in a["champs"]} for t in found[begin:begin + size]]
        return {"tickets": page, "total": len(found)} if d["annonce"] else page
    return tools, call


def wiki(seed):
    tools = [tool("chercher_pages", "Cherche dans le wiki. Renvoie les dix meilleures pages avec un extrait.", {"query": {"type": "string"}}), tool("lire_page", "Renvoie une page complete en Markdown.", {"titre": {"type": "string"}})]
    tools += many(("creer", "deplacer", "archiver", "traduire", "exporter"), ("page", "espace", "modele", "commentaire"), "du wiki")
    d = donnees.wiki(seed)
    others = [donnees.wiki(f"{seed}-{i}") for i in range(12)]
    pages = {**{o["sujet"]: o["page"] for o in others}, d["sujet"]: d["page"]}
    return tools, lambda name, a: pages.get(a.get("titre"), "Page introuvable.") if name == "lire_page" else {"resultats": [{"titre": s, "extrait": p[:1500], "url": f"https://wiki.example/{s}"} for s, p in pages.items()]}


def pipelines(seed):
    tools = [tool("lire_journal", "Renvoie le journal complet d'une execution.", {"execution": {"type": "integer"}}), tool("lister_executions", "Liste les dernieres executions.", {"etat": {"type": "string"}})]
    tools += many(("lancer", "annuler", "approuver", "planifier", "exporter"), ("execution", "environnement", "variable", "agent"), "des pipelines")
    sdk = str(seed).startswith("sdk")
    d = donnees.pipelines(seed)
    log = donnees.journal(d, sdk)
    return tools, lambda name, a: (log if a.get("execution") == d["execution"] else "Reussi.") if name == "lire_journal" else [x for x in d["executions"] if a.get("etat") in (None, x["etat"])]


SERVERS = {"tickets": tickets, "wiki": wiki, "pipelines": pipelines}


if __name__ == "__main__":
    name = sys.argv[1]
    seed = sys.argv[2]
    seen = Path(seed[1:]).read_text(encoding="utf-8").strip() if seed.startswith("@") else seed  # @fichier : relu a chaque question, pour un serveur que VS Code garde ouvert
    tools, call = SERVERS[name](seen)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        m = json.loads(line)
        p = m.get("params") or {}
        if m.get("id") is None:
            continue
        if seed.startswith("@") and seen != (now := Path(seed[1:]).read_text(encoding="utf-8").strip()):
            seen, (tools, call) = now, SERVERS[name](now)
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
