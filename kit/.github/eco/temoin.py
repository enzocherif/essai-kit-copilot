"""Rejoue un programme sur des fichiers connus, et dit ce qui a change dans ses resultats. Aucun credit.

  python temoin.py noter       lance tout, et garde les resultats comme reference (a faire AVANT de modifier le code)
  python temoin.py comparer    relance tout, et montre seulement les differences
  python temoin.py accepter    ces differences sont voulues : elles deviennent la reference

La premiere fois, tout en une commande (elle remplit temoins.json toute seule) :

  python temoin.py noter --nom projet-1 --commande "dotnet run --project src/Parseur -- --projet projet-1 {entree} {sortie}" --entrees "journaux/projet-1/*"

Ajouter un ou plusieurs NOMS pour n'en traiter que certains. Les reglages sont dans temoins.json, a cote de ce fichier :

  [{"nom": "projet-1", "commande": "dotnet run --project src/Parseur -- --projet projet-1 {entree} {sortie}", "entrees": "journaux/projet-1/*"}]

{entree} est chaque fichier trouve, {sortie} un fichier CSV ou texte que la commande ecrit. Sans {sortie}, c'est l'affichage qui est compare.
"ignorer" (facultatif) : les noms des colonnes qui changent a chaque fois, comme une date de calcul.
Les references restent sur ce PC, dans .git/eco-temoins. Code de sortie : 0 rien n'a change, 1 des differences, 2 reglage a revoir.
"""
import csv, gzip, hashlib, io, json, os, re, shlex, subprocess, sys, tempfile
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHOWN = 5  # exemples montres par fichier


def stop(text):
    print(text)
    sys.exit(2)


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.stdout.strip() if not done.returncode else stop("Il faut lancer cette commande dans un depot Git.")


def settings(root):
    path = HERE / "temoins.json"
    if not path.exists():
        stop(f"Il manque {path}. Exemple :\n" + __doc__.split("\n\n")[5])
    try:
        found = json.loads(path.read_text(encoding="utf-8-sig"))
        assert isinstance(found, list) and found and all(isinstance(x.get("nom"), str) and isinstance(x.get("commande"), str) and isinstance(x.get("entrees"), str) for x in found)
    except (ValueError, AssertionError, AttributeError) as exc:
        stop(f"{path} : il faut une liste avec nom, commande et entrees. {exc}")
    out = []
    for x in found:
        files = sorted(p for p in root.glob(x["entrees"]) if p.is_file())
        if not files:
            stop(f"{x['nom']} : aucun fichier pour « {x['entrees']} ».")
        out += [(x, f) for f in files]
    return out


def add(args):
    """`--nom --commande --entrees` : range un programme a rejouer dans temoins.json. Rend son nom."""
    given = dict(zip(args[::2], args[1::2]))
    if len(args) != 6 or set(given) != {"--nom", "--commande", "--entrees"}:
        stop('Il faut les trois : --nom NOM --commande "... {entree} {sortie}" --entrees "dossier/*"')
    path, name = HERE / "temoins.json", given["--nom"]
    if "{entree}" not in given["--commande"]:
        stop("La commande doit contenir {entree}, a la place du fichier a lire.")
    try:
        found = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else []
        kept = [x for x in found if x["nom"] != name]
    except (ValueError, KeyError, TypeError) as exc:
        stop(f"{path} est illisible : {exc}")
    kept.append({"nom": name, "commande": given["--commande"], "entrees": given["--entrees"]})
    path.write_text("[\n" + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in kept) + "\n]\n", encoding="utf-8")
    return name


def run(item, source, root):
    """(resultat, erreur). La commande est lancee depuis la racine du projet."""
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "sortie.csv"
        if os.name == "nt" and "%" in str(source):
            return None, "nom de fichier refuse : le terminal de Windows interprete le signe %. Le renommer"
        quote = (lambda p: f'"{p}"') if os.name == "nt" else (lambda p: shlex.quote(str(p)))  # un nom de fichier ne doit jamais devenir une commande
        plain = re.sub(r"""(["'])(\{entree\}|\{sortie\})\1""", r"\2", item["commande"])  # les guillemets sont mis ici, selon le terminal
        if re.search(r"""["'][^"'\s]*\{(?:entree|sortie)\}|\{(?:entree|sortie)\}[^"'\s]*["']""", plain):
            return None, "ecrire {entree} et {sortie} seuls, sans guillemets ni texte colle"
        command = plain.replace("{entree}", quote(source)).replace("{sortie}", quote(target))
        try:
            done = subprocess.run(command, shell=True, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=item.get("secondes", 600))
        except subprocess.TimeoutExpired:
            return None, "trop long"
        said = (done.stdout + b"\n" + done.stderr).decode("utf-8", "replace").strip()
        if done.returncode:
            return None, f"code {done.returncode} : {said[-600:]}"
        if "{sortie}" not in item["commande"]:
            return done.stdout, ""
        return (target.read_bytes(), "") if target.exists() else (None, "la commande n'a pas ecrit {sortie}")


def rows(raw):
    text = raw.decode("utf-8-sig", "replace").replace("\r\n", "\n")
    lines = [x for x in text.split("\n") if x]
    mark = max(";,\t", key=lambda m: lines[0].count(m)) if lines else ";"
    if not lines or mark not in lines[0]:
        return None, lines
    table = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=mark))
    return table[0], table[1:]


def differences(old, new, skip):
    """[lignes a afficher], vide si rien n'a change."""
    (head, a), (other, b) = rows(old), rows(new)
    if head is None or other is None or head != other:
        a, b = [x if isinstance(x, str) else ";".join(x) for x in ([head] if head else []) + a], [x if isinstance(x, str) else ";".join(x) for x in ([other] if other else []) + b]
        lost, more = list((Counter(a) - Counter(b)).elements()), list((Counter(b) - Counter(a)).elements())
        moved = "" if lost or more or a == b else "meme contenu, dans un autre ordre"
        return ([f"colonnes : {';'.join(head)} -> {';'.join(other)}"] if head and other else []) + [f"- {x[:200]}" for x in lost[:SHOWN]] + [f"+ {x[:200]}" for x in more[:SHOWN]] + ([f"{len(lost)} lignes retirees, {len(more)} ajoutees"] if lost or more else []) + ([moved] if moved else [])
    hidden = [i for i, h in enumerate(head) if h in skip]
    clean = lambda t: [tuple("" if i in hidden else c for i, c in enumerate(r)) for r in t]
    a, b = clean(a), clean(b)
    if a == b:
        return []
    if Counter(a) == Counter(b):
        return ["memes lignes, dans un autre ordre"]
    changed, lost, more = [], [], []
    for op, i1, i2, j1, j2 in blocks(a, b):
        if op == "replace" and i2 - i1 == j2 - j1:
            changed += zip(a[i1:i2], b[j1:j2])
        else:
            lost += a[i1:i2]
            more += b[j1:j2]
    out, columns = [], Counter(head[k] if k < len(head) else f"colonne {k + 1}" for x, y in changed for k in range(max(len(x), len(y))) if x[k:k + 1] != y[k:k + 1])
    out.append(f"{len(changed)} lignes changees, {len(lost)} retirees, {len(more)} ajoutees, sur {len(a)}" + (f". Colonnes touchees : {', '.join(f'{c} ({n})' for c, n in columns.most_common(8))}" if columns else ""))
    kinds = {}
    for x, y in changed:  # un exemple de chaque sorte, plutot que cinq fois la meme
        same = tuple(p for p, q in zip(x, y) if p == q and not re.search(r"\d", p))
        kinds.setdefault(same, []).append((x, y))
    for group in list(kinds.values())[:SHOWN]:
        out += [f"- {';'.join(group[0][0])}"[:200], f"+ {';'.join(group[0][1])}"[:200] + (f"   (et {len(group) - 1} du meme genre)" if len(group) > 1 else "")]
    if len(kinds) > SHOWN:
        out.append(f"et {len(kinds) - SHOWN} autres sortes de changements")
    out += [f"- {';'.join(x)}"[:200] for x in lost[:SHOWN]] + [f"+ {';'.join(x)}"[:200] for x in more[:SHOWN]]
    return out


def blocks(a, b):
    """Les differences entre deux longues listes. Sans les debuts et fins communs, et sans calcul interminable."""
    start = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    end = next((i for i, (x, y) in enumerate(zip(a[start:][::-1], b[start:][::-1])) if x != y), min(len(a), len(b)) - start)
    x, y = a[start:len(a) - end], b[start:len(b) - end]
    if len(x) == len(y) and sum(p != q for p, q in zip(x, y)) * 2 <= len(x) or len(x) + len(y) > 20000:  # memes lignes, quelques valeurs changees
        n = min(len(x), len(y))
        yield from (("replace", start + i, start + i + 1, start + i, start + i + 1) for i in range(n) if x[i] != y[i])
        if len(x) != len(y):
            yield "delete", start + n, start + len(x), start + n, start + len(y)
        return
    for op, i1, i2, j1, j2 in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if op != "equal":
            yield op, start + i1, start + i2, start + j1, start + j2


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 2 or sys.argv[1] not in ("noter", "comparer", "accepter"):
        stop(__doc__)
    action, wanted = sys.argv[1], sys.argv[2:]
    root = Path(git("rev-parse", "--show-toplevel"))
    if action == "noter" and any(x.startswith("--") for x in wanted):
        wanted = [add(wanted)]
    store = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")) / "eco-temoins"
    items = settings(root)
    unknown = set(wanted) - {x["nom"] for x, _ in items}
    if unknown:
        stop(f"Noms inconnus : {', '.join(sorted(unknown))}.")
    bad = same = 0
    for item, source in items:
        if wanted and item["nom"] not in wanted:
            continue
        name = f"{item['nom']} / {source.relative_to(root).as_posix()}"
        path = store / f"{hashlib.sha256(name.encode()).hexdigest()[:20]}.gz"
        if action == "noter" and path.exists():
            print(f"garde    {name} : deja note. Pour remplacer : accepter")
            continue
        if action == "comparer" and not path.exists():
            print(f"A NOTER  {name} : pas de reference. Lancer `noter` sur l'ancienne version du code")
            bad += 1
            continue
        result, error = run(item, source, root)
        if error:
            print(f"ECHEC    {name} : {error}")
            bad += 1
        elif action != "comparer":
            store.mkdir(exist_ok=True)
            path.write_bytes(gzip.compress(result, mtime=0))
            print(f"note     {name} : {result.count(10)} lignes")
        else:
            found = differences(gzip.decompress(path.read_bytes()), result, item.get("ignorer") or [])
            bad, same = bad + bool(found), same + (not found)
            if found:
                print(f"CHANGE   {name}\n    " + "\n    ".join(found))
    if action == "comparer":
        print(f"{same} identiques, {bad} a regarder")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
