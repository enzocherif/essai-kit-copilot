"""Le guide : les commandes qu'il donne existent, et elles changent avec le PC et le projet."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1] / "kit"
sys.path[:0] = [str(KIT / ".github/eco"), str(KIT)]
import guide as G  # noqa: E402

TOKENS = ["GITLAB_HOST", "GH_HOST", "AZURE_DEVOPS_URL", "GITLAB_TOKEN", "GITHUB_TOKEN", "GH_TOKEN", "AZURE_DEVOPS_EXT_PAT", "JENKINS_URL", "JENKINS_USER", "JENKINS_TOKEN"]


@pytest.fixture
def pc(monkeypatch, tmp_path):
    """Un PC et un projet inventes : pc(programmes, navigateur, adresse, fichiers, modules)."""
    for name in TOKENS:
        monkeypatch.delenv(name, raising=False)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    def build(programs=(), browser="", remote="", files=(), modules=()):
        monkeypatch.setattr(G, "has", lambda p: p in programs)
        monkeypatch.setattr(G, "browser", lambda: browser)
        monkeypatch.setattr(G, "module", lambda m: m in modules)
        if remote:
            subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", remote], check=True)
        for name in files:
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).write_text("x", encoding="utf-8")
        return tmp_path
    return build


@pytest.mark.parametrize("remote, files, name, missing", [
    ("https://gitlab.example.com/a/b.git", [".gitlab-ci.yml"], "gitlab", "GITLAB_TOKEN"),
    ("git@gitlab.example.com:a/b.git", [".gitlab-ci.yml"], "gitlab", "GITLAB_TOKEN"),
    ("https://github.com/a/b.git", [".github/workflows/x.yml"], "github", "gh auth login"),
    ("https://github.com/a/b.git", [], "", ""),
    ("https://github.com/a/b.git", ["azure-pipelines.yml"], "azure", '"service": "azure"'),
    ("https://github.com/a/b.git", ["Jenkinsfile"], "jenkins", "JENKINS_URL"),
    ("https://dev.azure.com/org/projet/_git/b", ["azure-pipelines.yml"], "azure", "az login"),
    ("https://bitbucket.org/a/b.git", [], "", ""),
    ("https://codeberg.org/a/b.git", [], "", ""),
    ("https://git.exemple.com/a/b.git", [".gitlab-ci.yml"], "gitlab", "GITLAB_HOST=git.exemple.com"),
    ("https://github.exemple.com/a/b.git", [".github/workflows/x.yml"], "github", "GH_ENTERPRISE_TOKEN"),
    ("/srv/git/x.git", [], "", ""), ("../x.git", ["Jenkinsfile"], "jenkins", "JENKINS_URL"), ("C:/repos/x.git", [], "", ""),
    ("", [], "", "")])
def test_service(pc, remote, files, name, missing):
    project = pc(remote=remote, files=files)
    found, _, ready, lacks = G.service(project)
    assert found == name and missing in lacks and ready == (not lacks)


def test_token_makes_it_ready(pc, monkeypatch):
    project = pc(remote="https://gitlab.example.com/a/b.git")
    assert "not ready" in G.pipeline(project)
    monkeypatch.setenv("GITLAB_TOKEN", "x")
    assert "GITLAB_HOST" in G.pipeline(project)
    monkeypatch.setenv("GITLAB_HOST", "gitlab.example.com")
    text = G.pipeline(project)
    assert "not ready" not in text and "attendre_ci.py" in text and "GitLab" in text


def test_choice_in_config_wins(pc, monkeypatch):
    project = pc(remote="https://github.com/a/b.git", files=[".github/workflows/x.yml", ".github/eco/config.json"])
    (project / ".github/eco/config.json").write_text('{"ci": {"service": "jenkins", "project": "Dossier/travail"}}', encoding="utf-8")
    for name in TOKENS[-3:]:
        monkeypatch.setenv(name, "x")
    assert G.service(project)[0] == "jenkins" and G.service(project)[2]


def test_website_follows_the_computer(pc):
    project = pc(programs=["npx"], browser="msedge")
    assert "--browser=msedge" in G.website(project) and G.CLI in G.website(project)
    pc(modules=["playwright"], browser="chrome")
    assert 'channel="chrome"' in G.website(project) and "npx" not in G.website(project)
    pc(browser="chrome")
    text = G.website(project)
    assert "No browser can be driven" in text and "npx" not in text and "Node.js missing" in text
    pc(programs=["npx"])
    assert "Edge or Chrome missing" in G.website(project)


def test_pdf_is_only_announced_when_missing(pc):
    project = pc()
    assert "pip install pdfplumber" in G.documents(project)
    pc(modules=["pdfplumber"])
    assert "pip install" not in G.documents(project)


def test_every_command_exists(pc):
    """Un guide qui donne une commande fausse coute plus cher que pas de guide."""
    project = pc(programs=["npx"], browser="chrome", remote="https://gitlab.example.com/a/b.git")
    texts = [topic(project) for topic in G.TOPICS.values()]
    texts += [p.read_text(encoding="utf-8") for p in (KIT / ".github").rglob("*.md")]
    seen = set()
    for script, word in re.findall(r"\.github/eco/(\w+)\.py(?: ([a-z]+)\b)?", "\n".join(texts)):
        source = KIT / ".github/eco" / f"{script}.py"
        assert source.is_file(), script
        if word:
            assert word in source.read_text(encoding="utf-8"), (script, word)
        seen.add(script)
    assert {"documents", "apercu", "attendre_ci", "temoin", "relire", "guide"} <= seen
    named = re.search(r"Four kinds of work (.*)", (KIT / ".github/copilot-instructions.md").read_text(encoding="utf-8"))[1]
    assert set(re.findall(r"\(`(\w+)`\)", named)) == {"documents", "data", "pipeline", "website"}


def test_company_block_is_told_not_avoided(pc, monkeypatch):
    project = pc(programs=["npx"], browser="msedge")
    assert "never look for a way round" in G.website(project)
    monkeypatch.setattr(G, "company_rules", lambda: [(None, "votre entreprise bloque les serveurs MCP", "x")])
    assert any("MCP" in text for _, text, _ in G.computer(project))


def test_command_line(tmp_path):
    def run(*args):
        return subprocess.run([sys.executable, str(KIT / ".github/eco/guide.py"), *args], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    for topic in [*G.TOPICS, "pc"]:
        done = run(topic)
        assert done.returncode == 0 and done.stdout.strip() and not done.stderr, (topic, done.stderr)
        assert len(done.stdout) < 2500, topic  # chaque caractere est paye
    assert run("inconnu").returncode == 2 and "documents" in run().stdout
