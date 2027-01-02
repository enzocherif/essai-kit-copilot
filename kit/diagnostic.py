"""Dit ou partent vos credits Copilot et quoi changer d'abord. Lit vos conversations sur ce PC, n'envoie rien.

  python diagnostic.py              les 30 derniers jours
  python diagnostic.py --jours 7
  python diagnostic.py --plafond 3900    votre budget du mois, en credits (12 800 sans cette option)
  python diagnostic.py --projet NOM un seul projet

Les montants viennent des prix que Copilot enregistre pour chaque appel. Les « economies possibles » sont des estimations, et elles se
recoupent : ne pas les additionner. VS Code (chat Copilot) et Copilot CLI seulement : ni les relectures de pull requests, ni l'agent
dans le cloud, qui n'ecrivent rien ici (voir FACTURE.md).
"""
import argparse
import datetime
import json
import sys
from collections import defaultdict
from pathlib import Path

ECO_TOOLS = 6000  # tokens de catalogue de l'agent Eco, arrondis au-dessus
CHEAP = {"input": 10e9 / 1e6, "cache_read": 1e9 / 1e6, "output": 50e9 / 1e6}  # Haiku 5.5, en milliardiemes de credit par token
LONG = 60000


def moment(text):
    return datetime.datetime.fromisoformat(str(text)[:19]).replace(tzinfo=datetime.timezone.utc)


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def read(path):
    """The calls to the model and the tool results of one conversation, in order."""
    calls, results, names, project, failed = [], [], {}, "", 0
    with open(path, encoding="utf-8", errors="replace") as file:
        for line in file:
            try:
                item = json.loads(line)
                kind, data, agent = item.get("type"), item.get("data") or {}, str(item.get("agentId") or "")
                if kind == "session.start":
                    project = str((data.get("context") or {}).get("cwd") or "").replace("\\", "/").rstrip("/").rpartition("/")[2]
                elif kind == "tool.execution_start":
                    names[data["toolCallId"]] = (str(data.get("toolName")), json.dumps(data.get("arguments"), sort_keys=True))
                elif kind == "tool.execution_complete":
                    name, args = names.get(data["toolCallId"], ("?", ""))
                    content = (data.get("result") or {}).get("content", "")
                    size = len(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)) // 4
                    results.append({"tool": name, "args": args, "tokens": size, "agent": agent, "after": len(calls), "ok": data.get("success") is not False})
                elif kind == "session.error":
                    failed += 1
                elif kind == "session.usage_record":
                    usage = data["usage"]
                    price = {str(d.get("tokenType")): number(d.get("costPerBatch")) / (number(d.get("batchSize")) or 1)
                             for d in (usage.get("copilotUsage") or {}).get("tokenDetails") or []}
                    calls.append({
                        "when": moment(item["timestamp"]), "agent": agent or str(data.get("agentId") or ""),
                        "sub": bool(agent or data.get("agentId")) or "agent" in str(usage.get("interactionType") or "").replace("conversation-agent", ""), "model": str(usage.get("model") or "?"),
                        "input": number(usage.get("inputTokens")), "cached": number(usage.get("cacheReadTokens")),
                        "written": number(usage.get("cacheWriteTokens")), "output": number(usage.get("outputTokens")),
                        "thinking": number(usage.get("reasoningTokens")), "effort": str(usage.get("reasoningEffort") or ""),
                        "tools": number(usage.get("toolTokenCount")), "count": number(usage.get("availableToolCount")), "price": price,
                        "expires": usage.get("cacheExpiresAt"), "cost": number((usage.get("copilotUsage") or {}).get("totalNanoAiu"))})
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    return {"project": project, "calls": calls, "results": results, "failed": failed}


def leaks(sessions):
    """{name: [credits spent, credits that could be saved, details]}"""
    out = defaultdict(lambda: [0.0, 0.0, defaultdict(float)])

    def add(name, spent, saved, detail=None):
        out[name][0] += spent
        out[name][1] += max(saved, 0)
        if detail:
            out[name][2][detail] += spent

    for session in sessions:
        previous = {}
        for position, call in enumerate(session["calls"]):
            price, fresh = call["price"], max(call["input"] - call["cached"], 0)
            new, old = price.get("input", 0), price.get("cache_read", 0)
            # 1. The list of tools comes first in the request: it is the first part to be read from the cache.
            if call["tools"]:
                known = min(call["tools"], call["cached"])
                spent = known * old + (call["tools"] - known) * new
                add("outils", spent, spent * (1 - ECO_TOOLS / call["tools"]) if call["tools"] > ECO_TOOLS else 0)
            # 2. A text already sent, paid again at full price.
            before = previous.get(call["agent"])
            if before and before["input"] > 5000 and call["cached"] < before["input"] * 0.5:
                again = min(fresh, before["input"] - call["cached"])
                expired = before["expires"] and call["when"] > moment(before["expires"])
                reason = ("changement de modele" if call["model"] != before["model"] else "pause trop longue" if expired
                          else "outils ou serveur MCP modifies en route" if call["tools"] != before["tools"]
                          else "changement d'effort" if call["effort"] != before["effort"] else "raison inconnue")
                spent = again * max(new - old, 0)
                add("cache", spent, spent, reason)
            # 3. Everything above LONG tokens, sent again at each step.
            if call["input"] > LONG:
                extra = call["input"] - LONG
                spent = extra * (old if call["cached"] >= call["input"] * 0.5 else new)
                add("longues", spent, spent * 0.7)
            # 4. The same tokens at the price of the cheap model.
            if new > CHEAP["input"] * 3:
                cheap = fresh * CHEAP["input"] + call["cached"] * CHEAP["cache_read"] + call["output"] * CHEAP["output"]
                add("modele", call["cost"], (call["cost"] - cheap) * 0.5, call["model"])
            # 5. Reflection asked for above the usual level.
            if call["effort"] in ("high", "xhigh", "max"):
                spent = call["thinking"] * price.get("output", 0)
                add("effort", spent, spent * 0.5, call["effort"])
            previous[call["agent"]] = call
        # 6. A tool answer is paid once in full, then again from the cache at each later call.
        seen = defaultdict(int)
        for result in session["results"]:
            later = [c for c in session["calls"][result["after"]:] if c["agent"] == result["agent"]]
            if later:
                spent = result["tokens"] * (later[0]["price"].get("input", 0) + sum(c["price"].get("cache_read", 0) for c in later[1:]))
                add("reponses", spent, spent * (1 - 1000 / result["tokens"]) if result["tokens"] > 1000 else 0, result["tool"])
            seen[result["tool"], result["args"]] += 1
            if seen[result["tool"], result["args"]] > 2 and later:
                add("boucles", later[0]["cost"], later[0]["cost"], result["tool"])
    return out


ADVICE = {
    "outils": ("Catalogue d'outils et de serveurs MCP", "Prendre l'agent Eco ou un agent specialise. Pour un serveur MCP : l'appeler depuis le terminal (MCP.md)."),
    "reponses": ("Reponses d'outils gardees dans la conversation", "Demander moins de champs et moins de lignes. MCP : le filtre. Commandes : les options courtes."),
    "cache": ("Texte paye deux fois (cache perdu)", "Regler modele, effort et outils avant de commencer. Apres une longue pause : nouveau chat ou /compact."),
    "longues": (f"Conversations au-dela de {LONG // 1000} 000 tokens", "Une conversation par tache. /compact quand elle s'allonge."),
    "modele": ("Modele cher (Sonnet, Opus, Sol...)", "Garder Haiku pour le courant. Estimation : si la moitie de ce travail passait sur Haiku."),
    "effort": ("Reflexion au-dessus du niveau normal", "Revenir a l'effort normal, et monter seulement pour un probleme difficile."),
    "boucles": ("La meme commande lancee 3 fois ou plus", "Arreter, donner l'information qui manque, ou passer a l'agent Expert."),
}


def cap(calls, limit, now):
    """Le mois en cours face au plafond de la personne. Il repart a zero le 1er du mois, a minuit UTC."""
    first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    following = (first + datetime.timedelta(days=32)).replace(day=1)
    spent = sum(c["cost"] for c in calls if c["when"] >= first) / 1e9
    done, whole = now - first, following - first
    show = lambda n: f"{n:,.0f}".replace(",", " ")
    text = f"Ce mois-ci : {show(spent)} credits sur {show(limit)} ({spent / limit:.0%} du plafond)."
    if spent >= limit:
        return text + " Plafond atteint."
    if done.days < 3 or not spent:
        return text
    if spent * (whole / done) <= limit:
        return text + f" A ce rythme : environ {show(spent * (whole / done))} a la fin du mois."
    return text + f" A ce rythme, il sera vide vers le {(first + done * (limit / spent)).day}."


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jours", type=int, default=30)
    parser.add_argument("--projet")
    parser.add_argument("--plafond", type=int, default=12800)
    parser.add_argument("--dossier", default=str(Path.home() / ".copilot" / "session-state"))
    args = parser.parse_args(argv)
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=max(args.jours, 1))
    sessions = [read(f) for f in Path(args.dossier).glob("*/events.jsonl")]
    every = [c for s in sessions for c in s["calls"]]
    sessions = [s for s in sessions if s["calls"] and s["calls"][-1]["when"] >= since and (not args.projet or s["project"].lower() == args.projet.lower())]
    for s in sessions:  # an old conversation taken up again: only its recent calls count
        s["calls"] = [c for c in s["calls"] if c["when"] >= since]
    calls = [c for s in sessions for c in s["calls"]]
    total = sum(c["cost"] for c in calls)
    if not total:
        print(f"Aucune conversation avec un cout depuis {args.jours} jours dans {args.dossier}.")
        return 1
    credit = lambda x: f"{x / 1e9:.2f}"
    print(f"{len(sessions)} conversations, {len(calls)} appels au modele, {credit(total)} credits en {args.jours} jours au plus.")
    print(cap(every, max(args.plafond, 1), datetime.datetime.now(datetime.timezone.utc)))
    print("Compte sur ce PC seulement : les relectures de pull requests et l'agent dans le cloud n'y sont pas.\n")
    parts = defaultdict(float)
    for c in calls:
        for name, amount in (("texte nouveau", max(c["input"] - c["cached"] - c["written"], 0) * c["price"].get("input", 0)),
                             ("texte relu du cache", c["cached"] * c["price"].get("cache_read", 0) + c["written"] * c["price"].get("cache_write", 0)),
                             ("reponses ecrites par le modele", c["output"] * c["price"].get("output", 0))):
            parts[name] += amount
    print("Ce que vous payez")
    for name, amount in sorted(parts.items(), key=lambda x: -x[1]):
        print(f"  {name:<34}{credit(amount):>8}  {amount / total:>4.0%}")
    found = sorted(leaks(sessions).items(), key=lambda x: -x[1][1])
    print("\nQuoi changer, du plus utile au moins utile (economies estimees, qui se recoupent)")
    rank = 0
    for name, (spent, saved, details) in found:
        if saved < total * 0.01:
            continue
        rank += 1
        title, advice = ADVICE[name]
        print(f"\n{rank}. {title}\n   paye {credit(spent)} ({spent / total:.0%}), economie possible : environ {credit(saved)} ({saved / total:.0%})")
        for detail, amount in sorted(details.items(), key=lambda x: -x[1])[:3]:
            print(f"      {credit(amount):>7}  {detail}")
        print(f"   -> {advice}")
    if not rank:
        print("\n  Rien de notable.")
    failed = sum(s["failed"] for s in sessions)
    lost = sum(not r["ok"] for s in sessions for r in s["results"])
    if failed or lost:
        print(f"\nAussi : {failed} erreur(s) de Copilot et {lost} action(s) d'outil en echec.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
