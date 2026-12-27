"""Vrais credits et tokens de VOS conversations Copilot, lus sur votre PC. Rien n'est envoye ni modifie.

  python sessions.py                 aujourd'hui
  python sessions.py --jours 7       les 7 derniers jours
  python sessions.py --csv sortie.csv
  python sessions.py --details       chaque appel au modele
  python sessions.py --outils        les outils (MCP compris) qui remplissent le plus vos conversations

VS Code (chat Copilot) et Copilot CLI ecrivent un fichier par conversation dans ~/.copilot/session-state. Ce format
n'est pas documente : il a ete lu avec VS Code 1.151 et peut changer. En cas de doute, le rapport d'usage GitHub fait foi.
"""
import argparse
import csv
import datetime
import json
import sys
from collections import Counter
from pathlib import Path

COLUMNS = ["debut", "projet", "demande", "modeles", "appels", "tokens_lus", "dont_cache_%", "tokens_ecrits", "taille_max", "credits", "dont_sous_agents"]


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def when(text):
    return datetime.datetime.fromisoformat(str(text)[:19]).replace(tzinfo=datetime.timezone.utc).astimezone()


def read_session(path, since=None):
    """One dict per conversation, with the calls made after `since` only, or None without any."""
    calls, start, project, request, agents = [], None, "", "", set()
    with open(path, encoding="utf-8", errors="replace") as file:
        for line in file:
            try:
                item = json.loads(line)
                kind, data = item.get("type"), item.get("data") or {}
                if kind == "session.start":
                    start = when(data.get("startTime") or item.get("timestamp"))
                    project = str((data.get("context") or {}).get("cwd") or "").replace("\\", "/").rstrip("/").rpartition("/")[2]
                elif kind == "user.message" and not request:
                    request = " ".join(str(data.get("content") or "").split())
                elif kind == "session.usage_record":
                    usage = data["usage"]
                    calls.append({
                        "heure": when(item["timestamp"]), "modele": usage.get("model") or data.get("model") or "?", "lus": number(usage.get("inputTokens")),
                        "cache": number(usage.get("cacheReadTokens")), "ecrits": number(usage.get("outputTokens")),
                        "credits": number((usage.get("copilotUsage") or {}).get("totalNanoAiu")) / 1e9,
                        "sous_agent": "agent" in str(usage.get("interactionType") or "").replace("conversation-agent", "")
                                      or bool(item.get("agentId") or data.get("agentId"))})
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    if since:
        calls = [c for c in calls if c["heure"] >= since]
    if not calls:
        return None
    read = sum(c["lus"] for c in calls)
    models = Counter()
    for c in calls:
        models[c["modele"]] += c["credits"]
    return {"debut": (start or calls[0]["heure"]), "projet": project, "demande": request, "modeles": " + ".join(m for m, _ in models.most_common()),
            "appels": len(calls), "tokens_lus": read, "dont_cache_%": round(100 * sum(c["cache"] for c in calls) / read) if read else 0,
            "tokens_ecrits": sum(c["ecrits"] for c in calls), "taille_max": max(c["lus"] for c in calls),
            "credits": round(sum(c["credits"] for c in calls), 3), "dont_sous_agents": round(sum(c["credits"] for c in calls if c["sous_agent"]), 3),
            "detail": calls}


def tool_sizes(paths, since):
    """{tool: [calls, characters returned to the model, longest answer]}"""
    sizes = {}
    for path in paths:
        names = {}
        with open(path, encoding="utf-8", errors="replace") as file:
            for line in file:
                try:
                    item = json.loads(line)
                    kind, data = item.get("type"), item.get("data") or {}
                    if kind == "tool.execution_start":
                        names[data["toolCallId"]] = str(data.get("toolName"))
                    elif kind == "tool.execution_complete" and when(item["timestamp"]) >= since:
                        content = (data.get("result") or {}).get("content", "")
                        size = len(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))
                        row = sizes.setdefault(names.get(data["toolCallId"], "?"), [0, 0, 0])
                        row[0], row[1], row[2] = row[0] + 1, row[1] + size, max(row[2], size)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
    return sizes


def main(argv=None):
    parser = argparse.ArgumentParser(description="Vrais credits et tokens de vos conversations Copilot.")
    parser.add_argument("--jours", type=int, default=1)
    parser.add_argument("--csv")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--outils", action="store_true")
    parser.add_argument("--dossier", default=str(Path.home() / ".copilot" / "session-state"))
    args = parser.parse_args(argv)
    since = (datetime.datetime.now().astimezone() - datetime.timedelta(days=max(args.jours, 1) - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    if args.outils:
        sizes = tool_sizes(Path(args.dossier).glob("*/events.jsonl"), since)
        print(f"{'Outil':<45}{'Appels':>7}{'Tokens':>9}{'Le plus long':>14}")
        for name, (count, size, longest) in sorted(sizes.items(), key=lambda x: -x[1][1])[:25]:
            print(f"{name[:44]:<45}{count:>7}{size // 4:>9}{longest // 4:>14}")
        print("\nTokens estimes (4 caracteres par token). Chaque reponse est renvoyee a tous les appels suivants de la conversation.")
        return 0 if sizes else 1
    rows = [r for f in Path(args.dossier).glob("*/events.jsonl") if (r := read_session(f, since))]
    rows.sort(key=lambda r: r["debut"])
    if not rows:
        print(f"Aucune conversation avec un cout depuis le {since:%d/%m/%Y} dans {args.dossier}.")
        return 1
    print(f"{'Debut':12}{'Credits':>8}{'Appels':>7}{'Lus':>10}{'Cache':>6}{'Max':>9}  Modeles / demande")
    for r in rows:
        print(f"{r['debut']:%d/%m %H:%M} {r['credits']:>8.3f}{r['appels']:>7}{r['tokens_lus']:>10}{r['dont_cache_%']:>5}%{r['taille_max']:>9}  {r['modeles']} / {r['demande'][:60]}")
        if args.details:
            for c in r["detail"]:
                print(f"    {c['heure']:%H:%M:%S} {c['credits']:.3f} credit, {c['lus']} lus dont {c['cache']} en cache, {c['ecrits']} ecrits, {c['modele']}{' (sous-agent)' if c['sous_agent'] else ''}")
    print(f"\n{len(rows)} conversations, {sum(r['credits'] for r in rows):.3f} credits, dont {sum(r['dont_sous_agents'] for r in rows):.3f} pour les sous-agents.")
    if args.csv:
        Path(args.csv).resolve().parent.mkdir(parents=True, exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(COLUMNS)
            for r in rows:
                writer.writerow([f"{r['debut']:%Y-%m-%d %H:%M}"] + ["'" + v if isinstance(v, str) and v[:1] in "=+-@" and v else str(v).replace(".", ",") if isinstance(v, float) else v
                                                                    for v in (r[c] for c in COLUMNS[1:])])
        print(f"Tableau ecrit dans {args.csv}. Il contient le debut de vos demandes : relisez-le avant de le partager.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
