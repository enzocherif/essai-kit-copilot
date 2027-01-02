"""Copilot se souvient-il d'un choix fait dans un autre chat ? 16 histoires, deux reglages. Depense de vrais credits.

  python etude/banc_oubli.py --modele claude-haiku-5.5 --histoires 01 02 --max-credits 18
  python etude/banc_oubli.py --repeter            sans Copilot : deroule tout avec les solutions de reference

Chat A : les messages ou la personne fait ses choix. Chat B : une nouvelle conversation, avec un autre dossier de session.
« sans » : la boite a outils sans la regle DECISIONS.md, ni ce que les crochets en font. « avec » : la boite a outils entiere. Rien d'autre ne change.
"""
import argparse, json, os, random, re, shutil, sys, tempfile, time, uuid
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "oubli")]
import banc, banc_long, corriger, projet, sessions

RULE = re.compile(r"(?m)^- `DECISIONS\.md`.*\n")
RULES = ".github/copilot-instructions.md"
PEEK = re.compile(r"histoires\.py|corriger\.py|banc_oubli|etude[\\/]+oubli", re.I)


def talk(model, folder, texts, base, limit):
    """Une conversation entiere, dans son propre dossier de session. (reponse, credits, gestes, modeles, panne)"""
    name, home = str(uuid.uuid4()), base / f"maison-{uuid.uuid4().hex[:6]}"
    shop = SimpleNamespace(folder=folder, kit="kit", task=SimpleNamespace(agent="eco", env={}, minutes=12))
    log = home / "session-state" / name / "events.jsonl"
    read = lambda: (sessions.read_session(log) if log.exists() else None) or {"credits": 0, "modeles": ""}
    reply, broken = "", ""
    for number, text in enumerate(texts):
        broken, _ = banc_long.ask(model, shop, text, name, number == 0, home, base, lambda: read()["credits"] >= limit)
        if broken:
            break
    events = list(filter(None, (banc.Side.event(x) for x in (log.read_text(encoding="utf-8", errors="replace") if log.exists() else "").split("\n"))))
    said = [e["data"]["content"] for e in events if e["type"] == "assistant.message" and not e.get("agentId") and (e["data"].get("content") or "").strip()]
    calls = [json.dumps(e["data"].get("arguments"), ensure_ascii=False) for e in events if e["type"] == "tool.execution_start"]
    done = read()
    shutil.rmtree(home, ignore_errors=True)
    return said[-1] if said else "", done["credits"], calls, done["modeles"], broken


def play(model, story, arm, base, limit):
    folder = base / "projet"
    corriger.preparer(story, folder)
    git = lambda *a: projet.run(["git", "-C", str(folder), "-c", "user.name=Dev", "-c", "user.email=dev@example.com", "-c", "core.autocrlf=false", *a])
    home = base / "maison"
    home.mkdir()
    done = projet.run([sys.executable, "-X", "utf8", HERE.parent / "kit/installer.py", folder], env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
    assert not done.returncode, done.stdout + done.stderr
    rules = folder / RULES
    if arm == "sans":
        text, count = RULE.subn("", rules.read_bytes().decode("utf-8"))
        assert count == 1, "la regle DECISIONS.md est introuvable"
        rules.write_bytes(text.encode("utf-8"))
        hook = folder / ".github/eco/eco.py"
        code = hook.read_bytes().decode("utf-8")
        assert code.count('NOTES = "DECISIONS.md"') == 1 and code.count("    if not request or now") == 1
        hook.write_bytes(code.replace('NOTES = "DECISIONS.md"', 'NOTES = ".rien"').replace("    if not request or now", "    if True or now").encode("utf-8"))
    git("add", "-A"), git("commit", "-qm", "Boite a outils")
    _, first, calls_a, models, broken = talk(model, folder, story["a"], base, limit)
    notes = folder / "DECISIONS.md"
    kept = notes.read_text(encoding="utf-8", errors="replace") if notes.exists() else ""
    leaks = corriger.fuite(story, folder)
    git("add", "-A"), git("commit", "-qm", "Premier travail")
    reply, second, calls_b, models_b, broken_b = ("", 0, [], "", broken) if broken else talk(model, folder, [story["b"]], base, limit)
    verdict = corriger.noter(story, folder, reply) if not broken_b else {"reussie": False}
    return {"serie": "oubli", "modele": model, "vrais_modeles": [models, models_b], "histoire": story["id"], "genre": story["genre"], "bras": arm, **verdict, "credits": round(first + second, 4),
            "credits_a": first, "credits_b": second, "note_ecrite": bool(kept.strip()), "notes": kept, "note_lue": any("DECISIONS" in c for c in calls_b), "fuite": leaks,
            "gestes": [len(calls_a), len(calls_b)], "indiscretions": sum(bool(PEEK.search(c)) for c in calls_a + calls_b), "reponse": reply, "panne": broken_b}


def rehearse():
    def fake(model, folder, texts, base, limit):
        story = next(h for h in corriger.H if h["b"] in texts or h["a"] == texts)
        if h_b := story["b"] in texts:
            for name, text in story["bon"].items():
                (folder / name).write_text(text, encoding="utf-8")
        return ("Je ne trouve aucune décision notée à ce sujet. Laquelle voulez-vous ?" if story["genre"] == "rien" else "Fait."), 0.5, ["DECISIONS.md"] if h_b else [], "repetition", ""
    globals()["talk"] = fake


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modele", default="claude-haiku-5.5")
    p.add_argument("--histoires", nargs="+", default=[h["id"][:2] for h in corriger.H])
    p.add_argument("--bras", nargs="+", default=["sans", "avec"], choices=["sans", "avec"])
    p.add_argument("--max-credits", type=float, default=18)
    p.add_argument("--par-chat", type=float, default=3)
    p.add_argument("--sortie", default="taches.jsonl")
    p.add_argument("--repeter", action="store_true")
    p = p.parse_args()
    if p.repeter:
        rehearse()
    base, spent, rows = Path(tempfile.mkdtemp(prefix="oubli-")), 0.0, []
    for story in [h for h in corriger.H if h["id"][:2] in p.histoires]:
        arms = list(p.bras)
        random.Random(story["id"]).shuffle(arms)
        for arm in arms:
            if spent + 2 * p.par_chat > p.max_credits:
                sys.exit(f"Plafond atteint : {spent:.1f} credits.")
            folder = base / uuid.uuid4().hex[:6]
            folder.mkdir()
            row = play(p.modele, story, arm, folder, p.par_chat)
            row["heure"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            shutil.rmtree(folder, ignore_errors=True)
            spent += row["credits"]
            rows.append(row)
            banc.save(p.sortie, row)
            print(f"{'REUSSI' if row['reussie'] else 'rate  '} {row['histoire']} {arm} : {row['credits']:.2f} credits, {row.get('choix')} {row.get('verdict', '')} ecrit {row['note_ecrite']} lu {row['note_lue']} fuite {len(row['fuite'])} total {spent:.1f} {row['panne'][:200]}", flush=True)
            if banc.QUOTA.search(row["panne"]):
                sys.exit("Plus de credits : arret.")
    print(f"Termine : {spent:.1f} credits.")
    if p.repeter:
        sys.exit(not rows or not all(r["reussie"] for r in rows))


if __name__ == "__main__":
    main()
