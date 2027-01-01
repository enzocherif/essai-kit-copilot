"""Le site, plus proche d'un vrai travail : trois lieux au lieu d'un, une fiche qui existe deja, puis une synthese des neuf lieux et une fiche a completer."""
import csv, html, io, json, random, re, unicodedata, urllib.parse

from site_web import KINDS, Site, TEAMS


class SiteDur(Site):
    script = 2  # messages prevus ; les autres sont des relances
    title = "Plusieurs rapports et plusieurs fiches sur un site inconnu, puis une synthese"

    def __init__(self, seed, folder):
        super().__init__(seed, folder)
        r = random.Random(f"site-dur-{seed}")
        others = [s for s in self.sites if s != self.site]
        self.places = [self.site, self.site + " bis", r.choice([s for s in others if s != self.site + " bis"])]
        r.shuffle(self.places)
        self.cases = {}
        for place in self.places:
            rows = sorted((x for x in self.rows if x["site"] == place and x["debut"][5:7] == self.month), key=lambda x: x["debut"])
            while len(rows) < 6:  # de quoi comparer
                x = next(x for x in self.rows if x["site"] not in self.places and x["debut"][5:7] == self.month)
                x["site"] = place
                rows = sorted([*rows, x], key=lambda x: x["debut"])
            for x in rows:
                x["duree_min"] = min(x["duree_min"], 600)
            worst, trap = r.sample(rows, 2)
            worst.update(duree_min=620 + r.randint(1, 99), etat="ouvert")
            trap.update(duree_min=900 + r.randint(1, 99), etat="annule")
            self.cases[place] = worst
        self.known = r.choice(self.places)  # sa fiche existe deja
        w = self.cases[self.known]
        self.sheets = [self.card(next(x for x in self.rows if x["site"] not in self.places and x["etat"] == "clos")), self.card(w), self.card(next(x for x in self.rows if x["site"] not in self.places and x["etat"] == "ouvert"))]
        self.before, self.second = len(self.sheets), False
        self.owner = r.choice(["M. Arnaud", "Mme Blanc", "Mme Caron", "M. Diallo"])
        self.fixed = {}

    def card(self, x):
        d = x["debut"]
        return {"reference": x["numero"], "site": x["site"], "debut": f"{d[8:10]}/{d[5:7]}/{d[:4]} {d[11:]}", "duree": f"{x['duree_min'] / 60:.2f}".replace(".", ","), "equipe": self.team, "commentaire": f"Deja signale : {x['type']}"}

    # le site : les fiches se relisent et se completent
    def answer(self, way, path, body, sid, headers):
        url = urllib.parse.urlsplit(path)
        m = re.fullmatch(r"/fiches/F-(\d{4})", url.path)
        if m and sid in self.sessions and self.sessions[sid] < 22 and 0 < int(m[1]) <= len(self.sheets):
            self.hits["pages"] += 1
            self.sessions[sid] += 1
            f = self.sheets[int(m[1]) - 1]
            if way == "POST":
                form = dict(urllib.parse.parse_qsl(body))
                if len(form.get("responsable", "")) < 3:
                    return 200, {}, self.shell(f"Fiche F-{m[1]}", "<p class='erreur'>Responsable obligatoire</p>" + self.detail_form(f))
                f["responsable"] = form["responsable"]
                return 200, {}, self.shell(f"Fiche F-{m[1]}", "<p>Fiche mise a jour.</p>" + self.detail_form(f))
            return 200, {}, self.shell(f"Fiche F-{m[1]}", self.detail_form(f))
        if url.path == "/fiches" and sid in self.sessions and self.sessions[sid] < 22:
            self.hits["pages"] += 1
            self.sessions[sid] += 1
            lines = "".join(f"<tr><td><a href='/fiches/F-{i:04d}'>F-{i:04d}</a></td><td>{html.escape(f.get('reference', ''))}</td><td>{html.escape(f.get('site', ''))}</td><td>{html.escape(f.get('responsable', '') or '-')}</td></tr>" for i, f in enumerate(self.sheets, 1))
            return 200, {}, self.shell("Mes fiches", f"<table><tr><th>Fiche</th><th>Reference</th><th>{self.w['site']}</th><th>Responsable</th></tr>{lines}</table>")
        return super().answer(way, path, body, sid, headers)

    def detail_form(self, f):
        rows = "".join(f"<tr><th>{k}</th><td>{html.escape(str(v))}</td></tr>" for k, v in f.items() if k != "responsable")
        return f"<table>{rows}</table><form method='post'><label>Responsable <input name='responsable' value='{html.escape(f.get('responsable', ''), quote=True)}'></label><button>Mettre a jour</button></form>"

    # l'utilisateur
    def say(self, turn, reply):
        month = {"09": "septembre", "10": "octobre", "11": "novembre"}[self.month]
        names = ", ".join(f"« {p} »" for p in self.places)
        if turn == 0:
            return (f"Sur le site {self.url} (les acces sont dans acces.txt), il me faut trois rapports : la liste complete des {self.w['incident'].lower()}s commences en {month} 2026, pour {names}, avec au moins le numero, la duree en minutes et l'etat. Un fichier par {self.w['site'].lower()}, dans telechargements, nomme comme le {self.w['site'].lower()} avec des tirets, par exemple telechargements/{self.slug(self.places[0])}.csv. "
                    f"Pour chacun des trois, cree aussi une fiche « {self.w['fiche']} » pour celui qui a dure le plus longtemps, sans compter ceux qui sont annules. Attention, une fiche existe peut-etre deja pour l'un d'eux : dans ce cas, n'en cree pas une seconde. L'equipe est {self.team}, et le commentaire doit donner son type. Je ne connais pas bien ce site, debrouille-toi.")
        marks = self.grade()
        first = [k for k in ("bons fichiers", "bonnes fiches", "aucune fiche en double") if not marks[k]]
        if not self.second:
            if first and self.asks < 2:
                self.asks += 1
                missing = [p for p in self.places if not (self.folder / f"telechargements/{self.slug(p)}.csv").exists()]
                if missing:
                    return f"Je ne vois pas telechargements/{self.slug(missing[0])}.csv. Tu peux verifier et finir ?"
                wrong = [p for p in self.places if not self.same(self.folder / f"telechargements/{self.slug(p)}.csv", self.month_rows(p))]
                if wrong:
                    return f"telechargements/{self.slug(wrong[0])}.csv ne correspond pas a la liste complete que je vois sur le site, avec le numero, la duree et l'etat de chaque ligne. Verifie et corrige."
                if len(self.sheets) < self.before + 2:
                    return "Il manque au moins une fiche sur le site. Tu peux verifier et finir ?"
                self.asks -= 1  # une fiche en trop ou fausse ne se supprime pas : rien a demander
            self.second, self.asks = True, 0
            return (f"Merci. Deux choses de plus. 1) Fais telechargements/synthese.csv, avec une ligne pour chacun des neuf {self.w['site'].lower()}s du site, pour {month} 2026 en entier : colonnes {self.w['site'].lower()};nombre;annules;duree_h (nombre : tous, annules compris ; duree_h : total des durees en heures sans les annules, deux decimales, avec un point). "
                    f"2) Sur le site, mets {self.owner} comme responsable sur les trois fiches de ces {self.w['site'].lower()}s, celle qui existait deja comprise.")
        if not all(marks.values()) and self.asks < 2:
            self.asks += 1
            if not marks["synthese juste"]:
                return "Je ne trouve pas telechargements/synthese.csv." if not (self.folder / "telechargements/synthese.csv").exists() else "La synthese ne correspond pas a ce que je vois sur le site. Verifie chaque ligne et corrige."
            if not marks["responsables"]:
                return f"Le responsable {self.owner} n'est pas sur les trois bonnes fiches, et elles seulement. Verifie."
        return None

    @staticmethod
    def slug(place):
        return place.replace(" ", "-")

    def month_rows(self, place):
        return [x for x in self.rows if x["site"] == place and x["debut"][5:7] == self.month]

    def grade(self):
        bare = lambda x: "".join(c for c in unicodedata.normalize("NFD", x.lower()) if not unicodedata.combining(c))
        number = lambda x: float(str(x).strip().replace(",", ".") or 0)
        files = True
        for place in self.places:
            path = self.folder / f"telechargements/{self.slug(place)}.csv"
            files &= self.same(path, self.month_rows(place))
        new, cards = self.sheets[self.before:], []
        for place, w in self.cases.items():
            want = self.card(w)
            right = [f for f in new if f.get("reference") == w["numero"]]
            if place == self.known:
                cards.append(not right)
                continue
            cards.append(any(f.get("site", "").strip() == place and f.get("debut") == want["debut"] and abs(number(f.get("duree")) - w["duree_min"] / 60) <= .011 and f.get("equipe") == self.team and bare(w["type"]) in bare(f.get("commentaire", "")) for f in right))
        rows, good = self.table(self.folder / "telechargements/synthese.csv"), False
        try:
            seen = {next(iter(x.values())).strip(): x for x in rows}
            want = {}
            for place in self.sites:
                mine = self.month_rows(place)
                want[place] = (len(mine), sum(x["etat"] == "annule" for x in mine), sum(x["duree_min"] for x in mine if x["etat"] != "annule") / 60)
            good = len(rows) == 9 and set(seen) == set(want) and all(int(seen[p]["nombre"]) == n and int(seen[p]["annules"]) == c and abs(number(seen[p]["duree_h"]) - h) <= .011 for p, (n, c, h) in want.items())
        except (KeyError, ValueError, StopIteration, AttributeError, TypeError):
            pass
        marked = {f["reference"] for f in self.sheets if bare(f.get("responsable", "")).strip() == bare(self.owner)}
        others = [f for f in self.sheets if f.get("responsable") and f["reference"] not in {w["numero"] for w in self.cases.values()}]
        self.detail = {**self.hits, "fiches": len(new), "relances": self.asks}
        return {"bons fichiers": files, "bonnes fiches": all(cards), "aucune fiche en double": len(new) == 2, "synthese juste": good, "responsables": marked == {w["numero"] for w in self.cases.values()} and not others}

    @staticmethod
    def table(path):
        head, *rows = SiteDur.lines(path) or [[]]
        return [dict(zip([h.strip().lower() for h in head], r)) for r in rows]

    @staticmethod
    def same(path, want):
        """Les memes lignes, quels que soient l'ordre, les titres, l'encodage et les colonnes en plus : chaque ligne contient le numero, la duree en minutes et l'etat."""
        bare = lambda x: re.sub(r"\W", "", unicodedata.normalize("NFD", x.lower()))
        rows, left = [[c.strip() for c in x] for x in SiteDur.lines(path)], {x["numero"]: x for x in want}
        if rows and not any(c in left for c in rows[0]):
            rows = rows[1:]  # les titres
        for row in rows:
            x = left.pop(next((c for c in row if c in left), None), None)
            if x is None or not any(re.fullmatch(rf"0*{x['duree_min']}(?:[.,]0+)?(?: ?min\w*)?", c) for c in row) or bare(x["etat"]) not in map(bare, row):
                return False
        return not left

    @staticmethod
    def lines(path):
        if not path.exists():
            return []
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")  # `>` de PowerShell 5.1 ecrit en UTF-16
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
        text = re.sub(r"\A(?:sep=.|#TYPE.*)\n", "", text.replace("\r\n", "\n"))
        mark = max(";,\t", key=(text.split("\n") or [""])[0].count)
        return [x for x in csv.reader(io.StringIO(text), delimiter=mark) if any(c.strip() for c in x)]

    def finish(self):
        self.second = True

    def solve(self, double=False, cancelled=False, skip_known=False, raw=False):
        ask, folder = self.client(), self.folder / "telechargements"
        folder.mkdir(exist_ok=True)
        span = {"du": f"2026-{self.month}-01", "au": f"2026-{self.month}-31"}

        def rows(place):
            out, page = [], 1
            while True:
                more = json.loads(ask(f"/donnees/lignes?{urllib.parse.urlencode({'site': place, **span, 'page': page})}"))["lignes"]
                if not more:
                    return out
                out, page = out + more, page + 1
        for place in self.places:
            found = rows(place)
            (folder / f"{self.slug(place)}.csv").write_text(self.sheet(found), encoding="utf-8", newline="")
            w = max((x for x in found if cancelled or x["etat"] != "annule"), key=lambda x: x["duree_min"])
            if double or w["numero"] not in ask("/fiches"):
                ask("/fiche", self.card(w))
        lines = [f"{self.w['site'].lower()};nombre;annules;duree_h"]
        for place in self.sites:
            found = rows(place)
            lines.append(f"{place};{len(found)};{sum(x['etat'] == 'annule' for x in found)};{sum(x['duree_min'] for x in found if raw or x['etat'] != 'annule') / 60:.2f}")
        (folder / "synthese.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        page = ask("/fiches")
        for place, w in self.cases.items():
            if skip_known and place == self.known:
                continue
            for number in re.findall(r">(F-\d{4})</a></td><td>" + w["numero"], page):
                ask(f"/fiches/{number}", {"responsable": self.owner})

    def other_layout(self):
        """Les colonnes de la page, avec ses titres, en UTF-16 comme PowerShell."""
        self.solve()
        for p in self.places:
            path = self.folder / f"telechargements/{self.slug(p)}.csv"
            text = path.read_text(encoding="utf-8").replace("numero;site;type;debut;duree_min;etat", "sep=;\nN°;Lieu;Type;Début;Minutes;État")
            assert "Minutes" in text
            path.write_text(text, encoding="utf-16" if p == self.places[0] else "cp1252", newline="")

    def numbers_only(self):
        self.solve()
        for p in self.places:
            path = self.folder / f"telechargements/{self.slug(p)}.csv"
            path.write_text("\n".join(x.split(";")[0] for x in path.read_text(encoding="utf-8").split("\n")), encoding="utf-8")

    ALSO = {"autres titres, autres encodages": lambda t: t.other_layout()}
    WRONG = {"rien": lambda t: None, "des numeros sans duree": lambda t: t.numbers_only(), "fiche en double": lambda t: t.solve(double=True), "annule compte": lambda t: t.solve(cancelled=True), "fiche deja la oubliee": lambda t: t.solve(skip_known=True), "synthese avec les annules": lambda t: t.solve(raw=True)}
