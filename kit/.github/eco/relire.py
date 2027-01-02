"""Relit un document Markdown ou texte sans IA : ce qu'une machine trouve mieux qu'un modele. Lecture seule.

  python .github/eco/relire.py DOCUMENT.md [AUTRE.md ...]

Mots en double, phrases coupees, renvois vides, liens et ancres casses, titres en double ou vides, restes de brouillon, blocs de code non fermes.
Chaque ligne donne la section, le numero de ligne et un extrait. Le modele n'a plus qu'a juger.
"""
import glob
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

LIMIT = 25  # lignes montrees par sorte de defaut
LATER = r"[aàAÀ]\s(?i:compl[ée]ter|d[ée]finir|pr[ée]ciser)\b"  # « rien a completer » est une phrase, « [A COMPLETER] » un oubli
DRAFT = re.compile(rf"(?:^|[:\[(|*]\s*){LATER}|\b[AÀ] (?:COMPL[ÉE]TER|D[ÉE]FINIR|PR[ÉE]CISER)\b|(?:^|[\[(|:*]\s*)(?:TODO|TBD|FIXME|XXX)\b(?!-)|\b(?:TODO|TBD|FIXME)\s*[:(\]]|\b(?i:to be (?:defined|completed|confirmed)|lorem ipsum)\b|\?\?\?")
VERB = r"(?:voir|cf\.?|see|refer to|se reporter [aà]|d[ée]crite? (?:dans|en|au))"
NOUN = r"(?:section|chapitre|chapter|figure|tableau|table|annexe|appendix|paragraphe|§)"
EMPTY = re.compile(rf"\b{VERB}\s+[.,;)]|\b{VERB}\s+(?:the |la |le |l'|au |en )?{NOUN}\s+[.,;)]|(?<![\w`)>])(?<!fonction )(?<!function )\(\s*\)|(?<![\w`\]])\[\s*\](?![(\[:])|\]\(\s*\)|\[\?+\]|\b{NOUN}\s*(?:X{{2,}}|\?{{2,}}|_{{2,}}|\.\.+)(?!\w)", re.I)
TWICE = re.compile(r"(?<![\w-])([^\W\d_]{2,})[ \t]+\1(?![\w-])", re.I)
FINE = {"nous", "vous", "had", "that"}  # « nous nous », « vous vous », « had had » sont corrects
HANGING = re.compile(r"(?<![\w'’-])(?:(?:les?|la|une?|des|du|the|an)\s*[.!?]?|(?:de|et|ou|[aà]|en|dans|par|pour|avec|sur|que|qui|est|sont|a|and|or|of|to|in|with|for|by|is|are))$", re.I)
ITEM = re.compile(r"(?:[-*+]|\d+[.)])\s+(?:\[[ xX]?\]\s)?")


def read(path):
    raw = path.read_bytes()
    for name in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(name).splitlines()
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1").splitlines()


def prose(lines):
    """Le texte seul : l'en-tete, le code et les commentaires sont effaces, sans changer les numeros de ligne. Et la ligne d'un bloc de code jamais ferme."""
    out, fence, opened, hidden = [], "", 0, ""
    end = {"---": ("---", "..."), "+++": ("+++",)}.get(lines[0].strip() if lines else "")
    front = next((n for n, line in enumerate(lines[1:], 2) if line.strip() in end), 0) if end else 0
    for number, line in enumerate(lines, 1):
        mark = re.match(r"[\s>]*(`{3,}|~{3,})(.*)", line)
        if number <= front:
            line = ""
        elif fence:
            if mark and mark[1][0] == fence[0] and len(mark[1]) >= len(fence) and not mark[2].strip():
                fence = ""
            line = ""
        elif hidden:
            _, closed, line = line.partition(hidden)
            hidden = "" if closed else hidden
        elif mark and not (mark[1][0] == "`" and "`" in mark[2]):
            fence, opened, line = mark[1], number, ""
        if not hidden:
            line = re.sub(r"<!--.*?-->|<(pre|script|style)\b.*?</\1>", "", line, flags=re.I)
            for start, stop in (("<!--", "-->"), ("<pre", "</pre>")):
                if start in line:
                    line, hidden = line[:line.index(start)], stop
        out.append(line)
    return out, opened if fence else 0


def title(lines, i):
    """(niveau, texte) si la ligne i est un titre."""
    head = re.match(r"(#{1,6})(?:[ \t]+(.*))?$", lines[i])
    if head:
        return len(head[1]), re.sub(r"(?:^|\s)#+\s*$", "", head[2] or "").strip()
    under = lines[i + 1].strip() if i + 1 < len(lines) else ""
    if re.fullmatch(r"=+|-{2,}", under) and re.match(r"\w", lines[i]) and "|" not in lines[i] and (i == 0 or not lines[i - 1].strip()):
        return (1 if under[0] == "=" else 2), lines[i].strip()


def anchors(lines, raw):
    """Les ancres comme GitHub les fabrique, plus celles ecrites en HTML."""
    known, seen = set(re.findall(r"<[^>]*\b(?:id|name)\s*=\s*[\"']?([^\"'\s>]+)", "\n".join(raw))), {}
    for i in range(len(lines)):
        head = title(lines, i)
        if head:
            text = re.sub(r"<[^>]+>", "", re.sub(r"!?\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])", r"\1", head[1]))
            text = re.sub(r"(?<!\w)_+([^_]+)_+(?!\w)", r"\1", text).strip().lower()
            name = base = re.sub(r"[^\w\- ]", "", text).replace(" ", "-")
            while name in seen:
                seen[base] += 1
                name = f"{base}-{seen[base]}"
            seen[name] = 0
    return known | set(seen)


def exists(path):
    try:
        return path.exists()
    except (OSError, ValueError):  # nom trop long ou impossible
        return False


def check(path):
    raw = read(path)
    lines, unclosed = prose(raw)
    found, section, titles, parents, block, links, mine = defaultdict(list), "debut", {}, [], [], [], anchors(lines, raw)

    def note(kind, number, text):
        found[kind].append((section, number, " ".join(text.split())[:110]))

    def close():
        """La fin d'un paragraphe : il ne doit pas s'arreter sur « vers le »."""
        if block:
            whole = " ".join(t for _, t in block)
            if len(whole.split()) >= 5 and HANGING.search(whole) and not EMPTY.search(block[-1][1]):
                note("Phrase coupee", block[-1][0], "..." + whole[-100:])
        block.clear()

    for number, line in enumerate(lines, 1):
        head = title(lines, number - 1)
        if head:
            close()
            level, name = head
            section = name or f"titre vide, ligne {number}"
            if not name:
                note("Titre vide", number, raw[number - 1])
            del parents[level - 1:]
            parents.extend([""] * (level - 1 - len(parents)) + [name.lower()])
            if name and tuple(parents) in titles:
                note("Titre en double", number, f"{name} (deja ligne {titles[tuple(parents)]})")
            titles.setdefault(tuple(parents), number)
        if re.match(r"(?: {4}|\t)", line) and not block:
            continue  # exemple de code en retrait
        plain = re.sub(r"(`+)(?!`).+?(?<!`)\1(?!`)", "`x`", line)
        reference = re.match(r"\s{0,3}\[[^\]^]+\]:\s*<?([^\s>]+)", plain)
        if reference:
            links.append((section, number, reference[1]))
            close()
            continue
        for m in re.finditer(r"(?<!\\)\[(?:[^\[\]]|\[[^\]]*\](?:\([^)]*\))?)*\]\(\s*(?:<([^>]+)>|((?:[^()\s]|\([^()\s]*\))+))(?:\s+[\"'][^)]*)?\)", plain):
            links.append((section, number, m[1] or m[2]))
        text = plain.strip()
        words = ITEM.sub("", text, count=1) if ITEM.match(text) else text
        for m in TWICE.finditer(words):
            if m[1].lower() not in FINE and not (m[1][0].isupper() and m[0].split()[1][0].isupper()):
                note("Mot en double", number, words[max(0, m.start() - 40):m.end() + 40])
        for kind, rule in (("Renvoi vide", EMPTY), ("Reste de brouillon", DRAFT)):
            for m in rule.finditer(words):
                note(kind, number, words[max(0, m.start() - 50):m.end() + 40])
        if head:
            continue
        if not text or ITEM.match(text) or text.startswith(("|", "<", ">", "---", "===")):
            close()
        elif not re.fullmatch(r"[-=]+", text):
            block.append((number, text))
    close()
    if unclosed:
        note("Bloc de code jamais ferme", unclosed, raw[unclosed - 1])
    for section, number, target in links:
        if re.match(r"[a-z][a-z0-9+.-]*:|/", target, re.I):
            continue  # adresse web, ou racine d'un site : inconnue ici
        name, _, mark = target.partition("#")
        name, mark, there = unquote(name), unquote(mark).lower(), mine
        if name:
            other = next((p for p in (path.parent / name, path.parent / name.split("?")[0]) if exists(p)), None)
            if not other:
                note("Lien casse", number, target)
                continue
            if not mark or other.suffix.lower() not in (".md", ".markdown") or not other.is_file():
                continue
            text = read(other)
            there = anchors(prose(text)[0], text)
        if mark and mark not in {a.lower() for a in there} and not re.fullmatch(r"l\d+(-l\d+)?|top", mark):
            note("Ancre introuvable", number, target)
    return len(raw), found


def main(names):
    if not names:
        sys.exit(__doc__)
    for name in [n for a in names for n in ((sorted(glob.glob(a)) if "*" in a else None) or [a])]:  # PowerShell ne developpe pas *.md
        path = Path(name)
        if not path.is_file():
            print(f"{name} : fichier introuvable")
            continue
        start = path.read_bytes()[:4096]
        if start.startswith(b"PK\x03\x04") or b"\0" in start and not start.startswith((b"\xff\xfe", b"\xfe\xff")) or start.startswith(b"%PDF"):
            print(f"{name} : ce n'est pas un fichier texte, rien n'a ete relu. Pour Word, Excel ou PDF : documents.py preparer DOSSIER, puis relire le texte dans DOSSIER/.documents")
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
