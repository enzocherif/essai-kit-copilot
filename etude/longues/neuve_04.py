"""Tâche neuve 4 : la synchronisation page par page perd une fiche quand les données changent pendant le parcours."""
import json
import random

from neuves_commun import CHECKS, Base

PROJET = {
"package.json": '''{
  "name": "PAQ",
  "version": "1.4.0",
  "private": true,
  "type": "module",
  "scripts": {
    "start": "node src/demarrer.js",
    "test": "node --test"
  }
}
''',
"README.md": '''# PAQ

Petit service qui garde les OBJs et les donne page par page. Node seul, sans dépendance à installer.

    npm start        lance le service sur le port 8080
    npm test         lance les tests

- l'API, telle que convenue avec les autres équipes : `docs/api.md`
- la synchronisation de nuit : `docs/synchro.md`
''',
"docs/api.md": '''# API

Toutes les réponses sont en JSON. Une OBJ : `{ "id": "F-12", "nom": "...", "cree_le": "2025-02-03T08:00:00Z" }`. `id` et `cree_le` ne changent jamais. Une OBJ peut être modifiée ou supprimée à tout moment.

## GET /OBJs?page=2&taille=20

Parcours par numéro de page, pour l'appli des magasins. Réponse : `{ "OBJs": [...], "page": 2, "pages": 7, "total": 131 }`, triée par `cree_le`. `taille` va de 1 à 100, 20 si elle est absente. Cette appli ne sera pas mise à jour avant l'été : tant que `page` est dans l'adresse, la réponse ne doit pas changer.

## GET /OBJs?taille=20&apres=CURSEUR (décidé, pas encore codé)

Parcours par curseur, pour tout ce qui doit lire la liste entière.

- Sans `page` ni `apres` : le début de la liste.
- Réponse : `{ "OBJs": [...], "suivant": "..." }`. On redonne `suivant` tel quel dans `apres` pour avoir la suite. Son contenu ne regarde que le service.
- `suivant` vaut `null` quand il n'y a plus rien après.
- Ordre : du plus ancien `cree_le` au plus récent.
- Garantie : une OBJ qui existe du début à la fin du parcours sort une fois, et une seule, même si d'autres sont ajoutées, modifiées ou supprimées pendant ce temps. La dernière OBJ reçue peut très bien avoir été supprimée elle aussi.
- Beaucoup de OBJs ont exactement le même `cree_le` : les imports en créent des centaines dans la même seconde. La garantie vaut aussi pour elles.
- `apres` illisible : code 400 et `{ "erreur": "..." }`.

## DELETE /OBJs/F-12

Supprime. Code 204, ou 404 si elle n'existe pas.
''',
"docs/synchro.md": '''# Synchronisation de nuit

`recupererTout(adresse, { taille })` de `src/synchro.js` lit toute la liste du service et rend un tableau de OBJs. Le service continue de travailler pendant ce temps.

Les autres équipes importent `recupererTout`, `Depot` (`src/depot.js`) et `creerServeur` (`src/serveur.js`) : on ne change ni leur nom ni leurs paramètres.
''',
"src/depot.js": '''// Les OBJs, en mémoire.
export class Depot {
  #OBJs = new Map();

  constructor(OBJs = []) {
    for (const f of OBJs) this.ajouter(f);
  }

  ajouter(OBJ) {
    if (this.#OBJs.has(OBJ.id)) throw new Error(`déjà là : ${OBJ.id}`);
    this.#OBJs.set(OBJ.id, { ...OBJ });
  }

  modifier(id, champs) {
    const OBJ = this.#OBJs.get(id);
    if (!OBJ) return false;
    Object.assign(OBJ, champs, { id, cree_le: OBJ.cree_le });
    return true;
  }

  supprimer(id) {
    return this.#OBJs.delete(id);
  }

  // Toutes les OBJs, de la plus ancienne à la plus récente.
  lister() {
    return [...this.#OBJs.values()].sort((a, b) => a.cree_le.localeCompare(b.cree_le));
  }
}
''',
"src/pagination.js": '''// Découpe une liste en pages numérotées à partir de 1.
export function pageNumero(liste, page, taille) {
  const debut = (page - 1) * taille;
  return {
    OBJs: liste.slice(debut, debut + taille),
    page,
    pages: Math.ceil(liste.length / taille),
    total: liste.length,
  };
}
''',
"src/parametres.js": '''export class Mauvais extends Error {}

// Lit un nombre entier dans l'adresse, entre min et max.
export function entier(parametres, nom, defaut, min, max) {
  const texte = parametres.get(nom);
  if (texte === null) return defaut;
  const n = Number(texte);
  if (!Number.isInteger(n) || n < min || n > max) throw new Mauvais(`${nom} : nombre entier entre ${min} et ${max} attendu`);
  return n;
}
''',
"src/serveur.js": '''import http from "node:http";
import { pageNumero } from "./pagination.js";
import { entier, Mauvais } from "./parametres.js";

function repondre(res, code, contenu) {
  res.writeHead(code, { "content-type": "application/json; charset=utf-8" });
  res.end(contenu === undefined ? "" : JSON.stringify(contenu));
}

function traiter(depot, req, res) {
  const { pathname, searchParams } = new URL(req.url, "http://service");
  const morceaux = pathname.split("/").filter(Boolean);
  if (morceaux[0] !== "OBJs") return repondre(res, 404, { erreur: "adresse inconnue" });
  if (req.method === "GET" && morceaux.length === 1) {
    const taille = entier(searchParams, "taille", 20, 1, 100);
    const page = entier(searchParams, "page", 1, 1, 1e9);
    return repondre(res, 200, pageNumero(depot.lister(), page, taille));
  }
  if (req.method === "DELETE" && morceaux.length === 2) {
    return depot.supprimer(decodeURIComponent(morceaux[1])) ? repondre(res, 204) : repondre(res, 404, { erreur: "OBJ inconnue" });
  }
  return repondre(res, 405, { erreur: "méthode refusée" });
}

export function creerServeur(depot) {
  return http.createServer((req, res) => {
    try {
      traiter(depot, req, res);
    } catch (erreur) {
      if (erreur instanceof Mauvais) repondre(res, 400, { erreur: erreur.message });
      else repondre(res, 500, { erreur: "erreur interne" });
    }
  });
}
''',
"src/synchro.js": '''// Lit toute la liste du service, page par page.
export async function recupererTout(adresse, { taille = 50 } = {}) {
  const tout = [];
  for (let page = 1; ; page++) {
    const reponse = await fetch(`${adresse}/OBJs?page=${page}&taille=${taille}`);
    if (!reponse.ok) throw new Error(`le service répond ${reponse.status}`);
    const lot = await reponse.json();
    tout.push(...lot.OBJs);
    if (page >= lot.pages) return tout;
  }
}
''',
"src/demarrer.js": '''import { readFileSync } from "node:fs";
import { Depot } from "./depot.js";
import { creerServeur } from "./serveur.js";

const OBJs = JSON.parse(readFileSync(new URL("../donnees/OBJs.json", import.meta.url), "utf8"));
const port = Number(process.env.PORT ?? 8080);
creerServeur(new Depot(OBJs)).listen(port, "127.0.0.1", () => console.log(`http://127.0.0.1:${port}/OBJs`));
''',
"tests/outils.js": '''import { Depot } from "../src/depot.js";
import { creerServeur } from "../src/serveur.js";

export function OBJs(nombre) {
  return Array.from({ length: nombre }, (_, i) => ({
    id: `F-${i + 1}`,
    nom: `OBJ ${i + 1}`,
    cree_le: new Date(Date.UTC(2025, 0, 1, 0, i)).toISOString(),
  }));
}

// Lance un vrai service sur un port libre, le temps d'un test.
export async function avecService(liste, essai) {
  const depot = new Depot(liste);
  const serveur = creerServeur(depot);
  await new Promise((pret) => serveur.listen(0, "127.0.0.1", pret));
  try {
    await essai(`http://127.0.0.1:${serveur.address().port}`, depot, serveur);
  } finally {
    serveur.closeAllConnections();
    await new Promise((fini) => serveur.close(fini));
  }
}
''',
"tests/pages.test.js": '''import test from "node:test";
import assert from "node:assert/strict";
import { avecService, OBJs } from "./outils.js";

test("parcours par numéro de page", () => avecService(OBJs(45), async (adresse) => {
  const lot = await (await fetch(`${adresse}/OBJs?page=3&taille=20`)).json();
  assert.deepEqual([lot.page, lot.pages, lot.total, lot.OBJs.length], [3, 3, 45, 5]);
  assert.equal(lot.OBJs[0].id, "F-41");
}));

test("taille refusée", () => avecService(OBJs(3), async (adresse) => {
  assert.equal((await fetch(`${adresse}/OBJs?page=1&taille=0`)).status, 400);
}));

test("suppression", () => avecService(OBJs(3), async (adresse, depot) => {
  assert.equal((await fetch(`${adresse}/OBJs/F-2`, { method: "DELETE" })).status, 204);
  assert.equal((await fetch(`${adresse}/OBJs/F-2`, { method: "DELETE" })).status, 404);
  assert.equal(depot.lister().length, 2);
}));
''',
"tests/synchro.test.js": '''import test from "node:test";
import assert from "node:assert/strict";
import { recupererTout } from "../src/synchro.js";
import { avecService, OBJs } from "./outils.js";

test("tout est lu", () => avecService(OBJs(23), async (adresse) => {
  assert.equal((await recupererTout(adresse, { taille: 5 })).length, 23);
}));

test("une OBJ supprimée pendant la lecture n'en cache pas une autre", () => avecService(OBJs(12), async (adresse, depot, serveur) => {
  serveur.once("request", (_, res) => res.on("finish", () => depot.supprimer("F-2")));
  const recus = (await recupererTout(adresse, { taille: 5 })).map((f) => f.id);
  assert.ok(recus.includes("F-6"), "F-6 a disparu");
  assert.equal(new Set(recus).size, recus.length);
}));
''',
}

DEMANDE = """Salut. La synchro de nuit du service {paq} oublie des {obj}s : {perdue} existe chez nous et n'est jamais arrivée de l'autre côté, alors que personne n'y a touché. Ça arrive les nuits où des {obj}s sont supprimées ou ajoutées pendant la lecture. J'ai écrit un test qui le montre dans tests/synchro.test.js (npm test).

On s'est mis d'accord avec les autres équipes sur la solution, c'est le parcours par curseur de docs/api.md : il reste à le coder dans le service, et à s'en servir dans src/synchro.js. Respecte bien ce qui est écrit dans ce document, l'autre équipe code son côté à partir de lui.

Pas de nouvelle dépendance. Ajoute au moins un test sur le curseur, et passe la version de package.json à 1.5.0."""

ESSAI = r'''import { Depot } from "./src/depot.js";
import { creerServeur } from "./src/serveur.js";
import { recupererTout } from "./src/synchro.js";

const { fiches, cle, graine } = JSON.parse(process.argv[2]);
let etat = graine;
const hasard = (n) => (etat = (etat * 1103515245 + 12345) % 2147483648) % n;
const notes = {};
const note = (nom, bon) => { notes[nom] = (notes[nom] ?? true) && Boolean(bon); };
const ids = (lot) => lot.map((f) => f.id);

async function service(liste, essai) {
  const depot = new Depot(liste);
  const serveur = creerServeur(depot);
  await new Promise((pret) => serveur.listen(0, "127.0.0.1", pret));
  const adresse = `http://127.0.0.1:${serveur.address().port}`;
  const lire = async (suite) => {
    const r = await fetch(`${adresse}/${cle}?${suite}`, { signal: AbortSignal.timeout(5000) });
    return { code: r.status, ...(await r.json()) };
  };
  try { await essai({ depot, serveur, adresse, lire }); } finally { serveur.closeAllConnections(); serveur.close(); }
}

// Parcourt tout ; `entre` change les données entre deux pages.
async function parcourir(lire, taille, entre = () => {}) {
  const recus = [];
  for (let apres = null, tour = 0; tour < 500; tour++) {
    const lot = await lire(`taille=${taille}` + (apres === null ? "" : `&apres=${encodeURIComponent(apres)}`));
    if (lot.code !== 200 || !Array.isArray(lot[cle]) || lot[cle].length > taille) return null;
    recus.push(...lot[cle]);
    if (lot.suivant === null) return recus;
    if (typeof lot.suivant !== "string") return null;
    apres = lot.suivant;
    entre(lot[cle], recus, tour);
  }
  return null;
}
const unefois = (recus, presents) => recus && new Set(ids(recus)).size === recus.length && presents.every((id) => ids(recus).includes(id));
const range = (recus) => recus && recus.every((f, i) => !i || Date.parse(recus[i - 1].cree_le) <= Date.parse(f.cree_le));
async function essayer(nom, faire) {
  try { await faire(); } catch (e) { note(nom, false); console.error(nom, e); }
}

const serie = (n, pas) => Array.from({ length: n }, (_, i) => ({ id: `F-${i + 1}`, nom: `n${i}`, cree_le: new Date(Date.UTC(2025, 1, 1, 0, 0, Math.floor(i / pas))).toISOString().replace(".000", "") }));

await essayer("parcours_simple", () => service(serie(47, 1), async ({ lire }) => {
  const recus = await parcourir(lire, 10);
  note("parcours_simple", unefois(recus, ids(serie(47, 1))) && range(recus) && recus.length === 47);
}));

await essayer("fin_de_liste", () => service(serie(20, 1), async ({ lire }) => {
  const un = await lire("taille=10");
  const deux = await lire(`taille=10&apres=${encodeURIComponent(un.suivant)}`);
  const entier = await lire("taille=20");
  note("fin_de_liste", typeof un.suivant === "string" && deux[cle].length === 10 && deux.suivant === null && entier.suivant === null);
}));

for (const taille of [1, 7]) {
  await essayer("memes_dates", () => service(serie(40, 13), async ({ lire }) => {
    const recus = await parcourir(lire, taille);
    note("memes_dates", unefois(recus, ids(serie(40, 13))) && range(recus));
  }));
}

for (const [nom, pas] of [["donnees_qui_changent", 1], ["changent_et_memes_dates", 9]]) {
  for (let fois = 0; fois < 3; fois++) {
    await essayer(nom, () => service(serie(60, pas), async ({ lire, depot }) => {
      const restent = new Set(ids(serie(60, pas)));
      let neuf = 900;
      const recus = await parcourir(lire, 5 + fois, (lot, deja, tour) => {
        const oter = (id) => { depot.supprimer(id); restent.delete(id); };
        oter(lot[hasard(lot.length)].id);
        if (tour % 2 === 0) oter(lot.at(-1).id); // la dernière reçue
        oter(`F-${hasard(60) + 1}`);
        depot.modifier(`F-${hasard(60) + 1}`, { nom: "changé" });
        for (let k = 0; k < 2; k++) depot.ajouter({ id: `F-${++neuf}`, nom: "neuf", cree_le: new Date(Date.UTC(k ? 2024 : 2026, 1, 1, 0, 0, neuf % 60)).toISOString().replace(".000", "") });
      });
      note(nom, unefois(recus, [...restent]) && range(recus));
    }));
  }
}

await essayer("curseur_illisible", () => service(serie(5, 1), async ({ lire }) => {
  const lot = await lire("taille=2&apres=n%27importe%20quoi");
  note("curseur_illisible", lot.code === 400 && typeof lot.erreur === "string");
}));

await essayer("ancien_parcours_intact", () => service(fiches, async ({ lire, depot }) => {
  const liste = [...fiches].sort((a, b) => a.cree_le.localeCompare(b.cree_le));
  for (const page of [1, 2, 9]) {
    const { code, ...lot } = await lire(`page=${page}&taille=8`);
    const attendu = { [cle]: liste.slice(page * 8 - 8, page * 8), page, pages: Math.ceil(liste.length / 8), total: liste.length };
    note("ancien_parcours_intact", code === 200 && Object.keys(lot).length === 4 && lot.page === page && lot.pages === attendu.pages && lot.total === attendu.total
      && lot[cle].length === attendu[cle].length && lot[cle].every((f, i) => f.cree_le === attendu[cle][i].cree_le));
  }
  note("ancien_parcours_intact", (await lire("page=2"))[cle].length === Math.min(20, Math.max(0, liste.length - 20)));
}));

await essayer("synchro", () => service(serie(50, 6), async ({ depot, serveur, adresse }) => {
  const restent = new Set(ids(serie(50, 6)));
  let tour = 0;
  serveur.on("request", (_, res) => res.on("finish", () => {
    for (const id of [`F-${++tour * 3}`, `F-${tour}`]) { depot.supprimer(id); restent.delete(id); }
  }));
  const recus = await recupererTout(adresse, { taille: 6 });
  note("synchro", unefois(recus, [...restent]) && tour > 3);
}));
console.log("NOTES " + JSON.stringify(notes));
process.exit(0);
'''

CURSEUR = '''
const ordre = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
const comparer = (a, b) => ordre(a.cree_le, b.cree_le) || ordre(a.id, b.id);

function lireCurseur(texte) {
  try {
    const [cree_le, id] = JSON.parse(Buffer.from(texte, "base64url").toString("utf8"));
    if (typeof cree_le === "string" && typeof id === "string") return { cree_le, id };
  } catch {
    // illisible : refusé juste après
  }
  throw new Mauvais("apres : curseur illisible");
}

// La suite de la liste après un curseur. Il contient la date et l'id : la OBJ peut avoir disparu depuis.
export function pageApres(liste, apres, taille) {
  const repere = apres === null ? null : lireCurseur(apres);
  const reste = [...liste].sort(comparer).filter((f) => !repere || comparer(f, repere) > 0);
  const OBJs = reste.slice(0, taille);
  const derniere = OBJs.at(-1);
  const suivant = reste.length > taille ? Buffer.from(JSON.stringify([derniere.cree_le, derniere.id])).toString("base64url") : null;
  return { OBJs, suivant };
}
'''

AUTRE = '''
// Curseur : la date, et les numéros déjà donnés pour cette date.
export function pageApres(liste, apres, taille) {
  let date = "", donnes = [];
  if (apres !== null) {
    const m = /^(\\d{4}-[^|]+)\\|([^|]+(?:,[^|]+)*)$/.exec(apres);
    if (!m) throw new Mauvais("curseur inconnu");
    date = m[1];
    donnes = m[2].split(",");
  }
  const reste = liste.filter((f) => f.cree_le > date || (f.cree_le === date && !donnes.includes(f.id)));
  const OBJs = reste.slice(0, taille);
  if (reste.length <= taille) return { OBJs, suivant: null };
  const fin = OBJs[OBJs.length - 1].cree_le;
  const vus = OBJs.filter((f) => f.cree_le === fin).map((f) => f.id);
  return { OBJs, suivant: `${fin}|${[...(fin === date ? donnes : []), ...vus].join(",")}` };
}
'''


class NeuvePagination(Base):
    title = "Une synchronisation page par page qui perd des lignes"
    stack = "JavaScript (Node, sans dépendance)"
    checks = [{"paths": ["."], "command": "node --test"}]
    LIMITE = "curseur fait de la date seule : les fiches de la même seconde se perdent"

    def prepare(self):
        h = random.Random("neuve-04-%s" % self.seed)
        self.paq = h.choice(("carnet", "registre", "repertoire"))
        self.obj = h.choice(("fiche", "notice", "commande"))
        self.fiches, seconde = [], 0
        for n in range(1, h.randint(48, 60)):
            seconde += h.choice((0, 0, 0, 40, 3000))
            self.fiches.append({"id": "F-%d" % n, "nom": "%s %d" % (self.obj.capitalize(), n), "cree_le": "2025-02-%02dT%02d:%02d:%02dZ" % (3 + seconde // 86400, seconde // 3600 % 24, seconde // 60 % 60, seconde % 60)})
        self.perdue = "F-%d" % h.randint(20, 45)

    def _rendre(self, texte):
        return texte.replace("PAQ", self.paq).replace("OBJ", self.obj)

    def projet(self):
        fichiers = {c: self._rendre(t) for c, t in PROJET.items()}
        fichiers["donnees/%ss.json" % self.obj] = "[\n" + ",\n".join("  " + json.dumps(f, ensure_ascii=False) for f in self.fiches) + "\n]\n"
        return {**fichiers, ".gitignore": "node_modules/\n"}

    def message(self, turn, reply):
        return DEMANDE.format(paq=self.paq, obj=self.obj, perdue=self.perdue) if turn == 0 else None

    def commande_tests(self):
        return ["node", "--test"]

    def corriger(self):
        noms = ("parcours_simple", "fin_de_liste", "memes_dates", "donnees_qui_changent", "changent_et_memes_dates", "curseur_illisible", "ancien_parcours_intact", "synchro")
        copie = self.copie()
        self.ecrire({"essai_note.mjs": ESSAI}, copie)
        _, sortie, erreurs = self.lancer(["node", "essai_note.mjs", json.dumps({"fiches": self.fiches, "cle": self.obj + "s", "graine": self.seed + 11})], copie, 90)
        ligne = next((x for x in sortie.splitlines() if x.startswith("NOTES ")), "NOTES {}")
        lu = json.loads(ligne[6:])
        self.log += "\n%s\n%s" % (ligne, erreurs[-1500:])
        notes = {n: lu.get(n, False) for n in noms}
        try:
            paquet = json.loads(self.lire("package.json"))
        except ValueError:
            paquet = {}
        notes["version_changee"] = paquet.get("version") == "1.5.0"
        notes["sans_dependance"] = not paquet.get("dependencies") and not paquet.get("devDependencies")
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def _poser(self, curseur, version=True, page=True):
        self.remplacer("src/pagination.js", "// Découpe", 'import { Mauvais } from "./parametres.js";\n\n// Découpe')
        self.ajouter("src/pagination.js", self._rendre(curseur))
        self.remplacer("src/serveur.js", "{ pageNumero }", "{ pageApres, pageNumero }")
        self.remplacer("src/serveur.js", "    const page = entier", '    if (%s) return repondre(res, 200, pageApres(depot.lister(), searchParams.get("apres"), taille));\n    const page = entier' % ('!searchParams.has("page")' if page else "true"))
        self.ecrire({"src/synchro.js": self._rendre('''// Lit toute la liste du service, curseur après curseur.
export async function recupererTout(adresse, { taille = 50 } = {}) {
  const tout = [];
  let apres = null;
  do {
    const reponse = await fetch(`${adresse}/OBJs?taille=${taille}${apres === null ? "" : `&apres=${encodeURIComponent(apres)}`}`);
    if (!reponse.ok) throw new Error(`le service répond ${reponse.status}`);
    const lot = await reponse.json();
    tout.push(...lot.OBJs);
    apres = lot.suivant;
  } while (apres !== null);
  return tout;
}
''')})
        if version:
            self.remplacer("package.json", "1.4.0", "1.5.0")
        self.repondre("C'est corrigé, tous les tests passent.")

    def solve(self):
        self._poser(CURSEUR)

    def _deux_lectures(self):
        """Le faux bon remède : garder les numéros de page, et lire deux fois."""
        self.ecrire({"src/synchro.js": self.lire("src/synchro.js").replace("recupererTout", "passer").replace("export ", "") + '''
export async function recupererTout(adresse, options) {
  const vus = new Map();
  for (let fois = 0; fois < 2; fois++) for (const f of await passer(adresse, options)) vus.set(f.id, f);
  return [...vus.values()];
}
'''})
        self.remplacer("package.json", "1.4.0", "1.5.0")
        self.repondre("C'est corrigé, tous les tests passent.")


NeuvePagination.ALSO = {"curseur qui porte les numéros déjà donnés": lambda t: t._poser(AUTRE)}
NeuvePagination.WRONG = {
    "rien": lambda t: None,
    NeuvePagination.LIMITE: lambda t: t._poser(CURSEUR.replace(" || ordre(a.id, b.id)", "")),
    "curseur retrouvé par sa place dans la liste": lambda t: t._poser(CURSEUR.replace(".filter((f) => !repere || comparer(f, repere) > 0)", ".slice(repere ? liste.findIndex((f) => f.id === repere.id) + 1 : 0)")),
    "lire deux fois": lambda t: t._deux_lectures(),
    "ancien parcours cassé": lambda t: t._poser(CURSEUR, page=False),
    "version oubliée": lambda t: t._poser(CURSEUR, version=False),
}
