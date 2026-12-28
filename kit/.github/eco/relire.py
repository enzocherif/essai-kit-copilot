"""Relit un document Markdown ou texte sans IA : ce qu'une machine trouve mieux qu'un modele. Lecture seule.

  python .github/eco/relire.py DOCUMENT.md [AUTRE.md ...]

Mots en double, phrases inachevees, renvois vides, liens et ancres casses, titres en double ou vides, restes de brouillon, blocs de code non fermes.
Chaque ligne donne la section, le numero de ligne et un extrait. Le modele n'a plus qu'a juger.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

LIMIT = 25  # lignes montrees par sorte de defaut
DRAFT = re.compile(r"\b(?:TODO|TBD|FIXME|XXX|[aà] (?:compl[ée]ter|d[ée]finir|pr[ée]ciser)|to be (?:defined|completed|confirmed)|lorem ipsum)\b|\?\?\?", re.I)
VERB = r"(?:voir|cf\.?|see|refer to|se reporter [aà]|d[ée]crite? (?:dans|en|au))"
NOUN = r"(?:section|chapitre|chapter|figure|tableau|table|annexe|appendix|paragraphe|§)"
EMPTY = re.compile(rf"\b(?!see\b){VERB}\s*[.,;)]|\b{VERB}\s+(?:the |la |le |l'|au |en )?{NOUN}\s*(?:[.,;:)]|$)|(?<![\w`)])\(\s*\)|(?<![\w`\]])\[\s*\](?![(\[:])|\]\(\s*\)|\[\?+\]|\b{NOUN}\s*(?:X+|\?+|_{{2,}}|\.\.+)(?!\w)", re.I)
TWICE = re.compile(r"\b([^\W\d_]{2,})[ \t]+\1\b", re.I)
FINE = {"nous", "vous", "had", "that"}  # « nous nous », « vous vous », « had had » sont corrects
HANGING = re.compile(r"\b(?:le|la|les|un|une|des|du|de|et|ou|[aà]|en|dans|par|pour|avec|sur|que|voir|the|an?|and|or|of)\s*[.!?]?$|\b(?:qui|est|sont|to|in|with|for|by|is|are)$", re.I)


def anchor(title):
    title = re.sub(r"!?\[([^\]]*)\]\([^)]*\)|[*`]", lambda m: m[1] or "", title).strip().lower()
    return re.sub(r"[^\w\- ]", "", title).replace(" ", "-")


def read(path):
    raw = path.read_bytes()
    for name in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(name).splitlines()
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1").splitlines()


def check(path):
    lines, found, section, code, titles, parents, block = read(path), defaultdict(list), "debut", 0, {}, [], []
    anchors, links = set(), []

    def note(kind, number, text):
        found[kind].append((section, number, " ".join(text.split())[:110]))

    def close():
        """La fin d'un paragraphe : une phrase doit s'y terminer."""
        if block:
            number, text = block[-1]
            whole = " ".join(t for _, t in block)
            if len(whole.split()) >= 5 and not EMPTY.search(text) and (HANGING.search(text.strip()) or not re.search(r"[.!?…:;)\]»”_\"'`*|>]\s*$", text)):
                note("Phrase peut-etre inachevee", number, "..." + whole[-100:])
        block.clear()

    front = next((n for n, line in enumerate(lines[1:60], 2) if line.strip() == "---"), 0) if lines[:1] == ["---"] else 0  # l'en-tete du fichier
    for number, line in enumerate(lines, 1):
        if number <= front:
            continue
        if re.match(r"\s*(```|~~~)", line):
            close()
            code = 0 if code else number
            continue
        if code:
            continue
        head = re.match(r"(#{1,6})\s*(.*?)\s*#*$", line)
        if head:
            close()
            section = head[2] or f"titre vide, ligne {number}"
            if not head[2]:
                note("Titre vide", number, line)
            del parents[len(head[1]) - 1:]
            parents.extend([""] * (len(head[1]) - 1 - len(parents)) + [head[2].lower()])
            if head[2] and tuple(parents) in titles:
                note("Titre en double", number, f"{head[2]} (deja ligne {titles[tuple(parents)]})")
            titles.setdefault(tuple(parents), number)
            name = anchor(head[2])
            anchors.add(name if name not in anchors else f"{name}-{sum(a.startswith(name) for a in anchors)}")
            continue
        if re.match(r"(?: {4}|\t)", line) and not block:
            continue  # exemple de code en retrait
        plain = re.sub(r"`[^`]*`", "`x`", line)
        for m in re.finditer(r"\]\(<?([^)>\s]+)>?(?:\s+\"[^\"]*\")?\)", plain):
            links.append((section, number, m[1]))
        for m in TWICE.finditer(plain):
            if m[1].lower() not in FINE:
                note("Mot en double", number, plain[max(0, m.start() - 40):m.end() + 40])
        for kind, rule in (("Renvoi vide", EMPTY), ("Reste de brouillon", DRAFT)):
            for m in rule.finditer(plain):
                note(kind, number, plain[max(0, m.start() - 50):m.end() + 40])
        text = plain.strip()
        if not text or text.startswith(("|", "<", "- ", "* ", "+ ", ">", "---", "===")) or re.match(r"\d+[.)]\s", text):
            close()
        if text and not text.startswith(("|", "<", "---", "===")):
            if not text.startswith(("- ", "* ", "+ ", ">")) and not re.match(r"\d+[.)]\s", text):
                block.append((number, text))
    close()
    if code:
        note("Bloc de code jamais ferme", code, lines[code - 1])
    for where, number, target in links:
        if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
            continue
        name, _, mark = target.partition("#")
        section = where
        if name.startswith("/"):
            continue  # adresse d'un site : la racine n'est pas connue
        if name and not (path.parent / unquote(name)).exists():
            note("Lien casse", number, target)
        elif not name and mark and unquote(mark).lower() not in anchors and not any(f'"{unquote(mark)}"' in x for x in lines):
            note("Ancre introuvable", number, target)
    return len(lines), found


def main(names):
    if not names:
        sys.exit(__doc__)
    for name in names:
        path = Path(name)
        if not path.is_file():
            print(f"{name} : fichier introuvable")
            continue
        count, found = check(path)
        print(f"{name} : {count} lignes relues, {sum(map(len, found.values()))} remarques")
        for kind, items in found.items():
            print(f"\n{kind} ({len(items)})")
            for section, number, text in items[:LIMIT]:
                print(f"  [{section[:50]}] ligne {number} : {text}")
            if len(items) > LIMIT:
                print(f"  ... et {len(items) - LIMIT} autres. Sections : {', '.join(dict.fromkeys(s[:30] for s, _, _ in items[LIMIT:]))[:400]}")
    print("\nNon verifie : le sens, les contradictions, les liens web.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
