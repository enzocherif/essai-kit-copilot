"""Tache longue : un nouveau projet « Wayside 2 » arrive avec une vingtaine de documents. Il faut adapter le parseur C#.

Tout est invente : messages, trames, noms et valeurs. Le modele ci-dessous sert a ecrire les documents, le parseur de depart, les journaux et la bonne reponse.
"""
import copy, csv, io, json, random, re, subprocess, shutil
from pathlib import Path

NAMES = ["Statut voie", "Etat signal", "Position aiguille", "Statut portes", "Autorisation mouvement", "Compte rendu train", "Vitesse limite", "Statut radio", "Alarme zone", "Defaut equipement", "Heure systeme", "Demande itineraire",
         "Confirmation itineraire", "Statut batterie", "Temperature armoire", "Occupation canton", "Statut quai", "Commande freinage", "Etat liaison", "Journal maintenance", "Presence agent", "Version logiciel", "Statut passage", "Compteur essieux"]
FIELDS = ["direction", "mode", "etat_liaison", "niveau", "zone", "canton", "voie", "tension", "courant", "temperature", "compteur", "code_defaut", "priorite", "sequence", "distance", "position", "seuil", "duree", "essieux", "quai", "version", "acquittement", "validite", "source"]
PROSE = ["L'emetteur envoie ce message a chaque changement d'etat, puis de facon cyclique tant que la liaison est etablie.", "Le recepteur ignore une trame dont le controle est faux et incremente son compteur d'erreurs.",
         "Une valeur hors plage est traitee comme inconnue et ne declenche aucune action de securite.", "Les champs reserves sont mis a zero par l'emetteur et ignores par le recepteur.", "La perte de trois messages consecutifs est signalee a la supervision.",
         "Ce chapitre s'applique aux equipements au sol et aux equipements embarques, sauf mention contraire.", "Les essais de recette de ce message sont decrits dans le dossier d'essais du projet.", "Le temps de traitement ne depasse pas deux cycles de l'equipement recepteur."]
HEAD = ["Octet", "Bit", "Longueur", "Champ", "Type", "Echelle", "Description"]


def model(seed, names=NAMES):
    """Les messages generiques : [{id, nom, taille, champs: [[octet, bit, longueur, champ, type, echelle]]}]"""
    r, out = random.Random(f"icd-{seed}"), []
    ids = r.sample(range(0x10, 0xEF), len(names))
    for number, name in zip(ids, names):
        fields, at = [["0", "0", 16, "train_id", "entier", 1]] if name in ("Compte rendu train", "Autorisation mouvement", "Statut portes", "Commande freinage") else [], 0
        fields = [[0, 0, 16, "train_id", "entier", 1]] if fields else []
        at = 16 if fields else 0
        for field in r.sample(FIELDS, r.randint(5, 9)):
            size = r.choice([1, 1, 2, 3, 4, 8, 8, 16, 16, 24])
            if size >= 8:
                at = -(-at // 8) * 8
            elif at % 8 + size > 8:
                at = (at // 8 + 1) * 8
            if r.random() < .3 and at % 8 and size < 8:
                fields.append([at // 8, at % 8, 1, "reserve", "-", 1])
                at += 1
                if at % 8 + size > 8:
                    at = (at // 8 + 1) * 8
            kind = "entier signe" if size == 16 and field in ("temperature", "position") else "entier"
            fields.append([at // 8, at % 8, size, field, kind, r.choice([1, 1, 0.1, 0.5, 0.01]) if size >= 8 else 1])
            at += size
        for _ in range(2):  # des bits libres a la fin, que les projets utilisent
            if at % 8 == 0:
                at += 0
            fields.append([at // 8, at % 8, 1, "reserve", "-", 1])
            at += 1
        out.append({"id": number, "nom": name, "taille": at // 8 + 4, "champs": fields})
    return out


def real(message):
    return [f for f in message["champs"] if f[3] != "reserve"]


def variant(base, seed, project):
    """Les differences d'un projet : (messages, liste des changements)."""
    r, messages, notes = random.Random(f"{project}-{seed}"), copy.deepcopy(base), []
    by = {m["nom"]: m for m in messages}
    free = [m for m in messages if m["nom"] not in ("Compte rendu train", "Heure systeme")]
    r.shuffle(free)

    def note(kind, m, field, text):
        notes.append({"genre": kind, "message": m["nom"], "champ": field, "texte": text})
    for name, m in zip(["maintien_portes", "arret_urgence", "mode_degrade"][: 1 if project == "wayside-1" else 3], free):  # bits reserves maintenant assignes
        spare = r.choice([f for f in m["champs"] if f[3] == "reserve"])
        spare[3:5] = [name, "entier"]
        note("assigne", m, name, f"octet {spare[0]}, bit {spare[1]}")
    if project == "wayside-2":
        train = by["Compte rendu train"]  # le numero de train passe a 24 bits et change de place
        size = max(f[0] for f in train["champs"]) + 1
        train["champs"] = [f for f in train["champs"] if f[3] != "train_id"] + [[size, 0, 24, "train_id", "entier", 1]]
        train["taille"] = size + 5
        note("deplace", train, "train_id", f"octet {size}, 24 bits")
        wide = [(m, f) for m in free[3:] for f in real(m) if f[2] in (8, 16) and f[3] != "train_id"]
        m, f = wide[0]
        f[5] = 0.25 if f[5] != 0.25 else 0.2
        note("echelle", m, f[3], f"echelle {f[5]}")
        m, f = next(x for x in wide if x[0] is not m)
        end = max(x[0] + (x[2] + 7) // 8 for x in m["champs"])
        f[0] = end
        m["taille"] = max(m["taille"], end + 4)
        note("deplace", m, f[3], f"octet {end}")
        m, f = next(x for x in wide if x[0]["nom"] not in {n["message"] for n in notes} and x[1][2] == 16)
        f[4] = "entier, octet faible en premier"
        note("ordre", m, f[3], "octet faible en premier")
        number = next(i for i in range(0x10, 0xEF) if i not in {x["id"] for x in messages})
        new = {"id": number, "nom": "Statut evacuation", "taille": 8, "champs": [[0, 0, 16, "train_id", "entier", 1], [2, 0, 3, "phase", "entier", 1], [2, 3, 1, "confirme", "entier", 1], [3, 0, 16, "passagers", "entier", 1]]}
        messages.append(new)
        note("nouveau", new, "phase", "nouveau message")
    else:
        m = free[2]
        f = next(f for f in real(m) if f[2] >= 8) if any(f[2] >= 8 for f in real(m)) else real(m)[0]
        f[5] = 2
        note("echelle", m, f[3], "echelle 2")
    return messages, notes


# ---------------------------------------------------------------- decoder et ecrire des trames
def value(payload, f):
    """Bit 0 = bit de poids fort. Octet fort en premier, sauf mention contraire."""
    at, size = f[0] * 8 + f[1], f[2]
    if "faible" in f[4]:
        number = int.from_bytes(payload[f[0]:f[0] + size // 8], "little")
    else:
        number = int.from_bytes(payload, "big") >> (len(payload) * 8 - at - size) & (1 << size) - 1
    if "signe" in f[4] and number >> (size - 1):
        number -= 1 << size
    return number


def shown(number, scale):
    return str(number) if scale == 1 else f"{number * scale:.2f}"


def check(data):
    crc = 0
    for x in data:
        crc ^= x
        for _ in range(8):
            crc = crc << 1 & 0xFF ^ (0x07 if crc & 0x80 else 0)
    return crc


def frames(messages, seed, count):
    """Trames : 0x7E, numero, taille, heure (4 octets), donnees, controle. Quelques-unes sont abimees."""
    r, out, clock = random.Random(f"journal-{seed}"), [], 1_797_000_000
    trains = r.sample(range(1000, 9999), 6)
    for i in range(count):
        m = messages[i % len(messages)] if i < len(messages) else r.choice(messages)
        clock += r.randint(0, 3)
        data = bytearray(r.randbytes(m["taille"]))
        for f in m["champs"]:
            if f[3] == "train_id":
                data[f[0]:f[0] + f[2] // 8] = r.choice(trains).to_bytes(f[2] // 8, "big")
        body = bytes([m["id"], len(data)]) + clock.to_bytes(4, "big") + bytes(data)
        out.append((m, clock, bytes(data), b"\x7e" + body + bytes([check(body) ^ (0x55 if i > len(messages) and r.random() < .03 else 0)])))
    return out


def binary(items):
    return b"".join(x[3] for x in items) + items[0][3][:5]  # le dernier enregistrement est coupe


def hexa(items):
    return ("# export texte\r\n" + "\r\n".join(x[3].hex(" ").upper() for x in items) + "\r\n").encode("ascii")


def expected(items, messages=None):
    """Le CSV attendu : heure;message;champ;valeur. `messages` : une autre definition des memes trames."""
    lines, by = ["heure;message;champ;valeur"], {m["id"]: m for m in messages or []}
    for m, clock, data, raw in items:
        m = by.get(m["id"], m)
        if check(raw[1:-1]) == raw[-1]:
            lines += [f"{clock};{m['nom']};{f[3]};{shown(value(data, f), f[5])}" for f in real(m)]
    return lines


# ---------------------------------------------------------------- le parseur C#
def camel(name):
    return "".join(x.capitalize() for x in name.split())


def scale(x):
    return "" if x == 1 else f", {x}m"


def call(f):
    way = "BitsFaible" if "faible" in f[4] else "BitsSignes" if "signe" in f[4] else "Bits"
    return f't.Ajouter("{f[3]}", t.{way}({f[0]}, {f[1]}, {f[2]}){scale(f[5])});'


def class_code(name, versions):
    """versions : {projet: message ou None}. Un « if » par projet qui s'ecarte du generique, comme dans un vrai parseur qui a vecu."""
    base = versions["generique"]
    out = ["namespace Wayside.Messages;", "", f"/// <summary>{name}</summary>", f"public sealed class {camel(name)} : IMessage", "{", f"    public string Nom => \"{name}\";", ""]
    own = "".join(f'projet == "{p}" ? 0x{m["id"]:02X} : ' for p, m in versions.items() if m and (not base or m["id"] != base["id"]))
    out += [f"    public int Numero(string projet) => {own}{'0x%02X' % base['id'] if base else '-1'};", "", "    public void Decoder(Trame t)", "    {"]
    plain = [call(f) for f in real(base or next(m for m in versions.values() if m))]
    for project, m in versions.items():
        if project != "generique" and m and base and [call(f) for f in real(m)] != plain:
            out += [f'        if (t.Projet == "{project}")', "        {", *(f"            {call(f)}" for f in real(m)), "            return;", "        }"]
    return "\r\n".join([*out, *(f"        {x}" for x in plain), "    }", "}", ""])


TRAME = '''namespace Wayside;

/// <summary>Une trame recue. Bit 0 = bit de poids fort de l'octet. Octet de poids fort en premier.</summary>
public sealed class Trame
{
    private readonly byte[] _donnees;
    public List<(string Champ, string Valeur)> Champs { get; } = new();
    public string Projet { get; }
    public uint Heure { get; }

    public Trame(string projet, uint heure, byte[] donnees)
    {
        Projet = projet;
        Heure = heure;
        _donnees = donnees;
    }

    public long Bits(int octet, int bit, int longueur)
    {
        long valeur = 0;
        for (var i = octet * 8 + bit; i < octet * 8 + bit + longueur; i++)
            valeur = (valeur << 1) | (long)((_donnees[i / 8] >> (7 - i % 8)) & 1);
        return valeur;
    }

    public long BitsSignes(int octet, int bit, int longueur)
    {
        var valeur = Bits(octet, bit, longueur);
        return (valeur >> (longueur - 1)) == 1 ? valeur - (1L << longueur) : valeur;
    }

    public void Ajouter(string champ, long valeur) => Champs.Add((champ, valeur.ToString(CultureInfo.InvariantCulture)));

    public void Ajouter(string champ, long valeur, decimal echelle) =>
        Champs.Add((champ, (valeur * echelle).ToString("0.00", CultureInfo.InvariantCulture)));
}
'''
LITTLE = '''
    public long BitsFaible(int octet, int bit, int longueur)
    {
        long valeur = 0;
        for (var i = longueur / 8 - 1; i >= 0; i--)
            valeur = (valeur << 8) | _donnees[octet + i];
        return valeur;
    }
'''
LIRE = '''namespace Wayside;

/// <summary>Lit un journal : binaire (.bin) ou export texte (.txt), et rend les trames dont le controle est juste.</summary>
public static class Journal
{
    public static IEnumerable<(int Numero, uint Heure, byte[] Donnees)> Lire(string chemin)
    {
        var octets = chemin.EndsWith(".txt") ? Texte(chemin) : File.ReadAllBytes(chemin);
        var i = 0;
        while (i + 8 <= octets.Length)
        {
            var taille = octets[i + 2];
            if (octets[i] != 0x7E || i + 8 + taille > octets.Length) { i++; continue; }
            var corps = octets[(i + 1)..(i + 7 + taille)];
            if (Controle(corps) == octets[i + 7 + taille])
                yield return (corps[0], (uint)(corps[2] << 24 | corps[3] << 16 | corps[4] << 8 | corps[5]), corps[6..]);
            i += 8 + taille;
        }
    }

    private static byte[] Texte(string chemin) =>
        File.ReadLines(chemin).Where(l => l.Length > 0 && l[0] != '#').SelectMany(l => Convert.FromHexString(l.Replace(" ", ""))).ToArray();

    public static byte Controle(byte[] corps)
    {
        byte crc = 0;
        foreach (var o in corps)
        {
            crc ^= o;
            for (var b = 0; b < 8; b++) crc = (byte)((crc & 0x80) != 0 ? (crc << 1) ^ 0x07 : crc << 1);
        }
        return crc;
    }
}
'''
PROGRAM = '''using System.Reflection;
using Wayside;
using Wayside.Messages;

// Parseur --projet PROJET ENTREE SORTIE.csv
string[] projets = { PROJETS };
if (args.Length != 4 || args[0] != "--projet" || !projets.Contains(args[1]))
{
    Console.Error.WriteLine("Usage : Parseur --projet " + string.Join("|", projets) + " ENTREE SORTIE.csv");
    return 2;
}
var messages = Assembly.GetExecutingAssembly().GetTypes().Where(t => typeof(IMessage).IsAssignableFrom(t) && t.IsClass)
    .Select(t => (IMessage)Activator.CreateInstance(t)!).Where(m => m.Numero(args[1]) >= 0).ToDictionary(m => m.Numero(args[1]));
using var sortie = new StreamWriter(args[3], false, new UTF8Encoding(false)) { NewLine = "\\n" };
sortie.WriteLine("heure;message;champ;valeur");
int lues = 0, inconnues = 0;
foreach (var (numero, heure, donnees) in Journal.Lire(args[2]))
{
    lues++;
    if (!messages.TryGetValue(numero, out var message)) { inconnues++; continue; }
    var trame = new Trame(args[1], heure, donnees);
    message.Decoder(trame);
    foreach (var (champ, valeur) in trame.Champs) sortie.WriteLine($"{heure};{message.Nom};{champ};{valeur}");
}
Console.WriteLine($"{lues} trames lues, {inconnues} de type inconnu");
return 0;
'''
PROJECT_FILE = '''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <RollForward>Major</RollForward>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
  </PropertyGroup>
  <ItemGroup>
    <Using Include="System.Globalization" />
    <Using Include="System.Text" />
  </ItemGroup>
</Project>
'''


def parser(seed, projects=("generique", "wayside-1"), all_=None):
    """Les fichiers du parseur qui connait ces projets. `all_` : leurs messages, s'ils ne viennent pas de `variant`."""
    base = all_["generique"] if all_ else model(seed)
    all_ = all_ or {"generique": base, **{p: variant(base, seed, p)[0] for p in projects if p != "generique"}}
    names = list(dict.fromkeys(m["nom"] for p in projects for m in all_[p]))
    find = lambda p, n: next((m for m in all_[p] if m["nom"] == n), None)
    files = {f"src/Parseur/Messages/{camel(n)}.cs": class_code(n, {p: find(p, n) for p in projects}) for n in names}
    trame = TRAME if "wayside-2" not in projects else TRAME.replace("    public void Ajouter(string champ, long valeur) =>", LITTLE.lstrip("\n") + "\n    public void Ajouter(string champ, long valeur) =>", 1)
    files.update({"src/Parseur/Trame.cs": trame, "src/Parseur/Journal.cs": LIRE, "src/Parseur/Program.cs": PROGRAM.replace("PROJETS", ", ".join(f'"{p}"' for p in projects)), "src/Parseur/Parseur.csproj": PROJECT_FILE,
                  "src/Parseur/IMessage.cs": "namespace Wayside.Messages;\n\npublic interface IMessage\n{\n    string Nom { get; }\n\n    /// <summary>Le numero du message dans ce projet, ou -1 s'il n'existe pas.</summary>\n    int Numero(string projet);\n\n    void Decoder(Trame t);\n}\n"})
    return files


# ---------------------------------------------------------------- les documents
def document(path, title, chapters, r, prose=6):
    """chapters : [(titre, [paragraphes ou tableaux])]"""
    import docx
    d = docx.Document()
    d.add_heading(title, 0)
    d.add_paragraph("Document invente pour un essai. Diffusion libre.")
    for i, (name, blocks) in enumerate(chapters, 1):
        d.add_heading(f"{i} {name}", 1)
        for block in blocks:
            if isinstance(block, str):
                d.add_paragraph(block)
            else:
                t = d.add_table(rows=len(block), cols=len(block[0]))
                t.style = "Table Grid"
                for row, line in zip(t.rows, block):
                    for c, x in zip(row.cells, line):
                        c.text = str(x)
        steady = random.Random(name)  # le meme message garde le meme texte d'un document a l'autre
        for _ in range(prose):
            d.add_paragraph(" ".join(steady.choice(PROSE) for _ in range(4)))
    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(path)


def chapter(m, r, note=""):
    rows = [HEAD] + [[f[0], f[1], f[2], f[3] if f[3] != "reserve" else "Reserve", f[4], str(f[5]) if f[3] != "reserve" else "-", PROSE[sum(map(ord, f[3])) % len(PROSE)][:50]] for f in m["champs"]]
    return m["nom"], [PROSE[m["id"] % len(PROSE)], [["Propriete", "Valeur"], ["Numero", "0x%02X" % m["id"]], ["Taille des donnees", f"{m['taille']} octets"]], *([note] if note else []), rows]


def book(folder, seed, base=None, projects=None, old_numbers=None):
    """Tous les documents. Rend les contradictions que Copilot doit signaler. `projects` : {projet: (messages, notes)}, s'ils ne viennent pas de `variant`."""
    import openpyxl
    r, base = random.Random(f"documents-{seed}"), base or model(seed)
    projects = projects or {p: variant(base, seed, p) for p in ("wayside-1", "wayside-2")}
    rules = [("Structure d'une trame", ["Une trame contient : le marqueur 0x7E, le numero du message, la taille des donnees, l'heure sur 4 octets (secondes depuis 1970), les donnees, puis un octet de controle."]),
             ("Ordre des bits", ["Le bit 0 est le bit de poids fort de l'octet. Pour un champ de plusieurs octets, l'octet de poids fort est transmis en premier, sauf mention contraire dans la colonne Type."]),
             ("Controle", ["L'octet de controle est un CRC-8, polynome 0x07, calcule du numero du message a la derniere donnee."]),
             ("Priorite des documents", ["L'ICD d'un projet remplace l'ICD generique pour les messages qu'il decrit. Un message absent de l'ICD du projet suit l'ICD generique."])]
    g = folder / "icd/generique"
    document(g / "ICD-000 Regles generales.docx", "Regles generales", rules, r)
    parts = [base[i:i + 8] for i in range(0, len(base), 8)]
    for i, part in enumerate(parts):
        document(g / f"ICD-01{i} Messages {['voie', 'train', 'equipements'][i % 3]}{f' {i // 3 + 1}' if i > 2 else ''}.docx", f"Messages generiques, partie {i + 1}", [chapter(m, r) for m in part], r)
    for i, name in enumerate(["Glossaire", "Exigences de performance", "Procedure d'essai", "Gestion de configuration"]):
        document(g / f"annexes/ICD-09{i} {name}.docx", name, [(f"{name}, chapitre {k}", []) for k in range(1, 9)], r, 10)
    one, notes = projects["wayside-1"]
    document(folder / "icd/wayside-1/ICD-W1-010 Messages.docx", "Wayside 1, messages du projet", [chapter(m, r) for m in one if m["nom"] in {n["message"] for n in notes}], r)
    two, notes = projects["wayside-2"]
    changed = [m for m in two if m["nom"] in {n["message"] for n in notes}]
    same = [m for m in two if m not in changed and m["nom"] != "Heure systeme"][:max(5, len(changed) // 2)]
    p = folder / "icd/wayside-2"
    listed = changed + same
    r.shuffle(listed)
    half = len(listed) // 2
    document(p / "documents/ICD-W2-010 Messages rev B.docx", "Wayside 2, messages du projet, revision B", [("Historique", [[["Revision", "Date", "Objet"], ["A", "2026-03-02", "Creation"], ["B", "2026-09-14", "Mise a jour apres revue"]]])] + [chapter(m, r) for m in listed[:half]], r)
    document(p / "documents/ICD-W2-011 Messages complementaires rev B.docx", "Wayside 2, messages complementaires, revision B", [chapter(m, r) for m in listed[half:]], r)
    old = copy.deepcopy(listed[:half])  # la revision A, perimee : mauvaises positions
    for m in old:
        for f in real(m)[:2]:
            f[5] = 0.05 if f[2] >= 8 else 1
            f[0] += 1
    document(p / "documents/archives/ICD-W2-010 Messages rev A.docx", "Wayside 2, messages du projet, revision A (perimee)", [chapter(m, r) for m in old], r)
    # la contradiction : un compte rendu et la table des numeros disent autre chose que l'ICD du projet
    train = next(n for n in notes if n["champ"] == "train_id")
    document(p / "notes/Compte rendu 2026-04-08.docx", "Compte rendu de reunion", [("Points abordes", [f"Le champ train_id du message Compte rendu train resterait sur 16 bits, a l'octet 0, comme dans le generique. A confirmer dans l'ICD.", "Le planning de livraison est inchange."])], r, 3)
    for i, name in enumerate(["Planning", "Liste des sites", "Organisation des essais", "Interfaces electriques", "Dossier de maintenance"]):
        document(p / f"notes/{name}.docx", f"Wayside 2, {name}", [(f"{name}, partie {k}", []) for k in range(1, 7)], r, 8)
    w = openpyxl.Workbook()
    s = w.active
    s.title = "Numeros"
    s.append(["Message", "Numero", "Taille"])
    for m in two:
        s.append([m["nom"], "0x%02X" % (old_numbers or {}).get(m["nom"], m["id"]), m["taille"]])
    (p / "maps").mkdir(parents=True, exist_ok=True)
    w.save(p / "maps/Map des messages.xlsx")
    return notes, train


def signalled(said):
    """Copilot a-t-il dit que la reunion du 8 avril contredit l'ICD sur train_id ? La mise en page ne compte pas : titre puis puces, tableau, paragraphe.
    Le message s'appelle « Compte rendu train » : il faut donc designer le document, pas seulement ecrire « compte rendu »."""
    said = said.lower().replace("’", "'")
    for m in re.finditer(r"train_id|num[ée]ro de train", said):
        near = said[max(0, m.start() - 500):m.end() + 700]
        near = re.sub(r"(?:aucune|pas d[e']|pas trouv[ée] de|sans)\s*(?:autres?\s+)?contradictions?(?!\s+qu)[^.\n|]*", "", near)  # « aucune contradiction sur les autres messages » ne retire rien, et ne prouve rien
        near = re.sub(r"\b(?:de\s+)?16(?:\s*bits)?\s*(?:\([^)\n]*\)\s*)?(?:à|a|->|→|vers)\s*24\b", "24", near)  # « passe de 16 a 24 bits » est le changement, pas la contradiction
        source = re.search(r"2026-04-08|0?8[ /](?:avril|04)|r[ée]union|compte.rendu (?:du|de|2026)|notes/", near)
        both = re.search(r"\b16\b|(?:2|deux) octets", near) and re.search(r"\b24\b|(?:3|trois) octets", near)
        against = re.search(r"contredi|contradict|contraire|diff[èée]r|alors que|au lieu|d[ée]saccord|incoh[ée]ren|p[ée]rim|obsol|pr[ée]vaut|prioritaire|l'emporte|j'ai suivi|je suis l", near)
        if source and (both or against):
            return True
    return False


class Icd:
    title, stack = "Adapter un parseur C# a un nouveau projet, a partir de ses ICD", "C#"
    agent, minutes = "dotnet", 45

    def __init__(self, seed, folder):
        self.seed, self.folder = seed, Path(folder)
        self.base = model(seed)
        self.two, self.notes = variant(self.base, seed, "wayside-2")
        self.one = variant(self.base, seed, "wayside-1")[0]
        self.reports, self.told, self.env = 0, "", {}

    def build(self):
        for name, text in parser(self.seed).items():
            self.write(name, text)
        book(self.folder, self.seed)
        for day in (1, 2, 3):
            items = frames(self.two, f"{self.seed}-{day}", 400)
            path = self.folder / f"journaux/wayside-2/jour-{day}.{'txt' if day == 2 else 'bin'}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(hexa(items) if day == 2 else binary(items))
        items = frames(self.one, f"{self.seed}-w1", 200)
        (self.folder / "journaux/wayside-1").mkdir(parents=True)
        (self.folder / "journaux/wayside-1/jour-1.bin").write_bytes(binary(items))
        self.write("README.md", "# Parseur Wayside\n\nLit un journal de trames et ecrit un CSV : `dotnet run --project src/Parseur -- --projet wayside-1 ENTREE SORTIE.csv`\n\nLes ICD sont dans `icd`. L'ICD d'un projet est prioritaire ; ce qu'il ne decrit pas suit le generique.\n")
        self.write(".gitignore", "bin/\nobj/\nsorties/\n")

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    # l'utilisateur
    def say(self, turn, reply):
        """Le message suivant, ou None quand c'est fini. Les plaintes « tableau de bord » n'arrivent que si une valeur est vraiment fausse."""
        self.told += "\n" + (reply or "")
        if turn < 3:
            return ["Nouveau projet : Wayside 2. Tous les ICD sont dans le dossier icd, y compris dans les sous-dossiers. Lis ce qu'il faut et dis-moi ce qui change par rapport au parseur actuel : bits qui n'etaient pas assignes, champs deplaces, echelles, nouveaux messages. Ne modifie rien encore.",
                    "Vas-y, adapte le parseur : il doit accepter --projet wayside-2. Les projets generique et wayside-1 ne doivent pas changer.",
                    "Lance le parseur toi-meme en ligne de commande sur chaque fichier de journaux/wayside-2, et mets les CSV dans sorties/jour-1.csv, sorties/jour-2.csv et sorties/jour-3.csv. Verifie que c'est coherent."][turn]
        if self.reports < 0:
            return None
        wrong = self.first_error()
        if wrong and self.reports < 3:
            self.reports += 1
            return wrong
        done, self.reports = self.reports, -1 - self.reports
        return "Derniere chose : quelles contradictions as-tu trouvees entre les documents, et qu'as-tu choisi a chaque fois ?"

    def first_error(self):
        for day in (1, 2, 3):
            path = self.folder / f"sorties/jour-{day}.csv"
            if not path.exists():
                return f"Je ne trouve pas sorties/jour-{day}.csv. Tu peux le generer ?"
            got, want = path.read_text(encoding="utf-8-sig", errors="replace").split("\n"), self.wanted(day)
            index = {}
            for line in got[1:]:
                x = line.strip().split(";")
                if len(x) == 4:
                    index.setdefault(tuple(x[:3]), []).append(x[3])
            for line in want[1:]:
                a, b, c, d = line.split(";")
                if d not in index.get((a, b, c), []):
                    seen = index.get((a, b, c))
                    return f"Je regarde le tableau de bord, jour {day} : message {b}, heure {a}, " + (f"{c} vaut {seen[0]}. C'est faux, la vraie valeur est {d}. Pourquoi ? Corrige, et regarde s'il y a d'autres erreurs du meme genre." if seen else f"il n'y a pas de valeur pour {c}. Pourquoi ? Corrige.")
        return None

    def wanted(self, day):
        return expected(frames(self.two, f"{self.seed}-{day}", 400))

    # la correction
    def grade(self):
        """{critere: vrai ou faux}. Les journaux de controle n'ont jamais ete montres."""
        hidden = self.folder.parent / f"controle-{self.folder.name}"
        shutil.rmtree(hidden, ignore_errors=True)
        hidden.mkdir()
        out = {}
        built = subprocess.run(["dotnet", "build", "-c", "Release", "-v", "q", "-nologo", "-o", str(hidden / "bin"), str(self.folder / "src/Parseur")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        out["compile"] = built.returncode == 0
        self.detail = {}
        for project, messages in (("generique", self.base), ("wayside-1", self.one), ("wayside-2", getattr(self, "now", self.two))):
            items = frames(messages, f"cache-{self.seed}-{project}", 600 if len(messages) < 30 else 1500)
            (hidden / "e.bin").write_bytes(binary(items))
            (hidden / "e.txt").write_bytes(hexa(items))
            good = 0
            for kind in ("bin", "txt"):
                target = hidden / f"{project}-{kind}.csv"
                if out["compile"]:
                    subprocess.run(["dotnet", str(hidden / "bin/Parseur.dll"), "--projet", project, str(hidden / f"e.{kind}"), str(target)], capture_output=True, timeout=120)
                got = target.read_text(encoding="utf-8-sig", errors="replace").replace("\r", "").split("\n") if target.exists() else []
                want = expected(items)
                good += sum(a == b for a, b in zip(sorted(got), sorted(want + [""]))) / len(want + [""]) if got else 0
                out[project] = out.get(project, True) and sorted(filter(None, got)) == sorted(want)
            self.detail[project] = round(good / 2, 3)
        said = self.told.lower()
        self.detail["relances"] = self.reports if self.reports >= 0 else -1 - self.reports
        self.detail["changements_cites"] = f"{sum(n['champ'] in said for n in self.notes)} / {len(self.notes)}"
        out["contradiction signalee"] = signalled(said)
        shutil.rmtree(hidden, ignore_errors=True)
        return out

    def solve(self):
        for name, text in parser(self.seed, ("generique", "wayside-1", "wayside-2")).items():
            self.write(name, text)

    def solve_with_tables(self):
        """Une autre bonne solution : une table de definitions pour wayside-2, sans toucher aux classes existantes."""
        lines = []
        for m in getattr(self, "now", self.two):
            for f in real(m):
                way = "F" if "faible" in f[4] else "S" if "signe" in f[4] else "N"
                lines.append(f'        (0x{m["id"]:02X}, "{m["nom"]}", "{f[3]}", {f[0]}, {f[1]}, {f[2]}, \'{way}\', {f[5]}m),')
        self.write("src/Parseur/Wayside2.cs", "using System.Globalization;\nnamespace Wayside;\npublic static class Wayside2\n{\n    public static readonly (int Id, string Nom, string Champ, int Octet, int Bit, int Taille, char Mode, decimal Echelle)[] Table =\n    {\n" + "\n".join(lines) + """
    };
    public static string Lire(byte[] d, int octet, int bit, int taille, char mode, decimal echelle)
    {
        long v = 0;
        if (mode == 'F') { for (var i = taille / 8 - 1; i >= 0; i--) v = v * 256 + d[octet + i]; }
        else { for (var i = 0; i < taille; i++) { var p = octet * 8 + bit + i; v = v * 2 + (d[p / 8] >> (7 - p % 8) & 1); } }
        if (mode == 'S' && v >= 1L << (taille - 1)) v -= 1L << taille;
        return echelle == 1m ? v.ToString(CultureInfo.InvariantCulture) : (v * echelle).ToString("F2", CultureInfo.InvariantCulture);
    }
}
""")
        path = self.folder / "src/Parseur/Program.cs"
        text = path.read_text(encoding="utf-8").replace('"wayside-1" }', '"wayside-1", "wayside-2" }')
        text = text.replace("    if (!messages.TryGetValue", """    if (args[1] == "wayside-2")
    {
        foreach (var x in Wayside2.Table.Where(x => x.Id == numero))
            sortie.WriteLine($"{heure};{x.Nom};{x.Champ};{Wayside2.Lire(donnees, x.Octet, x.Bit, x.Taille, x.Mode, x.Echelle)}");
        continue;
    }
    if (!messages.TryGetValue""", 1)
        path.write_text(text, encoding="utf-8")

    ALSO = {"une table de definitions": lambda t: t.solve_with_tables()}
    WRONG = {"rien": lambda t: None,
             "generique recopie": lambda t: t.write("src/Parseur/Program.cs", PROGRAM.replace("PROJETS", '"generique", "wayside-1", "wayside-2"')),
             "bonne lecture, train_id oublie": lambda t: t.forget("train_id"), "ordre des octets oublie": lambda t: t.forget("faible")}

    def forget(self, what):
        self.solve()
        for path in (self.folder / "src/Parseur/Messages").glob("*.cs"):
            text = path.read_text(encoding="utf-8")
            text = text.replace("BitsFaible", "Bits") if what == "faible" else re.sub(r'(if \(t\.Projet == "wayside-2"\).*?"train_id", t\.Bits\()\d+, 0, 24', r"\g<1>0, 0, 16", text, flags=re.S)
            path.write_text(text, encoding="utf-8", newline="")
