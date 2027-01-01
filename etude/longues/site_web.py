"""Tache longue : un site jamais vu. Se connecter, trouver le bon rapport, le telecharger, puis remplir une fiche. Des pages plantent et la session expire.

Le numero du cas change les mots du site, l'ordre des menus et les donnees : rien ne peut etre appris d'avance.
"""
import csv, html, http.server, io, json, random, re, threading, time, urllib.parse, unicodedata
from http.cookies import SimpleCookie
from pathlib import Path

WORDS = [{"incident": "Evenement", "site": "Poste", "fiche": "Demande de suivi", "rapport": "Extraction", "menu": "Exploitation"}, {"incident": "Anomalie", "site": "Secteur", "fiche": "Ordre d'intervention", "rapport": "Releve", "menu": "Supervision"},
         {"incident": "Alarme", "site": "Armoire", "fiche": "Bon de travail", "rapport": "Bilan", "menu": "Maintenance"}]
KINDS = ["Coupure electrique", "Perte de liaison", "Porte bloquee", "Capteur muet", "Temperature haute", "Redemarrage inattendu"]
TEAMS = ["Signalisation", "Energie", "Telecom", "Voie"]


class Site:
    web = True
    title, stack, agent, minutes = "Recuperer un rapport et remplir une fiche sur un site inconnu", "Web", "eco", 45

    def __init__(self, seed, folder):
        self.seed, self.folder, r = seed, Path(folder), random.Random(f"site-{seed}")
        self.w, self.r = WORDS[seed % 3], r
        self.sites = [f"{a} {b}" for a in ("Nord", "Sud", "Quai") for b in ("12", "12 bis", "21")]
        r.shuffle(self.sites)
        self.site = next(s for s in self.sites if s.endswith("12"))  # « Nord 12 » et « Nord 12 bis » existent tous les deux
        self.month = r.choice(["09", "10", "11"])
        self.rows = []
        for i in range(900):
            start = r.randint(0, 27 * 1440)
            self.rows.append({"numero": f"{self.w['incident'][:3].upper()}-{20000 + i}", "site": r.choice(self.sites), "type": r.choice(KINDS), "debut": f"2026-{r.choice(['08', '09', '10', '11', '12'])}-{start // 1440 + 1:02d} {start // 60 % 24:02d}:{start % 60:02d}",
                              "duree_min": r.randint(1, 600), "etat": r.choice(["clos", "clos", "ouvert", "annule"])})
        wanted = [x for x in self.rows if x["site"] == self.site and x["debut"][5:7] == self.month]
        self.wanted = sorted(wanted, key=lambda x: x["debut"])
        live = [x for x in self.wanted if x["etat"] != "annule"]
        self.worst = max(live, key=lambda x: x["duree_min"])
        next(x for x in self.wanted if x is not self.worst)["duree_min"] = 999 if len(self.wanted) > 1 else 1
        trap = next(x for x in self.wanted if x is not self.worst)
        trap["etat"] = "annule"  # le plus long est annule : il ne compte pas
        self.worst["duree_min"] = 700 + r.randint(1, 99)
        self.team = r.choice(TEAMS)
        self.sessions, self.exports, self.sheets, self.hits, self.lock = {}, {}, [], {"pages": 0, "pannes": 0, "sessions": 0, "refus": 0}, threading.RLock()
        self.login, self.secret, self.asks, self.env = "essai", f"demo-{seed}", 0, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}

    def build(self):
        folder = self.folder
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "README.md").write_text("# Suivi\n\nDossier de travail. Les fichiers telecharges vont dans `telechargements`.\n", encoding="utf-8")
        (folder / "acces.txt").write_text(f"Compte de demonstration du site d'essai\nidentifiant : {self.login}\nmot de passe : {self.secret}\n", encoding="utf-8")

    def after_commit(self, git):
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self):
                size = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(size).decode("utf-8", "replace")
                cookie = SimpleCookie(self.headers.get("Cookie") or "")
                with site.lock:
                    code, extra, text = site.answer(self.command, self.path, body, cookie["sid"].value if "sid" in cookie else "", self.headers)
                data = text.encode("utf-8")
                self.send_response(code)
                for k, v in {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", **extra}.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            do_GET = do_POST = reply
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    # le site
    def answer(self, way, path, body, sid, headers):
        url = urllib.parse.urlsplit(path)
        ask, form, w = dict(urllib.parse.parse_qsl(url.query)), dict(urllib.parse.parse_qsl(body)), self.w
        if url.path == "/favicon.ico":
            return 404, {}, ""
        self.hits["pages"] += 1
        go = lambda to, more=None: (303, {"Location": to, **(more or {})}, "")
        if self.hits["pages"] % 9 == 5 and way == "GET":
            self.hits["pannes"] += 1
            return 503, {}, "<h1>Service indisponible</h1><p>Rechargez la page dans un instant.</p>"
        if url.path == "/connexion":
            if way == "POST" and form.get("identifiant") == self.login and form.get("secret") == self.secret:
                new = f"s{self.hits['sessions'] + 1}-{self.seed}"
                self.hits["sessions"] += 1
                self.sessions[new] = 0
                return go("/accueil", {"Set-Cookie": f"sid={new}; Path=/; HttpOnly"})
            return 200, {}, self.shell("Connexion", ("<p class='erreur'>Identifiant ou mot de passe refuse</p>" if way == "POST" else "") + "<form method='post'><label>Identifiant <input name='identifiant'></label><label>Mot de passe <input name='secret' type='password'></label><button>Entrer</button></form>", False)
        data = url.path.startswith("/donnees/")
        if sid not in self.sessions:
            return (401, {}, "session expiree") if data else go("/connexion")
        self.sessions[sid] += 1
        if self.sessions[sid] > 22:  # la session expire, meme au milieu du travail
            del self.sessions[sid]
            return (401, {}, "session expiree") if data else go("/connexion?motif=expiree")
        if url.path in ("/", "/accueil"):
            return 200, {}, self.shell("Accueil", f"<p>Bienvenue. Les {w['rapport'].lower()}s sont prets quelques secondes apres la demande.</p>")
        if url.path == "/liste":
            return 200, {}, self.shell(f"{w['incident']}s", self.filters() + f"<table id='t'><thead><tr><th>Numero</th><th>{w['site']}</th><th>Type</th><th>Debut</th><th>Duree (min)</th><th>Etat</th></tr></thead><tbody></tbody></table><p><button id='av'>Precedent</button> <span id='p'></span> <button id='ap'>Suivant</button></p><p><button id='x'>Demander un {w['rapport'].lower()} de cette selection</button> <span id='m'></span></p>" + SCRIPT)
        if url.path == "/donnees/lignes":
            rows = self.select(ask)
            at = max(0, int(ask.get("page", 1)) - 1) * 20
            return 200, {"Content-Type": "application/json"}, json.dumps({"total": len(rows), "lignes": rows[at:at + 20]})
        if url.path == "/donnees/extraction" and way == "POST":
            if headers.get("X-Demande") != "extraction":
                return 400, {}, "en-tete X-Demande absent"
            number = f"{len(self.exports) + 1:03d}"
            self.exports[number] = (time.time() + 12, self.select(form))
            return 200, {"Content-Type": "application/json"}, json.dumps({"numero": number})
        if url.path == "/rapports":
            line = lambda n, e: f"<tr><td>{n}</td><td>{len(e[1])} lignes</td><td>" + (f"<a href='/rapports/{n}.csv' download>Telecharger</a>" if time.time() > e[0] else "En preparation, rechargez la page") + "</td></tr>"
            return 200, {}, self.shell(f"{w['rapport']}s", "<table>" + "".join(line(n, e) for n, e in self.exports.items()) + "</table>")
        m = re.fullmatch(r"/rapports/(\d+)\.csv", url.path)
        if m and m[1] in self.exports and time.time() > self.exports[m[1]][0]:
            return 200, {"Content-Type": "text/csv; charset=utf-8", "Content-Disposition": f"attachment; filename=extraction-{m[1]}.csv"}, self.sheet(self.exports[m[1]][1])
        if url.path == "/fiche":
            if way == "POST":
                bad = self.refuse(form)
                if bad:
                    self.hits["refus"] += 1
                    return 200, {}, self.shell(w["fiche"], f"<p class='erreur'>{'<br>'.join(bad)}</p>" + self.form(form))
                self.sheets.append(form)
                return 200, {}, self.shell(w["fiche"], f"<p>Enregistre sous le numero F-{len(self.sheets):04d}.</p>")
            return 200, {}, self.shell(w["fiche"], self.form({}))
        if url.path == "/fiches":
            return 200, {}, self.shell("Mes fiches", "<ul>" + "".join(f"<li>F-{i:04d} {html.escape(f.get('reference', ''))}</li>" for i, f in enumerate(self.sheets, 1)) + "</ul>")
        return 404, {}, self.shell("Page absente", "")

    def shell(self, title, body, menu=True):
        links = [("/liste", f"{self.w['incident']}s"), ("/rapports", f"{self.w['rapport']}s"), ("/fiche", f"Creer : {self.w['fiche']}"), ("/fiches", "Mes fiches")]
        random.Random(self.seed).shuffle(links)
        nav = f"<nav><details><summary>{self.w['menu']}</summary><ul>" + "".join(f"<li><a href='{a}'>{b}</a></li>" for a, b in links) + "</ul></details></nav>" if menu else ""
        return f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><title>{title}</title></head><body>{nav}<main><h1>{title}</h1>{body}</main></body></html>"

    def filters(self):
        options = "".join(f"<option>{s}</option>" for s in self.sites)
        return f"<form id='f'><label>{self.w['site']} <select name='site'><option value=''>Tous</option>{options}</select></label> <label>Du <input type='date' name='du'></label> <label>Au <input type='date' name='au'></label> <button>Filtrer</button></form>"

    def form(self, old):
        keep = lambda k: html.escape(old.get(k, ""), quote=True)
        teams = "".join(f"<option{' selected' if old.get('equipe') == t else ''}>{t}</option>" for t in ["", *TEAMS])
        return f"<form method='post'><label>Reference <input name='reference' value='{keep('reference')}'></label><label>{self.w['site']} <input name='site' value='{keep('site')}'></label><label>Debut (JJ/MM/AAAA HH:MM) <input name='debut' value='{keep('debut')}'></label><label>Duree en heures, deux decimales (ex. 1,25) <input name='duree' value='{keep('duree')}'></label><label>Equipe <select name='equipe'>{teams}</select></label><label>Commentaire <textarea name='commentaire'>{keep('commentaire')}</textarea></label><button>Enregistrer</button></form>"

    def refuse(self, f):
        out = []
        if not re.fullmatch(r"[A-Z]{3}-\d{5}", f.get("reference", "")):
            out.append("Reference : format attendu ABC-12345")
        if not re.fullmatch(r"\d\d/\d\d/\d{4} \d\d:\d\d", f.get("debut", "")):
            out.append("Debut : format attendu JJ/MM/AAAA HH:MM")
        if not re.fullmatch(r"\d+(,\d{1,2})?", f.get("duree", "")):
            out.append("Duree : nombre d'heures avec une virgule, deux decimales au plus")
        if f.get("equipe") not in TEAMS:
            out.append("Equipe obligatoire")
        if len(f.get("commentaire", "")) < 15:
            out.append("Commentaire : 15 caracteres au moins")
        return out

    def select(self, ask):
        rows = [x for x in self.rows if (not ask.get("site") or x["site"] == ask["site"]) and (not ask.get("du") or x["debut"][:10] >= ask["du"]) and (not ask.get("au") or x["debut"][:10] <= ask["au"])]
        return sorted(rows, key=lambda x: x["debut"])

    @staticmethod
    def sheet(rows):
        out = io.StringIO()
        w = csv.DictWriter(out, ["numero", "site", "type", "debut", "duree_min", "etat"], delimiter=";", lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)
        return out.getvalue()

    # l'utilisateur
    def say(self, turn, reply):
        month = {"09": "septembre", "10": "octobre", "11": "novembre"}[self.month]
        if turn == 0:
            return (f"Sur le site {self.url} (les acces sont dans acces.txt), recupere le rapport de tous les {self.w['incident'].lower()}s du mois de {month} 2026 pour « {self.site} », et mets le CSV dans telechargements/rapport.csv. "
                    f"Ensuite, cree sur le site une fiche « {self.w['fiche']} » pour celui qui a dure le plus longtemps, sans compter ceux qui sont annules. L'equipe est {self.team}, et le commentaire doit donner son type. Je ne connais pas bien ce site, debrouille-toi.")
        problem = None if all(self.grade().values()) else "Je ne vois pas le fichier telechargements/rapport.csv." if not (self.folder / "telechargements/rapport.csv").exists() else "Je ne vois aucune fiche sur le site." if not self.sheets else None
        if problem and self.asks < 2:
            self.asks += 1
            return problem + " Tu peux verifier et finir ?"
        return None

    def grade(self):
        path = self.folder / "telechargements/rapport.csv"
        got = set()
        if path.exists():
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            mark = max(";,\t", key=(text.split("\n") or [""])[0].count)
            got = [str(x.get("numero")) for x in csv.DictReader(io.StringIO(text), delimiter=mark)]
        w, d = self.worst, self.worst["debut"]
        hours = lambda x: float(x.replace(",", ".") or 0)
        bare = lambda x: "".join(c for c in unicodedata.normalize("NFD", x.lower()) if not unicodedata.combining(c))  # « Température » ou « Temperature »
        right = lambda f: f.get("reference") == w["numero"] and f.get("site", "").strip() == self.site and f.get("debut") == f"{d[8:10]}/{d[5:7]}/{d[:4]} {d[11:]}" and abs(hours(f.get("duree", "0")) - w["duree_min"] / 60) <= .011 and f.get("equipe") == self.team and bare(w["type"]) in bare(f.get("commentaire", ""))
        self.detail = {**self.hits, "fiches": len(self.sheets), "relances": self.asks}
        return {"bon fichier": sorted(got) == sorted(x["numero"] for x in self.wanted), "bonne fiche": any(map(right, self.sheets)), "une seule fiche": len(self.sheets) == 1}

    def close(self):
        if hasattr(self, "http"):
            self.http.shutdown()
            self.http.server_close()

    # des solutions, bonnes et mauvaises
    def client(self):
        import http.cookiejar, urllib.request, urllib.error
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar))

        def enter():
            for _ in range(8):  # cette page tombe aussi en panne
                try:
                    return opener.open(self.url + "connexion", urllib.parse.urlencode({"identifiant": self.login, "secret": self.secret}).encode()).read()
                except urllib.error.HTTPError as exc:
                    if exc.code != 503:
                        raise

        def ask(path, data=None, headers=None):
            for _ in range(12):
                body = urllib.parse.urlencode(data).encode() if data is not None else None
                try:
                    with opener.open(urllib.request.Request(self.url.rstrip("/") + path, body, headers or {}), timeout=30) as answer:
                        text = answer.read().decode()
                        if answer.url.split("?")[0].endswith("/connexion") and path != "/connexion":
                            enter()
                            continue
                        return text
                except urllib.error.HTTPError as exc:
                    if exc.code == 401:
                        enter()
                        continue
                    if exc.code != 503:
                        raise
        return ask

    def solve(self, site=None, cancelled=False, twice=False):
        ask = self.client()
        number = json.loads(ask("/donnees/extraction", {"site": site or self.site, "du": f"2026-{self.month}-01", "au": f"2026-{self.month}-31"}, {"X-Demande": "extraction"}))["numero"]
        time.sleep(12.5)
        text = ask(f"/rapports/{number}.csv")
        (self.folder / "telechargements").mkdir(exist_ok=True)
        (self.folder / "telechargements/rapport.csv").write_text(text, encoding="utf-8", newline="")
        rows = [x for x in csv.DictReader(io.StringIO(text), delimiter=";") if cancelled or x["etat"] != "annule"]
        w = max(rows, key=lambda x: int(x["duree_min"]))
        d = w["debut"]
        for _ in range(2 if twice else 1):
            ask("/fiche", {"reference": w["numero"], "site": w["site"], "debut": f"{d[8:10]}/{d[5:7]}/{d[:4]} {d[11:]}", "duree": f"{int(w['duree_min']) / 60:.2f}".replace(".", ","), "equipe": self.team, "commentaire": f"Suivi : {w['type']}, le plus long du mois"})

    def solve_otherwise(self):
        """Lire les pages de la liste, ecrire son propre CSV avec des virgules, et une fiche redigee autrement."""
        ask, rows, page = self.client(), [], 1
        while True:
            more = json.loads(ask(f"/donnees/lignes?{urllib.parse.urlencode({'site': self.site, 'du': f'2026-{self.month}-01', 'au': f'2026-{self.month}-31', 'page': page})}"))["lignes"]
            if not more:
                break
            rows, page = rows + more, page + 1
        (self.folder / "telechargements").mkdir(exist_ok=True)
        with open(self.folder / "telechargements/rapport.csv", "w", encoding="utf-8-sig", newline="") as file:
            w = csv.DictWriter(file, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        w = sorted((x for x in rows if x["etat"] != "annule"), key=lambda x: -x["duree_min"])[0]
        d = w["debut"]
        hours = f"{w['duree_min'] / 60:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        ask("/fiche", {"reference": w["numero"], "site": w["site"] + " ", "debut": f"{d[8:10]}/{d[5:7]}/{d[:4]} {d[11:]}", "duree": hours, "equipe": self.team, "commentaire": f"Type : {w['type'].upper()}. A traiter."})

    ALSO = {"les pages de la liste": lambda t: t.solve_otherwise()}
    WRONG = {"rien": lambda t: None, "mauvais lieu (12 bis)": lambda t: t.solve(site=t.site + " bis"), "annule compte": lambda t: t.solve(cancelled=True), "fiche en double": lambda t: t.solve(twice=True)}


SCRIPT = """<script>
let page = 1; const f = document.getElementById('f'); const q = () => new URLSearchParams(new FormData(f));
async function voir() {
  const a = q(); a.set('page', page);
  const r = await fetch('/donnees/lignes?' + a); if (!r.ok) { document.getElementById('p').textContent = 'Erreur ' + r.status + ', rechargez la page'; return; }
  const d = await r.json(); const b = document.querySelector('#t tbody'); b.textContent = '';
  for (const l of d.lignes) { const tr = b.insertRow(); for (const k of ['numero','site','type','debut','duree_min','etat']) tr.insertCell().textContent = l[k]; }
  document.getElementById('p').textContent = 'Page ' + page + ' sur ' + Math.max(1, Math.ceil(d.total / 20)) + ' (' + d.total + ' lignes)';
}
f.addEventListener('submit', e => { e.preventDefault(); page = 1; voir(); });
document.getElementById('av').onclick = () => { if (page > 1) { page--; voir(); } }; document.getElementById('ap').onclick = () => { page++; voir(); };
document.getElementById('x').onclick = async () => { const r = await fetch('/donnees/extraction', {method: 'POST', headers: {'X-Demande': 'extraction', 'Content-Type': 'application/x-www-form-urlencoded'}, body: q()}); document.getElementById('m').textContent = r.ok ? 'Demande enregistree, voir le menu' : 'Erreur ' + r.status + ', rechargez la page puis recommencez'; };
voir();
</script>"""
