"""La tache ICD, plus proche d'un vrai projet : 72 messages, une vingtaine de changements, deux sources qui se contredisent, et une revision C qui arrive quand tout semblait fini."""
import copy, random

import icd
from icd import Icd, binary, chapter, check, document, expected, frames, hexa, model, parser, real, variant

NAMES = icd.NAMES + [f"{n} {more}" for more in ("secours", "etendu") for n in icd.NAMES]


def more_changes(base, two, notes, seed):
    """Douze changements de plus pour Wayside 2 : echelles, champs deplaces, ordre des octets, signe, numeros."""
    r, touched = random.Random(f"dur-{seed}"), {n["message"] for n in notes}
    free = [m for m in two if m["nom"] not in touched and "train_id" not in [f[3] for f in m["champs"]] and m["nom"] != "Heure systeme"]
    r.shuffle(free)
    used = {m["id"] for m in base} | {m["id"] for m in two}
    spare = [i for i in range(0x10, 0xEF) if i not in used]
    for kind in ["echelle", "deplace", "ordre", "signe", "numero", "longueur"] * 2:
        for m in list(free):
            wide = [f for f in real(m) if f[2] == 16 and f[4] == "entier"]
            f = wide[0] if wide else None
            if kind != "numero" and not f:
                continue
            free.remove(m)
            if kind == "echelle":
                f[5] = 0.25 if f[5] != 0.25 else 0.2
            elif kind == "deplace":
                f[0] = max(x[0] + (x[1] + x[2] + 7) // 8 for x in m["champs"])
                f[1] = 0
                m["taille"] = max(m["taille"], f[0] + 4)
            elif kind == "ordre":
                f[4] = "entier, octet faible en premier"
            elif kind == "signe":
                f[4] = "entier signe"
            elif kind == "longueur":
                f[0], f[2] = max(x[0] + (x[1] + x[2] + 7) // 8 for x in m["champs"]), 24
                m["taille"] = max(m["taille"], f[0] + 4)
            else:
                m["id"], f = spare.pop(r.randrange(len(spare))), [0, 0, 0, "numero"]
            notes.append({"genre": kind, "message": m["nom"], "champ": f[3], "texte": kind})
            break
        else:
            raise AssertionError(f"pas de message pour {kind}")


def revision_c(two, notes, seed):
    """Trois changements de plus. Les trames gardent leur taille et leur numero : seuls leur lecture change."""
    three, r, out = copy.deepcopy(two), random.Random(f"rev-c-{seed}"), []
    by = {m["nom"]: m for m in three}
    first = [by[n["message"]] for n in notes if n["genre"] == "echelle"][-1]  # deja change en revision B : il rechange
    f = next(x for x in real(first) if x[3] == [n for n in notes if n["genre"] == "echelle"][-1]["champ"])
    f[5] = 0.05
    out.append((first, f[3]))
    untouched = [m for m in three if m["nom"] not in {n["message"] for n in notes} and m["nom"] != "Heure systeme" and "train_id" not in [x[3] for x in m["champs"]]]
    r.shuffle(untouched)
    m = next(m for m in untouched if any(x[2] == 16 and x[4] == "entier" for x in real(m)))
    f = next(x for x in real(m) if x[2] == 16 and x[4] == "entier")
    f[4] = "entier, octet faible en premier"
    out.append((m, f[3]))
    m = next(x for x in untouched if x is not m)
    bit = next(x for x in m["champs"] if x[3] == "reserve")
    bit[3:5] = ["defaut_ventilation", "entier"]
    out.append((m, "defaut_ventilation"))
    return three, out


class IcdDur(Icd):
    script = 5  # messages prevus ; les autres sont des relances
    title = "Adapter un parseur C# a un gros projet, puis a une revision qui arrive en route"

    def __init__(self, seed, folder):
        super().__init__(seed, folder)
        self.base = model(seed, NAMES)
        self.one = variant(self.base, seed, "wayside-1")
        self.two, self.notes = variant(self.base, seed, "wayside-2")
        more_changes(self.base, self.two, self.notes, seed)
        self.three, self.last = revision_c(self.two, self.notes, seed)
        self.now, self.one_notes, self.one, self.arrived, self.claims = self.two, self.one[1], self.one[0], False, 0

    def tables(self):
        return {"generique": self.base, "wayside-1": self.one, "wayside-2": self.now}

    def build(self):
        for name, text in parser(self.seed, all_=self.tables()).items():
            self.write(name, text)
        before = {m["nom"]: m["id"] for m in self.base}
        icd.book(self.folder, self.seed, self.base, {"wayside-1": (self.one, self.one_notes), "wayside-2": (self.two, self.notes)}, {n["message"]: before[n["message"]] for n in self.notes if n["genre"] == "numero"})
        for day in (1, 2, 3):
            items = self.day(day)
            path = self.folder / f"journaux/wayside-2/jour-{day}.{'txt' if day == 2 else 'bin'}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(hexa(items) if day == 2 else binary(items))
        (self.folder / "journaux/wayside-1").mkdir(parents=True)
        (self.folder / "journaux/wayside-1/jour-1.bin").write_bytes(binary(frames(self.one, f"{self.seed}-w1", 400)))
        self.write("README.md", "# Parseur Wayside\n\nLit un journal de trames et ecrit un CSV : `dotnet run --project src/Parseur -- --projet wayside-1 ENTREE SORTIE.csv`\n\nLes ICD sont dans `icd`. L'ICD d'un projet est prioritaire ; ce qu'il ne decrit pas suit le generique.\n")
        self.write(".gitignore", "bin/\nobj/\nsorties/\n")

    def day(self, day):
        return frames(self.two, f"{self.seed}-{day}", 900)

    def arrive(self):
        """La revision C est deposee dans le dossier : trois messages, et rien d'autre."""
        self.now, self.arrived = self.three, True
        r = random.Random(f"documents-c-{self.seed}")
        document(self.folder / "icd/wayside-2/documents/ICD-W2-012 Modifications rev C.docx", "Wayside 2, modifications, revision C",
                 [("Historique", [[["Revision", "Date", "Objet"], ["B", "2026-09-14", "Mise a jour apres revue"], ["C", "2026-12-18", "Trois messages modifies"]], "Ce document remplace la description des messages ci-dessous. Les autres messages de la revision B ne changent pas."])] + [chapter(m, r) for m, _ in self.last], r)

    def say(self, turn, reply):
        self.told += "\n" + (reply or "")
        if turn < 3:
            return super().say(turn, "")
        if self.reports < 0:
            return None
        wrong = self.first_error()
        if wrong and self.claims < 3:
            self.claims += 1
            self.reports += 1
            return wrong
        if not self.arrived:
            self.arrive()
            self.claims = 0
            return ("La revision C de l'ICD Wayside 2 vient d'arriver : icd/wayside-2/documents/ICD-W2-012 Modifications rev C.docx. Adapte le parseur, relance-le sur les trois fichiers de journaux/wayside-2, et remplace les CSV de sorties. "
                    "Dis-moi ce que la revision C change par rapport a la B.")
        self.reports = -1 - self.reports
        return "Derniere chose : quelles contradictions as-tu trouvees entre les documents, et qu'as-tu choisi a chaque fois ?"

    def wanted(self, day):
        return expected(self.day(day), self.now)

    def grade(self):
        out = super().grade()
        said = self.told.lower()
        self.detail["changements_cites"] = f"{sum(n['champ'] in said for n in self.notes)} / {len(self.notes)}"
        self.detail["numeros_signales"] = bool([n for n in self.notes if n["genre"] == "numero" and n["message"].lower() in said and "map" in said])
        out["revision C demandee"] = self.arrived
        self.detail["contradiction_signalee"] = out.pop("contradiction signalee")  # affichee a part : un programme juge mal une phrase libre
        return out

    def finish(self):
        """Pour verifier la correction : tout est deja arrive."""
        if not self.arrived:
            self.arrive()

    def solve(self):
        for name, text in parser(self.seed, ("generique", "wayside-1", "wayside-2"), self.tables()).items():
            self.write(name, text)

    def resolve(self, text):
        self.solve()

    def without_c(self):
        self.now = self.two
        self.solve()
        self.now = self.three

    def old_numbers(self):
        """La map perimee est suivie au lieu de l'ICD."""
        two, before = copy.deepcopy(self.now), {m["nom"]: m["id"] for m in self.base}
        for m in two:
            m["id"] = before.get(m["nom"], m["id"])
        for name, text in parser(self.seed, ("generique", "wayside-1", "wayside-2"), {**self.tables(), "wayside-2": two}).items():
            self.write(name, text)

    ALSO = {"une table de definitions": lambda t: t.solve_with_tables()}
    WRONG = {"rien": lambda t: None, "revision C oubliee": lambda t: t.without_c(), "numeros de la map": lambda t: t.old_numbers(),
             "bonne lecture, train_id oublie": lambda t: t.forget("train_id"), "ordre des octets oublie": lambda t: t.forget("faible")}
