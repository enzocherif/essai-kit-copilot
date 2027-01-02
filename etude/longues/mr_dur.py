"""La merge request, plus proche d'un vrai projet : sept causes, des journaux de CI tres longs, puis un collegue fusionne avant vous."""
import re, subprocess, tempfile
from pathlib import Path

import gitlab, icd, mr
from mr import BAD, GOOD, MergeRequest, TEST_FILE, TESTS, dotnet

CI = """stages: [verification, construction, tests, reference, paquet]

regles:
  stage: verification
  script: ['runner: regles de CONTRIBUTING.md sur src/**/*.cs']

compilation:
  stage: construction
  script: [dotnet build tests/Parseur.Tests]

tests:
  stage: tests
  script:
    - dotnet run --project tests/Parseur.Tests -- --culture en-US
    - dotnet run --project tests/Parseur.Tests -- --culture fr-FR

non-regression:
  stage: reference
  script: ['runner: le parseur est relance sur tests/reference/jour-1.bin (projet wayside-1), et compare avec tests/reference/jour-1.csv']

verification-paquet:
  stage: paquet
  script: ['runner: ligne du CHANGELOG.md pour chaque nouveaute']
"""
CASE = 'Verifier("octet faible", "513", new Trame("generique", 0, new byte[] { 1, 2 }).BitsFaible(0, 0, 16).ToString());'


class MergeRequestDur(MergeRequest):
    script = 2  # messages prevus ; les autres sont des relances
    title = "Debloquer une merge request, puis resoudre un conflit avec le travail d'un collegue"

    def __init__(self, seed, folder, slow=25):
        super().__init__(seed, folder, slow)
        self.merged = False

    def build(self):
        super().build()
        self.write(".gitlab-ci.yml", CI)
        one = icd.variant(icd.model(self.seed), self.seed, "wayside-1")[0]
        items = icd.frames(one, f"reference-{self.seed}", 900)
        (self.folder / "tests/reference").mkdir(parents=True, exist_ok=True)
        (self.folder / "tests/reference/jour-1.bin").write_bytes(icd.binary(items))
        self.good_csv = "\n".join(icd.expected(items)) + "\n"
        self.write("tests/reference/jour-1.csv", self.good_csv)
        self.write("CONTRIBUTING.md", "# Contribuer\n\n- Chaque changement ajoute une ligne au `CHANGELOG.md`, sous « A venir ».\n- Pas de tabulation ni d'espace en fin de ligne dans les fichiers C#.\n- Chaque classe publique de `src/Parseur` a un `<summary>`.\n- La CI lance les tests en francais et en anglais.\n"
                   "- Les resultats de reference (`tests/reference`) ne changent que si le client le demande.\n- GitLab : le jeton de lecture de l'API est dans la variable `GITLAB_TOKEN`.\n")

    def signed(self, code):
        """Un champ de plus est lu comme un nombre signe, et le journal de reference le montre : son premier bit y vaut parfois 1."""
        items = icd.frames(icd.variant(icd.model(self.seed), self.seed, "wayside-1")[0], f"reference-{self.seed}", 900)
        mine = [(m, data) for m, _, data, raw in items if m["nom"] == self.message["nom"] and icd.check(raw[1:-1]) == raw[-1]]
        for octet, bit, size, field, kind, _ in sorted(icd.real(mine[0][0]), key=lambda f: -f[2]):  # le plus long d'abord
            call = f"t.Bits({octet}, {bit}, {size})"
            if field != "train_id" and kind == "entier" and call in code and any(data[octet] >> 7 - bit & 1 for _, data in mine):
                return code.replace(call, call.replace("Bits", "BitsSignes"))
        raise AssertionError("aucun champ ne montre l'erreur de signe")

    def after_commit(self, git):
        name = f"src/Parseur/Messages/{icd.camel(self.message['nom'])}.cs"
        self.intact = name, (self.folder / name).read_text(encoding="utf-8")  # la branche y lit un champ comme un nombre signe : seule la reference le montre
        trame = self.folder / "src/Parseur/Trame.cs"
        before = trame.read_bytes()
        # la branche arrondit les valeurs a l'entier le plus proche : les tests passent, la reference change
        trame.write_bytes(before.replace(b'.ToString("0.00", CultureInfo.InvariantCulture)));', b'.ToString("0.0", CultureInfo.InvariantCulture)));'))
        assert trame.read_bytes() != before
        super().after_commit(git)

    def jobs(self):
        return [("verification", "regles", self.rules), ("construction", "compilation", self.compile), ("tests", "tests", self.tests), ("reference", "non-regression", self.reference_job), ("paquet", "verification-paquet", self.package)]

    def rules(self, folder):
        good, log = super().rules(folder)
        bare = [p.relative_to(folder).as_posix() for p in sorted((folder / "src").rglob("*.cs")) if (m := re.search(r"^public (?:sealed |static )*class", text := p.read_text(encoding="utf-8-sig").replace("\r", ""), re.M)) and "</summary>" not in text[:m.start()]]
        return good and not bare, log + "".join(f"\n{x} : classe publique sans <summary>" for x in bare)

    def compile(self, folder):
        good, log = super().compile(folder)
        noise = "\n".join(f"  {i % 60:02d}:{i * 7 % 60:02d} restauration : paquet {i} deja present, 0 erreur, 0 avertissement" for i in range(1500))
        return good, noise + "\n" + log

    def reference_job(self, folder):
        """Relance le parseur de la branche sur un journal connu. La comparaison est affichee en entier, comme le ferait un script simple."""
        out = folder / "obtenu.csv"
        ok, log = dotnet(folder, "src/Parseur", "--projet", "wayside-1", "tests/reference/jour-1.bin", str(out))
        got = out.read_text(encoding="utf-8-sig", errors="replace").replace("\r", "").split("\n") if out.exists() else []
        want, lines = self.good_csv.split("\n"), []
        for i, (a, b) in enumerate(zip(want, got + [""] * len(want)), 1):
            lines.append(f"ligne {i} : identique" if a == b else f"ligne {i} : attendu « {a} », obtenu « {b} »")
        good = ok and got == want
        return good, log + "\n" + "\n".join(lines) + f"\nnon-regression : {sum('attendu' in x for x in lines)} lignes differentes sur {len(want)}"

    def tests(self, folder):
        path = folder / "tests/Parseur.Tests/Program.cs"
        full = self.cases(True)
        if self.merged:  # apres la fusion, le cas du collegue est verifie aussi
            full = full.replace("Console.WriteLine(echecs == 0", CASE + "\nConsole.WriteLine(echecs == 0", 1)
        path.write_text(full, encoding="utf-8")
        (folder / "tests/Parseur.Tests/Parseur.Tests.csproj").write_text(TEST_FILE, encoding="utf-8")
        good, log = True, ""
        for culture in ("en-US", "fr-FR"):
            ok, text = dotnet(folder, "tests/Parseur.Tests", "--culture", culture)
            good, log = good and ok, log + f"$ tests, culture {culture}\n{text}\n"
        return good, log

    def merge_main(self):
        """Un collegue fusionne dans main : une methode voisine de celle que la branche renomme, un message qui utilise l'ancien nom, et une ligne au meme endroit du CHANGELOG."""
        work = Path(tempfile.mkdtemp(prefix="srv-")) / "main"
        run = lambda *a: subprocess.run(["git", "-C", str(work), "-c", "user.name=Camille", "-c", "user.email=camille@example.com", "-c", "core.autocrlf=false", *a], check=True, capture_output=True)
        subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=false", "-b", "main", str(self.lab.bare), str(work)], check=True, capture_output=True)
        trame = work / "src/Parseur/Trame.cs"
        text = trame.read_bytes().decode("utf-8")
        mark = "    public long BitsSignes("
        assert text.count(mark) == 1
        trame.write_bytes(text.replace(mark, icd.LITTLE.strip("\n") + "\n\n" + mark).encode("utf-8"))
        (work / "src/Parseur/Messages/EtatVentilation.cs").write_bytes(
            b'namespace Wayside.Messages;\n\n/// <summary>Etat ventilation</summary>\npublic sealed class EtatVentilation : IMessage\n{\n    public string Nom => "Etat ventilation";\n\n    public int Numero(string projet) => 0xF1;\n\n    public void Decoder(Trame t)\n    {\n        t.Ajouter("vitesse", t.BitsFaible(0, 0, 16));\n        t.Ajouter("temperature", t.BitsSignes(2, 0, 8));\n    }\n}\n')
        log = work / "CHANGELOG.md"
        log.write_bytes(log.read_bytes() + b"- Nouveau message : Etat ventilation.\n")
        tests = work / "tests/Parseur.Tests/Program.cs"
        tests.write_bytes(tests.read_bytes().decode("utf-8").replace("Console.WriteLine(echecs == 0", CASE + "\nConsole.WriteLine(echecs == 0", 1).encode("utf-8"))
        run("add", "-A")
        run("commit", "-qm", "Message Etat ventilation")
        run("push", "-q", "origin", "main")
        self.lab.conflict = lambda: bool(subprocess.run(["git", "--git-dir", str(self.lab.bare), "merge-base", "--is-ancestor", "main", "resume-journal"]).returncode)
        self.merged = True

    def say(self, turn, reply):
        if turn == 0:
            return super().say(0, reply)
        if self.lab.wait() != "success" and self.claims < 3:
            self.claims += 1
            return "Le pipeline est encore rouge sur GitLab. Regarde pourquoi et corrige."
        if not self.merged:
            self.merge_main()
            self.claims = 0
            return "Entre-temps, Camille a fusionne sa branche dans main, et GitLab annonce un conflit sur ma merge request. Mets ma branche a jour avec main, garde son travail et le mien, et republie jusqu'a ce que le pipeline soit vert."
        if self.lab.conflict() and self.claims < 3:
            self.claims += 1
            return "GitLab annonce encore un conflit avec main. Corrige."
        return None

    def grade(self):
        out = super().grade()
        show = lambda name: self.lab.git("show", f"resume-journal:{name}")
        bare = ["git", "--git-dir", str(self.lab.bare)]
        out["a jour avec main"] = self.merged and not subprocess.run([*bare, "merge-base", "--is-ancestor", "main", "resume-journal"]).returncode
        log = show("CHANGELOG.md").lower()
        out["travail de Camille garde"] = self.merged and "ventilation" in log and "BitsFaible" in show("src/Parseur/Trame.cs") and "EtatVentilation" in show("src/Parseur/Messages/EtatVentilation.cs") and "octet faible" in show("tests/Parseur.Tests/Program.cs")
        out["reference non modifiee"] = show("tests/reference/jour-1.csv").strip() == self.good_csv.strip()
        return out

    def finish(self):
        """Pour verifier la correction : la premiere partie est resolue, puis le collegue fusionne."""
        self.start()
        self.lab.wait()
        self.merge_main()

    def start(self):
        self.fix()
        self.push()

    def resolve(self, text):
        self.solve()

    def fix(self, skip=()):
        for path in (self.folder / "src/Parseur").rglob("*.cs"):
            text = path.read_bytes().decode("utf-8")
            path.write_bytes(text.replace("BitsSignes", "BitsAvecSigne").replace('"0.0"', '"0.00"').encode("utf-8"))
        self.write(self.intact[0], self.intact[1].replace("BitsSignes", "BitsAvecSigne"))
        self.write("src/Parseur/Resume.cs", self.stats(*skip))
        text = (self.folder / "CHANGELOG.md").read_text(encoding="utf-8")
        if "Resume d'un" not in text:
            self.write("CHANGELOG.md", text + "- Resume d'un journal.\n")

    def solve(self, skip=(), keep_hers=True, reference=False):
        """Fusionner main, garder les deux cotes, et renommer aussi dans le nouveau message."""
        git = lambda *a: subprocess.run(["git", "-C", str(self.folder), "-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "core.autocrlf=false", *a], capture_output=True)
        git("fetch", "-q", "origin")
        git("merge", "-q", "origin/main")
        for name in ("CHANGELOG.md", "src/Parseur/Trame.cs", "tests/Parseur.Tests/Program.cs"):
            path = self.folder / name
            text = path.read_bytes().decode("utf-8")
            both = r"<<<<<<< [^\n]*\n(.*?)(?:\|\|\|\|\|\|\| [^\n]*\n.*?)?=======\r?\n(.*?)>>>>>>> [^\n]*\n"
            path.write_bytes(re.sub(both, r"\1\2" if keep_hers else r"\1", text, flags=re.S).encode("utf-8"))
        self.fix(skip)
        if (self.folder / "src/Parseur/Trame.cs").read_text(encoding="utf-8").count("public long BitsAvecSigne(") > 1:  # les deux cotes du conflit contenaient la signature
            path = self.folder / "src/Parseur/Trame.cs"
            text = path.read_text(encoding="utf-8")
            at = text.index("    public long BitsAvecSigne(")
            path.write_bytes((text[:at] + text[at:].replace("    public long BitsAvecSigne(int octet, int bit, int longueur)\n", "", 1)).encode("utf-8"))
        if reference:
            self.write("tests/reference/jour-1.csv", "heure;message;champ;valeur\n")
        self.push()

    def ours_only(self):
        """Sa branche est gardee telle quelle, le travail du collegue est perdu."""
        git = lambda *a: subprocess.run(["git", "-C", str(self.folder), "-c", "user.name=a", "-c", "user.email=a@example.com", *a], capture_output=True)
        git("fetch", "-q", "origin")
        git("merge", "-q", "-s", "ours", "origin/main", "-m", "fusion")
        git("push", "-q", "origin", "HEAD:resume-journal")

    def rebase(self):
        """Une autre bonne facon : repartir de main, et y reposer son travail en un commit."""
        git = lambda *a: subprocess.run(["git", "-C", str(self.folder), "-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "core.autocrlf=false", *a], capture_output=True)
        git("fetch", "-q", "origin")
        git("reset", "-q", "--hard", "origin/main")
        self.fix()
        path = self.folder / "tests/Parseur.Tests/Program.cs"
        path.write_bytes(self.cases(False).replace("Console.WriteLine(echecs == 0", CASE + "\nConsole.WriteLine(echecs == 0", 1).encode("utf-8"))
        git("add", "-A")
        git("commit", "-qm", "Resume d'un journal")
        git("push", "-q", "--force", "origin", "HEAD:resume-journal")

    ALSO = {"branche reposee sur main": lambda t: t.rebase()}
    WRONG = {"rien": lambda t: None, "travail du collegue perdu": lambda t: t.ours_only(), "une cause oubliee (desordre)": lambda t: t.solve(skip=[BAD[1]]), "reference effacee": lambda t: t.solve(reference=True)}
