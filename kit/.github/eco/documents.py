"""Lit des ICD (Word, Excel, PDF, Markdown, CSV) une seule fois, puis cherche et compare sans IA. Aucun credit, rien n'est envoye.

  python documents.py preparer DOSSIER          convertit tout, sous-dossiers compris, dans DOSSIER/.documents
  python documents.py chercher DOSSIER MOTS     les lignes qui contiennent tous les mots, avec leur document et leur section
  python documents.py lire DOSSIER DOC SECTION  une seule section, par son numero ou un bout de son titre
  python documents.py comparer DOSSIER A B      ce qui change de A a B : sections, lignes de tableau, valeurs. A et B : un document, ou un sous-dossier entier

Relancer `preparer` ne relit que les fichiers modifies. Les PDF demandent : pip install pdfplumber
"""
import argparse, bisect, csv, datetime, functools, hashlib, io, json, re, sys, unicodedata, zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
UNREAD = {".doc": "l'enregistrer en .docx avec Word", ".xls": "l'enregistrer en .xlsx avec Excel", ".xlsb": "l'enregistrer en .xlsx avec Excel", ".rtf": "l'enregistrer en .docx avec Word", ".odt": "l'enregistrer en .docx", ".ods": "l'enregistrer en .xlsx", ".pptx": "l'exporter en PDF", ".ppt": "l'exporter en PDF", **dict.fromkeys((".xml", ".html", ".htm", ".mht"), "l'ouvrir et l'enregistrer en .docx ou .csv"), **dict.fromkeys((".zip", ".7z", ".rar"), "archive a extraire"), ".msg": "message a enregistrer en texte", ".vsd": "schema, a regarder a la main", ".vsdx": "schema, a regarder a la main"}
KINDS = {".docx", ".docm", ".xlsx", ".xlsm", ".pdf", ".md", ".txt", ".csv", ".tsv"}
TWINS = [".docx", ".docm", ".pdf", ".md", ".txt"]  # meme nom : le Word d'abord, car ses tableaux sont exacts
FORMAT = 10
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
    count, pictures, struck, symbols, automatic = [0] * 10, [0], [0], [0], [0]

    def text(node):
        """Le texte tel qu'il s'affiche : insertions gardees, suppressions suivies ignorees."""
        out = []
        for child in node:
            tag = child.tag.split("}")[1]
            if tag in ("del", "moveFrom", "Fallback", "pPr", "instrText", "delText"):
                continue
            if tag == "tbl":  # dans un paragraphe : un tableau pose dans une zone de texte
                out.append(" " + " ; ".join(" , ".join("".join(t.text or "" for t in tc.iter(W + "t")) for tc in tr.iter(W + "tc")) for tr in child.iter(W + "tr")) + " ")
                continue
            if tag in ("f", "sSup", "sSub", "rad") and "/math" in child.tag:  # 1/28 et 12 puissance 8 ne doivent pas donner « 128 »
                part = lambda n: next((text(x) for x in child if x.tag.endswith("}" + n)), "")
                out.append({"f": f"({part('num')})/({part('den')})", "sSup": f"{part('e')}^{part('sup')}", "sSub": f"{part('e')}_{part('sub')}", "rad": f"racine({part('e')})"}[tag])
                continue
            if tag == "checkBox":
                state = child.find(W + "checked")
                out.append("[x]" if state is not None and state.get(W + "val") not in ("0", "false") else "[ ]")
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
                inner, strike = text(child), next((x for x in (child.find(f"{W}rPr/{W}strike"), child.find(f"{W}rPr/{W}dstrike")) if x is not None), None)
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
                if not value and (tc.find(f".//{W}numPr") is not None or any(re.search("number|num", x.get(W + "val") or "", re.I) for x in tc.iter(W + "pStyle"))):
                    value, automatic[0] = "(numero automatique)", automatic[0] + 1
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
    if automatic[0]:
        notes.append(f"{automatic[0]} numeros automatiques dans des tableaux, non lus : leur valeur depend de l'ordre")
    if struck[0]:
        notes.append(f"{struck[0]} passages barres, notes ~~ainsi~~")
    return out


def excel(path, notes):
    pack, ns = zipfile.ZipFile(path), "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    names = pack.namelist()
    shared = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(pack.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in names else []
    links = {r.get("Id"): r.get("Target") for r in ET.fromstring(pack.read("xl/_rels/workbook.xml.rels"))}
    dates, first, crossed, units, barred = set(), datetime.datetime(1899, 12, 30), set(), {}, 0
    if "xl/styles.xml" in names:
        styles = ET.fromstring(pack.read("xl/styles.xml"))
        custom = {f.get("numFmtId"): re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode") or "") for f in styles.iter(ns + "numFmt")}
        raw = {f.get("numFmtId"): f.get("formatCode") or "" for f in styles.iter(ns + "numFmt")}
        fonts = [any(y.get("val") not in ("0", "false") for y in f.findall(ns + "strike")) for f in (styles.find(ns + "fonts") if styles.find(ns + "fonts") is not None else [])]
        for i, x in enumerate(styles.find(ns + "cellXfs") if styles.find(ns + "cellXfs") is not None else []):
            number = x.get("numFmtId") or "0"
            if int(x.get("fontId") or 0) < len(fonts) and fonts[int(x.get("fontId") or 0)]:
                crossed.add(str(i))
            unit = re.fullmatch(r'[0#.,? ]+((?:"[^"]*"|\\.)+)', raw.get(number, "").split(";")[0])
            if unit:  # « 100 » affiche « 100 ms »
                units[str(i)] = re.sub(r'"|\\', "", unit[1])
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
        page = ET.fromstring(pack.read(target))
        down = {}  # cellules fusionnees vers le bas : la valeur du dessus est repetee, comme dans Word
        for m in page.iter(ns + "mergeCell"):
            a, b = (re.match(r"([A-Z]+)(\d+)", x) for x in (m.get("ref").split(":") * 2)[:2])
            if a and b and a[2] != b[2]:
                down.update({f"{a[1]}{k}": f"{a[1]}{a[2]}" for k in range(int(a[2]) + 1, min(int(b[2]), int(a[2]) + 5000) + 1)})
        rows, values, at = [], {}, 0
        for row in page.iter(ns + "row"):
            if rows and rows[-1] and int(row.get("r") or at + 1) > at + 1:
                rows.append([])
            at = int(row.get("r") or at + 1)
            line = []
            for c in row.iter(ns + "c"):
                col = 0
                for letter in re.match(r"[A-Z]+", c.get("r") or "A")[0]:
                    col = col * 26 + ord(letter) - 64
                v = c.find(ns + "v")
                value = shared[int(v.text)] if c.get("t") == "s" and v is not None else "".join(t.text or "" for t in c.iter(ns + "t")) if c.get("t") == "inlineStr" else v.text or "" if v is not None else ""
                if c.get("t") in (None, "n") and c.get("s") in dates and re.fullmatch(r"[\d.]+", value):
                    value = moment(value)
                value += units.get(c.get("s"), "") if value and c.get("t") in (None, "n") else ""
                if value.strip() and c.get("s") in crossed:
                    value, barred = f"~~{value}~~", barred + 1
                value = value or values.get(down.get(c.get("r")), "")
                values[c.get("r")] = value
                empty += c.find(ns + "f") is not None and not value and c.get("t") != "str"
                line += [""] * (col - 1 - len(line)) + [value]
            if any(x.strip() for x in line):
                rows.append(line)
            elif rows and rows[-1]:
                rows.append([])
        blocks = [[]]
        for n, row in enumerate(rows):
            after = rows[n + 1] if n + 1 < len(rows) else []
            titles = [x for x in after if x.strip()]
            if row:
                blocks[-1].append(row)
            elif len(titles) > 1 and not any(re.search(r"\d", x) for x in titles) and len(blocks[-1]) > 1:  # une ligne vide, puis des noms de colonnes : un autre tableau
                blocks.append([])
        rows = [b for b in blocks if b]
        if rows:
            hidden = sheet.get("state") in ("hidden", "veryHidden")
            if hidden:
                notes.append(f"feuille cachee : {sheet.get('name')}")
            out.append(f"# {sheet.get('name')}{' (feuille cachee)' if hidden else ''}\n\n{chr(10).join(headed(b) + chr(10) for b in rows)}")
    if barred:
        notes.append(f"{barred} cellules barrees, notees ~~ainsi~~")
    if any(re.search(r"comments", n, re.I) for n in names):
        notes.append("des commentaires, non lus")
    if any(n.startswith("xl/media/") or n.startswith("xl/charts/") for n in names):
        notes.append("des images ou des graphiques, non lus")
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
        part += stacked(plain_page, row.cells, values) if any(values) or not part else []
        for t in sorted((t for t in inner if row.bbox[1] <= (t.bbox[1] + t.bbox[3]) / 2 <= row.bbox[3]), key=lambda t: t.bbox[1]):
            out += [part, [[pdf_cell(page, c) for c in x.cells] for x in t.rows]]
            part = [list(out[0][0])]
    if len(part) > 1 or not out:
        out.append(part)
    return [(table.bbox[1] + n * .001, Part(x, table if len(out) == 1 else None)) for n, x in enumerate(out)]


class Part(list):
    """Les lignes d'un tableau de PDF, avec la place de ses colonnes."""
    def __init__(self, rows, table=None):
        super().__init__(rows)
        self.left, self.right = sorted({c[0] for c in table.cells}) if table else [], table.bbox[2] if table else 0


def closing(page, tables):
    """Une ligne coupee par la page n'a pas de bord en haut ou en bas : ce bord, la ou s'arretent les traits verticaux du tableau."""
    lines, upright = [], [e for e in page.edges if e["orientation"] == "v" and e["bottom"] - e["top"] > 3]
    flat = [e for e in page.edges if e["orientation"] == "h" and e["x1"] - e["x0"] > 15]  # pas les petits carres des coins
    for columns in {tuple(sorted({round(c[0]) for c in t.cells} | {round(t.bbox[2])})) for t in tables}:
        for side, other in (("top", "bottom"), ("bottom", "top")):
            stops = [{round(e[side]) for e in upright if abs(e["x0"] - x) < 3 and not any(f is not e and abs(f["x0"] - e["x0"]) < 1.5 and abs(f[other] - e[side]) < 3 for f in upright)} for x in columns]
            for y in set().union(*stops):
                if sum(any(abs(y - z) < 3 for z in x) for x in stops) >= 2 and not any(abs(e["top"] - y) < 4 and e["x0"] < columns[-1] and e["x1"] > columns[0] for e in flat + lines):
                    lines.append({"object_type": "line", "orientation": "h", "x0": columns[0], "x1": columns[-1], "top": y, "bottom": y, "width": columns[-1] - columns[0], "height": 0})
    return lines


def tighten(rows):
    """Deux colonnes voisines jamais remplies en meme temps n'en font qu'une : des cellules decalees par le dessin du tableau."""
    k = 1
    while len(rows) > 2 and k + 1 < len(rows[0]):
        if any(x[k] and x[k + 1] for x in rows) or not any(x[k + 1] for x in rows):
            k += 1
        else:
            for x in rows:
                x[k:k + 2] = [x[k] or x[k + 1]]
    return rows


def aligned(last, piece):
    """La suite d'un tableau peut avoir moins de colonnes, ou plus, que son debut : on les remet en face, d'apres leur place dans la page."""
    if len(last[0]) == len(piece[0]):
        return True
    if not (getattr(last, "left", 0) and getattr(piece, "left", 0)) or len(last.left) != len(last[0]) or len(piece.left) != len(piece[0]) or abs(last.right - piece.right) > 4:
        return False
    few, many = sorted((last, piece), key=lambda t: len(t.left))
    places = [next((k for k, x in enumerate(many.left) if abs(x - y) < 4), None) for y in few.left]
    if None in places or len(few.left) < 2:
        return False
    few[:] = [[row[places.index(k)] if k in places else "" for k in range(len(many.left))] for row in few]
    few.left = many.left
    return True


CODE = r"(?:Bit )?(?:0x)?[\dA-F]+(?: ?(?:-|–|…|\.{2,3}) ?[\dA-F]+)?|[01x]+(?: [01x]+)*|…"


def stacked(page, boxes, values):
    """Des valeurs empilees dans une seule cellule, « 0 » puis « 1 », en face de leurs libelles : une ligne pour chacune."""
    if not any(re.match(r"(?:Bit )?[\dx]+\W", v or "") for v in values):
        return [values]
    lines = [inside_of(page, c).extract_text_lines(strip=True, x_tolerance_ratio=.15) if c else [] for c in boxes]
    codes = [x for x in lines if len(x) > 1 and all(re.fullmatch(CODE, y["text"]) for y in x)]
    if not codes:
        return [values]
    marks = max(codes, key=len)
    near = lambda x, m: next((k for k, y in enumerate(x) if abs(y["top"] - m["top"]) < 4), None)
    faces = [bool(x) and near(x, marks[0]) == 0 and None not in [near(x, m) for m in marks] for x in lines]
    if faces[0] and any(x["text"][:1].islower() for x in lines[0][1:]):  # « Special/reserved », puis « value » : un seul intitule
        faces[0] = False
    if sum(faces) < 2:  # rien en face : on ne decoupe pas
        return [values]
    out = []
    for n, m in enumerate(marks):
        until = marks[n + 1]["top"] - 4 if n + 1 < len(marks) else 1e9
        out.append([" ".join(y["text"] for y in x if m["top"] - 4 < y["top"] <= until) if face else v if not n else "" for x, v, face in zip(lines, values, faces)])
    return out


def inside_of(page, box):
    """Les lettres dont le milieu est dans la cellule : la premiere touche parfois le trait."""
    return page.filter(lambda o: o["object_type"] == "char" and box[0] <= (o["x0"] + o["x1"]) / 2 <= box[2] and box[1] <= (o["top"] + o["bottom"]) / 2 <= box[3])


def pdf_cell(page, box):
    """Le texte d'une cellule. Un mot trop long pour la colonne est coupe par le PDF : on le recolle, sans coller deux mots."""
    if not box:
        return ""
    part = inside_of(page, box)
    lines = part.extract_text_lines(strip=True, return_chars=True, x_tolerance_ratio=.15)
    if not lines:
        return ""
    edge, out = min(x["x0"] for x in lines) - box[0], lines[0]["text"]
    for before, line in zip(lines, lines[1:]):
        letter = line["chars"][0]["x1"] - line["chars"][0]["x0"]
        full = " " not in before["text"].strip() and before["x1"] + letter > box[2] - max(edge, 1) - .5 and not (before["text"].isdigit() and line["text"].isdigit() and len(line["text"]) >= len(before["text"]))  # « 0 » puis « 1 » : deux valeurs, pas « 01 »
        out += line["text"] if full or re.search(r"\w-$", out) else " " + line["text"]  # « E- » puis « Mail »
    return out


def joined(last, piece):
    """Ajoute a un tableau sa suite, sur la page d'apres : en-tete repetee et ligne coupee par le saut de page."""
    same = lambda a, b: [plain_value(x) for x in a] == [plain_value(x) for x in b]
    while piece and any(same(piece[0], x) for x in last[:2]):
        piece = piece[1:]
    if piece and len(last) == 1 and (not piece[0][0] or last[0][0].endswith("-") or not getattr(last, "left", 0)) and 0 < len([x for x in piece[0] if x]) <= len(piece[0]) // 2 and not any(re.search(r"\d", x) for x in piece[0]):
        last[0], piece = [a + b for a, b in zip(last[0], piece[0])], piece[1:]  # l'en-tete elle-meme est coupee
    if piece and len(last) > 1:
        filled = [k for k, x in enumerate(piece[0]) if x]
        shape = lambda x: re.sub(r"\d+", "#", x)
        fresh = bool(re.search(r"\d", piece[0][0])) and shape(piece[0][0]) == shape(last[-1][0])  # « Eu.X.12 » apres « Eu.X.11 » : une nouvelle ligne
        if not fresh and filled and filled != [0] and len(filled) <= len(piece[0]) // 2 and all(last[-1][k] for k in filled) and not re.fullmatch(CODE, piece[0][filled[0]]):  # « Bit 23 » apres « Bit 22 » : une nouvelle ligne
            for k in filled:
                last[-1][k] += ("" if re.search(r"_\w*$", last[-1][k]) else " ") + piece[0][k]
            piece = piece[1:]
    last += piece


def edge_of(page, top, bottom, text):
    """Les signatures d'une ligne tout en haut ou tout en bas d'une page : meme hauteur, meme texte, au numero de page pres."""
    if not (bottom < page.height * .14 or top > page.height * .86) or not text.strip():
        return set()
    text = re.sub(r"\b[ivxl]+$|^(?:page )?[a-z\d]{1,3}-\d{1,3}$", "#", " ".join(text.split()), flags=re.I)
    paged = [text[:m.start()] + f"#{int(m[0]) - page.page_number}" + text[m.end():] for m in re.finditer(r"(?<![\w.])\d{1,4}(?![\w.])", text) if re.search(r"\bpage|\d ?(?:/|sur|of) ?\d|^\W*\d+\W*$", text, re.I) or abs(int(m[0]) - page.page_number) <= 30 and (m.end() == len(text) or not m.start())]  # « Page 12 sur 40 »
    return {("haut" if bottom < page.height * .14 else "bas", round(top / 4), t) for t in [text, *paged]}


def pdf(path, notes):
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("PDF non converti : lancer d'abord `python -m pip install pdfplumber`")
    out, empty, last, pages, turned, images, before = [], 0, None, [], [], 0, []
    with pdfplumber.open(path) as doc:
        letters = [c for page in doc.pages[:30] for c in page.chars]
        usual, bold = Counter(round(c["size"], 1) for c in letters).most_common(1)[0][0] if letters else 0, lambda c: re.search("bold|black|heavy", c["fontname"], re.I)
        for page in doc.pages:
            aside = sum(not c["upright"] for c in page.chars)
            if aside:  # un texte couche sortirait en charabia
                page = page.filter(lambda o: o["object_type"] != "char" or o["upright"])
            tables = page.find_tables()
            missing = closing(page, tables + before)
            tables = page.find_tables({"explicit_horizontal_lines": missing}) if missing else tables
            before = tables[-1:]
            boxes = [t.bbox for t in tables]
            inside = lambda o: any(b[0] <= (o["x0"] + o["x1"]) / 2 <= b[2] and b[1] <= (o["top"] + o["bottom"]) / 2 <= b[3] for b in boxes)
            pieces = [(line["top"], line) for line in page.filter(lambda o: o["object_type"] != "char" or not inside(o)).extract_text_lines(x_tolerance_ratio=.15)]
            ends = {}
            for t in tables:
                found = pdf_table(page, t, tables)
                ends.update((top, t.bbox[3]) for top, _ in found)
                pieces += found
            empty += not pieces
            images += len(page.images)
            if aside > 3:
                turned.append(page.page_number)
                pieces.append((page.height / 2, {"text": f"[page {page.page_number} du PDF : texte ou tableau couche, NON LU, a lire a la main]", "bottom": page.height / 2, "chars": []}))
            pages.append([(piece, edge_of(page, top, ends[top] if isinstance(piece, list) else piece["bottom"], " ".join(c for r in piece for c in r) if isinstance(piece, list) else piece["text"])) for top, piece in sorted(pieces, key=lambda p: p[0])])
        often, seen = Counter(e for page in pages for e in set().union(*(e for _, e in page))), {}
        for page in pages:
            entries = [bool(re.search(r"[^\d.] +\d+$", p["text"])) for p, _ in page if not isinstance(p, list) and re.match(r"\d+(\.\d+)* +\D", p["text"])]
            summary = len(entries) >= 5 and sum(entries) >= .8 * len(entries)  # une table des matieres
            common_edge = lambda x, side: any(e[0] == side and often[e] >= max(3, len(pages) * (.5 if isinstance(x[0], list) else .2)) for e in x[1])
            top_run = next((n for n, x in enumerate(page) if not common_edge(x, "haut")), len(page))
            start = next((n for n, x in enumerate(page) if not common_edge(x, "haut")), 0)
            low_run = next((n for n, x in enumerate(reversed(page)) if not common_edge(x, "bas")), len(page))
            for n_piece, (piece, edge) in enumerate(page):
                edge = edge if n_piece < top_run or n_piece >= len(page) - low_run else set()
                edge = max(edge, key=lambda e: often[e], default=None)
                if edge and often[edge] >= max(3, len(pages) * (.5 if isinstance(piece, list) else .2)):  # en-tete ou pied de page : note une fois, a la fin
                    seen.setdefault(edge, " / ".join(c for r in piece for c in r if c) if isinstance(piece, list) else piece["text"])
                    continue
                if isinstance(piece, list):
                    if last and out and out[-1] is last and (len(last[0]) == len(piece[0]) or n_piece == start and aligned(last, piece)):  # suite du tableau de la page d'avant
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
    if images:
        notes.append(f"{images} images non lues")
    if turned:
        notes.append(f"texte couche non lu, pages {', '.join(map(str, turned))}")
    if empty:
        notes.append(f"{empty} pages sans texte (images scannees ?)")
    return "\n\n".join(grid(tighten(x)) if isinstance(x, list) else x for x in out).replace("\uf0b7", "•").replace("\uf02d", "-")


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
        usual = Counter(wide).most_common(1)[0] if wide else (0, 0)
        return usual[0] > 1, usual[1] / max(1, len(wide)), max(wide, default=0)
    comma = max(";\t,|", key=steady)
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=comma) if r]
    return headed(rows) if rows else ""


def headed(rows):
    """Un titre ou une remarque au-dessus des noms de colonnes ne doit pas passer pour ces noms."""
    full = lambda r: sum(bool(c.strip()) for c in r)
    usual = sorted(map(full, rows))[len(rows) // 2]
    first = next((n for n, r in enumerate(rows[:12]) if full(r) >= max(2, .6 * usual)), 0)
    if first and not any(re.fullmatch(r"[\d.,x%-]+", c.strip()) for c in rows[first]):
        return "\n\n".join(" ".join(filter(None, map(str.strip, r))) for r in rows[:first]) + "\n\n" + grid(rows[first:])
    return grid(rows)


def convert(path, notes):
    if path.suffix.lower() in (".docx", ".docm", ".xlsx", ".xlsm") and zipfile.is_zipfile(path):
        main = next((n for n in ("word/document.xml", "xl/workbook.xml") if n in zipfile.ZipFile(path).namelist()), None)
        if main and b"purl.oclc.org/ooxml" in zipfile.ZipFile(path).read(main)[:4000]:
            raise RuntimeError("format « Strict Open XML » : l'enregistrer en format normal avec Office")
    kind = path.suffix.lower()
    if kind in (".xlsx", ".xlsm") and not zipfile.is_zipfile(path):
        start = path.read_bytes()[:2000]
        if b"\0" in start.replace(b"\xff\xfe", b"", 1) and start[:2] != b"\xff\xfe" or start[:4] == b"\xd0\xcf\x11\xe0":
            raise RuntimeError("ancien format Excel ou fichier protege : l'ouvrir et l'enregistrer en .xlsx")
        if b"<html" in start.lower() or b"<table" in start.lower() or b"<?xml" in start:
            raise RuntimeError("page web nommee .xlsx : l'ouvrir dans Excel et l'enregistrer en .xlsx")
        notes.append("fichier texte nomme .xlsx, lu comme un CSV")
        return table_file(path)
    return word(path, notes) if kind in (".docx", ".docm") else excel(path, notes) if kind in (".xlsx", ".xlsm") else pdf(path, notes) if kind == ".pdf" else table_file(path) if kind in (".csv", ".tsv") else re.sub(r"\r\n?", "\n", plain(path))  # sans cela, Windows double les lignes et casse les tableaux


def prepare(folder, quiet=False):
    """Convertit ce qui est nouveau ou modifie. `quiet` : ne dit que ce qui n'a pas pu etre lu."""
    store = folder / ".documents"
    store.mkdir(exist_ok=True)
    (store / ".gitignore").write_text("*\n", encoding="utf-8")  # ces copies ne partent jamais dans Git
    index = store / "index.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    files = [f for f in sorted(folder.rglob("*")) if f.is_file() and not any(p.startswith(".") for p in f.relative_to(folder).parts) and not f.name.startswith("~$")]
    twins, new, unread = {}, {}, {}
    for f in files:
        if f.suffix.lower() in TWINS:
            twins.setdefault(f.with_suffix(""), []).append(f)
    skipped = {f: min(g, key=lambda x: TWINS.index(x.suffix.lower())) for g in twins.values() for f in g if f != min(g, key=lambda x: TWINS.index(x.suffix.lower()))}
    for f in files:
        name = f.relative_to(folder).as_posix()
        if f.suffix.lower() in UNREAD:
            unread[name] = UNREAD[f.suffix.lower()]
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
            unread[name] = str(exc) if isinstance(exc, RuntimeError) else f"fichier illisible, {type(exc).__name__} {exc}"
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        new[name] = {"marque": mark, "tokens": round(len(text) / 3.6), "notes": notes}
    index.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    if quiet:
        return unread
    for name, why in unread.items():
        print(f"  NON LU    {name} : {why}")
    for name, d in new.items():
        size = f"{d['tokens']:,}".replace(",", " ")
        print(f"  {size:>8} tokens  {name}{' : ' + ', '.join(d['notes']) if d['notes'] else ''}")
    for f, kept in skipped.items():
        print(f"  DOUBLON   {f.relative_to(folder).as_posix()} : ignore, {kept.name} est utilise")
    total = f"{sum(d['tokens'] for d in new.values()):,}".replace(",", " ")
    print(f"{len(new)} documents, {total} tokens en tout si l'IA les lisait en entier.")


# ---------------------------------------------------------------- lire, chercher, comparer
@functools.lru_cache(maxsize=200000)
def flat(text):
    text = unicodedata.normalize("NFD", text.lower().replace("≠", "!=").replace("\u2212", "-").replace("\u00b5", "\u03bc"))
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


START = "(debut) "


OLD = r"archive|ancien|obsolete|perime|\bold\b|backup"


def group(folder, name):
    """Un document, ou tous ceux d'un sous-dossier. Les archives sont laissees de cote, et c'est dit."""
    texts, start = load(folder), name.replace("\\", "/").strip("/") + "/"
    inside = {n: t for n, t in texts.items() if n.startswith(start)}
    if not inside:
        found = next(iter(load(folder, name).items()))
        return (*found, [found[0]], [found])
    old = [n for n in inside if re.search(OLD, flat(n[len(start):]))]
    kept = {n: t for n, t in inside.items() if n not in old or len(old) == len(inside)}
    label = f"{start} ({len(kept)} documents)" + (f", sans les archives : {', '.join(old)}" if len(kept) < len(inside) else "")
    parts = [(n, t if t.lstrip().startswith("#") or len(kept) == 1 else f"# {START if re.search(r'^#+ ', t, re.M) else ''}{Path(n).stem}\n\n{t}") for n, t in kept.items()]  # le debut d'un document n'est pas la suite du precedent
    return label, "\n\n".join(t for _, t in parts), list(kept), parts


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
        i, first, last_end = 0, len(out), 0
        while i < len(lines) - 1:
            if lines[i].startswith("|") and re.fullmatch(RULE, lines[i + 1]):
                j = i + 2
                while j < len(lines) and lines[j].startswith("|"):
                    j += 1
                head, rows = cells(lines[i]), [cells(x) for x in lines[i + 2:j]]
                if len(head) == 1:
                    head, rows = ["(cadre)"], [head] + rows
                elif len(head) == 2 and re.search(r"\d", head[1]) and not re.search(r"\d", head[0]):  # une fiche « Periode | 100 ms », sans ligne de titres
                    head, rows = ["(propriete)", "(valeur)"], [head] + rows
                if "" in head and any(k < len(r) and r[k] for r in rows for k, h in enumerate(head) if not h):
                    head = [h or f"(colonne {k + 1})" if any(k < len(r) and r[k] for r in rows) else h for k, h in enumerate(head)]
                rows = [r + [""] * (len(head) - len(r)) for r in rows]
                twice = [k for k, h in enumerate(head) if head.count(h) > 1]
                if rows and twice and all(rows[0][k] == h or k in twice for k, h in enumerate(head)) and len({rows[0][k] for k in twice}) == len(twice):
                    head = [rows[0][k] or h for k, h in enumerate(head)]  # « Position » au-dessus de « Octet » et « Bit »
                    rows = rows[1:]
                elif rows and any(h.startswith("(colonne ") or not h for h in head) and not any(re.search(r"\d", x) for x in rows[0]) and sum(concept(x) in WORDS for x in rows[0]) >= 2:
                    head, rows = [x or h for h, x in zip(head, rows[0])], rows[1:]  # la meme chose dans un PDF, ou une cellule fusionnee est vide a droite
                rows = [r for r in rows if r != head and any(r) and not (sum(concept(x) in WORDS and concept(x) == concept(h) for x, h in zip(r, head)) >= 3 and not any(re.search(r"\d", x) for x in r))]
                near = out[-1] if len(out) > first and not any(x and not re.fullmatch(r"\W*(suite|continued|cont)\W*", x, re.I) for x in lines[last_end:i]) else None
                if near and len(head) > 2 and len(near[1]) == len(head) and sum(concept(p) == concept(q) for p, q in zip(near[1], head)) >= .8 * len(head):
                    near[2].extend(rows)  # le meme tableau, coupe en deux
                else:
                    out.append((title, head, rows))
                i = last_end = j
            else:
                i += 1
    return out


def subtitle(row):
    """Une ligne d'intertitre : une seule cellule, fusionnee sur toute la largeur."""
    if not row or len(row) < 3 or not re.search(r"[^\W\d_]", row[0]) or plain_value(row[0]) == "reserve":
        return False
    return len(set(row)) == 1 or not any(row[1:])


WORDS = {"octet": "octet octets byte bytes offset|byte offset|byte no|n octet|byte nr|byte n|octet n|numero octet|octet debut|start byte|byte position|position octet|decalage",
         "mot": "halfword halfwords|halfword location|word offset",
         "bit": "bit bits|bit no|bit number|numero bit|n bit|start bit|bit debut|bit position|position bit|bit offset",
         "longueur": "longueur length size taille width largeur|nb bits|nombre de bits|number of bits|bit length|length bits|size bits|taille bits|longueur bits",
         "champ": "champ signal field name nom parametre parameter variable|signal name|field name|nom du champ|nom du signal|nom signal|parameter name|element|content|contents|contenu",
         "type": "type format|data type|type de donnee", "echelle": "echelle scale resolution lsb factor facteur|scale factor|facteur d echelle",
         "unite": "unite unit units", "valeur": "valeur value valeurs values", "propriete": "propriete property attribut attribute",
         "description": "description comment comments commentaire commentaires remarque remarques remark remarks note notes meaning signification libelle"}
CONCEPTS = {w: k for k, v in WORDS.items() for n, part in enumerate(v.split("|")) for w in (part.split() if n == 0 else [part])}  # les mots seuls d'abord, puis les expressions


@functools.lru_cache(maxsize=200000)
def concept(title):
    """« Byte offset », « Octet » et « Offset » sont la meme colonne."""
    t = re.sub(r"[^a-z0-9 ]+", " ", flat(title))
    t = re.sub(r"\s+", " ", t).strip()
    return CONCEPTS.get(t, t)


@functools.lru_cache(maxsize=200000)
def plain_value(text):
    """Deux ecritures d'une meme valeur : 0x0A et 10, 0,1 et 0.10, 3..5 et 3-5."""
    t = re.sub(r"(?<=\w)- (?=\w)", "-", flat(text).replace("’", "'"))  # « e- mail », coupe en fin de ligne
    if t in ("-", "–", "n/a", "na", "none", "neant", "sans objet", "s.o."):
        return ""
    if t in ("reserve", "reserves", "reserved", "spare", "spares", "unused", "not used", "non utilise", "inutilise", "libre", "n/u", "rfu"):
        return "reserve"
    t = re.sub(r"\b0x([0-9a-f]+)\b|\b([0-9][0-9a-f]*)h\b", lambda m: str(int(m[1] or m[2], 16)), t)
    t = re.sub(r"(?<![\d.,])(\d+),(\d+)(?![\d.,])", lambda m: m[0] if len(m[2]) == 3 else f"{m[1]}.{m[2]}", t)
    t = re.sub(r"(?<![\d.])\d+\.\d+(?![\d.]*\d)", lambda m: m[0].rstrip("0").rstrip("."), t)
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


def depth(*docs):
    """Combien de niveaux de titre il faut pour ne pas confondre deux « Format des donnees »."""
    for deep in (1, 2, 3):
        if all(max(Counter(short(p, deep) for p in doc).values(), default=1) == 1 for doc in docs):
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
    here, there = {short(t[0], deep) for t in old}, {short(t[0], deep) for t in new}
    for i, a in enumerate(old):
        for j, b in enumerate(new):
            columns = common(a, b)
            head = len(columns) / max(1, min(len(a[1]), len(b[1])))
            if len(columns) < min(2, len(a[1]), len(b[1])) or not columns or head < .5:
                continue
            alike = SequenceMatcher(None, short(a[0], deep), short(b[0], deep)).ratio()
            x, y = names(a), names(b)
            same = len(x & y) / max(1, len(x | y))
            if alike >= .9:
                ranked.append((2 + alike + head + same - abs(i - j) * .001, i, j, False))
            elif same >= .6 and len(x & y) >= 3 and short(b[0], deep) not in here and short(a[0], deep) not in there:  # le meme titre existe de l'autre cote : pas renomme
                ranked.append((same, i, j, True))
    for _, i, j, renamed in sorted(ranked, reverse=True):
        if i not in done and j in left:
            pairs.append((i, j, renamed))
            done.add(i)
            left.discard(j)
    return sorted(pairs), [i for i in range(len(old)) if i not in done], sorted(left)


def zeros(x, y):
    """1.1 et 1.10 : le meme nombre, mais deux versions differentes. On ne peut pas trancher, donc on le dit."""
    p, q = re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", x), re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", y)
    return [f"{v} et {w}" for v, w in zip(p, q) if v != w and float(v) == float(w)] if len(p) == len(q) else []


def upper(x, y):
    """Meme mots, casse differente : TrainId et TrainID, kb et kB. Une simple majuscule de debut ne compte pas."""
    x, y = re.findall(r"\w+", x), re.findall(r"\w+", y)
    return len(x) == len(y) and any(v != w and v.lower() == w.lower() and (v[1:] != w[1:] or len(v) < 3) for v, w in zip(x, y))


RENAMED = "colonne renommee : "


def compare_rows(a, b, everything=False):
    """Les lignes a afficher pour deux tableaux qui se correspondent, et le nombre de descriptions reformulees."""
    columns, lines, k = common(a, b), [], key_column(a, b)
    other = columns.get(k, 0)
    old, new = [r for r in a[2] if not subtitle(r)], [r for r in b[2] if not subtitle(r)]
    at = lambda r, c: r[c] if c < len(r) else ""
    spots = [c for c in columns if concept(a[1][c]) in ("octet", "bit") or re.search(r"\bword\b|\bmot\b|position", flat(a[1][c]))]
    notes = [c for c in columns if concept(a[1][c]) == "description"]
    def banded(t):
        band, res = "", {}
        for r in t[2]:
            band = r[0] if subtitle(r) else band
            res[id(r)] = band
        return res
    under = banded(a), banded(b)
    count = [Counter(plain_value(at(r, c)) for r in rows) for rows, c in ((old, k), (new, other))]
    x, y, match = list(old), list(new), []
    # 0. les lignes identiques ; 1. par nom, quand il est unique des deux cotes ; 2. par position : un bit reserve qui recoit un nom ; 3. les lignes repetees, dans l'ordre
    for sign in (lambda r, on: (under[on][id(r)], *(plain_value(at(r, q if on else p)) for p, q in columns.items())),
                 lambda r, on: tuple(plain_value(at(r, q if on else p)) for p, q in columns.items()),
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
    same = list(dict.fromkeys(z for row, new_row in match for p, q in columns.items() for z in zeros(at(row, p), at(new_row, q))))
    for row, new_row in sorted(match, key=lambda m: order[id(m[0])]):
        changes = {p: f"{a[1][p]} : {at(row, p) or '(vide)'} -> {at(new_row, q) or '(vide)'}" for p, q in columns.items() if plain_value(at(row, p)) != plain_value(at(new_row, q)) or upper(at(row, p), at(new_row, q))}
        where = "".join(f", {a[1][c]} {at(row, c)}" for c in spots)
        if under[0][id(row)] in under[1].values() and under[1][id(new_row)] in under[0].values() and under[0][id(row)] != under[1][id(new_row)]:
            changes[-1] = f"intertitre : {under[0][id(row)] or '(aucun)'} -> {under[1][id(new_row)] or '(aucun)'}"
        if set(changes) - set(notes):
            lines.append(f"  - CHANGE   {at(row, k)}{where} | " + " ; ".join(changes.values()))
        elif changes:
            reworded.append(f"  - TEXTE    {at(row, k)}{where} | " + " ; ".join(changes.values()))
    if same:
        lines.append(f"  - ECRITURE differente, meme nombre sauf si c'est un numero de version : {' ; '.join(same[:8])}{f' ; et {len(same) - 8} autres' if len(same) > 8 else ''}")
    rank = {id(row): n for n, row in enumerate(new)}
    seq = [(row, rank[id(n)]) for row, n in sorted(match, key=lambda m: order[id(m[0])])]
    if not (spots and all(any(at(r, c) for c in spots) and all(at(r, c) for c in spots) for r, _ in seq)):
        best = []  # la plus longue suite restee dans l'ordre ; le reste a bouge
        tails, back, ends = [], [None] * len(seq), []
        for n, (_, v) in enumerate(seq):
            k2 = bisect.bisect_left(tails, v)
            tails[k2:k2 + 1], ends[k2:k2 + 1] = [v], [n]
            back[n] = ends[k2 - 1] if k2 else None
        n = ends[-1] if ends else None
        while n is not None:
            best.append(n)
            n = back[n]
        moved = [at(r, k) or show(a[1], r) for n, (r, _) in enumerate(seq) if n not in set(best)]
        if moved:
            lines.append(f"  - ORDRE    {len(moved)} lignes deplacees (l'offset peut changer) : {', '.join(moved[:20])}{' ...' if len(moved) > 20 else ''}")
    missing = [f"  - ABSENT DE B   {show(a[1], row)}" for row in x]
    if len(missing) > 12 and not everything:
        missing = missing[:3] + [f"  - ABSENT DE B   et {len(x) - 3} autres lignes : {', '.join(at(r, k) or show(a[1], r)[:40] for r in x[3:])[:1500]}. Detail : ajouter --tout"]
    lines += missing + [f"  - AJOUTE   {show(b[1], row)}" for row in y]
    other_names = [f"{a[1][p]} -> {b[1][q]}" for p, q in columns.items() if flat(a[1][p]) != flat(b[1][q])]
    extra = [h for q, h in enumerate(b[1]) if q not in columns.values() and h] + [f"-{h}" for p, h in enumerate(a[1]) if p not in columns and h]
    if extra:
        lines.append(f"  - COLONNES sans equivalent, NON COMPAREES : {', '.join(extra)}")
    p, q = ([r[0] for r in t[2] if subtitle(r)] for t in (a, b))
    bands = [f"retire : {t}" for t in p if plain_value(t) not in map(plain_value, q)] + [f"ajoute : {t}" for t in q if plain_value(t) not in map(plain_value, p)]
    return lines, reworded, bands + [RENAMED + x for x in other_names]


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
            if not first and shape(head[0]) in shapes:
                rows = [head] + rows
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
        match = {h: h for h in values if h in old}
        for h in values:
            other = next((o for o in old if o not in match.values() and concept(o) == concept(h)), None)
            if h not in match and other:
                match[h] = other
        both = [(h, old[o], values[h]) for h, o in match.items()]
        alone = " ".join(v for h, v in old.items() if h not in match.values()), " ".join(v for h, v in values.items() if h not in match)
        lines = [f"{h} : {x} -> {y}" for h, p, q in both for x, y in changed(p, q)]
        lines += [f"{h}, ecriture : {z}" for h, p, q in both for z in zeros(p, q)]
        lines += [f"colonnes differentes : {x or '(vide)'} -> {y or '(vide)'}" for x, y in changed(*alone)]
        for h, p, q in both:  # un nom qui ne change que par ses majuscules compte dans du code
            x, y = Counter(re.findall(r"\w+", p)), Counter(re.findall(r"\w+", q))
            pairs = [(v, w) for v in x - y for w in y - x if v != w and v.lower() == w.lower()]
            lines += [f"{h}, majuscules : {', '.join(f'{v} -> {w}' for v, w in pairs)}"] if pairs else []
        if lines:
            say(title, f"  - CHANGE   {key} | " + " ; ".join(lines))
    for key, (title, values) in a.items():
        if key not in b:
            say(title + " (section de A)", f"  - ABSENT DE B   {key} : " + " | ".join(values.values()))
    of = lambda doc: {bare(t.split(" > ")[-1]) for t, _ in doc.values()}
    here, there, trips = of(a), of(b), {}
    for key, (title, _) in b.items():
        x, y = (bare(t.split(" > ")[-1]) for t in (a.get(key, (title,))[0], title))
        if x != y and x in there and y in here:
            trips.setdefault((a[key][0].split(" > ")[-1], title.split(" > ")[-1]), []).append(key)
    for (x, y), keys in trips.items():
        say("Exigences deplacees", f"  - DEPLACE  {', '.join(keys)} : {x} -> {y}")
    for title, lines in where.items():
        shown = [x if everything or len(x) <= 700 else f"{x[:700]} [... {len(x) - 700} caracteres de plus : ajouter --tout]" for x in lines]
        plenty = [x for x in shown if not x.startswith(("  - CHANGE", "  - DEPLACE"))]
        if not everything and len(plenty) > 15:  # une section entiere nouvelle ou retiree
            shown = [x for x in shown if x not in plenty] + plenty[:3] + [f"  - et {len(plenty) - 3} autres : " + ", ".join(re.sub(r" :.*", "", x[4:]) for x in plenty[3:]) + ". Texte : ajouter --tout"]
        out.append(f"\n[{title}] exigences\n" + "\n".join(shown))
    return out


def loose(lines):
    """Le texte d'une section, avec les lignes en « | » qui ne forment pas un tableau : elles ne doivent pas disparaitre."""
    out, inside = [], False
    dotted = [bool(re.search(r"(?:\.{4,}|(?:\. ?){5,}) *[\divx-]*$", x)) for x in lines]
    summary = sum(dotted) >= 5  # une table des matieres ne compte pas ; « Vitesse ........ 9600 » compte
    for n, line in enumerate(lines):
        if summary and dotted[n]:
            continue
        inside = line.startswith("|") and (inside or n + 1 < len(lines) and re.fullmatch(RULE, lines[n + 1]) is not None)
        if not inside:
            out.append(line)
    return out


def changed(x, y, around=6):
    """[(avant, apres)] : seulement les mots qui changent, avec quelques mots autour. Un simple retour a la ligne ne compte pas."""
    if plain_value(x) == plain_value(y):
        return [(x, y)] if upper(x, y) else []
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
    return [(cut(a, i1, i2), cut(b, j1, j2)) for i1, i2, j1, j2 in groups if glued(a[i1:i2]) != glued(b[j1:j2]) or re.fullmatch("[-\u2212\u2013]", "".join(a[i1:i2] + b[j1:j2])) and (b[j2:j2 + 1] or [""])[0][:1].isdigit()]


DOCUMENT = r"\b(?:documents?|icds?|specifications?|revisions?|versions?|annexe?s?|appendix|generi\w+|standards?|normes?|projects?|projets?|baseline|herein|contract|contrat)\b"
SILENCE = r"\b(?:absente?s?|missing|omitted|(?:not|non|n'est pas|ne sont pas|n'y sont pas) (?:explicitly |explicitement )?(?:described|listed|defined|specified|mentioned|covered|included|changed|modified|decrite?s?|mentionnee?s?|definie?s?|liste?e?s?|citee?s?|traitee?s?|modifiee?s?)|unless|sauf (?:si|mention|indication)|sauf|except|autres?|others?|remaining|everything else|anything else|tout le reste|le reste|pour le reste)\b"
KEEPS = r"\b(?:suit|suivent|s'applique\w*|restent?|demeurent?|valables?|ne changent? pas|inchangee?s?|conformes?|identiques?|voir|se (?:referer|reporter)|appl(?:y|ies)|remains?|unchanged|follows?|as (?:defined|described|specified|stated|in)|see|refer|identical|not (?:used|applicable|supported|implemented)|(?:non|pas) (?:utilise|applicable)\w*|removed|deleted|withdrawn|supprimee?s?|retiree?s?|n'existent pas)\b"
WINS = r"\b(?:prevaut|prevalent|prime(?:nt)?|l'emporte\w*|remplace(?:nt)?|annule(?:nt)?|fait foi|font foi|complete(?:nt)?|complements?|supplements?|amends?|supersedes?|superseded|overrides?|prevails?|takes? precedence|ordre de (?:priorite|preseance)|order of (?:precedence|priority)|priorite des documents|replaces?)\b"
ONLY = r"\b(?:only|uniquement|seulement|ne (?:decrit|contient|liste|donne) que)\b.*\b(?:differences?|ecarts?|modifications?|changes?|deltas?)\b"


def precedence(docs, limit=6):
    """Les phrases qui parlent de la priorite entre documents, ou de ce qui vaut quand l'un se tait : [(document, phrase)]. Une aide, pas une preuve."""
    best = {}
    for name, text in docs:
        for line in text.split("\n"):
            if line.startswith("#") or re.fullmatch(RULE, line):
                continue
            for piece in cells(line) if line.startswith("|") else [line]:
                for phrase in re.split(r"(?<=[.;!?])\s+", piece):
                    low = flat(phrase)
                    words = re.findall(DOCUMENT, low)
                    score = 4 * bool(re.search(SILENCE, low) and re.search(KEEPS, low)) + 4 * bool(re.search(ONLY, low)) + bool(re.search(WINS, low)) * (3 if len(words) > 1 else 1)
                    if words and score and 20 < len(phrase) <= 400:
                        best.setdefault(low, (-score, name, phrase.strip()))
    return [(name, phrase) for _, name, phrase in sorted(best.values(), key=lambda x: x[0])[:limit]]


def compare(old_text, new_text, everything=False, parts=(), old_parts=()):
    """`parts`, `old_parts` : les documents de B et de A, [(nom, texte)], pour dire d'ou vient un tableau decrit plusieurs fois."""
    old, new, out = tables(old_text), tables(new_text), []
    owners = [n for n, t in parts for _ in tables(t)] if len(parts) > 1 else []
    owner = {id(t): n for t, n in zip(new, owners)} if len(owners) == len(new) else {}
    (a, others), (b, more) = requirements(old), requirements(new)
    counted = ""
    if len(a.keys() & b.keys()) >= max(5, .2 * min(len(a), len(b))):
        old, new, out = others, more, compare_requirements(a, b, everything)
        counted = f"\nExigences suivies par identifiant : {len(a)} dans A, {len(b)} dans B."
    before, after = sections(old_text), sections(new_text)
    each = lambda docs, whole: [[p for p, _ in sections(t)] for _, t in docs] if len(docs) > 1 else [[p for p, _ in whole]]
    deep = depth(*each(old_parts, before), *each(parts, after))  # deux documents peuvent decrire le meme message
    pairs, gone, fresh = pair_tables(old, new, deep)
    partner, copies = {short(old[i][0], deep) + "|" + "|".join(map(concept, old[i][1])): (i, j) for i, j, _ in pairs}, {}
    for j in list(fresh):  # le meme message dans deux documents de B, comme une revision et son complement : chacun est compare a A
        first_copy = partner.get(short(new[j][0], deep) + "|" + "|".join(map(concept, new[j][1])))
        if first_copy and owner.get(id(new[j])) != owner.get(id(new[first_copy[1]])):
            fresh.remove(j)
            pairs.append((first_copy[0], j, False))
            copies.setdefault(first_copy[1], [first_copy[1]]).append(j)
    several = {j for group_ in copies.values() for j in group_}
    renamed, reworded, bands = {}, [], Counter()
    for i, j, other_title in sorted(pairs):
        a, b = old[i], new[j]
        lines, texts, more = compare_rows(a, b, everything)
        bands.update(more)
        reworded += [f"[{b[0]}] {t.strip()[2:]}" for t in texts]
        if other_title:
            x, y = a[0].split(" > "), b[0].split(" > ")
            for up in range(len(x) if len(x) == len(y) else 1):  # le tableau, et les titres au-dessus
                p, q = " > ".join(x[:len(x) - up]), " > ".join(y[:len(y) - up])
                if short(p, deep) != short(q, deep):
                    renamed[short(q, deep)] = short(p, deep)
            lines.insert(0, f"  - RENOMME ? « {a[0].split(' > ')[-1]} » dans A a presque les memes lignes. A confirmer")
        if j in several and not lines:
            lines = ["  - identique a A"]
        if lines:
            out.append(f"\n[{b[0]}] tableau « {', '.join(b[1][:5])} »{f', DANS {owner[id(b)]}' if j in several else ''}\n" + "\n".join(lines))

    if copies:
        twice = {}
        for group_ in copies.values():
            twice.setdefault(bare(new[group_[0]][0].split(" > ")[-1]), {}).update({owner[id(new[j])]: 1 for j in group_})
        out.insert(0, "DECRITS PAR PLUSIEURS DOCUMENTS DE B, chacun compare a A : choisir lequel l'emporte, par l'historique des revisions\n" + "\n".join(f"  - {t} : {' ; '.join(n)}" for t, n in twice.items()))

    parts_of = parts

    def merge(parts):
        found = {}
        for path, body in parts:
            title, lines = found.setdefault(short(path, deep), (path, []))
            lines.extend([x for x in body if x not in lines and not x.startswith("|")] if lines and len(parts_of) > 1 else body)  # une section recopiee dans un autre document ne compte qu'une fois
        return found
    first, second = merge(before), merge(after)
    twin = {k: renamed.get(k, k) for k in second}
    dropped = lambda t: re.sub(r"^\d+(?:\.\d+)*\.? +(?!(?:[mkµ]?[svaw]|k?bits?|octets?|bytes?|k?hz)\b)", "", flat(t.split(" > ")[-1]))
    ids = lambda t: [plain_value(x) for x in re.findall(r"\b0x[0-9a-f]+\b|\b[0-9][0-9a-f]*h\b|^\d+ ", dropped(t))]
    titles = [f"  - {first[twin[k]][0].split(' > ')[-1]} -> {t.split(' > ')[-1]}" for k, (t, _) in second.items() if twin[k] in first and ids(t) and ids(first[twin[k]][0]) and ids(t) != ids(first[twin[k]][0])]
    if titles:
        out.append("\nTitres dont le nombre ou l'identifiant change\n" + "\n".join(titles))
    known = set(twin.values())
    for i in gone:
        if short(old[i][0], deep) in known:
            out.append(f"\n[{old[i][0]}] tableau de A SANS EQUIVALENT dans B, NON COMPARE : « {', '.join(old[i][1][:5])} », {len(old[i][2])} lignes")
    for j in fresh:
        if twin[short(new[j][0], deep)] in first:
            out.append(f"\n[{new[j][0]}] tableau de B SANS EQUIVALENT dans A, NON COMPARE, a lire : « {', '.join(new[j][1][:5])} », {len(new[j][2])} lignes")
    leaf = lambda t: t.split(" > ")[-1]
    leafy = lambda t, doc: t != "(debut)" and not any(o.startswith(t + " > ") for o, _ in doc.values())
    lost, added = [leaf(t) for k, (t, b) in first.items() if k not in known and (any(b) or leafy(t, first))], [t for k, (t, b) in second.items() if twin[k] not in first and (any(b) or leafy(t, second))]
    intro = lambda t, doc: leaf(t).startswith(START) and sum(map(len, next(b for p, b in doc.values() if p == t or leaf(p) == t))) < 300  # un titre et une date
    lost, added = [t for t in lost if not intro(t, first)], [t for t in added if not intro(t, second)]
    most = 10 ** 9 if everything else 60 if len(lost) <= 60 and len(parts) < 2 else 20
    if lost:
        out.append(f"\nSections de A ABSENTES DE B : {len(lost)} : " + " ; ".join(lost[:most]) + (f" ; et {len(lost) - most} autres" if len(lost) > most else ""))
    if added:
        out.append("\nSections nouvelles dans B, a lire en entier\n" + "\n".join(f"  - {t}" for t in added))
    words, prose = [], lambda b: [z for z in loose(b) if z and not re.fullmatch(r"\W*(suite|continued|cont)\W*", z, re.I)]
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
    titles = Counter({k[len(RENAMED):]: n for k, n in bands.items() if k.startswith(RENAMED)})
    bands = Counter({k: n for k, n in bands.items() if not k.startswith(RENAMED)})
    if titles:
        out.append("\nColonnes renommees, comparees quand meme : " + " ; ".join(f"{t}{f' ({n} fois)' if n > 1 else ''}" for t, n in titles.most_common()))
    if bands:
        out.append("\nIntertitres dans les tableaux\n" + "\n".join(f"  - {t}{f' ({n} fois)' if n > 1 else ''}" for t, n in bands.most_common()))
    total = f"{counted}\nCompares : {len(pairs)} tableaux. Sans equivalent dans l'autre document : {len(gone)} de A, {len(fresh)} de B."
    return ("\n".join(out).strip() or "Aucune difference trouvee. Non compares : images, schemas, mise en forme, commentaires.") + "\n" + total


def search(folder, words, limit=40):
    found, named = [], []
    for name, text in load(folder).items():
        for title, lines in sections(text):
            head = None
            if all(flat(w) in flat(title.split(" > ")[-1]) for w in words):
                named.append(f"{name} [{title}] (titre d'une section de {len(lines)} lignes : `lire` pour la voir)")
            for n, line in enumerate(lines):
                if line.startswith("|") and n + 1 < len(lines) and re.fullmatch(RULE, lines[n + 1]):
                    head = cells(line)
                if not line.startswith("|"):
                    head = None
                if all(flat(w) in flat(line + " " + title) for w in words) and any(flat(w) in flat(line) for w in words):
                    found.append(f"{name} [{title}] " + (", ".join(f"{h}={c}" for h, c in zip(head, cells(line)) if c) if head and cells(line) != head else line)[:1500])
    found = named[:10] + found
    print("\n".join(found[:limit]) or "Rien trouve.")
    if len(found) > limit:
        print(f"[{limit} lignes sur {len(found)}. Ajouter un mot pour preciser]")


READ = 16000  # caracteres affiches au plus par `lire`
LONG = 32000  # caracteres affiches au plus par `comparer`


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["preparer", "chercher", "lire", "comparer"])
    p.add_argument("dossier", type=Path)
    p.add_argument("mots", nargs="*")
    p.add_argument("--tout", action="store_true", help="comparer, lire : ne rien abreger")
    a = p.parse_args()
    if not a.dossier.is_dir():
        sys.exit(f"Dossier introuvable : {a.dossier}")
    unread = prepare(a.dossier, a.action != "preparer")  # un fichier modifie depuis est relu
    if a.action == "preparer":
        return
    if a.action == "chercher" and a.mots:
        search(a.dossier, a.mots)
    elif a.action == "lire" and len(a.mots) >= 2:
        (name, text), wanted = next(iter(load(a.dossier, a.mots[0]).items())), " ".join(a.mots[1:])
        parts = sections(text)
        leaf = lambda t: t.split(" > ")[-1]
        hit = [(t, b) for t, b in parts if t == wanted or leaf(t) == wanted or leaf(t).split(" ")[0].rstrip(".") == wanted] or [(t, b) for t, b in parts if flat(wanted) in flat(leaf(t))] or [(t, b) for t, b in parts if flat(wanted) in flat(t)]
        shown = "\n\n".join(f"## {t}\n" + "\n".join(b) for t, b in hit[:5])
        if len(shown) > READ and not a.tout:
            stop = shown.rfind("\n", READ // 2, READ)
            shown = shown[:stop if stop > 0 else READ] + f"\n[COUPE ICI, {len(shown)} caracteres en tout. Utiliser `chercher` avec un mot, ou ajouter --tout]"
        print(shown + (f"\n\n[{len(hit)} sections correspondent, 5 affichees : preciser le titre]" if len(hit) > 5 else "") or "Section introuvable. Sections :\n" + "\n".join(leaf(t) for t, _ in parts))
    elif a.action == "comparer" and len(a.mots) == 2:
        x, y = (group(a.dossier, m) for m in a.mots)
        rules = precedence([(n, t) for n, t in load(a.dossier).items() if not re.search(OLD, flat(n)) or n in x[2] + y[2]])
        rules = ("PHRASES SUR LA PRIORITE ENTRE DOCUMENTS (recherche automatique, a verifier)\n" + "\n".join(f"  - {n} : « {p} »" for n, p in rules) if rules else "Aucune phrase sur la priorite entre documents trouvee automatiquement : lire l'introduction de B et les regles generales.") + "\n\n"
        text = compare(x[1], y[1], a.tout, y[3], x[3])
        if "ABSENT DE B" in text or "ABSENTES DE B" in text:
            rules = "ABSENT DE B ne veut pas dire retire. Si B complete A (un projet, des modifications), ce qui manque reste valable tel que dans A. Si B remplace A en entier, c'est retire. Trouver la phrase qui le dit avant d'ecrire du code.\n\n" + rules
        else:
            rules = rules if "«" in rules else ""
        text = f"De A = {x[0]}\na  B = {y[0]}\n\n{rules}{text}"
        if len(text) > LONG and not a.tout:  # tout afficher couterait plus cher que de chercher dedans
            full, cut = a.dossier / ".documents/comparaison.txt", text.rfind("\n[", 0, LONG)
            full.write_text(text, encoding="utf-8")
            cut = cut if cut > LONG // 2 else LONG
            heads = [x for x in text[cut:].split("\n") if re.match(r"\[|[A-Z][^ ].* (?:dans|de|ou|sans) ", x)]
            text = text[:cut] + f"\n\n[COUPE ICI : {len(text) - cut} caracteres de plus, {len(heads)} blocs. Tout est dans {full.as_posix()} : y chercher un message ou un champ, ne pas l'ouvrir en entier]\n" + text[text.rfind("\nCompares :"):].strip()
        print(text)
        index = json.loads((a.dossier / ".documents/index.json").read_text(encoding="utf-8"))
        for name in x[2] + y[2]:
            if index[name]["notes"]:
                print(f"ATTENTION, {name} : {', '.join(index[name]['notes'])}")
        whole = [m.replace("\\", "/").strip("/") + "/" for m in a.mots]
        for name, why in unread.items():
            if any(name.startswith(w) or name == w[:-1] for w in whole):
                print(f"ATTENTION, {name} NON LU, donc pas compare : {why}")
    else:
        p.error("il manque des mots, une section ou un document")


if __name__ == "__main__":
    main()
