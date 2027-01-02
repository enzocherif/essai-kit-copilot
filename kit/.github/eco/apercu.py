"""L'apercu d'un gros fichier, sans IA : ce qu'il contient, et ce qui parait anormal, avec les numeros de ligne.

  python apercu.py FICHIER                    journal, CSV, JSON, JSON par ligne, XML ou Excel, meme compresse (.gz, .bz2, .xz, .zip)
  python apercu.py DOSSIER                    les fichiers, regroupes par famille
  python apercu.py FICHIER --feuille NOM      une autre feuille d'un classeur Excel
  python apercu.py FICHIER --colonne NOM      tout sur une colonne
  python apercu.py FICHIER --sans-valeurs     n'affiche aucune valeur : seulement des comptes et des numeros de ligne
  python apercu.py FICHIER --tout             toutes les remarques, sans les couper

Python seul, rien a installer. Le fichier n'est ni modifie ni envoye. Une remarque n'est pas une erreur : c'est une ligne a regarder.
"""
import argparse, bz2, codecs, csv, datetime, functools, gzip, heapq, io, json, lzma, random, re, sys, time, zipfile, zlib
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

csv.field_size_limit(2 ** 31 - 1)
NOTHING = {"", "na", "n/a", "nan", "null", "none", "nil", "-", "--", "#n/a", "(null)", "\\n", "vide"}
SENTINELS = {-999999.0, -99999.0, -9999.0, -999.0, -99.0, 999.0, 9999.0, 99999.0, 999999.0, 9999999.0, 127.0, 255.0, 32767.0, 65535.0, -32768.0, 2147483647.0, -2147483648.0, 4294967295.0}
LEVEL = re.compile(r"\b(FATAL|CRITICAL|CRITIQUE|EMERG|SEVERE|PANIC|ERROR|ERREUR|ERR|FAILURE|WARNING|WARN|AVERTISSEMENT|NOTICE|INFO|DEBUG|TRACE|VERBOSE)\b", re.I)
BAD = re.compile(r"\b(fatal|critical|critique|severe|panic|errors?|erreurs?|err|failures?|failed|exceptions?|traceback|echecs?|échecs?|denied|refus\w*|timeout|unreachable|corrupt\w*)\b", re.I)
CALM = re.compile(r"\b(?:0|no|without|aucune?|sans) +(?:\w+ +)?(?:errors?|erreurs?|failures?|failed|exceptions?|echecs?|échecs?)\b|\b(?:errors?|erreurs?|failures?|failed|echecs?|échecs?) *[:=] *0\b", re.I)
LOOSE = re.compile(r"\W{0,3}(?:FATAL|CRITICAL|CRITIQUE|EMERG|SEVERE|PANIC|ERROR|ERREUR|FAILURE)\b")  # une erreur ecrite sans heure, au bord de la ligne
SPACE = "\u00a0\u202f\u2009 '\u2019"  # ce qui separe les milliers
number_text = lambda n: f"{n:,}".replace(",", " ")


# ---------------------------------------------------------------- lire
def opened(path):
    """Le contenu en octets, decompresse."""
    kind = path.suffix.lower()
    if kind == ".zip" and zipfile.is_zipfile(path):
        pack = zipfile.ZipFile(path)
        names = [n for n in pack.namelist() if not n.endswith("/")]
        if len(names) != 1:
            sys.exit(f"{path.name} contient {len(names)} fichiers : {', '.join(names[:12])}. L'extraire, puis lancer l'apercu sur le dossier.")
        return pack.open(names[0])
    return {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}.get(kind, open)(path, "rb")


def rescue(problem):
    """Un octet qui n'est pas de l'UTF-8, loin dans le fichier : le lire comme Windows-1252, et le compter."""
    rescue.count += 1
    return problem.object[problem.start:problem.end].decode("cp1252", "replace"), problem.end


rescue.count = 0
codecs.register_error("secours", rescue)


def beginning(raw, size):
    """Le debut du fichier, meme si l'archive est coupee : (octets, coupee ?)."""
    parts = []
    try:
        while size > 0 and (part := raw.read1(min(size, 65536))):
            parts.append(part)
            size -= len(part)
    except EOFError:
        return b"".join(parts), True
    return b"".join(parts), False


def encoding(sample):
    """(encodage, son nom pour un humain), ou (None, "") pour un fichier qui n'est pas du texte."""
    for mark, code, name in ((codecs.BOM_UTF8, "utf-8-sig", "UTF-8 avec marque"), (codecs.BOM_UTF16_LE, "utf-16", "UTF-16"), (codecs.BOM_UTF16_BE, "utf-16", "UTF-16")):
        if sample.startswith(mark):
            return code, name
    if b"\0" in sample[:4000]:
        for code, part in (("utf-16-le", sample[1:2000:2]), ("utf-16-be", sample[0:2000:2])):
            if part and part.count(0) > .8 * len(part) and (sample[0:2000:2] + sample[1:2000:2]).count(0) < .6 * len(sample[:2000]):
                return code, "UTF-16 sans marque"
        return None, ""
    if sum(c < 9 or 13 < c < 27 or 27 < c < 32 for c in sample[:4000]) > .02 * len(sample[:4000]):
        return None, ""
    try:
        codecs.getincrementaldecoder("utf-8")().decode(sample)
        return "utf-8", "ASCII" if len(sample) < 400_000 and max(sample, default=0) < 128 else "UTF-8"
    except UnicodeDecodeError:
        return "cp1252", "Windows-1252 (supposé)"


class Unsure(float):
    """Un nombre dont la virgule ou le point peut separer les milliers."""


class Column:
    """Tout ce que l'on apprend d'une colonne en la lisant une fois."""
    def __init__(self, name):
        self.name, self.count, self.empty, self.kinds, self.first = name, 0, 0, Counter(), {}
        self.values, self.many, self.twins, self.unique = Counter(), False, [], set()
        self.low, self.high, self.sample, self.numbers, self.zeros = [], [], [], 0, 0
        self.back, self.gap, self.last, self.span, self.dates, self.spaces, self.print = [0, 0], (0, 0), None, [None, None], Counter(), [0, 0], 0
        self.changes, self.before = 0, None
        self.styles, self.unsure = Counter(), {}

    def feed(self, text, line):
        self.count += 1
        kind, value, shape = sort_out(text)
        if kind == "vide":
            self.empty += 1
            self.first.setdefault("vide", line)
            return
        self.kinds[kind] += 1
        if self.kinds[kind] <= 3:
            self.first.setdefault(kind, []).append((line, text))
        if text != self.before:
            self.changes, self.before = self.changes + 1, text
        if text[:1] == " " or text[-1:] == " ":
            self.spaces[0] += 1
            self.spaces[1] = self.spaces[1] or line
        if not self.many:
            self.values[text] += 1
            self.many = len(self.values) > 1000
        if self.unique is not None:  # un identifiant ? toutes ses valeurs doivent etre differentes
            if text in self.unique:
                self.twins.append((line, text)) if len(self.twins) < 200 else None
                if len(self.twins) > max(3, .01 * self.count) or len(self.twins) >= 200:
                    self.unique, self.twins = None, []
            else:
                self.unique.add(text)
                if len(self.unique) > 1_500_000:
                    self.unique, self.twins = None, []
        if kind == "nombre":
            self.numbers += 1
            self.zeros += value == 0
            high, low = self.high, self.low
            if shape:
                self.styles[shape] += 1
                if shape[0] == "?":  # « 1,100 » : la suite de la colonne dira si c'est 1,1 ou 1 100
                    high, low = self.unsure.setdefault(shape, ([], []))
                    value = Unsure(value)
                    value.shape = shape
            entry = (value, -line, text)
            if len(high) < 6:
                heapq.heappush(high, entry)
            elif value > high[0][0]:
                heapq.heapreplace(high, entry)
            entry = (-value, -line, text)
            if len(low) < 6:
                heapq.heappush(low, entry)
            elif -value > low[0][0]:
                heapq.heapreplace(low, entry)
            if len(self.sample) < 20000:
                self.sample.append(value)
            elif (k := random.randrange(self.numbers)) < 20000:
                self.sample[k] = value
        elif kind == "date":
            self.dates[shape] += 1
            self.note(value, line, 0)

    def note(self, value, line, more=1):
        """Une date de plus : plus tot, plus tard, retour en arriere, trou."""
        self.count += more
        if self.last is not None:
            step = (value - self.last).total_seconds()
            if step < 0:
                self.back = [self.back[0] + 1, self.back[1] or line]
            elif step > self.gap[0]:
                self.gap = (step, line)
        self.last = value
        self.span = [value if self.span[0] is None or value < self.span[0] else self.span[0], value if self.span[1] is None or value > self.span[1] else self.span[1]]

    def settle(self, english):
        """« 1,100 » vaut 1 100 si d'autres valeurs de la colonne separent surement les milliers ainsi, sinon 1,1.
        `english` : le fichier separe ses colonnes par des virgules, donc une virgule entre guillemets separe plutot des milliers. Rend une valeur restee douteuse."""
        doubt = ""
        for shape, (high, low) in self.unsure.items():
            mark = shape[1]
            whole = mark == "," and not self.styles["decimal,"] and (english or self.styles["entier"] and self.styles[shape] >= 5)  # 950, puis 1,100
            times = 1000 if self.styles["mille" + mark] > self.styles["decimal" + mark] or whole and not self.styles["mille."] else 1
            self.sample = [float(v) * times if isinstance(v, Unsure) and v.shape == shape else v for v in self.sample]
            self.high = sorted(self.high + [(float(v) * times, n, t) for v, n, t in high])[-6:]
            self.low = sorted(self.low + [(float(v) * times, n, t) for v, n, t in low])[-6:]
            if mark == "," and not self.styles["mille,"] and not self.styles["decimal,"] and not (english and self.styles["entier"]):
                doubt = high[0][2], times
        self.unsure = {}
        return doubt

    @property
    def filled(self):
        return self.count - self.empty

    @property
    def kind(self):
        return self.kinds.most_common(1)[0][0] if self.kinds else "vide"


DATES = [(re.compile(p), f, n) for p, f, n in (
    (r"\d{4}-\d\d-\d\d", "%Y-%m-%d", "AAAA-MM-JJ"), (r"\d{4}/\d\d/\d\d", "%Y/%m/%d", "AAAA/MM/JJ"), (r"\d{1,2}/\d{1,2}/\d{4}", None, "JJ/MM/AAAA"),
    (r"\d{1,2}\.\d{1,2}\.\d{4}", "%d.%m.%Y", "JJ.MM.AAAA"), (r"\d{4}\.\d\d\.\d\d", "%Y.%m.%d", "AAAA.MM.JJ"), (r"\d{1,2}-\d{1,2}-\d{4}", "%d-%m-%Y", "JJ-MM-AAAA"), (r"\d{1,2}[- ][A-Za-z]{3}[- ]\d{4}", "%d-%b-%Y", "JJ-mois-AAAA"))]
CLOCK = re.compile(r"[T _]?(\d\d):(\d\d)(?::(\d\d)(?:[.,](\d{1,9}))?)?\s*(Z|UTC|[+-]\d\d:?\d\d|AM|PM)?$", re.I)
NUMBER = re.compile(rf"[+-]?(?:\d{{1,3}}(?:\.\d{{3}})+,\d+|(?:\d{{1,3}}(?:[{SPACE}]\d{{3}})+|\d{{1,3}}(?:,\d{{3}})+|\d*)(?:[.,]\d+)?(?:[eE][+-]?\d+)?)")


@functools.lru_cache(maxsize=300_000)
def sort_out(text):
    """(nature, valeur, format) d'une cellule."""
    t = text.strip()
    if t.lower() in NOTHING:
        return "vide", None, ""
    if t[0].isdigit() or t[0] in "+-.,":
        if NUMBER.fullmatch(t) and any(c.isdigit() for c in t):
            n, shape = re.sub(f"[{SPACE}]", "", t), ""
            if re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+,\d+", n):
                n, shape = n.replace(".", "").replace(",", "."), "mille."
            elif re.fullmatch(r"[+-]?\d{1,3}(,\d{3}){2,}(\.\d+)?|[+-]?\d{1,3}(,\d{3})+\.\d+", n):
                n, shape = n.replace(",", ""), "mille,"
            elif "," in n:
                shape = "?," if re.fullmatch(r"[+-]?[1-9]\d{0,2},\d{3}", n) and n == t else "decimal,"
                n = n.replace(",", ".")
            elif "." in n:
                shape = "?." if re.fullmatch(r"[+-]?[1-9]\d{0,2}\.\d{3}", n) else "decimal."
            else:
                shape = "entier"
            try:
                if len(n) > 1 and n[0] == "0" and n[1].isdigit():  # 0042 : un code, pas un nombre
                    return "code", None, ""
                return "nombre", float(n), shape
            except ValueError:
                pass
        clock = CLOCK.search(t)
        day = t[:clock.start()] if clock else t
        moment, name = None, ""
        for pattern, form, label in DATES:
            if pattern.fullmatch(day):
                try:
                    if form is None:
                        a, b, y = map(int, day.split("/"))
                        moment, name = datetime.datetime(y, a, b) if b > 12 else datetime.datetime(y, b, a), "MM/JJ/AAAA" if b > 12 else "JJ/MM/AAAA" if a > 12 else "JJ/MM ou MM/JJ"
                    else:
                        moment, name = datetime.datetime.strptime(day.replace(" ", "-") if "%b" in form else day, form), label
                except ValueError:
                    return "date impossible", None, ""
        if clock and (moment or not day):
            h, m, s = int(clock[1]), int(clock[2]), int(clock[3] or 0)
            h = h % 12 + 12 * (clock[5].upper() == "PM") if clock[5] and clock[5].upper() in ("AM", "PM") else h
            if h > 24 or m > 59 or s > 60 or h == 24 and (m or s):
                return "date impossible", None, ""
            step = datetime.timedelta(hours=h, minutes=m, seconds=s, microseconds=int((clock[4] or "0")[:6].ljust(6, "0")))
            if not moment:
                return "date", datetime.datetime(1900, 1, 1) + step, "heure seule"
            if clock[5] and clock[5][0] in "+-":
                z = clock[5].replace(":", "")
                step -= (1 if z[0] == "+" else -1) * datetime.timedelta(hours=int(z[1:3]), minutes=int(z[3:]))
            return "date", moment + step, name + " heure" + (" et fuseau" if clock[5] and clock[5][0] in "+-Zz" else "")
        if moment:
            return "date", moment, name
    if re.fullmatch(r"0[xX][0-9a-fA-F]+", t):
        return "hexa", None, ""
    return ("oui/non", None, "") if t.lower() in ("true", "false", "yes", "no", "oui", "non", "vrai", "faux") else ("texte", None, "")


class View:
    """Ce qui sera affiche : un titre, un tableau, des remarques."""
    def __init__(self, a):
        self.a, self.remarks, self.end = a, [], time.time() + a.secondes
        self.english = False
        self.stopped, self.errors = "", False  # errors : des erreurs du journal sont deja affichees

    def say(self, weight, text, name="", kind=""):
        """`kind` : la meme remarque sur beaucoup de colonnes `name` ne fait qu'une ligne."""
        self.remarks.append((-weight, len(self.remarks), f"{name} : {text}" if name else text, name, kind))

    def grouped(self):
        kinds = {}
        for r in sorted(self.remarks):
            kinds.setdefault(r[4] or r[1], []).append(r)
        out = []
        for kind, items in kinds.items():
            if len(items) < 4 or self.a.tout or self.a.colonne:
                out += items
            else:
                names = ", ".join(r[3] for r in items[:6]) + (f" et {len(items) - 6} autres" if len(items) > 6 else "")
                out.append((items[0][0], items[0][1], f"{len(items)} colonnes, {kind} : {names}. Par exemple, {items[0][2]}"))
        return [r[2] for r in sorted(out, key=lambda r: r[:2])]

    def value(self, text, size=28):
        text = " ".join(str(text).split())
        return "***" if self.a.sans_valeurs else text if len(text) <= size else text[:size - 1] + "…"

    def field(self, name):
        """Un nom de champ JSON. Avec --sans-valeurs, un nom qui ressemble a une donnee (adresse, numero, phrase) est cache."""
        return "***" if self.a.sans_valeurs and re.search(r"[@\s]|\d{2}|^\d|[^\x00-\x7f]", str(name)) else str(name)

    def late(self, line, share):
        """Un fichier enorme : s'arreter plutot que faire attendre, et le dire."""
        if line % 5000 == 0 and time.time() > self.end:
            part = share()
            self.stopped = f"ARRET apres {self.a.secondes:g} s, a la ligne {number_text(line)}{f' ({part:.0%} du fichier)' if part else ''}. Pour tout lire : --secondes 3600"
            return True
        return False

    def finish(self):
        if self.stopped:
            print("\n" + self.stopped)
        found = self.grouped()
        if not found:
            print("\nRien d'autre a signaler parmi ce que cet outil sait verifier." if self.errors else "\nRien d'anormal parmi ce que cet outil sait verifier.")
            return
        kept = found if self.a.tout else found[:20]
        print(f"\nA REGARDER ({len(found)})")
        for text in kept:
            print("- " + text)
        if len(found) > len(kept):
            print(f"- … et {len(found) - len(kept)} autres remarques (--tout)")


def short(number):
    if abs(number) >= 1e15 or 0 < abs(number) < 1e-4:
        return f"{number:.4g}"
    return f"{number:.6f}".rstrip("0").rstrip(".") if number != int(number) else str(int(number))


def length(seconds):
    for size, name in ((86400, "j"), (3600, "h"), (60, "min")):
        if seconds >= size:
            return f"{seconds / size:.1f} {name}".replace(".0 ", " ")
    return f"{seconds:g} s"


def isolated(values, middle):
    """Les valeurs coupees de toutes les autres : au moins quatre fois plus loin du milieu que la suivante."""
    far = [abs(v[0] - middle) for v in values]
    for k in range(min(5, len(values) - 1), 0, -1):
        if far[k - 1] > 4 * far[k] > 0:
            return values[:k]
    return []


def judge(view, col, word):
    """Les remarques sur une colonne."""
    kind, name, total = col.kind, col.name, col.filled
    say = lambda weight, group, text: view.say(weight, text, name, group)
    where = lambda items: ", ".join(f"{word} {n} « {view.value(t)} »" for n, t in items[:3])
    if not total:
        say(5, "toujours vides", "toujours vide")
        return
    kinds = Counter(col.kinds)
    if kinds["oui/non"] and kinds["texte"]:  # « no » parmi des mots n'est pas un autre type
        kinds["texte"] += kinds.pop("oui/non")
        kind = kinds.most_common(1)[0][0]
    if kinds["code"] and kinds["nombre"] and kinds["code"] > .2 * total:
        kinds["code"] += kinds.pop("nombre")
        kind = "code"
    for k, n in kinds.items():
        if k != kind and (n <= .05 * total or k == "date impossible"):
            say(9, "avec quelques valeurs d'un autre type", f"{n} valeur{'s' * (n > 1)} de type « {k} » dans une colonne de type « {kind} » : {where(col.first[k])}")
    mixed = [k for k, n in kinds.items() if n > .05 * total]
    if len(mixed) > 1:
        say(4, "de types melanges", f"types melanges ({', '.join(f'{k} {kinds[k] / total:.0%}' for k in mixed)})")
    if col.empty and col.empty <= .05 * col.count:
        say(5, "avec quelques vides", f"{col.empty} vide{'s' * (col.empty > 1)} seulement, la premiere {word} {col.first['vide']}")
    if len(col.values) == 1 and not col.many and total > 20:
        say(4, "toujours a la meme valeur", f"toujours la meme valeur « {view.value(next(iter(col.values)))} »")
    whole = kind in ("texte", "code", "hexa") or kind == "nombre" and all(v == int(v) for v in col.sample[:500] if abs(v) < 1e15)
    if col.twins and col.unique is not None and whole and len(col.unique) > 100 and len(col.twins) <= .01 * total:
        say(8, "presque sans doublon", f"presque un identifiant, mais {len(col.twins)} doublon{'s' * (len(col.twins) > 1)} : {where(col.twins)}")
    if col.spaces[0] and col.spaces[0] < .5 * total:
        say(3, "avec des espaces en trop", f"{col.spaces[0]} valeur{'s' * (col.spaces[0] > 1)} avec une espace au debut ou a la fin, la premiere {word} {col.spaces[1]}")
    if not col.many and kind in ("texte", "oui/non"):
        same = {}
        for v in col.values:
            same.setdefault(" ".join(v.lower().split()), []).append(v)
        for group in [g for g in same.values() if len({" ".join(v.split()) for v in g}) > 1][:3]:
            say(6, "avec des ecritures differentes", f"ecritures differentes de la meme valeur : {', '.join(f'« {view.value(v)} » x{col.values[v]}' for v in group[:4])}")
        rare = [v for v, n in col.values.items() if n == 1]
        if total > 200 and 0 < len(rare) <= 3 and len(col.values) <= 30:
            say(5, "avec des valeurs vues une fois", f"vu une seule fois : {', '.join(f'« {view.value(v)} »' for v in rare)}")
    if col.numbers > 20:
        s = sorted(col.sample)
        q1, mid = s[len(s) // 4], s[len(s) // 2]
        for side, sign in ((sorted(col.high, key=lambda x: -x[0]), 1), (sorted(((-v, n, t) for v, n, t in col.low), key=lambda x: x[0]), -1)):
            far = [(-n, t) for _, n, t in isolated(side, mid)]
            if far:
                say(7, "avec des valeurs isolees", f"valeur{'s' * (len(far) > 1)} tres loin de toutes les autres (mediane {'***' if view.a.sans_valeurs else short(mid)}) : {where(sorted(far))}")
        for v, n in col.values.items() if not col.many else ():
            x = sort_out(v)[1]
            if x in SENTINELS and n > 1 and (x == s[-1] or x == s[0]) and n < .5 * total:
                say(6, "avec une valeur speciale", f"{n} fois « {view.value(v)} », qui veut souvent dire « absent » ou « sature »")
        if col.zeros and col.zeros <= .02 * total and s[0] >= 0 and next((v for v in s if v > 0), 0) > .1 * mid:
            say(4, "avec quelques zeros", f"{col.zeros} zero{'s' * (col.zeros > 1)} parmi des valeurs positives")
    if col.dates:
        real = {k: n for k, n in col.dates.items() if not k.startswith("JJ/MM ou MM/JJ")} if any(k.startswith(("JJ/MM/AAAA", "MM/JJ/AAAA")) for k in col.dates) else dict(col.dates)
        if len(real) > 1:
            say(8, "avec plusieurs formats de date", f"plusieurs formats de date : {', '.join(f'{k} x{n}' for k, n in real.items())}")
        elif any(k.startswith("JJ/MM ou") for k in real):
            say(3, "de dates ambigues", "jour et mois ne se distinguent pas (tous les deux jusqu'a 12)")
        judge_time(view, col, word, total)


def judge_time(view, col, word, total):
    if total > 20 and 0 < col.back[0] <= max(2, .01 * total):
        view.say(8, f"{col.name} : le temps recule {col.back[0]} fois, la premiere {word} {col.back[1]}")
    if col.back[0] <= .01 * total and total > 20 and col.gap[0] > 20 * max((col.back[0] + 1) * (col.span[1] - col.span[0]).total_seconds() / total, 1e-6) and col.gap[0] >= 1:
        view.say(6, f"{col.name} : trou de {length(col.gap[0])} juste avant {word} {col.gap[1]}")


def table_of(view, cols, word):
    """Le tableau des colonnes, puis les remarques."""
    names = Counter(c.name for c in cols)
    for c in cols:
        doubt = c.settle(view.english)
        if doubt:
            view.say(6, f"« {view.value(doubt[0])} » peut avoir une virgule decimale ou separer les milliers : lu ici comme {'un millier' if doubt[1] > 1 else 'une decimale'}", c.name, "avec une virgule ambigue")
    for name, n in names.items():
        if n > 1:
            view.say(6, f"« {name} » : {n} colonnes portent ce nom")
    a = view.a
    if a.colonne:
        cols = [c for c in cols if c.name.lower() == a.colonne.lower()] or [c for c in cols if a.colonne.lower() in c.name.lower()]
        if not cols:
            sys.exit(f"Aucune colonne « {a.colonne} ». Colonnes : {', '.join(names)}")
    print("\nColonne | Type | Vides | Differentes | Du plus petit au plus grand | Valeurs frequentes")
    for c in cols[:80]:
        most = c.values.most_common(12 if a.colonne else 3)
        spread = ""
        if c.numbers and c.kind == "nombre" and not a.sans_valeurs:
            s = sorted(c.sample)
            spread = f"{short(-max(c.low)[0])} … {short(s[len(s) // 2])} … {short(max(c.high)[0])}"
        elif c.span[0] and c.kind == "date" and not a.sans_valeurs:
            form = "%H:%M:%S" if "heure seule" in c.dates else "%Y-%m-%d %H:%M:%S"
            spread = " … ".join(d.strftime(form).replace(" 00:00:00", "") for d in c.span)
        often = ", ".join(f"{view.value(v, 60 if a.colonne else 22)} x{number_text(n)}" for v, n in most) if not c.many and most and most[0][1] > 1 else f"ex. {view.value(next(iter(c.values), ''))}" if c.values else ""
        different = "toutes" if c.unique is not None and not c.twins and c.filled > 1 else "plus de 1 000" if c.many else str(len(c.values))
        print(f"{c.name} | {c.kind} | {c.empty or ''} | {different} | {spread} | {often}")
        if a.colonne and c.numbers and c.kind == "nombre" and not a.sans_valeurs:
            s = sorted(c.sample)
            print("  centiles 1, 5, 25, 50, 75, 95, 99 : " + ", ".join(short(s[min(len(s) - 1, int(len(s) * x / 100))]) for x in (1, 5, 25, 50, 75, 95, 99)))
    if len(cols) > 80:
        print(f"… et {len(cols) - 80} colonnes de plus : {', '.join(c.name for c in cols[80:140])}")
    lines = Counter(c.first[k][0][0] for c in cols for k, n in c.kinds.items() if k != c.kind and n == 1)
    for line, n in lines.most_common(2):
        if n > 3:  # une seule remarque pour toute la ligne
            view.say(9, f"{word} {line} : {n} colonnes y ont une valeur d'un autre type qu'ailleurs. Une deuxieme ligne de titres, un total, des colonnes decalees ?")
            for c in cols:
                for k in [k for k, m in c.kinds.items() if k != c.kind and m == 1 and c.first[k][0][0] == line]:
                    del c.kinds[k]
    for c in cols:
        judge(view, c, word)


def is_header(row, after):
    """La premiere ligne donne-t-elle des noms ? Du texte partout, et pas les memes valeurs que dessous."""
    cells = [c.strip() for c in row]
    if not all(cells) and sum(map(bool, cells)) < max(2, .5 * len(cells)):
        return False
    below = [{r[k].strip() for r in after if k < len(r)} for k in range(len(cells))]
    kinds = [sort_out(c)[0] for c in cells]
    year = lambda c: bool(re.fullmatch(r"(?:19|20)\d\d", c))
    for c, kind, under_it in zip(cells, kinds, below):
        if kind in ("hexa", "code") or kind == "nombre" and not year(c) or kind == "date" and any(sort_out(v)[0] == "date" for v in under_it):
            return False
        if year(c) and sum(map(year, under_it)) > .5 * len(under_it):  # une colonne d'annees, pas un titre
            return False
    if "texte" not in kinds:
        return False
    return len(set(cells)) > .5 * len(cells) and sum(bool(c) and c in b for c, b in zip(cells, below)) <= .1 * len(cells)


def rows_view(view, rows, word, title):
    """Un tableau, quelle que soit son origine. `rows` : (numero de ligne, cellules)."""
    head = []
    for item in rows:
        head.append(item)
        if len(head) >= 60:
            break
    full = [r for _, r in head if any(c.strip() for c in r)]
    if not full:
        print(title + "\nAucune donnee.")
        return
    usual = Counter(map(len, full)).most_common(1)[0][0]
    first = next((n for n, (_, r) in enumerate(head) if len(r) == usual and sum(bool(c.strip()) for c in r) >= .6 * usual), 0)
    above = [" ".join(filter(None, map(str.strip, r))) for _, r in head[:first]]
    titled = is_header(head[first][1], [r for _, r in head[first + 1:first + 40]])
    if titled and view.a.sans_valeurs and all(sort_out(c)[0] in ("texte", "vide") for _, r in head[first + 1:first + 40] for c in r):
        titled = False  # que du texte partout : cette ligne est peut-etre une donnee, donc rien n'en est montre
        view.say(2, f"noms de colonnes non montres : {word} {head[first][0]} est peut-etre une donnee")
    names = [c.strip() or f"(colonne {k + 1})" for k, c in enumerate(head[first][1])] if titled else [f"colonne {k + 1}" for k in range(usual)]
    cols, count, blank, lengths, repeated, seen, copies = [Column(n) for n in names], 0, 0, {}, [], set(), []
    start, last = first + titled, 0

    def everything():
        yield from head[start:]
        yield from rows
    for line, row in everything():
        if not any(c.strip() for c in row):
            blank += 1
            continue
        count, last = count + 1, line
        if len(row) != usual:
            lengths.setdefault(len(row), []).append(line)
        if titled and row[:2] == head[first][1][:2] and row == head[first][1]:
            repeated.append(line)
            continue
        if len(seen) < 2_000_000:
            mark = hash(tuple(row))
            copies.append(line) if mark in seen else seen.add(mark)
        for col, cell in zip(cols, row):
            col.feed(cell, line)
        if view.late(count, lambda: view.share()):
            break
    print(f"{title}, {number_text(count)} lignes de donnees, {usual} colonnes" + ("" if titled else ", sans noms de colonnes"))
    if any(above):
        print(f"Au-dessus du tableau : {' / '.join(view.value(x, 80) for x in above[:4] if x)}")
    odd = sorted((n, lines) for n, lines in lengths.items())
    if odd:
        many = sum(len(x) for _, x in odd)
        view.say(10, f"{many} ligne{'s' * (many > 1)} sans le bon nombre de colonnes ({usual}) : " + ", ".join(f"{n} colonnes {word} {', '.join(map(str, x[:3]))}{'…' if len(x) > 3 else ''}" for n, x in odd[:4])
                 + (". La derniere ligne est coupee : le fichier est peut-etre incomplet" if last in dict(odd).get(min(lengths), []) and min(lengths) < usual else ""))
    if repeated:
        view.say(7, f"la ligne des titres revient {len(repeated)} fois, la premiere {word} {repeated[0]}")
    if copies and len(copies) < .5 * count:
        view.say(7, f"{len(copies)} ligne{'s' * (len(copies) > 1)} en double, la premiere {word} {copies[0]}")
    if blank:
        view.say(1, f"{blank} lignes vides au milieu")
    table_of(view, cols, word)


# ---------------------------------------------------------------- les differents fichiers
def delimiter(lines):
    """Le separateur qui donne le meme nombre de colonnes presque partout."""
    best = (0,)
    for mark in ";\t,|":
        try:
            rows = [r for r in csv.reader(lines, delimiter=mark) if r]
        except csv.Error:
            continue
        if rows:
            columns, same = Counter(map(len, rows)).most_common(1)[0]
            share, cells = same / len(rows), [c for r in rows[1:60] for c in r]
            if columns > 1 and share > .8 and (columns > 2 or share == 1):  # « 0,01;1,10 » : la virgule est decimale, et les titres le confirment
                clean = sum(sort_out(c)[0] != "texte" for c in cells) / max(1, len(cells))
                best = max(best, (round(share, 1), len(rows[0]) == columns, round(clean, 1), columns, mark))
    return best[-1] or ""


def excel_rows(path, sheet):
    """(noms des feuilles, feuille choisie, lignes)."""
    pack, ns = zipfile.ZipFile(path), "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    links = {r.get("Id"): r.get("Target") for r in ET.fromstring(pack.read("xl/_rels/workbook.xml.rels"))}
    book = ET.fromstring(pack.read("xl/workbook.xml"))
    sheets = {s.get("name"): links[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")] for s in book.iter(ns + "sheet")}
    sizes = {}
    for name, target in list(sheets.items()):
        sheets[name] = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if sheets[name] in pack.namelist():
            sizes[name] = pack.getinfo(sheets[name]).file_size
    chosen = next((s for s in sizes if sheet and s.lower() == sheet.lower()), None) or (sys.exit(f"Aucune feuille « {sheet} ». Feuilles : {', '.join(sizes)}") if sheet else max(sizes, key=sizes.get))
    shared = []
    if "xl/sharedStrings.xml" in pack.namelist():
        for _, si in ET.iterparse(pack.open("xl/sharedStrings.xml")):
            if si.tag == ns + "si":
                shared.append("".join(t.text or "" for t in si.iter(ns + "t")))
                si.clear()
    dates, base = set(), datetime.datetime(1904, 1, 1) if any(x.get("date1904") in ("1", "true") for x in book.iter(ns + "workbookPr")) else datetime.datetime(1899, 12, 30)
    if "xl/styles.xml" in pack.namelist():
        styles = ET.fromstring(pack.read("xl/styles.xml"))
        custom = {f.get("numFmtId"): re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode") or "") for f in styles.iter(ns + "numFmt")}
        for i, x in enumerate(styles.find(ns + "cellXfs") if styles.find(ns + "cellXfs") is not None else []):
            n = x.get("numFmtId") or "0"
            if 14 <= int(n) <= 22 or 45 <= int(n) <= 47 or re.search(r"[ymdhs]", custom.get(n, ""), re.I) and not re.search(r"[0#]", custom[n].split(";")[0].replace("ss.0", "")):
                dates.add(str(i))

    def moment(text):
        try:
            found = base + datetime.timedelta(days=float(text)) + datetime.timedelta(microseconds=500)
        except OverflowError:  # Excel affiche alors #####
            return text
        return found.strftime("%H:%M:%S") if float(text) < 1 else found.strftime("%Y-%m-%d") if (found.hour, found.minute, found.second) == (0, 0, 0) else found.strftime("%Y-%m-%d %H:%M:%S")

    def rows():
        at = width = 0
        for _, row in ET.iterparse(pack.open(sheets[chosen])):
            if row.tag != ns + "row":
                continue
            at, line = int(row.get("r") or at + 1), []
            for c in row.iter(ns + "c"):
                col = 0
                for letter in re.match(r"[A-Z]*", c.get("r") or "")[0]:
                    col = col * 26 + ord(letter) - 64
                v, kind = c.find(ns + "v"), c.get("t")
                text = "".join(t.text or "" for t in c.iter(ns + "t")) if kind == "inlineStr" else "" if v is None or v.text is None else shared[int(v.text)] if kind == "s" else {"1": "true", "0": "false"}.get(v.text, v.text) if kind == "b" else v.text
                if kind in (None, "n") and c.get("s") in dates and re.fullmatch(r"\d+(\.\d+)?(E-?\d+)?", text):
                    text = moment(text)
                line += [""] * ((col or len(line) + 1) - 1 - len(line)) + [text]
            row.clear()
            width = max(width, len(line))
            yield at, line + [""] * (width - len(line))
    return sizes, chosen, rows()


def json_view(view, data, title):
    """Un document JSON : la liste d'objets la plus longue devient un tableau, le reste est decrit."""
    paths = Counter()
    lists = []

    def walk(x, path, depth=0):
        if isinstance(x, dict):
            for k, v in x.items():
                k = view.field(k)
                walk(v, f"{path}.{k}" if path else k, depth + 1)
        elif isinstance(x, list):
            if x and sum(isinstance(i, dict) for i in x) > .8 * len(x):
                lists.append((len(x), path, x))
            for v in x:
                if isinstance(v, (dict, list)):
                    walk(v, path + "[]", depth + 1)
                else:
                    paths[path + "[]", type(v).__name__] += 1
        else:
            paths[path, type(x).__name__] += 1
    walk(data, "")
    if not lists or max(lists, key=lambda x: x[0])[0] < 5:
        print(title)
        print("\nChemin | Type | Nombre")
        for (path, kind), n in list(paths.items())[:80]:
            print(f"{path or '(racine)'} | {kind} | {n}")
        if len(paths) > 80:
            print(f"… et {len(paths) - 80} chemins de plus")
        return
    _, path, items = max(lists, key=lambda x: x[0])
    others = [f"{p or '(racine)'} ({n})" for n, p, _ in sorted(lists, key=lambda x: -x[0]) if p != path]
    at = [0]
    view.share = lambda: at[0] / len(items)

    def each():
        for at[0], x in enumerate(items, 1):
            yield at[0], x
    objects_view(view, each(), f"{title}, liste « {path or '(racine)'} »" + (f". Autres listes : {', '.join(list(dict.fromkeys(others))[:6])}" if others else ""), "element")


def objects_view(view, items, title, word):
    """Des objets JSON : une colonne par champ, y compris les champs imbriques."""
    cols, count, wrong = {}, 0, []

    def flat(x, path=""):
        for k, v in x.items():
            k = view.field(k)
            name = f"{path}.{k}" if path else k
            if isinstance(v, dict) and v:
                yield from flat(v, name)
            elif isinstance(v, (list, dict)):
                yield name, f"[{len(v)} elements]"
            else:
                yield name, "" if v is None else json.dumps(v) if isinstance(v, bool) else str(v)
    for line, x in items:
        if not isinstance(x, dict):
            wrong.append(line)
            continue
        count += 1
        for name, text in flat(x):
            if name not in cols:
                cols[name] = Column(name)
            cols[name].feed(text, line)
        if view.late(count, view.share):
            break
    print(f"{title}, {number_text(count)} objets, {len(cols)} champs")
    if wrong:
        view.say(10, f"{len(wrong)} elements illisibles ou qui ne sont pas des objets, le premier : {word} {wrong[0]}")
    for c in cols.values():
        if c.count < count:
            view.say(9 if c.count > .95 * count else 6 if c.count < .05 * count else 3, f"{c.name} : champ absent de {number_text(count - c.count)} objets sur {number_text(count)}")
    table_of(view, list(cols.values()), word)


VARIES = [(re.compile(p, f), r) for p, r, f in (
    (r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b", "<id>", re.I), (r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b", "<ip>", 0), (r"\b0x[0-9a-f]+\b|\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{8,}\b", "<hex>", re.I),
    (r"(?:[A-Za-z]:)?(?:[\\/][\w.@~+-]+){2,}[\\/]?", "<chemin>", 0), (r"\"[^\"]*\"|'[^']*'", "<texte>", 0), (r"[-+]?\d+(?:[.,:]\d+)*", "<n>", 0))]
STAMPS = [(re.compile(p), f) for p, f in (  # la premiere forme qui marche sur la plupart des lignes est gardee pour tout le fichier
    (r"\d{4}-\d\d-\d\d[T _]\d\d:\d\d(?::\d\d(?:[.,]\d+)?)?(?:Z|[+-]\d\d:?\d\d)?", None), (r"\d{4}/\d\d/\d\d[T _]\d\d:\d\d(?::\d\d(?:[.,]\d+)?)?", None),
    (r"\d{1,2}[/.-]\d{1,2}[/.-]\d{4}[ _T]\d\d:\d\d(?::\d\d(?:[.,]\d+)?)?", None), (r"\d{4}-\d\d-\d\d-\d\d\.\d\d\.\d\d", "%Y-%m-%d-%H.%M.%S"),
    (r"[A-Z][a-z]{2} [A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d(?:\.\d+)? \d{4}", "%a %b %d %H:%M:%S %Y"), (r"\d\d/[A-Z][a-z]{2}/\d{4}:\d\d:\d\d:\d\d", "%d/%b/%Y:%H:%M:%S"),
    (r"\d{8}[-T ]\d\d:\d\d:\d\d", "%Y%m%d-%H:%M:%S"), (r"(?<!\d)\d{8}[-T_]\d{6}(?!\d)", "%Y%m%d-%H%M%S"), (r"(?<!\d)\d\d/\d\d/\d\d \d\d:\d\d:\d\d", "%y/%m/%d %H:%M:%S"),
    (r"[A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d", "%b %d %H:%M:%S"), (r"(?<!\d)\d\d-\d\d \d\d:\d\d:\d\d", "%m-%d %H:%M:%S"), (r"(?<!\d)\d\d\.\d\d \d\d:\d\d:\d\d", "%m.%d %H:%M:%S"),
    (r"(?<![\d:])\d\d:\d\d:\d\d(?:[.,]\d+)?", None), (r"^\W{0,2}\d{6} \d{6}(?= )", "%y%m%d %H%M%S"), (r"(?<!\d)1[0-9]{9}(?:\.\d+)?(?!\d)", "epoch"))]


def stamp_of(lines):
    """La forme de l'heure dans ce journal, cherchee dans les 90 premiers caracteres."""
    own = [x for x in lines if not re.match(r"\s|at |Caused by|Traceback|\.\.\.", x)]  # sans les piles d'appels
    lines = own if len(own) >= 5 else lines
    for pattern, form in STAMPS:
        good = 0
        for x in lines:
            m = pattern.search(x[:90])
            good += bool(m and read_stamp(m[0], form))
        if lines and good >= .5 * len(lines):
            return pattern, form
    return None, None


@functools.lru_cache(maxsize=100_000)
def read_stamp(text, form):
    if form is None:
        kind, value, _ = sort_out(text.replace("_", " "))
        return value if kind == "date" else None
    try:
        if form == "epoch":
            return datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=float(text))
        text = text.strip("[(< ")
        if form.startswith("%Y%m%d-"):
            text = re.sub("[T _]", "-", text, count=1)
        text = re.sub(r"(:\d\d)\.\d+", r"\1", " ".join(text.split()))
        return datetime.datetime.strptime(text if "%Y" in form or "%y" in form else "2000 " + text, form if "%Y" in form or "%y" in form else "%Y " + form)
    except ValueError:
        return None


def level_of(body):
    """Le niveau ecrit en majuscules d'abord : dans « [trace=ab1] ERROR refus », c'est ERROR."""
    found = [m for m in LEVEL.finditer(body[:120]) if body[m.end():m.end() + 1] != "="]
    level = next((m for m in found if m[1].isupper()), found[0] if found else None)
    level = level[1].upper() if level else ""
    return {"WARNING": "WARN", "AVERTISSEMENT": "WARN", "ERR": "ERROR", "ERREUR": "ERROR", "CRITIQUE": "CRITICAL"}.get(level, level)


def log_view(view, lines, title, sample):
    """Un journal : periode, niveaux, messages regroupes par modele, trous et retours en arriere."""
    clock, levels, kinds, count, blank, follow, wide = Column("heure"), Counter(), {}, 0, 0, 0, 0
    stamped, too_many, quiet, other, loose = 0, 0, [0, 0], [0, 0], [0, 0]
    pattern, form = stamp_of(sample)
    no_year = bool(form) and form != "epoch" and "%Y" not in form and "%y" not in form
    years = datetime.timedelta(0)
    for line, text in enumerate(lines, 1):
        text = text.rstrip("\r\n").rpartition("\r")[2]  # une barre de progression se reecrit sur la meme ligne
        count = line
        if view.late(line, view.share):
            break
        if not text.strip():
            blank += 1
            continue
        m = pattern.search(text[:90]) if pattern else None
        moment = read_stamp(m[0], form) if m else None
        if moment:
            stamped += 1
            if no_year:
                if clock.last and (clock.last - moment - years).days > 180:  # le journal passe d'une annee a la suivante
                    years += datetime.timedelta(days=366)
                moment += years
            elif moment.year == 1900:  # l'heure seule : apres minuit, un jour de plus
                if clock.last and (clock.last - moment - years).total_seconds() > 43200:
                    years += datetime.timedelta(days=1)
                moment += years
            clock.note(moment, line)
        elif pattern:
            m = next((m for p, f in STAMPS[:-1] if (m := p.search(text[:60])) and m.start() < 30 and read_stamp(m[0], f)), None) if text[:1] not in " \t" and any(c.isdigit() for c in text[:30]) else None
            if m:  # une heure, mais ecrite autrement
                other = [other[0] + 1, other[1] or line]
                text = text[:m.start()] + text[m.end():]
            elif LOOSE.match(text):
                loose = [loose[0] + 1, loose[1] or line]
            else:  # la suite d'un message : pile d'appels, bloc de donnees
                follow += 1
                continue
        body = text[:m.start()] + text[m.end():] if moment else text
        meant = CALM.sub(" ", body)  # « no error », « 0 failed »
        level = level_of(meant)
        levels[level] += 1
        shape = body[:300]
        for varies, mark in VARIES:
            shape = varies.sub(mark, shape)
        shape = " ".join(shape.split())[:160]
        entry = kinds.get(shape)
        if entry:
            entry[0] += 1
            entry[2] = line
        elif len(kinds) < 20000:
            kinds[shape] = [1, line, line, level, body.strip(), bool(BAD.search(meant))]
        else:
            too_many += 1
        if level in ("INFO", "DEBUG", "TRACE", "VERBOSE", "NOTICE") and BAD.search(meant):
            quiet = [quiet[0] + 1, quiet[1] or line]
    print(f"{title}, {number_text(count)} lignes" + (f", dont {number_text(follow)} de suite (piles d'appels, blocs)" if follow else ""))
    if clock.span[0] and not view.a.sans_valeurs:
        shown = "%H:%M:%S" if clock.span[0].year == 1900 else "%m-%d %H:%M:%S" if no_year else "%Y-%m-%d %H:%M:%S"
        print(f"Du {clock.span[0].strftime(shown)} au {clock.span[1].strftime(shown)} ({length((clock.span[1] - clock.span[0]).total_seconds())})" + (", annee absente du journal" if no_year else ""))
    if any(levels):
        print("Niveaux : " + ", ".join(f"{k or 'sans niveau'} {number_text(n)}" for k, n in levels.most_common()))
    show = lambda shape, e: ("***" if view.a.sans_valeurs else (e[4] if e[0] == 1 else shape)[:150])
    ranked = sorted(kinds.items(), key=lambda x: -x[1][0])
    print(f"\n{number_text(len(kinds))} sortes de messages. Les plus frequentes :")
    for shape, e in ranked[:10]:
        print(f"{number_text(e[0]):>9} x  {show(shape, e)}  (lignes {e[1]} a {e[2]})" if e[0] > 1 else f"        1 x  {show(shape, e)}  (ligne {e[1]})")
    grave = ("FATAL", "CRITICAL", "EMERG", "SEVERE", "PANIC", "ERROR", "FAILURE")
    calm = ("INFO", "DEBUG", "TRACE", "VERBOSE", "NOTICE")
    bad = [(s, e) for s, e in ranked if e[3] in grave or e[3] not in calm and e[5]]
    if bad:
        view.errors = True
        print(f"\nErreurs : {number_text(sum(e[0] for _, e in bad))} lignes, {len(bad)} sortes")
        for shape, e in sorted(bad, key=lambda x: x[1][1])[:12] if len(bad) <= 12 else sorted(bad[:12], key=lambda x: x[1][1]):
            print(f"{number_text(e[0]):>9} x  {show(shape, e)}  (premiere : ligne {e[1]}, derniere : ligne {e[2]})")
        if len(bad) > 12:
            print(f"          … et {len(bad) - 12} autres sortes d'erreurs")
    known = {s for s, _ in bad} | {s for s, _ in ranked[:10]}
    rare = [(s, e) for s, e in ranked if e[0] == 1 and s not in known]
    if rare and len(rare) <= 40:
        print(f"\nVus une seule fois ({len(rare)}) :")
        for shape, e in rare[:8]:
            print(f"          {show(shape, e)}  (ligne {e[1]})")
        if len(rare) > 8:
            print(f"          … lignes {', '.join(str(e[1]) for _, e in rare[8:30])}")
    if too_many:
        view.say(5, f"plus de 20 000 sortes de messages : {number_text(too_many)} lignes ne sont pas regroupees")
    if other[0]:
        view.say(6, f"{number_text(other[0])} lignes ont une heure ecrite autrement, la premiere : ligne {other[1]}. Elles ne comptent pas dans la periode")
    if loose[0]:
        view.say(8, f"{number_text(loose[0])} erreurs ecrites sans heure, la premiere : ligne {loose[1]}")
    if quiet[0]:
        view.say(6, f"{number_text(quiet[0])} lignes de niveau INFO ou moins contiennent un mot d'erreur, la premiere : ligne {quiet[1]}")
    judge_time(view, clock, "ligne", clock.count)
    if blank and blank < .3 * count:
        view.say(1, f"{number_text(blank)} lignes vides")


def binary_view(path, sample, hidden):
    print(f"{path.name} : fichier binaire, {size_text(path.stat().st_size)}. Il faut son programme de lecture, ou la description de son format.")
    known = {b"%PDF": "PDF : python .github/eco/documents.py", b"PK\x03\x04": "archive ZIP ou document Office", b"\xd0\xcf\x11\xe0": "ancien format Office : l'enregistrer en .xlsx ou .docx", b"SQLite f": "base SQLite : sqlite3",
             b"PAR1": "Parquet : pandas ou duckdb", b"\x7fELF": "programme Linux", b"MZ": "programme Windows", b"\xd4\xc3\xb2\xa1": "capture reseau : tshark", b"\x0a\x0d\x0d\x0a": "capture reseau : tshark", b"\x89HDF": "HDF5 : h5py", b"\x89PNG": "image PNG"}
    print(next((f"Reconnu : {name}" for mark, name in known.items() if sample.startswith(mark)), "Format non reconnu." + ("" if hidden else " Premiers octets :")))
    if hidden:
        return
    for n in range(0, 64, 16):
        part = sample[n:n + 16]
        print(f"  {n:04x}  {part.hex(' '):<48}  {''.join(chr(c) if 32 <= c < 127 else '.' for c in part)}")


def xml_view(view, open_again):
    """La balise qui se repete le plus, avec le plus de details, devient un tableau : ses attributs et ses enfants simples sont les colonnes."""
    counts, detail, stack = Counter(), Counter(), []
    short_name = lambda tag: tag.rpartition("}")[2]
    for event, x in ET.iterparse(open_again(), events=("start", "end")):
        if event == "start":
            stack.append(short_name(x.tag))
            counts["/".join(stack)] += 1
        else:
            detail["/".join(stack)] += len(x.attrib) + sum(1 for c in x if not len(c) and (c.text or "").strip())
            stack.pop()
            for c in x:
                c.clear()
    chosen = max(counts, key=lambda k: (detail[k] if counts[k] > 4 else 0, -k.count("/")))
    print("\nBalise | Nombre")
    for tag, n in list(counts.items())[:40]:
        print(f"{tag} | {number_text(n)}")
    if len(counts) > 40:
        print(f"… et {len(counts) - 40} autres")
    if counts[chosen] < 5 or not detail[chosen]:
        return

    again = {}

    def items():
        stack.clear()
        n = 0
        for event, x in ET.iterparse(open_again(), events=("start", "end")):
            if event == "start":
                stack.append(short_name(x.tag))
                continue
            if "/".join(stack) == chosen:
                n += 1
                found = {f"@{short_name(k)}": v for k, v in x.attrib.items()}
                for c in x:
                    if short_name(c.tag) in found:
                        again[short_name(c.tag)] = again.get(short_name(c.tag)) or n
                    found.setdefault(short_name(c.tag), " ".join((c.text or "").split()) if not len(c) else f"[{len(c)} elements]")
                if (x.text or "").strip() and not len(x):
                    found["(texte)"] = " ".join(x.text.split())
                yield n, found
            stack.pop()
            if len(stack) < chosen.count("/") + 1:
                x.clear()
    print()
    objects_view(view, items(), f"Balise « {chosen} »", "element")
    for tag, n in list(again.items())[:5]:
        view.say(5, f"« {tag} » est repete dans un meme element (le premier : element {n}) : seul le premier est lu ici")


def size_text(n):
    for unit in ("octets", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return f"{n:.1f} {unit}".replace(".0 ", " ").replace(".", ",")
        n /= 1024


def folder_view(folder):
    """Un dossier : les fichiers de la meme famille sur une seule ligne."""
    kinds, total = {}, 0
    for f in sorted(folder.rglob("*")):
        if f.is_file() and not any(p.startswith(".") for p in f.relative_to(folder).parts):
            name = re.sub(r"\d+", "#", f.relative_to(folder).as_posix())
            kinds.setdefault(name, []).append(f)
            total += 1
    print(f"{folder.name}/ : {number_text(total)} fichiers, {len(kinds)} familles")
    for name, files in sorted(kinds.items(), key=lambda x: -sum(f.stat().st_size for f in x[1]))[:60]:
        sizes = [f.stat().st_size for f in files]
        odd = [f.name for f in files if len(files) > 4 and f.stat().st_size < .1 * sorted(sizes)[len(sizes) // 2]]
        print(f"{len(files):>6} x  {name}  {size_text(sum(sizes))}" + (f", de {files[0].name} a {files[-1].name}" if len(files) > 1 else "") + (f". Tres petits : {', '.join(odd[:3])}" if odd else ""))
    if len(kinds) > 60:
        print(f"… et {len(kinds) - 60} familles de plus")


def main():
    try:
        look()
    except (EOFError, zlib.error, lzma.LZMAError, zipfile.BadZipFile, gzip.BadGzipFile) as exc:
        sys.exit(f"Archive ou classeur abime : {exc}")
    except RecursionError:
        sys.exit("Donnees imbriquees trop profondement pour cet outil : ecrire un petit script.")


def look():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fichier", type=Path)
    p.add_argument("--feuille")
    p.add_argument("--colonne")
    p.add_argument("--sans-valeurs", action="store_true")
    p.add_argument("--tout", action="store_true")
    p.add_argument("--secondes", type=float, default=120)
    a = p.parse_args()
    path = a.fichier
    if path.is_dir():
        return folder_view(path)
    if not path.is_file():
        sys.exit(f"Fichier introuvable : {path}")
    random.seed(1)  # deux lancements donnent le meme resultat
    view, size = View(a), path.stat().st_size
    view.share = lambda: 0
    if path.suffix.lower() in (".xlsx", ".xlsm") and zipfile.is_zipfile(path):
        try:
            sheets, chosen, rows = excel_rows(path, a.feuille)
        except (KeyError, ET.ParseError) as exc:
            sys.exit(f"Classeur Excel illisible : {exc}")
        rows_view(view, rows, "ligne", f"{path.name} : Excel, {size_text(size)}, feuille « {chosen} »" + (f" (autres : {', '.join(s for s in sheets if s != chosen)})" if len(sheets) > 1 else ""))
        return view.finish()
    raw = opened(path)
    try:
        sample, cut = beginning(raw, 400_000)
    except OSError as exc:
        sys.exit(f"{path.name} n'est pas une archive valide : {exc}")
    if cut:
        view.say(10, "l'archive est coupee : la fin manque")
    if not sample:
        print(f"{path.name} : fichier vide")
        return
    code, name = encoding(sample)
    if not code:
        return binary_view(path, sample, a.sans_valeurs)
    raw.seek(0)
    head = codecs.getincrementaldecoder(code)("replace").decode(sample)
    file = io.TextIOWrapper(raw, encoding=code, errors="secours" if code.startswith("utf-8") else "replace", newline="\n" if "\n" in head else "")
    reading = [raw]
    view.share = lambda: min(1, reading[-1].tell() / max(1, size)) if path.suffix.lower() not in (".gz", ".bz2", ".xz", ".zip") else 0

    def again():
        reading.append(opened(path))
        return reading[-1]

    def lines():
        try:
            yield from file
        except EOFError:
            view.say(10, "l'archive est coupee : la fin manque") if not cut else None
    title, start = f"{path.name} : {{}}, {name}, {size_text(size)}", head.lstrip("\ufeff \t\r\n")
    whole = (head if "\n" in head else head.replace("\r", "\n")).split("\n")
    whole = whole[:-1] or whole
    text = [x for x in whole if x.strip()][:200]

    def is_json(x):
        try:
            return isinstance(json.loads(x), (dict, list))
        except ValueError:
            return False
    if start[:1] in "{[" and len(text) > 1 and sum(map(is_json, text[:20])) >= .8 * len(text[:20]):
        def items():
            for n, x in enumerate(lines(), 1):
                if x.strip():
                    try:
                        yield n, json.loads(x)
                    except ValueError:
                        yield n, None
        objects_view(view, items(), title.format("JSON, un objet par ligne"), "ligne")
    elif start[:1] in "{[" and (path.suffix.lower() == ".json" or stamp_of(text)[0] is None) and (data := load_json(file, path, size, start)) is not None:
        json_view(view, data, title.format("JSON"))
    elif start[:1] == "<" and re.match(r"<(\?xml|!--|[A-Za-z_][\w:.-]*[\s>/])", start) and not re.match(r"<(!doctype )?html", start, re.I) and not re.match(r"<\d+>", start):
        print(title.format("XML"))
        try:
            xml_view(view, again)
        except ET.ParseError as exc:
            print(f"XML casse : {exc}")
            return
    elif (mark := delimiter(text)) and not (stamp_of(text)[0] and sum(bool(LEVEL.search(x[:120])) for x in text) > .5 * len(text)):
        quotes, view.english = [0], mark == ","

        def clean():
            for x in lines():
                quotes[0] += x.count('"')
                yield x.replace("\r\n", "\n").replace("\r", " ") if "\r" in x[:-1] else x
        reader = csv.reader(clean(), delimiter=mark)

        def rows():
            """Un guillemet jamais ferme avale la fin du fichier : le dire, et ne pas compter ce morceau comme une ligne."""
            kept, start, end = None, 0, 0
            for row in reader:
                if kept:
                    yield end, kept
                kept, start, end = row, end + 1, reader.line_num
                if end - start > 200:
                    view.say(7, f"une cellule s'etend de la ligne {start} a la ligne {end} : un guillemet de trop ?")
            if kept and end > start and quotes[0] % 2:
                view.remarks = [x for x in view.remarks if f"de la ligne {start} a la ligne {end}" not in x[2]]
                view.say(10, f"un guillemet ouvert ligne {start} n'est jamais ferme : les {number_text(end - start + 1)} dernieres lignes n'ont pas pu etre lues comme un tableau")
            elif kept:
                yield end, kept
        rows_view(view, rows(), "ligne", title.format(f"tableau, separateur « {'tabulation' if mark == chr(9) else mark} »"))
    else:
        log_view(view, lines(), title.format("texte ou journal"), text)
    if rescue.count:
        view.say(6, f"{number_text(rescue.count)} caracteres ne sont pas en UTF-8 : lus comme du Windows-1252")
    if code != "utf-16" and "\ufffd" in head and "�".encode() not in sample:
        view.say(6, "des caracteres ne se lisent pas dans cet encodage")
    view.finish()


def load_json(file, path, size, start):
    if size > 300_000_000:
        sys.exit(f"{path.name} : JSON de {size_text(size)}, trop gros pour etre lu d'un coup. Le convertir en un objet par ligne (jq -c '.[]').")
    try:
        return json.load(file)
    except (ValueError, RecursionError) as exc:
        file.seek(0)
        if path.suffix.lower() in (".json", ".geojson"):
            print(f"JSON casse : {exc}. Lu comme du texte.")
        return None


if __name__ == "__main__":
    main()
