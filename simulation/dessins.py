"""Les schemas pour comprendre : aucun calcul ici, seulement des dessins. Les chiffres sont donnes par analyse.py et metiers.py."""
from statistiques import bar, number, svg, text


def whole(n):
    return f"{n:,.0f}".replace(",", "\u00a0")


def frame(x, y, w, h, theme, stroke, fill=None):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill or theme["surface"]}" stroke="{stroke}" stroke-width="1.5"/>'


def before_after(theme, f):
    """La meme demande, sans et avec. f : les moyennes mesurees, [sans, avec]."""
    body = [text(400, 36, "La même demande, la même réponse", theme, 20, weight=600, anchor="middle"),
            text(400, 59, "Moyenne de 2 000 demandes identiques des deux côtés, avec un modèle rapide", theme, 13, True, anchor="middle")]
    most = max(f["debut"])
    for i, (x, name, color) in enumerate(((24, "Copilot bien réglé", theme["normal"]), (412, "Avec la boîte à outils", theme["tool"]))):
        body += [frame(x, 80, 364, 252, theme, color), text(x + 20, 110, name, theme, 16, weight=600),
                 text(x + 20, 142, "Envoyé au modèle avant de lire votre code", theme, 12.5, True), bar(x + 20, 151, f["debut"][i] / most * 200, 20, color),
                 text(x + 20 + f["debut"][i] / most * 200 + 8, 166, f"{whole(round(f['debut'][i], -2))} tokens", theme, 13, weight=600),
                 text(x + 20, 198, "Allers-retours avec le modèle", theme, 12.5, True)]
        count = round(f["appels"][i])
        body += [f'<circle cx="{x + 28 + 22 * k}" cy="216" r="8" fill="{color}"/>' for k in range(count)] + [text(x + 28 + 22 * count, 221, str(count), theme, 13, weight=600)]
        body += [text(x + 20, 256, "Prix d'une demande", theme, 12.5, True), text(x + 20, 292, number(f["prix"][i]), theme, 32, weight=600), text(x + 104, 292, "crédit", theme, 14, True),
                 text(x + 200, 256, "Demandes pour 1 $", theme, 12.5, True), text(x + 200, 292, whole(100 / f["prix"][i]), theme, 32, weight=600), text(x + 20, 318, "1 crédit = 0,01 $", theme, 11.5, True)]
    return svg(800, 350, theme, f"La même demande : {number(f['prix'][0])} crédit avec Copilot, {number(f['prix'][1])} avec la boîte à outils", body)


def words(theme):
    """Un aller-retour, avec le nom de chaque chose."""
    ink = {**theme, "ink": "#ffffff", "soft": "#ffffff"}
    body = [text(24, 34, "Un aller-retour avec le modèle, morceau par morceau", theme, 18, weight=600), text(24, 56, "Une petite demande en compte environ cinq. Tout ceci repart à chaque fois.", theme, 13, True)]
    parts = [(250, theme["normal"], "Liste d'outils", "« voici tout ce que", "tu peux faire »"), (150, theme["soft"], "Consignes", "« voici comment", "travailler »"), (190, theme["ink"], "Conversation", "votre demande,", "le code déjà lu")]
    x = 24
    for i, (w, color, name, a, b) in enumerate(parts):
        inside = ink if i < 2 else {**theme, "ink": theme["surface"], "soft": theme["surface"]}
        body += [f'<rect x="{x}" y="82" width="{w - 4}" height="78" rx="6" fill="{color}"/>', text(x + w / 2 - 2, 108, name, inside, 14.5, weight=600, anchor="middle"), text(x + w / 2 - 2, 128, a, inside, 12, anchor="middle"), text(x + w / 2 - 2, 145, b, inside, 12, anchor="middle")]
        x += w
    body += [f'<path d="M620 121h36" stroke="{theme["soft"]}" stroke-width="2"/><path d="M664 121l-10 -5v10z" fill="{theme["soft"]}"/>', frame(668, 82, 108, 78, theme, theme["tool"]), text(722, 116, "Modèle", theme, 14.5, weight=600, anchor="middle"), text(722, 136, "répond", theme, 12, True, anchor="middle")]
    rows = [("Token", "Un morceau de mot. 1 000 tokens : environ 750 mots, une page et demie."), ("Cache", "Ce qui a déjà été envoyé coûte 10 à 20 fois moins cher à relire. Moins cher, pas gratuit."),
            ("Outil", "Une action que le modèle peut demander : lire un fichier, lancer une commande…"), ("Serveur MCP", "Un programme qui ajoute des outils : tickets, wiki, pipelines. Souvent plusieurs dizaines d'un coup."), ("Crédit", "L'unité de facturation de Copilot : 0,01 $.")]
    for i, (name, what) in enumerate(rows):
        y = 200 + 27 * i
        body += [text(24, y, name, theme, 13.5, weight=600), text(130, y, what, theme, 13)]
    return svg(800, 330, theme, "Ce que contient un aller-retour : liste d'outils, consignes, conversation", body)


def ladder(theme, rungs):
    """Les niveaux de preuve, du plus controle au plus reel. rungs : (titre, nombre, ce que ca prouve, ce que ca ne prouve pas)."""
    body = [text(24, 34, "Ce qui est prouvé, et par quoi", theme, 18, weight=600), text(24, 56, "Du plus contrôlé, en haut, au plus proche de votre travail, en bas.", theme, 13, True),
            text(330, 86, "Ce que cela prouve", theme, 12.5, True, weight=600), text(566, 86, "Ce que cela ne prouve pas", theme, 12.5, True, weight=600)]
    for i, (name, count, yes, no) in enumerate(rungs):
        y = 98 + 74 * i
        body += [frame(24, y, 752, 64, theme, theme["box"]), f'<rect x="24" y="{y}" width="{6}" height="64" rx="3" fill="{theme["tool"]}"/>', text(46, y + 27, name, theme, 14.5, weight=600), text(46, y + 47, count, theme, 12.5, True)]
        for x, lines in ((330, yes), (566, no)):
            body += [text(x, y + (27 if len(lines) > 1 else 37) + 19 * k, line, theme, 13, soft=x > 400) for k, line in enumerate(lines)]
    return svg(800, 98 + 74 * len(rungs) + 6, theme, "Les niveaux de preuve", body)


def levers(theme, name, bars):
    """Ce que chaque changement enleve a la facture d'une personne. bars : (nom, dollars par mois)."""
    body = [text(24, 34, "Par où commencer ? La consommation d'une personne, un changement à la fois", theme, 18, weight=600), text(24, 56, f"{name}, par mois, avant de retirer les crédits inclus dans la licence. Simulation, habitudes supposées.", theme, 13, True)]
    most = max(v for _, v in bars)
    for i, (label, value) in enumerate(bars):
        y = 78 + 40 * i
        color = theme["normal"] if i == 0 else theme["tool"] if i == len(bars) - 1 else theme["box"]
        body += [text(300, y + 18, label, theme, 13.5, weight=600 if i in (0, len(bars) - 1) else 400, anchor="end"), bar(314, y, value / most * 360, 26, color), text(314 + value / most * 360 + 9, y + 18, f"{value:.0f} $", theme, 14, weight=600)]
        if i:
            body.append(text(314 + value / most * 360 + 50, y + 18, f"−{100 * (1 - value / bars[0][1]):.0f} %", theme, 13, True))
    return svg(800, 78 + 40 * len(bars) + 8, theme, "La consommation mensuelle d'une personne selon le réglage changé", body)


def waterfall(theme, steps):
    """Le prix, piece apres piece. steps : pour chaque famille, (nom, prix apres cette piece, prouve ?)."""
    body = [text(24, 34, "Quelle pièce fait baisser le prix ?", theme, 18, weight=600), text(24, 56, "Prix moyen d'une demande, en crédits, en ajoutant une pièce à la fois. Les mêmes cas partout.", theme, 13, True)]
    for side, (family, rows) in enumerate(steps):
        left = 24 + 392 * side
        body.append(text(left, 88, family, theme, 14.5, weight=600))
        most = rows[0][1]
        for i, (name, value) in enumerate(rows):
            y = 100 + 58 * i
            before = rows[i - 1][1] if i else 0
            wide = lambda v: v / most * 290
            color = theme["normal"] if i == 0 else theme["tool"] if i == len(rows) - 1 else theme["soft"]
            body += [text(left, y + 13, name, theme, 13, weight=600 if i in (0, len(rows) - 1) else 400), bar(left, y + 20, wide(value), 20, color)]
            if i and before > value:
                body.append(f'<rect x="{left + wide(value) + 1:.1f}" y="{y + 20}" width="{wide(before) - wide(value):.1f}" height="20" fill="none" stroke="{theme["soft"]}" stroke-dasharray="3 3"/>')
            body.append(text(left + max(wide(value), wide(before)) + 8, y + 35, number(value) + (f"  ({'−' if value < before else '+'}{abs(100 * (1 - value / before)):.0f} %)" if i else ""), theme, 12.5, weight=600))
    return svg(800, 100 + 58 * max(len(r) for _, r in steps) + 6, theme, "Le prix d'une demande en ajoutant une pièce à la fois", body)
