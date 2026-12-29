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
FORMAT = 6
MONTHS = r"(?:jan|feb|f[ée]v|mar|a[pv]r|ma[iy]|ju[inl]|a[uo][gu]|sep|oct|nov|d[ée]c)[a-zéû]*\.? (?:19|20)\d\d"


def cell(text):
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()


def grid(rows):
    """Un tableau Markdown. Une ligne « Head | 3.4.1 Command » d'un tableau d'exigences devient un vrai titre."""
    out, part = [], []
    for row in rows:
        title = next((c for c in map(cell, row) if re.match(r"\d+(?:\.\d+)* \S.{0,150}$", c)), None) if any(cell(c).lower() in ("head", "heading", "header", "titre", "title") for c in row) else None
        if title and part:
            out += [part] if len(part) > 1 else []
            out.append("#" * min(6, title.split()[0].count(".") + 1) + " " + title.replace("\\|", "|"))
            part = [rows[0], [c if cell(c).replace("\\|", "|") != title.replace("\\|", "|") else "(titre)" for c in row]]
        else:
            part.append(row)
    return "\n\n".join(x if isinstance(x, str) else one_grid(x) for x in [*out, part]) if out else one_grid(rows)


def one_grid(rows):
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


def pdf_table(page, table, every):
    """[(hauteur, lignes)] : un tableau. Un tableau pose dans une cellule est sorti juste apres sa ligne."""
    within = lambda a, b: a is not b and b[0] - 1 <= a[0] and b[1] - 1 <= a[1] and a[2] <= b[2] + 1 and a[3] <= b[3] + 1 and (a[2] - a[0]) * (a[3] - a[1]) < .95 * (b[2] - b[0]) * (b[3] - b[1])
    if any(within(table.bbox, t.bbox) for t in every):
        return []
    inner = [t for t in every if within(t.bbox, table.bbox) and len(t.rows) > 1 and max(len(r.cells) for r in t.rows) > 1]
    plain_page = page.filter(lambda o: o["object_type"] != "char" or not any(t.bbox[0] <= (o["x0"] + o["x1"]) / 2 <= t.bbox[2] and t.bbox[1] <= (o["top"] + o["bottom"]) / 2 <= t.bbox[3] for t in inner)) if inner else page
    out, part = [], []
    for row in table.rows:
        values = [pdf_cell(plain_page, c) for c in row.cells]
        part += [values] if any(values) or not part else []
        for t in sorted((t for t in inner if row.bbox[1] <= (t.bbox[1] + t.bbox[3]) / 2 <= row.bbox[3]), key=lambda t: t.bbox[1]):
            out += [part, [[pdf_cell(page, c) for c in x.cells] for x in t.rows]]
            part = [list(out[0][0])]
    if len(part) > 1 or not out:
        out.append(part)
    return [(table.bbox[1] + n * .001, x) for n, x in enumerate(out)]


def pdf_cell(page, box):
    """Le texte d'une cellule. Un mot trop long pour la colonne est coupe par le PDF : on le recolle, sans coller deux mots."""
    if not box:
        return ""
    part = page.within_bbox((max(box[0], page.bbox[0]), max(box[1], page.bbox[1]), min(box[2], page.bbox[2]), min(box[3], page.bbox[3])), strict=False)
    lines = part.extract_text_lines(strip=True, return_chars=True, x_tolerance_ratio=.15)
    if not lines:
        return ""
    edge, out = min(x["x0"] for x in lines) - box[0], lines[0]["text"]
    for before, line in zip(lines, lines[1:]):
        letter = line["chars"][0]["x1"] - line["chars"][0]["x0"]
        full = " " not in before["text"].strip() and before["x1"] + letter > box[2] - max(edge, 1) - .5
        out += line["text"] if full or re.search(r"\w-$", out) else " " + line["text"]  # « E- » puis « Mail »
    return out


def joined(last, piece):
    """Ajoute a un tableau sa suite, sur la page d'apres : en-tete repetee et ligne coupee par le saut de page."""
    same = lambda a, b: [plain_value(x) for x in a] == [plain_value(x) for x in b]
    while piece and any(same(piece[0], x) for x in last[:2]):
        piece = piece[1:]
    if piece and len(last) == 1 and 0 < len([x for x in piece[0] if x]) <= len(piece[0]) // 2 and not any(re.search(r"\d", x) for x in piece[0]):
        last[0], piece = [a + b for a, b in zip(last[0], piece[0])], piece[1:]  # l'en-tete elle-meme est coupee
    if piece and len(last) > 1:
        filled = [k for k, x in enumerate(piece[0]) if x]
        shape = lambda x: re.sub(r"\d+", "#", x)
        fresh = bool(re.search(r"\d", piece[0][0])) and shape(piece[0][0]) == shape(last[-1][0])  # « Eu.X.12 » apres « Eu.X.11 » : une nouvelle ligne
        if not fresh and filled and filled != [0] and len(filled) <= len(piece[0]) // 2 and all(last[-1][k] for k in filled):
            for k in filled:
                last[-1][k] += ("" if re.search(r"_\w*$", last[-1][k]) else " ") + piece[0][k]
            piece = piece[1:]
    last += piece


def edge_of(page, top, bottom, text):
    """Les signatures d'une ligne tout en haut ou tout en bas d'une page : meme hauteur, meme texte, au numero de page pres."""
    if not (bottom < page.height * .14 or top > page.height * .86) or not text.strip():
        return set()
    text = re.sub(r"\b[ivxl]+$|^(?:page )?[a-z\d]{1,3}-\d{1,3}$", "#", " ".join(text.split()), flags=re.I)
    paged = [text[:m.start()] + f"#{int(m[0]) - page.page_number}" + text[m.end():] for m in re.finditer(r"(?<![\w.])\d{1,4}(?![\w.])", text)]  # « Page 12 sur 40 »
    return {(round(top / 4), t) for t in [text, *paged]}


def pdf(path, notes):
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("PDF non converti : lancer d'abord `python -m pip install pdfplumber`")
    out, empty, last, pages, turned = [], 0, None, [], []
    with pdfplumber.open(path) as doc:
        letters = [c for page in doc.pages[:30] for c in page.chars]
        usual, bold = Counter(round(c["size"], 1) for c in letters).most_common(1)[0][0] if letters else 0, lambda c: re.search("bold|black|heavy", c["fontname"], re.I)
        for page in doc.pages:
            aside = sum(not c["upright"] for c in page.chars)
            if aside:  # un texte couche sortirait en charabia
                page = page.filter(lambda o: o["object_type"] != "char" or o["upright"])
            tables = page.find_tables()
            boxes = [t.bbox for t in tables]
            inside = lambda o: any(b[0] <= (o["x0"] + o["x1"]) / 2 <= b[2] and b[1] <= (o["top"] + o["bottom"]) / 2 <= b[3] for b in boxes)
            pieces = [(line["top"], line) for line in page.filter(lambda o: o["object_type"] != "char" or not inside(o)).extract_text_lines(x_tolerance_ratio=.15)]
            ends = {}
            for t in tables:
                found = pdf_table(page, t, tables)
                ends.update((top, t.bbox[3]) for top, _ in found)
                pieces += found
            empty += not pieces
            if aside > 30:
                turned.append(page.page_number)
                pieces.append((page.height / 2, {"text": f"[page {page.page_number} du PDF : texte ou tableau couche, NON LU, a lire a la main]", "bottom": page.height / 2, "chars": []}))
            pages.append([(piece, edge_of(page, top, ends[top] if isinstance(piece, list) else piece["bottom"], " ".join(c for r in piece for c in r) if isinstance(piece, list) else piece["text"])) for top, piece in sorted(pieces, key=lambda p: p[0])])
        often, seen = Counter(e for page in pages for e in set().union(*(e for _, e in page))), {}
        for page in pages:
            entries = [bool(re.search(r"[^\d.] +\d+$", p["text"])) for p, _ in page if not isinstance(p, list) and re.match(r"\d+(\.\d+)* +\D", p["text"])]
            summary = len(entries) >= 5 and sum(entries) >= .8 * len(entries)  # une table des matieres
            for piece, edge in page:
                edge = max(edge, key=lambda e: often[e], default=None)
                if edge and often[edge] >= max(3, len(pages) * (.5 if isinstance(piece, list) else .2)):  # en-tete ou pied de page : note une fois, a la fin
                    seen.setdefault(edge, " / ".join(c for r in piece for c in r if c) if isinstance(piece, list) else piece["text"])
                    continue
                if isinstance(piece, list):
                    if last and out and out[-1] is last and len(last[0]) == len(piece[0]):  # suite du tableau de la page d'avant
                        joined(last, piece)
                    elif last and out and out[-1] is last and len(last) == 1 and len(piece[0]) > len(last[0]) and any(piece[0]):  # la page coupe une en-tete sur deux lignes
                        lead, span = next(k for k, x in enumerate(piece[0]) if x), len(piece[0]) - len(last[0])
                        up = [last[0][k] if k < lead else "" if k <= lead + span else last[0][k - span] for k in range(len(piece[0]))]
                        piece[0] = [a + b for a, b in zip(up, piece[0])]
                        out[-1] = last = piece
                    else:
                        last = piece
                        out.append(piece)
                else:
                    if summary and re.search(r"\D +\d+$", piece["text"]):
                        out.append(re.sub(r" +(\d+)$", r" ........ \1", piece["text"]))
                        continue
                    strong = piece["chars"] and all(c["size"] > usual + .4 or bold(c) for c in piece["chars"] if c["text"].strip())  # un titre est plus gros ou en gras
                    piece = piece["text"]
                    m = re.match(r"(\d+(?:\.\d+)*)\.? +[A-Za-zÀ-ÿ].{0,90}$", piece)
                    title = m and not re.search(r"\.{4}|(?:\. ){3}|[.;,]$", piece) and not re.match(r"\d+ " + MONTHS, piece, re.I) and (strong or m[1].count("."))
                    out.append("#" * min(6, m[1].count(".") + 1) + " " + piece if title else piece)
    if seen:
        out += ["# En-tetes, pieds de page et notes", *seen.values()]
    if any(isinstance(x, list) for x in out):
        notes.append("tableaux reconstruits depuis un PDF, moins surs que dans un Word")
    if turned:
        notes.append(f"texte couche non lu, pages {', '.join(map(str, turned))}")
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
    return word(path, notes) if kind in (".docx", ".docm") else excel(path, notes) if kind in (".xlsx", ".xlsm") else pdf(path, notes) if kind == ".pdf" else table_file(path) if kind == ".csv" else re.sub(r"\r\n?", "\n", plain(path))  # sans cela, Windows double les lignes et casse les tableaux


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
        found = next(iter(load(folder, name).items()))
        return (*found, [found[0]])
    old = [n for n in inside if re.search(r"archive|ancien|obsolete|perime|\bold\b|backup", flat(n[len(start):]))]
    kept = {n: t for n, t in inside.items() if n not in old or len(old) == len(inside)}
    label = f"{start} ({len(kept)} documents)" + (f", sans les archives : {', '.join(old)}" if len(kept) < len(inside) else "")
    return label, "\n\n".join(kept.values()), [n for n in kept]


def sections(text):
    """[(chemin des titres, [lignes])]. Les lignes d'un tableau restent telles quelles."""
    out, fence, stack = [("(debut)", [])], False, []
    for line in text.split("\n"):
        fence ^= line.startswith("```")
        m = None if fence else re.match(r"(#{1,6}) +(.+)", line)
        if m:
            stack = [x for x in stack if x[0] < len(m[1])] + [(len(m[1]), m[2].strip())]
            out.append((" > ".join(x[1] for x in stack), []))
        elif line.strip() or out[-1][1] and out[-1][1][-1]:
            out[-1][1].append(line.strip())  # une ligne vide separe deux tableaux qui se suivent
    return out


def cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


RULE = r"\|(?:\s*:?-+:?\s*\|)+"


def tables(text):
    """[(section, entete, lignes)]. Remet d'aplomb : entete sur deux lignes, entete repetee, intertitres, tableau continue plus loin."""
    out = []
    for title, lines in sections(text):
        i, first = 0, len(out)
        while i < len(lines) - 1:
            if lines[i].startswith("|") and re.fullmatch(RULE, lines[i + 1]):
                j = i + 2
                while j < len(lines) and lines[j].startswith("|"):
                    j += 1
                head, rows = cells(lines[i]), [cells(x) for x in lines[i + 2:j]]
                rows = [r + [""] * (len(head) - len(r)) for r in rows]
                twice = [k for k, h in enumerate(head) if head.count(h) > 1]
                if rows and twice and all(rows[0][k] == h or k in twice for k, h in enumerate(head)) and len({rows[0][k] for k in twice}) == len(twice):
                    head = [rows[0][k] or h for k, h in enumerate(head)]  # « Position » au-dessus de « Octet » et « Bit »
                    rows = rows[1:]
                elif rows and "" in head and not any(re.search(r"\d", x) for x in rows[0]) and sum(concept(x) in WORDS for x in rows[0]) >= 2:
                    head, rows = [x or h for h, x in zip(head, rows[0])], rows[1:]  # la meme chose dans un PDF, ou une cellule fusionnee est vide a droite
                rows = [r for r in rows if r != head and any(r) and not (sum(concept(x) in WORDS for x in r) >= 3 and not any(re.search(r"\d", x) for x in r))]
                near = out[-1] if len(out) > first else None
                if near and len(head) > 2 and len(near[1]) == len(head) and sum(concept(p) == concept(q) for p, q in zip(near[1], head)) >= .8 * len(head):
                    near[2].extend(rows)  # le meme tableau, coupe en deux
                else:
                    out.append((title, head, rows))
                i = j
            else:
                i += 1
    return out


def subtitle(row):
    """Une ligne d'intertitre : une seule cellule, fusionnee sur toute la largeur."""
    return len(row) > 2 and len(set(row)) == 1 or len(row) > 2 and row[0] and not any(row[1:])


WORDS = {"octet": "octet octets byte bytes offset|byte offset|byte no|n octet|byte nr|byte n|octet n|numero octet|halfword|halfword location|octet debut|start byte|byte position|position octet|decalage",
         "bit": "bit bits|bit no|bit number|numero bit|n bit|start bit|bit debut|bit position|position bit|bit offset",
         "longueur": "longueur length size taille width largeur|nb bits|nombre de bits|number of bits|bit length|length bits|size bits|taille bits|longueur bits",
         "champ": "champ signal field name nom parametre parameter variable|signal name|field name|nom du champ|nom du signal|nom signal|parameter name|element|content|contents|contenu",
         "type": "type format|data type|type de donnee", "echelle": "echelle scale resolution lsb factor facteur|scale factor|facteur d echelle",
         "unite": "unite unit units", "valeur": "valeur value valeurs values", "propriete": "propriete property attribut attribute",
         "description": "description comment comments commentaire commentaires remarque remarques remark remarks note notes meaning signification libelle"}
CONCEPTS = {w: k for k, v in WORDS.items() for n, part in enumerate(v.split("|")) for w in (part.split() if n == 0 else [part])}  # les mots seuls d'abord, puis les expressions


def concept(title):
    """« Byte offset », « Octet » et « Offset » sont la meme colonne."""
    t = re.sub(r"[^a-z0-9 ]+", " ", flat(title))
    t = re.sub(r"\s+", " ", t).strip()
    return CONCEPTS.get(t, t)


def plain_value(text):
    """Deux ecritures d'une meme valeur : 0x0A et 10, 0,1 et 0.10, 3..5 et 3-5."""
    t = re.sub(r"(?<=\w)- (?=\w)", "-", flat(text).replace("’", "'"))  # « e- mail », coupe en fin de ligne
    if t in ("-", "–", "n/a", "na", "none", "neant", "sans objet", "s.o."):
        return ""
    if t in ("reserve", "reserves", "reserved", "spare", "spares", "unused", "not used", "non utilise", "inutilise", "libre", "n/u", "rfu"):
        return "reserve"
    t = re.sub(r"\b0x([0-9a-f]+)\b|\b([0-9][0-9a-f]*)h\b", lambda m: str(int(m[1] or m[2], 16)), t)
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    t = re.sub(r"\d+\.\d+", lambda m: m[0].rstrip("0").rstrip("."), t)
    t = re.sub(r"(?<=\d)\s*(?:\.{2,3}|…|–|—|-|:| to | a )\s*(?=\d)", "-", t) if re.fullmatch(r"\d+\s*(?:\.{2,3}|…|–|—|-|:| to | a )\s*\d+", t) else t
    t = re.sub(r"(?<=\d) (?=[a-z%])", "", t)
    return re.sub(r"(?<=_) (?=\w)|(?<=[a-z]) (?=[a-z_])", "", t)  # « l'equipemen t » dans un PDF


def bare(title):
    """Un titre sans son numero, ni le mot « message », ni l'identifiant qui le precede."""
    t = re.sub(r"^[\d.]+\s*", "", flat(title))
    t = re.sub(r"^(?:appendix|annexe?|chapter|chapitre|section|part|partie) (?:\d+|[a-z])\s*[:.–-]\s*", "", t)  # une annexe renumerotee reste la meme
    t = re.sub(r"^(?:message|msg|trame|frame|telegramme|telegram)\b[\s:]*", "", t)
    return re.sub(r"^(?:0x[0-9a-f]+|[0-9a-f]+h)\b[\s:–-]*", "", t).strip(" :-–") or flat(title)


def short(path, deep):
    return " > ".join(bare(x) for x in path.split(" > ")[-deep:])


def depth(old, new):
    """Combien de niveaux de titre il faut pour ne pas confondre deux « Format des donnees »."""
    for deep in (1, 2, 3):
        if all(max(Counter(short(p, deep) for p in doc).values(), default=1) == 1 for doc in (old, new)):
            return deep
    return 3


def common(a, b):
    """{colonne de a: colonne de b}, par leur titre, ou par leur sens."""
    x, y = [flat(h) for h in a[1]], [flat(h) for h in b[1]]
    out = {i: y.index(h) for i, h in enumerate(x) if h and y.count(h) == 1 and x.count(h) == 1}
    p, q = [concept(h) for h in a[1]], [concept(h) for h in b[1]]
    for i, h in enumerate(p):
        if i not in out and h and p.count(h) == 1 and q.count(h) == 1 and q.index(h) not in out.values():
            out[i] = q.index(h)
    return out


def key_column(a, b):
    """La colonne qui nomme les lignes : valeurs uniques, et les memes des deux cotes."""
    columns = common(a, b)

    def score(c):
        if c not in columns:
            return -1
        x, y = ([plain_value(r[p]) for r in t[2] if not subtitle(r)] for t, p in ((a, c), (b, columns[c])))
        if not x or not y:
            return -1
        same = len(set(x) & set(y)) / max(len(set(x)), len(set(y)))
        return min(len(set(x)) / len(x), len(set(y)) / len(y)) * (.2 + same) + (.3 if concept(a[1][c]) == "champ" else 0) - (.3 if concept(a[1][c]) == "description" else 0)
    return max(range(len(a[1])), key=score)


def names(table):
    """Les noms des lignes d'un tableau, pour reconnaitre un message renomme."""
    c = next((i for i, h in enumerate(table[1]) if concept(h) == "champ"), 0)
    return {plain_value(r[c]) for r in table[2] if not subtitle(r)} - {"", "reserve"}


def pair_tables(old, new, deep):
    """[(i, j, renomme)] : meme titre d'abord, puis meme contenu sous un autre titre."""
    ranked, pairs, left, done = [], [], set(range(len(new))), set()
    for i, a in enumerate(old):
        for j, b in enumerate(new):
            columns = common(a, b)
            head = len(columns) / max(1, min(len(a[1]), len(b[1])))
            if len(columns) < 2 or head < .5:
                continue
            alike = SequenceMatcher(None, short(a[0], deep), short(b[0], deep)).ratio()
            x, y = names(a), names(b)
            same = len(x & y) / max(1, len(x | y))
            if alike >= .9:
                ranked.append((2 + alike + head + same - abs(i - j) * .001, i, j, False))
            elif same >= .6 and len(x & y) >= 3:
                ranked.append((same, i, j, True))
    for _, i, j, renamed in sorted(ranked, reverse=True):
        if i not in done and j in left:
            pairs.append((i, j, renamed))
            done.add(i)
            left.discard(j)
    return sorted(pairs), [i for i in range(len(old)) if i not in done], sorted(left)


def compare_rows(a, b):
    """Les lignes a afficher pour deux tableaux qui se correspondent, et le nombre de descriptions reformulees."""
    columns, lines, k = common(a, b), [], key_column(a, b)
    other = columns.get(k, 0)
    old, new = [r for r in a[2] if not subtitle(r)], [r for r in b[2] if not subtitle(r)]
    at = lambda r, c: r[c] if c < len(r) else ""
    spots = [c for c in columns if concept(a[1][c]) in ("octet", "bit") or re.search(r"\bword\b|\bmot\b|position", flat(a[1][c]))]
    notes = [c for c in columns if concept(a[1][c]) == "description"]
    count = [Counter(plain_value(at(r, c)) for r in rows) for rows, c in ((old, k), (new, other))]
    x, y, match = list(old), list(new), []
    # 0. les lignes identiques ; 1. par nom, quand il est unique des deux cotes ; 2. par position : un bit reserve qui recoit un nom ; 3. les lignes repetees, dans l'ordre
    for sign in (lambda r, on: tuple(plain_value(at(r, q if on else p)) for p, q in columns.items()),
                 lambda r, on: (n := plain_value(at(r, other if on else k))) and count[0][n] == count[1][n] == 1 and n,
                 lambda r, on: spots and any(at(r, columns[c] if on else c) for c in spots) and tuple(plain_value(at(r, columns[c] if on else c)) for c in spots),
                 lambda r, on: plain_value(at(r, other if on else k))):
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
    order, reworded = {id(row): n for n, row in enumerate(old)}, []
    for row, new_row in sorted(match, key=lambda m: order[id(m[0])]):
        changes = {p: f"{a[1][p]} : {at(row, p) or '(vide)'} -> {at(new_row, q) or '(vide)'}" for p, q in columns.items() if plain_value(at(row, p)) != plain_value(at(new_row, q))}
        where = "".join(f", {a[1][c]} {at(row, c)}" for c in spots)
        if set(changes) - set(notes):
            lines.append(f"  - CHANGE   {at(row, k)}{where} | " + " ; ".join(changes.values()))
        elif changes:
            reworded.append(f"  - TEXTE    {at(row, k)}{where} | " + " ; ".join(changes.values()))
    lines += [f"  - RETIRE   {show(a[1], row)}" for row in x] + [f"  - AJOUTE   {show(b[1], row)}" for row in y]
    extra = [h for q, h in enumerate(b[1]) if q not in columns.values() and h] + [f"-{h}" for p, h in enumerate(a[1]) if p not in columns and h]
    if extra:
        lines.append(f"  - COLONNES sans equivalent, NON COMPAREES : {', '.join(extra)}")
    p, q = ([r[0] for r in t[2] if subtitle(r)] for t in (a, b))
    bands = [f"retire : {t}" for t in p if plain_value(t) not in map(plain_value, q)] + [f"ajoute : {t}" for t in q if plain_value(t) not in map(plain_value, p)]
    return lines, reworded, bands


def requirements(found):
    """{identifiant: (section, {colonne: valeur})} pour les tableaux d'exigences, et les autres tableaux. Un identifiant suit l'exigence meme si sa section change."""
    out, rest, last = {}, [], None
    shape = lambda x: re.sub(r"\d+", "#", x)
    whole = lambda head, rows: flat(head[0]) in ("id", "identifiant", "identifier", "req id", "requirement id", "object id", "object identifier") and all(re.fullmatch(r"(?=\S*[A-Za-z])\S*\d\S*", r[0]) for r in rows if r[0])
    heads = {len(head): head for _, head, rows in found if whole(head, rows)}
    shapes = {shape(r[0]) for _, head, rows in found if whole(head, rows) for r in rows if r[0]}
    for title, head, rows in found:
        if not whole(head, rows):
            first = next((n for n, r in enumerate(rows) if shape(r[0]) in shapes), None)
            if first is None or len(head) not in heads:
                rest.append((title, head, rows))
                continue
            if first:  # des exigences collees au bout d'un autre tableau par un saut de page
                rest.append((title, head, rows[:first]))
            head, rows = heads[len(head)], rows[first:]
        name = re.sub(r"^\d+(?:\.\d+)*\.? ", "", title.split(" > ")[-1])
        for row in rows:
            values = {h or f"colonne {k + 1}": name if v == "(titre)" else v for k, (h, v) in enumerate(zip(head, row)) if k and v}
            if row[0] and row[0] not in out:
                last = row[0]
                out[last] = (title, values)
            elif (row[0] or last) in out:  # la suite, apres un tableau pose dans la cellule
                for h, v in values.items():
                    kept = out[row[0] or last][1]
                    kept[h] = f"{kept[h]} {v}" if h in kept else v
            else:
                rest.append((title, head, [row]))
    return out, rest


def compare_requirements(a, b, everything):
    """Les exigences changees, ajoutees et retirees, rangees par section."""
    out, where = [], {}
    say = lambda title, line: where.setdefault(title, []).append(line)
    for key, (title, values) in b.items():
        if key not in a:
            say(title, f"  - AJOUTE   {key} : " + " | ".join(values.values()))
            continue
        old = a[key][1]
        names = {concept(h): h for h in old}
        both = [(h, old[names[concept(h)]], v) for h, v in values.items() if concept(h) in names]
        alone = " ".join(v for h, v in old.items() if concept(h) not in map(concept, values)), " ".join(v for h, v in values.items() if concept(h) not in names)
        lines = [f"{h} : {x} -> {y}" for h, p, q in both for x, y in changed(p, q)]
        lines += [f"colonnes differentes : {x or '(vide)'} -> {y or '(vide)'}" for x, y in changed(*alone)]
        for h, p, q in both:  # un nom qui ne change que par ses majuscules compte dans du code
            x, y = Counter(re.findall(r"\w+", p)), Counter(re.findall(r"\w+", q))
            pairs = [(v, w) for v in x - y for w in y - x if v != w and v.lower() == w.lower()]
            lines += [f"{h}, majuscules : {', '.join(f'{v} -> {w}' for v, w in pairs)}"] if pairs else []
        if lines:
            say(title, f"  - CHANGE   {key} | " + " ; ".join(lines))
    for key, (title, values) in a.items():
        if key not in b:
            say(title + " (section de A)", f"  - RETIRE   {key} : " + " | ".join(values.values()))
    for title, lines in where.items():
        shown = [x if everything or len(x) <= 700 else f"{x[:700]} [... {len(x) - 700} caracteres de plus : ajouter --tout]" for x in lines]
        plenty = [x for x in shown if not x.startswith("  - CHANGE")]
        if not everything and len(plenty) > 15:  # une section entiere nouvelle ou retiree
            shown = [x for x in shown if x.startswith("  - CHANGE")] + plenty[:3] + [f"  - et {len(plenty) - 3} autres : " + ", ".join(re.sub(r" :.*", "", x[4:]) for x in plenty[3:]) + ". Texte : ajouter --tout"]
        out.append(f"\n[{title}] exigences\n" + "\n".join(shown))
    return out


def loose(lines):
    """Le texte d'une section, avec les lignes en « | » qui ne forment pas un tableau : elles ne doivent pas disparaitre."""
    out, inside = [], False
    for n, line in enumerate(lines):
        inside = line.startswith("|") and (inside or n + 1 < len(lines) and re.fullmatch(RULE, lines[n + 1]) is not None)
        if not inside:
            out.append(line)
    return out


def changed(x, y, around=6):
    """[(avant, apres)] : seulement les mots qui changent, avec quelques mots autour. Un simple retour a la ligne ne compte pas."""
    if plain_value(x) == plain_value(y):
        return []
    a, b = x.split(), y.split()
    ops = [o for o in SequenceMatcher(None, [plain_value(w) for w in a], [plain_value(w) for w in b], autojunk=False).get_opcodes() if o[0] != "equal"]
    if not a or not b or sum(o[2] - o[1] + o[4] - o[3] for o in ops) > .7 * (len(a) + len(b)):
        return [(x, y)]
    groups = []
    for _, i1, i2, j1, j2 in ops:
        if groups and i1 - groups[-1][1] <= around:
            groups[-1][1], groups[-1][3] = i2, j2
        else:
            groups.append([i1, i2, j1, j2])
    cut = lambda w, i, j: ("... " if i > around else "") + " ".join(w[max(0, i - around):j + around]) + (" ..." if j + around < len(w) else "")
    glued = lambda w: re.sub(r"[\s•\uf0b7]", "", plain_value(" ".join(w)))
    return [(cut(a, i1, i2), cut(b, j1, j2)) for i1, i2, j1, j2 in groups if glued(a[i1:i2]) != glued(b[j1:j2])]


def compare(old_text, new_text, everything=False):
    old, new, out = tables(old_text), tables(new_text), []
    (a, others), (b, more) = requirements(old), requirements(new)
    counted = ""
    if len(a.keys() & b.keys()) >= max(5, .2 * min(len(a), len(b))):
        old, new, out = others, more, compare_requirements(a, b, everything)
        counted = f"\nExigences suivies par identifiant : {len(a)} dans A, {len(b)} dans B."
    before, after = sections(old_text), sections(new_text)
    deep = depth([p for p, _ in before], [p for p, _ in after])
    pairs, gone, fresh = pair_tables(old, new, deep)
    renamed, reworded, bands = {}, [], Counter()
    for i, j, other_title in pairs:
        a, b = old[i], new[j]
        lines, texts, more = compare_rows(a, b)
        bands.update(more)
        reworded += [f"[{b[0]}] {t.strip()[2:]}" for t in texts]
        if other_title:
            x, y = a[0].split(" > "), b[0].split(" > ")
            for up in range(len(x) if len(x) == len(y) else 1):  # le tableau, et les titres au-dessus
                p, q = " > ".join(x[:len(x) - up]), " > ".join(y[:len(y) - up])
                if short(p, deep) != short(q, deep):
                    renamed[short(q, deep)] = short(p, deep)
            lines.insert(0, f"  - RENOMME ? « {a[0].split(' > ')[-1]} » dans A a presque les memes lignes. A confirmer")
        if lines:
            out.append(f"\n[{b[0]}] tableau « {', '.join(b[1][:5])} »\n" + "\n".join(lines))

    def merge(parts):
        found = {}
        for path, body in parts:
            title, lines = found.setdefault(short(path, deep), (path, []))
            lines.extend(body)
        return found
    first, second = merge(before), merge(after)
    twin = {k: renamed.get(k, k) for k in second}
    known = set(twin.values())
    for i in gone:
        if short(old[i][0], deep) in known:
            out.append(f"\n[{old[i][0]}] tableau de A SANS EQUIVALENT dans B, NON COMPARE : « {', '.join(old[i][1][:5])} », {len(old[i][2])} lignes")
    for j in fresh:
        if twin[short(new[j][0], deep)] in first:
            out.append(f"\n[{new[j][0]}] tableau de B SANS EQUIVALENT dans A, NON COMPARE, a lire : « {', '.join(new[j][1][:5])} », {len(new[j][2])} lignes")
    leaf = lambda t: t.split(" > ")[-1]
    lost, added = [leaf(t) for k, (t, b) in first.items() if k not in known and any(b)], [t for k, (t, b) in second.items() if twin[k] not in first and any(b)]
    if lost:
        out.append("\nSections de A absentes de B (non detaillees : verifier si le generique s'applique) : " + " ; ".join(lost[:60]) + (f" ; et {len(lost) - 60} autres" if len(lost) > 60 else ""))
    if added:
        out.append("\nSections nouvelles dans B, a lire en entier\n" + "\n".join(f"  - {t}" for t in added))
    words, prose = [], lambda b: [z for z in loose(b) if z and not re.fullmatch(r"\W*(suite|continued|cont)\W*", z, re.I) and not re.search(r"(?:\.{4,}|(?:\. ?){5,}) *[\divx-]*$", z)]  # la table des matieres ne compte pas
    for k, (title, body) in second.items():
        if twin[k] in first:
            p, q = prose(first[twin[k]][1]), prose(body)
            for op, i1, i2, j1, j2 in SequenceMatcher(None, [plain_value(z) for z in p], [plain_value(z) for z in q], autojunk=False).get_opcodes():
                if op != "equal":
                    number = lambda t: re.findall(r"0x[0-9a-fA-F]+|\d+(?:[.,]\d+)?", t)
                    piece = lambda t: (t if everything or len(t) <= 240 else f"{t[:240]} [... {len(t) - 240} caracteres de plus : ajouter --tout]") or "(rien)"
                    words += [(number(x) != number(y), f"  - [{leaf(title)}] « {piece(x)} » -> « {piece(y)} »") for x, y in changed(" ".join(p[i1:i2]), " ".join(q[j1:j2]))]
    limit = 10 ** 9 if everything else 25
    figures, others = [w for n, w in words if n], [w for n, w in words if not n]
    if figures:
        out.append("\nPhrases ou un nombre a change\n" + "\n".join(figures[:limit * 2]) + (f"\n  - et {len(figures) - limit * 2} autres : ajouter --tout" if len(figures) > limit * 2 else ""))
    if others:
        out.append("\nPhrases modifiees\n" + "\n".join(others[:limit]) + (f"\n  - et {len(others) - limit} autres : ajouter --tout" if len(others) > limit else ""))
    if reworded:
        some = reworded if everything or len(reworded) <= 12 else reworded[:3]
        out.append(f"\nDescriptions reformulees, sans autre changement : {len(reworded)}\n" + "\n".join(f"  - {t}" for t in some) + ("" if len(some) == len(reworded) else "\n  - pour les voir toutes : ajouter --tout"))
    if bands:
        out.append("\nIntertitres dans les tableaux\n" + "\n".join(f"  - {t}{f' ({n} fois)' if n > 1 else ''}" for t, n in bands.most_common()))
    total = f"{counted}\nCompares : {len(pairs)} tableaux. Sans equivalent dans l'autre document : {len(gone)} de A, {len(fresh)} de B."
    return ("\n".join(out).strip() or "Aucune difference dans les textes ni dans les tableaux.") + "\n" + total


def search(folder, words, limit=40):
    found = []
    for name, text in load(folder).items():
        for title, lines in sections(text):
            head = None
            for n, line in enumerate(lines):
                if line.startswith("|") and n + 1 < len(lines) and re.fullmatch(RULE, lines[n + 1]):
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
    p.add_argument("--tout", action="store_true", help="comparer : ne rien abreger")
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
        leaf = lambda t: t.split(" > ")[-1]
        hit = [(t, b) for t, b in parts if t == wanted or leaf(t) == wanted or leaf(t).split(" ")[0].rstrip(".") == wanted] or [(t, b) for t, b in parts if flat(wanted) in flat(leaf(t))] or [(t, b) for t, b in parts if flat(wanted) in flat(t)]
        print("\n\n".join(f"## {t}\n" + "\n".join(b) for t, b in hit[:5]) + (f"\n\n[{len(hit)} sections correspondent, 5 affichees : preciser le titre]" if len(hit) > 5 else "") or "Section introuvable. Sections :\n" + "\n".join(leaf(t) for t, _ in parts))
    elif a.action == "comparer" and len(a.mots) == 2:
        x, y = (group(a.dossier, m) for m in a.mots)
        print(f"De A = {x[0]}\na  B = {y[0]}\n\n{compare(x[1], y[1], a.tout)}")
        index = json.loads((a.dossier / ".documents/index.json").read_text(encoding="utf-8"))
        for name in x[2] + y[2]:
            if index[name]["notes"]:
                print(f"ATTENTION, {name} : {', '.join(index[name]['notes'])}")
    else:
        p.error("il manque des mots, une section ou un document")


if __name__ == "__main__":
    main()
