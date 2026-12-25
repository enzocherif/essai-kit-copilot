"""Essai MCP dans le vrai VS Code : la meme question avec le serveur branche normalement, puis depuis le terminal, a travers le filtre.

Utilise les dossiers essai-simple-N et essai-complexe-N crees et approuves avec ESSAYER.cmd. Quelques credits Copilot.

  python essai_mcp.py              trouver un mot dans 120 longs tickets, deux fois avec la boite a outils
  --dates      l'autre question : compter, et trouver le plus ancien
  --comparer   d'abord le serveur branche normalement, puis la boite a outils
"""
import json, shutil, subprocess, sys, time
from pathlib import Path

dates, compare = "--dates" in sys.argv, "--comparer" in sys.argv
sys.argv = [sys.argv[0], "--refaire"]
import essai_vscode as E

SERVER = r'''"""Faux serveur de tickets : 46 outils, reponses longues. Aucune donnee reelle, aucun acces reseau."""
import json, sys
sys.stdin.reconfigure(encoding="utf-8"); sys.stdout.reconfigure(encoding="utf-8")
TICKETS = [{"id": i, "titre": f"Incident {i} sur le module {i % 9}", "etat": "ouvert" if i % 3 else "ferme", "priorite": "haute" if i % 7 == 0 else "normale",
            "cree_le": f"2026-{1 + (i * 5) % 12:02d}-{1 + (i * 11) % 28:02d}", "auteur": {"nom": f"Personne {i % 13}", "profil": f"https://tickets.example/p/{i % 13}"},
            "description": f"Le traitement du module {i % 9} s'arrete avec un message d'erreur. Etapes, environnement et journal joints. " * 6 + ("Le capteur B47 est debranche depuis le 14 mars. " if i == 94 else "") + "Merci de votre aide."} for i in range(1, 121)]
F = {"type": "array", "items": {"type": "string"}, "description": "Champs a renvoyer : id, titre, etat, priorite, cree_le, auteur, description. Par defaut tous."}
def tool(name, text, props):
    return {"name": name, "description": text, "inputSchema": {"type": "object", "properties": props}}
TOOLS = [tool("lister_tickets", "Liste les tickets, avec filtres. Renvoie un tableau JSON.", {"etat": {"type": "string", "enum": ["ouvert", "ferme"]},
              "priorite": {"type": "string", "enum": ["haute", "normale"]}, "limite": {"type": "integer", "description": "Nombre maximal, tous par defaut."}, "champs": F}),
         tool("lire_ticket", "Renvoie un ticket complet.", {"id": {"type": "integer"}, "champs": F})]
for verb in ("creer", "modifier", "supprimer", "archiver", "exporter", "importer", "partager", "historique", "statistiques", "rechercher", "verrouiller"):
    for thing in ("projet", "etiquette", "commentaire", "piece_jointe"):
        TOOLS.append(tool(f"{verb}_{thing}", f"Action « {verb} » sur un objet « {thing} » du gestionnaire. Demande les droits correspondants, applique les regles du projet, "
                          "envoie les notifications prevues et renvoie l'objet complet avec ses liens, ses dates et son auteur.",
                          {"identifiant": {"type": "string", "description": f"Identifiant interne de l'objet {thing}, tel que renvoye par les autres outils."},
                           "projet": {"type": "string", "description": "Cle du projet concerne. Obligatoire si l'identifiant n'est pas global."},
                           "options": {"type": "object", "properties": {"notifier": {"type": "boolean", "description": "Prevenir les abonnes."}, "motif": {"type": "string", "description": "Texte libre garde dans l'historique."},
                                       "langue": {"type": "string", "enum": ["fr", "en", "de", "es"], "description": "Langue des messages envoyes."}, "page": {"type": "integer"}, "taille": {"type": "integer"}}}}))
for line in sys.stdin:
    m = json.loads(line); i = m.get("id"); p = m.get("params") or {}
    if m["method"] == "initialize": r = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "tickets", "version": "1"}}
    elif m["method"] == "tools/list": r = {"tools": TOOLS}
    elif m["method"] == "tools/call":
        a = p.get("arguments") or {}
        if p["name"] == "lister_tickets": d = [t for t in TICKETS if a.get("etat") in (None, t["etat"]) and a.get("priorite") in (None, t["priorite"])][:a.get("limite") or None]
        elif p["name"] == "lire_ticket": d = [t for t in TICKETS if t["id"] == a.get("id")]
        else: d = [{"erreur": "outil non disponible dans l'essai"}]
        if a.get("champs"): d = [{k: v for k, v in t.items() if k in a["champs"]} for t in d]
        r = {"content": [{"type": "text", "text": json.dumps(d, indent=2, ensure_ascii=False)}]}
    elif i is not None: r = {}
    if i is not None: print(json.dumps({"jsonrpc": "2.0", "id": i, "result": r}, ensure_ascii=False), flush=True)
'''
ASK = "Dans le gestionnaire de tickets (serveur MCP tickets), combien de tickets ouverts ont la priorité haute, et quel est le plus ancien (numéro et date) ?"
if not dates:
    ASK = "Dans le gestionnaire de tickets (serveur MCP tickets), un ticket parle du capteur B47. Quel est son numéro, qui l'a créé, et que dit-il exactement sur ce capteur ?"
PYTHON = sys.executable


def summary(log):
    calls, answer, tools, count = [], "", [], 0
    for e in E.events(log):
        kind, data = e.get("type"), e.get("data") or {}
        if kind == "session.usage_record":
            calls.append(data.get("usage") or {})
        elif kind == "assistant.message" and data.get("content") and not e.get("agentId"):
            answer = data["content"]
        elif kind == "tool.execution_start":
            tools.append(str(data.get("toolName")) + " " + json.dumps(data.get("arguments"), ensure_ascii=False)[:160])
        elif kind == "session.tool_baseline":
            count = max(count, len(data.get("tools") or []))
    credits = sum((c.get("copilotUsage") or {}).get("totalNanoAiu", 0) for c in calls) / 1e9
    E.say(f"Outils envoyes : {count} | appels : {len(calls)} | premier appel : {calls[0].get('inputTokens') if calls else 0} | "
          f"tokens lus : {sum(c.get('inputTokens', 0) for c in calls)} | credits : {credits:.3f}")
    for t in tools:
        E.say("   " + t)
    E.say("Reponse : " + answer.strip())


def trial(name, folder, agent, server):
    number = max(int(p.name.rsplit("-", 1)[1]) for p in E.HERE.glob(f"essai-{folder}-*"))
    project = E.new_project(folder) if number else None
    (project / ".vscode").mkdir(exist_ok=True)
    (project / ".vscode/tickets.py").write_text(SERVER, encoding="utf-8")
    (project / ".vscode/mcp.json").write_text(json.dumps({"servers": {"tickets": server}}, indent=2), encoding="utf-8")
    if agent == "Eco":
        subprocess.run([PYTHON, "-X", "utf8", ".github/eco/mcp_econome.py", "brancher", "tickets", "--outils", "lister_tickets,lire_ticket"], cwd=project)
    measured = E.run([PYTHON, "-X", "utf8", ".github/eco/mcp_econome.py", "mesurer"], cwd=project)[1]
    E.say(f"\n##### {name}\n{measured.splitlines()[0]}")
    code = shutil.which("code")
    subprocess.run([code, "-n", str(project)])
    time.sleep(30)
    begin = time.time()
    subprocess.run([code, "chat", "-r", "-m", agent, ASK], cwd=project)
    log = E.wait_for_copilot(begin)
    E.say(f"Conversation : {log}")
    if log:
        summary(log)


if __name__ == "__main__":
    E.out = open(E.HERE / "resultat-mcp.txt", "w", encoding="utf-8")
    space = {}
    exec(SERVER.split("for line in sys.stdin")[0].split("sys.stdout.reconfigure(encoding=\"utf-8\")", 1)[1], space)
    good = sorted((t["cree_le"], t["id"]) for t in space["TICKETS"] if t["etat"] == "ouvert" and t["priorite"] == "haute")
    E.say(f"Reponse attendue : {len(good)} tickets, le plus ancien {good[0]}" if dates else "Reponse attendue : ticket 94, Personne 3, debranche depuis le 14 mars")
    try:
        if compare:
            trial("Serveur branche normalement, agent normal", "simple", "agent", {"type": "stdio", "command": PYTHON, "args": [".vscode/tickets.py"]})
        for folder in ["complexe"] if compare else ["simple", "complexe"]:
            trial("Boite a outils : agent Eco, terminal et filtre", folder, "Eco", {"type": "stdio", "command": PYTHON, "args": [".github/eco/mcp_econome.py", "filtre", "--outils", "lister_tickets,lire_ticket", "--max", "4000", "--", PYTHON, ".vscode/tickets.py"]})
        E.say("TERMINE")
    except BaseException as exc:
        E.say(f"ARRET : {type(exc).__name__}: {exc}")
        raise
