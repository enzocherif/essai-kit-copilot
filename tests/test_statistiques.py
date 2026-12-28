import re, subprocess, sys
from pathlib import Path
from urllib.parse import unquote
from xml.dom import minidom

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mesures"))
import statistiques as S


def test_everything_is_up_to_date():
    done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "mesures/statistiques.py"), "--verifier"], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr


def test_figures():
    stats = S.summary(S.load())
    assert round(stats["complexe"]["gain"], 2) == 0.56 and round(stats["mcp-reel"]["gain"], 2) == 0.45
    assert all(s["worst"] <= s["gain"] + 1e-9 for s in stats.values())


def test_rows():
    for row in S.load():
        assert row["demande"] in S.NAMES and row["reglage"] in ("normal", "boite", "boite-avant", "agent-python") and row["juste"] in ("oui", "non") and row["credits"] > 0


def test_images_are_valid():
    images = list((ROOT / "mesures/images").glob("*.svg"))
    names = {i.stem.rsplit("-", 1)[0] for i in images}
    assert {i.stem for i in images} == {f"{n}-{shade}" for n in names for shade in ("clair", "sombre")}
    pages = "".join(p.read_text(encoding="utf-8") for p in ROOT.rglob("*.md"))
    assert not [n for n in names if f"{n}-clair.svg" not in pages], "image que plus aucune page ne montre"
    for image in images:
        minidom.parse(str(image))


def test_links():
    for page in [ROOT / "README.md", ROOT / "PLAN-DE-TEST.md", ROOT / "ETUDE.md", ROOT / "simulation/SIMULATION.md", ROOT / "simulation/METIERS.md", ROOT / "simulation/FICHES.md", *(ROOT / "kit").glob("*.md")]:
        text = page.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)#\s]+)\)|(?:src|srcset)=\"([^\"]+)\"", text):
            link = unquote(link[0] or link[1])
            assert link.startswith("http") or (page.parent / link).exists(), (page.name, link)
