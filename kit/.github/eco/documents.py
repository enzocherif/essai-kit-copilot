"""Lit des ICD (Word, Excel, PDF, Markdown, CSV) une seule fois, puis cherche et compare sans IA. Aucun credit, rien n'est envoye.

  python documents.py preparer DOSSIER          convertit tout, sous-dossiers compris, dans DOSSIER/.documents
  python documents.py chercher DOSSIER MOTS     les lignes qui contiennent tous les mots, avec leur document et leur section
  python documents.py lire DOSSIER DOC SECTION  une seule section, par son numero ou un bout de son titre
  python documents.py comparer DOSSIER A B      ce qui change de A a B : sections, lignes de tableau, valeurs. A et B : un document, ou un sous-dossier entier

Relancer `preparer` ne relit que les fichiers modifies. Les PDF demandent : pip install pdfplumber
"""
import argparse, csv, datetime, hashlib, io, json, re, sys, unicodedata, zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
UNREAD = {".doc": "l'enregistrer en .docx avec Word", ".xls": "l'enregistrer en .xlsx avec Excel", ".xlsb": "l'enregistrer en .xlsx avec Excel", ".rtf": "l'enregistrer en .docx avec Word", ".odt": "l'enregistrer en .docx", ".ods": "l'enregistrer en .xlsx", ".pptx": "l'exporter en PDF", ".ppt": "l'exporter en PDF", ".vsd": "schema, a regarder a la main", ".vsdx": "schema, a regarder a la main"}
KINDS = {".docx", ".docm", ".xlsx", ".xlsm", ".pdf", ".md", ".txt", ".csv"}
TWINS = [".docx", ".docm", ".pdf", ".md", ".txt"]  # meme nom : le Word d'abord, car ses tableaux sont exacts
FORMAT = 2


def cell(text):
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()


def grid(rows):
    """Un tableau Markdown."""
    wide = max(map(len, rows))
    rows = [[cell(c) for c in r] + [""] * (wide - len(r)) for r in rows]
    line = lambda r: "| " + " | ".join(r) + " |"
    return "\n".join([line(rows[0]), "|" + "---|" * wide, *map(line, rows[1:])])


# ---------------------------------------------------------------- convertir
SYMBOLS = {0xB1: "±", 0xB3: "≥", 0xA3: "≤", 0xB9: "≠", 0xB0: "°", 0xB4: "×", 0xB8: "÷", 0x6D: "µ", 0x57: "Ω", 0x44: "Δ", 0x64: "δ", 0xAE: "→", 0xDE: "⇒", 0xA5: "∞", 0xBB: "≈", 0xE5: "Σ", 0x70: "π", 0x6C: "λ", 0x61: "α", 0x62: "β", 0xD7: "·", 0xB7: "•"}  # police Symbol


def word(path, notes):
    pack = zipfile.ZipFile(path)
    levels, numbered = {}, set()
    if "word/styles.xml" in pack.namelist():
        parents = {}
        for style in ET.fromstring(pack.read("word/styles.xml")).iter(W + "style"):
            key, name = style.get(W + "styleId"), style.find(W + "name")
            m = re.match(r"(?:heading|titre) (\d)", name.get(W + "val").lower()) if name is not None else None
            level, base = style.find(f"{W}pPr/{W}outlineLvl"), style.find(W + "basedOn")
            if m or level is not None and int(level.get(W + "val")) < 9:
                levels[key] = int(m[1]) if m else int(level.get(W + "val")) + 1
            if style.find(f"{W}pPr/{W}numPr") is not None:
                numbered.add(key)
            parents[key] = base.get(W + "val") if base is not None else None
        for key in parents:
            up = parents[key]
            while up and key not in levels:
                if up in levels:
                    levels[key] = levels[up]
                    if up in numbered:
                        numbered.add(key)
                up = parents.get(up)
    count, pictures, struck, symbols = [0] * 10, [0], [0], [0]

    def text(node):
        """Le texte tel qu'il s'affiche : insertions gardees, suppressions suivies ignorees."""
        out = []
        for child in node:
            tag = child.tag.split("}")[1]
            if tag in ("del", "moveFrom", "Fallback", "pPr", "instrText", "delText", "tbl"):
                continue
            if tag == "t":
                out.append(child.text or "")
            elif tag in ("tab", "br", "cr"):
                out.append(" ")
            elif tag == "sym":  # un caractere d'une police de symboles
                symbols[0] += 1
                code = int(child.get(W + "char") or "0", 16) & 0xFF
                out.append(SYMBOLS.get(code, f"[symbole {code:02X}]"))
            elif tag == "noBreakHyphen":
                out.append("-")
            elif tag in ("drawing", "pict", "object"):
                pictures[0] += 1
                out.append(text(child))
            elif tag == "r":
                inner, strike = text(child), child.find(f"{W}rPr/{W}strike")
                if inner.strip() and strike is not None and strike.get(W + "val") not in ("0", "false"):
                    struck[0] += 1
                    inner = f"~~{inner}~~"
                raised = child.find(f"{W}rPr/{W}vertAlign")
                if inner.strip() and raised is not None and raised.get(W + "val") in ("superscript", "subscript"):  # 2 puissance -7 ne doit pas devenir 2-7
                    inner = ("^" if raised.get(W + "val") == "superscript" else "_") + inner.strip()
                out.append(inner)
            else:
                out.append(text(child))
        return "".join(out)

    def table(node):
        rows, above = [], {}
        for tr in node.iter(W + "tr"):
            row = []
            for tc in tr.findall(W + "tc") + [c for s in tr.findall(f"{W}sdt/{W}sdtContent") for c in s.findall(W + "tc")]:
                span, merge = tc.find(f"{W}tcPr/{W}gridSpan"), tc.find(f"{W}tcPr/{W}vMerge")
                value = " ".join(filter(None, (text(p).strip() for p in tc.iter(W + "p"))))
                if merge is not None and merge.get(W + "val") != "restart":
                    value = above.get(len(row), "")  # cellule fusionnee : la valeur du dessus est repetee
                above[len(row)] = value
                row += [value] * (int(span.get(W + "val")) if span is not None else 1)
            rows.append(row)
        return grid(rows) if rows else ""

    def blocks(node):
        for child in node:
            tag = child.tag.split("}")[1]
            if tag == "tbl":
                yield table(child)
            elif tag == "p":
                style = child.find(f"{W}pPr/{W}pStyle")
                style = style.get(W + "val") if style is not None else ""
                line = re.sub(r"\s+", " ", text(child)).strip()
                level = levels.get(style)
                if level and line:
                    if style in numbered and not re.match(r"\d+(\.\d+)*[. ]", line):
                        count[level] += 1
                        count[level + 1:] = [0] * (9 - level)
                        line = ".".join(str(max(1, n)) for n in count[1:level + 1]) + " " + line
                    line = "#" * min(level, 6) + " " + line
                yield line
            elif tag in ("sdt", "sdtContent", "ins", "customXml"):
                yield from blocks(child)
    out = "\n\n".join(filter(None, blocks(ET.fromstring(pack.read("word/document.xml")).find(W + "body"))))
    edges = []
    for name in sorted(n for n in pack.namelist() if re.fullmatch(r"word/(header|footer|footnotes|endnotes)\d*\.xml", n)):
        found = " / ".join(filter(None, (re.sub(r"\s+", " ", text(p)).strip() for p in ET.fromstring(pack.read(name)).iter(W + "p"))))
        if found and found not in edges:
            edges.append(found)
    if edges:
        out += "\n\n# En-tetes, pieds de page et notes\n\n" + "\n\n".join(edges)
    if symbols[0]:
        notes.append(f"{symbols[0]} caracteres speciaux, a verifier")
    if any(re.match(r"word/comments", n) for n in pack.namelist()):
        notes.append("des commentaires, non lus")
    if pictures[0]:
        notes.append(f"{pictures[0]} images ou schemas non lus")
    if struck[0]:
        notes.append(f"{struck[0]} passages barres, notes ~~ainsi~~")
    return out


def excel(path, notes):
    pack, ns = zipfile.ZipFile(path), "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    names = pack.namelist()
    shared = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(pack.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in names else []
    links = {r.get("Id"): r.get("Target") for r in ET.fromstring(pack.read("xl/_rels/workbook.xml.rels"))}
    dates, first = set(), datetime.datetime(1899, 12, 30)
    if "xl/styles.xml" in names:
        styles = ET.fromstring(pack.read("xl/styles.xml"))
        custom = {f.get("numFmtId"): re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode") or "") for f in styles.iter(ns + "numFmt")}
        for i, x in enumerate(styles.find(ns + "cellXfs") if styles.find(ns + "cellXfs") is not None else []):
            number = x.get("numFmtId") or "0"
            if 14 <= int(number) <= 22 or 45 <= int(number) <= 47 or re.search(r"[ymdhs]", custom.get(number, ""), re.I) and not re.search(r"[0#]", custom[number].split(";")[0].replace("ss.0", "")):
                dates.add(str(i))
    book = ET.fromstring(pack.read("xl/workbook.xml"))
    if any(x.get("date1904") in ("1", "true") for x in book.iter(ns + "workbookPr")):
        first = datetime.datetime(1904, 1, 1)
    empty = 0

    def moment(number):
        found = first + datetime.timedelta(days=float(number))
        found = (found + datetime.timedelta(microseconds=500000)).replace(microsecond=0)
        return found.strftime("%H:%M:%S") if float(number) < 1 else found.strftime("%Y-%m-%d") if found.time() == datetime.time() else found.strftime("%Y-%m-%d %H:%M:%S")
    out = []
    for sheet in book.iter(ns + "sheet"):
        target = links[sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
        target = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if target not in names or "worksheets" not in target:
            continue
        rows = []
        for row in ET.fromstring(pack.read(target)).iter(ns + "row"):
            line = []
            for c in row.iter(ns + "c"):
                col = 0
                for letter in re.match(r"[A-Z]+", c.get("r") or "A")[0]:
                    col = col * 26 + ord(letter) - 64
                v = c.find(ns + "v")
                value = shared[int(v.text)] if c.get("t") == "s" and v is not None else "".join(t.text or "" for t in c.iter(ns + "t")) if c.get("t") == "inlineStr" else v.text or "" if v is not None else ""
                if c.get("t") in (None, "n") and c.get("s") in dates and re.fullmatch(r"[\d.]+", value):
                    value = moment(value)
                empty += c.find(ns + "f") is not None and not value and c.get("t") != "str"
                line += [""] * (col - 1 - len(line)) + [value]
            if any(x.strip() for x in line):
                rows.append(line)
        if rows:
            hidden = sheet.get("state") in ("hidden", "veryHidden")
            if hidden:
                notes.append(f"feuille cachee : {sheet.get('name')}")
            out.append(f"# {sheet.get('name')}{' (feuille cachee)' if hidden else ''}\n\n{grid(rows)}")
    if empty:
        notes.append(f"{empty} formules sans valeur : ouvrir et enregistrer le fichier dans Excel")
    return "\n\n".join(out)


def pdf(path, notes):
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("PDF non converti : lancer d'abord `python -m pip install pdfplumber`")
    out, empty, last = [], 0, None
    with pdfplumber.open(path) as doc:
        letters = [c for page in doc.pages[:30] for c in page.chars]
        usual, bold = Counter(round(c["size"], 1) for c in letters).most_common(1)[0][0] if letters else 0, lambda c: re.search("bold|black|heavy", c["fontname"], re.I)
        for page in doc.pages:
            tables = page.find_tables()
            boxes = [t.bbox for t in tables]
            inside = lambda o: any(b[0] <= (o["x0"] + o["x1"]) / 2 <= b[2] and b[1] <= (o["top"] + o["bottom"]) / 2 <= b[3] for b in boxes)
            pieces = [(line["top"], line) for line in page.filter(lambda o: o["object_type"] != "char" or not inside(o)).extract_text_lines()]
            pieces += [(t.bbox[1], [[c or "" for c in r] for r in t.extract()]) for t in tables]
            empty += not pieces
            for _, piece in sorted(pieces, key=lambda p: p[0]):
                if isinstance(piece, list):
                    if last and out and out[-1] is last and len(last[0]) == len(piece[0]):  # suite du tableau de la page d'avant
                        last += piece[1:] if piece[0] == last[0] else piece
                    else:
                        last = piece
                        out.append(piece)
                else:
                    strong = all(c["size"] > usual + .4 or bold(c) for c in piece["chars"] if c["text"].strip())  # un titre est plus gros ou en gras
                    piece = piece["text"]
                    m = re.match(r"(\d+(?:\.\d+)*)\.? +[A-Za-zÀ-ÿ].{0,90}$", piece)
                    title = m and not re.search(r"\.{4}|[.;,]$", piece) and (strong or m[1].count("."))
                    out.append("#" * min(6, m[1].count(".") + 1) + " " + piece if title else piece)
    if empty:
        notes.append(f"{empty} pages sans texte (images scannees ?)")
    return "\n\n".join(grid(x) if isinstance(x, list) else x for x in out)


def plain(path):
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for code in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(code)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


def table_file(path):
    text = plain(path)
    head = [x for x in text.split("\n")[:30] if x.strip()]

    def steady(mark):  # le bon separateur donne le meme nombre de colonnes a chaque ligne
        wide = [len(r) for r in csv.reader(head, delimiter=mark)]
        return max(wide, default=0) > 1, sum(w == wide[0] for w in wide) / max(1, len(wide)), max(wide, default=0)
    comma = max(";\t,|", key=steady)
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=comma) if r]
    return grid(rows) if rows else ""


def convert(path, notes):
    if path.suffix.lower() in (".docx", ".docm", ".xlsx", ".xlsm") and zipfile.is_zipfile(path):
        main = next((n for n in ("word/document.xml", "xl/workbook.xml") if n in zipfile.ZipFile(path).namelist()), None)
        if main and b"purl.oclc.org/ooxml" in zipfile.ZipFile(path).read(main)[:4000]:
            raise RuntimeError("format « Strict Open XML » : l'enregistrer en format normal avec Office")
    kind = path.suffix.lower()
    return word(path, notes) if kind in (".docx", ".docm") else excel(path, notes) if kind in (".xlsx", ".xlsm") else pdf(path, notes) if kind == ".pdf" else table_file(path) if kind == ".csv" else plain(path)


def prepare(folder):
    store = folder / ".documents"
    store.mkdir(exist_ok=True)
    (store / ".gitignore").write_text("*\n", encoding="utf-8")  # ces copies ne partent jamais dans Git
    index = store / "index.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    files = [f for f in sorted(folder.rglob("*")) if f.is_file() and not any(p.startswith(".") for p in f.relative_to(folder).parts) and not f.name.startswith("~$")]
    twins, new = {}, {}
    for f in files:
        if f.suffix.lower() in TWINS:
            twins.setdefault(f.with_suffix(""), []).append(f)
    skipped = {f: min(g, key=lambda x: TWINS.index(x.suffix.lower())) for g in twins.values() for f in g if f != min(g, key=lambda x: TWINS.index(x.suffix.lower()))}
    for f in files:
        name = f.relative_to(folder).as_posix()
        if f.suffix.lower() in UNREAD:
            print(f"  A FAIRE   {name} : non lu, {UNREAD[f.suffix.lower()]}")
        if f.suffix.lower() not in KINDS or f in skipped:
            continue
        mark = f"{FORMAT} {hashlib.sha256(f.read_bytes()).hexdigest()}"
        target = store / (name + ".md")
        if old.get(name, {}).get("marque") == mark and target.exists():
            new[name] = old[name]
            continue
        notes = []
        try:
            text = convert(f, notes)
        except Exception as exc:  # un fichier illisible ne doit pas arreter les autres
            print(f"  RATE      {name} : non lu, {type(exc).__name__} {exc}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        new[name] = {"marque": mark, "tokens": round(len(text) / 3.6), "notes": notes}
    index.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, d in new.items():
        size = f"{d['tokens']:,}".replace(",", " ")
        print(f"  {size:>8} tokens  {name}{' : ' + ', '.join(d['notes']) if d['notes'] else ''}")
    for f, kept in skipped.items():
        print(f"  DOUBLON   {f.relative_to(folder).as_posix()} : ignore, {kept.name} est utilise")
    total = f"{sum(d['tokens'] for d in new.values()):,}".replace(",", " ")
    print(f"{len(new)} documents, {total} tokens en tout si l'IA les lisait en entier.")


# ---------------------------------------------------------------- lire, chercher, comparer
def flat(text):
    text = unicodedata.normalize("NFD", text.lower())
    return re.sub(r"\s+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def load(folder, name=None):
    store = folder / ".documents"
    if not (store / "index.json").exists():
        sys.exit("Lancer d'abord : python documents.py preparer DOSSIER")
    names = list(json.loads((store / "index.json").read_text(encoding="utf-8")))
    if name:
        found = [n for n in names if n == name or Path(n).name == name] or [n for n in names if flat(name) in flat(n)]
        if len(found) != 1:
            sys.exit(f"{len(found)} documents pour « {name} » : {', '.join(found or names)}")
        names = found
    return {n: (store / (n + ".md")).read_text(encoding="utf-8") for n in names}


def group(folder, name):
    """Un document, ou tous ceux d'un sous-dossier. Les archives sont laissees de cote, et c'est dit."""
    texts, start = load(folder), name.replace("\\", "/").strip("/") + "/"
    inside = {n: t for n, t in texts.items() if n.startswith(start)}
    if not inside:
        return next(iter(load(folder, name).items()))
    old = [n for n in inside if re.search(r"archive|ancien|obsolete|perime|\bold\b|backup", flat(n[len(start):]))]
    kept = {n: t for n, t in inside.items() if n not in old or len(old) == len(inside)}
    label = f"{start} ({len(kept)} documents)" + (f", sans les archives : {', '.join(old)}" if len(kept) < len(inside) else "")
    return label, "\n\n".join(kept.values())


def sections(text):
    """[(titre, [lignes])]. Les lignes d'un tableau restent telles quelles."""
    out, fence = [("(debut)", [])], False
    for line in text.split("\n"):
        fence ^= line.startswith("```")
        m = None if fence else re.match(r"#{1,6} +(.+)", line)
        if m:
            out.append((m[1].strip(), []))
        elif line.strip() or out[-1][1] and out[-1][1][-1]:
            out[-1][1].append(line.strip())  # une ligne vide separe deux tableaux qui se suivent
    return out


def cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def tables(text):
    """[(section, entete, lignes)]"""
    out = []
    for title, lines in sections(text):
        i = 0
        while i < len(lines) - 1:
            if lines[i].startswith("|") and re.fullmatch(r"\|(?:\s*:?-+:?\s*\|)+", lines[i + 1]):
                j = i + 2
                while j < len(lines) and lines[j].startswith("|"):
                    j += 1
                out.append((title, cells(lines[i]), [cells(x) for x in lines[i + 2:j]]))
                i = j
            else:
                i += 1
    return out


def bare(title):
    return flat(re.sub(r"^[\d.]+\s*", "", title))


def key_column(a, b):
    """La colonne qui nomme les lignes : valeurs uniques, et les memes des deux cotes."""
    columns = common(a, b)

    def score(c):
        if c not in columns:
            return -1
        x, y = ([flat(r[p]) for r in t[2] if p < len(r)] for t, p in ((a, c), (b, columns[c])))
        if not x or not y:
            return -1
        same = len(set(x) & set(y)) / max(len(set(x)), len(set(y)))
        return min(len(set(x)) / len(x), len(set(y)) / len(y)) * (.2 + same) + (.3 if re.search(r"name|nom|signal|field|champ|variable|param", flat(a[1][c])) else 0)
    return max(range(len(a[1])), key=score)


def common(a, b):
    """{colonne de a: colonne de b}, par leur titre."""
    names = [flat(x) for x in b[1]]
    return {i: names.index(flat(x)) for i, x in enumerate(a[1]) if flat(x) in names}


def pair_tables(old, new):
    pairs, left = [], list(range(len(new)))
    ranked = []
    for i, a in enumerate(old):
        for j, b in enumerate(new):
            head = len(common(a, b)) / max(len(a[1]), len(b[1]))
            alike = SequenceMatcher(None, bare(a[0]), bare(b[0])).ratio()
            if head >= .5 and alike >= .9:  # un titre seulement voisin est un autre message
                ranked.append((alike * 2 + head - abs(i - j) * .001, i, j))
    done = set()
    for score, i, j in sorted(ranked, reverse=True):
        if i not in done and j in left:
            pairs.append((i, j))
            done.add(i)
            left.remove(j)
    return sorted(pairs), [i for i in range(len(old)) if i not in done], left


def compare(old_text, new_text):
    old, new, out = tables(old_text), tables(new_text), []
    pairs, gone, fresh = pair_tables(old, new)
    for i, j in pairs:
        a, b = old[i], new[j]
        columns, lines = common(a, b), []
        k = key_column(a, b)
        other = columns.get(k, 0)

        at = lambda r, c: r[c] if c < len(r) else ""
        spots = [c for c in columns if re.search(r"byte|octet|bit|offset|position|start|word|mot\b", flat(a[1][c])) and not re.search(r"length|size|longueur|taille|nb|number|nombre", flat(a[1][c]))]
        count = [Counter(flat(at(r, c)) for r in rows) for rows, c in ((a[2], k), (b[2], other))]
        x, y, match = list(a[2]), list(b[2]), []
        # 1. par nom, quand il est unique des deux cotes ; 2. par position : un bit reserve qui recoit un nom ; 3. les lignes repetees, dans l'ordre
        for sign in (lambda r, new: (n := flat(at(r, other if new else k))) and count[0][n] == count[1][n] == 1 and n,
                     lambda r, new: spots and tuple(flat(at(r, columns[c] if new else c)) for c in spots),
                     lambda r, new: flat(at(r, other if new else k))):
            waiting = {}
            for row in y:
                if sign(row, True):
                    waiting.setdefault(sign(row, True), []).append(row)
            for row in list(x):
                rows = waiting.get(sign(row, False)) if sign(row, False) else None
                if rows:
                    match.append((row, rows.pop(0)))
                    x = [z for z in x if z is not row]
                    y = [z for z in y if z is not match[-1][1]]
        show = lambda head, r: ", ".join(f"{h}={v}" for h, v in zip(head, r) if v)
        order = {id(row): n for n, row in enumerate(a[2])}
        for row, new_row in sorted(match, key=lambda m: order[id(m[0])]):
            changes = [f"{a[1][p]} : {at(row, p) or '(vide)'} -> {at(new_row, q) or '(vide)'}" for p, q in columns.items() if flat(at(row, p)) != flat(at(new_row, q))]
            if changes:
                where = "".join(f", {a[1][c]} {at(row, c)}" for c in spots)
                lines.append(f"  - CHANGE   {at(row, k)}{where} | " + " ; ".join(changes))
        lines += [f"  - RETIRE   {show(a[1], row)}" for row in x] + [f"  - AJOUTE   {show(b[1], row)}" for row in y]
        extra = [h for q, h in enumerate(b[1]) if q not in columns.values()] + [f"-{h}" for p, h in enumerate(a[1]) if p not in columns]
        if extra:
            lines.append(f"  - COLONNES differentes : {', '.join(extra)}")
        if lines:
            out.append(f"\n[{b[0]}] tableau « {', '.join(b[1][:5])} »\n" + "\n".join(lines))
    first, second = {bare(t): (t, b) for t, b in sections(old_text)}, {bare(t): (t, b) for t, b in sections(new_text)}
    for i in gone:
        if bare(old[i][0]) in second:
            out.append(f"\n[{old[i][0]}] tableau absent de B : « {', '.join(old[i][1][:5])} », {len(old[i][2])} lignes")
    for j in fresh:
        if bare(new[j][0]) in first:
            out.append(f"\n[{new[j][0]}] tableau nouveau dans B : « {', '.join(new[j][1][:5])} », {len(new[j][2])} lignes")
    lost, added = [t for k, (t, _) in first.items() if k not in second], [t for k, (t, _) in second.items() if k not in first]
    if lost:
        out.append("\nSections de A absentes de B (non detaillees : verifier si le generique s'applique) : " + " ; ".join(lost[:60]) + (f" ; et {len(lost) - 60} autres" if len(lost) > 60 else ""))
    if added:
        out.append("\nSections nouvelles dans B, a lire en entier\n" + "\n".join(f"  - {t}" for t in added))
    words = []
    for k, (title, body) in second.items():
        if k in first:
            x, y = ([flat(z) for z in b if z and not z.startswith("|")] for b in (first[k][1], body))
            for op, i1, i2, j1, j2 in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
                if op != "equal":
                    p, q = ([z for z in b if z and not z.startswith("|")] for b in (first[k][1], body))
                    words.append(f"  - [{title}] « {' '.join(p[i1:i2])[:160] or '(rien)'} » -> « {' '.join(q[j1:j2])[:160] or '(rien)'} »")
    if words:
        out.append("\nPhrases modifiees\n" + "\n".join(words[:25] + ([f"  - et {len(words) - 25} autres : comparer document par document"] if len(words) > 25 else [])))
    return "\n".join(out).strip() or "Aucune difference dans les textes ni dans les tableaux."


def search(folder, words, limit=40):
    found = []
    for name, text in load(folder).items():
        for title, lines in sections(text):
            head = None
            for n, line in enumerate(lines):
                if line.startswith("|") and n + 1 < len(lines) and re.fullmatch(r"\|(?:\s*:?-+:?\s*\|)+", lines[n + 1]):
                    head = cells(line)
                if not line.startswith("|"):
                    head = None
                if all(flat(w) in flat(line + " " + title) for w in words) and any(flat(w) in flat(line) for w in words):
                    found.append(f"{name} [{title}] " + (", ".join(f"{h}={c}" for h, c in zip(head, cells(line)) if c) if head and cells(line) != head else line)[:500])
    print("\n".join(found[:limit]) or "Rien trouve.")
    if len(found) > limit:
        print(f"[{limit} lignes sur {len(found)}. Ajouter un mot pour preciser]")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["preparer", "chercher", "lire", "comparer"])
    p.add_argument("dossier", type=Path)
    p.add_argument("mots", nargs="*")
    a = p.parse_args()
    if not a.dossier.is_dir():
        sys.exit(f"Dossier introuvable : {a.dossier}")
    if a.action == "preparer":
        prepare(a.dossier)
    elif a.action == "chercher" and a.mots:
        search(a.dossier, a.mots)
    elif a.action == "lire" and len(a.mots) >= 2:
        (name, text), wanted = next(iter(load(a.dossier, a.mots[0]).items())), " ".join(a.mots[1:])
        parts = sections(text)
        hit = [(t, b) for t, b in parts if t == wanted or t.split(" ")[0].rstrip(".") == wanted] or [(t, b) for t, b in parts if flat(wanted) in flat(t)]
        print("\n\n".join(f"## {t}\n" + "\n".join(b) for t, b in hit[:5]) or "Section introuvable. Sections :\n" + "\n".join(t for t, _ in parts))
    elif a.action == "comparer" and len(a.mots) == 2:
        x, y = (group(a.dossier, m) for m in a.mots)
        print(f"De A = {x[0]}\na  B = {y[0]}\n\n{compare(x[1], y[1])}")
    else:
        p.error("il manque des mots, une section ou un document")


if __name__ == "__main__":
    main()
