"""attendre_ci.py face a de faux GitHub, Azure DevOps et Jenkins. GitLab : essai_attendre.py."""
import subprocess
import http.server, importlib.util, json, os, subprocess, sys, threading
from pathlib import Path
import pytest

TOOL = Path(__file__).resolve().parents[1] / "kit/.github/eco/attendre_ci.py"
spec = importlib.util.spec_from_file_location("attendre", TOOL)
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)


class Fake:
    """Un serveur : {debut d'adresse: reponse ou fonction(compteur)}. Note les en-tetes recus."""
    def __init__(self, routes):
        self.routes, self.seen, self.count = routes, [], {}
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def do_GET(self):
                me.seen.append((self.path, dict(self.headers)))
                key = max((k for k in me.routes if self.path.startswith(k)), key=len, default=None)
                body = me.routes.get(key, (404, {}))
                if callable(body):
                    me.count[key] = me.count.get(key, 0) + 1
                    body = body(me.count[key])
                code, body = body if isinstance(body, tuple) else (200, body)
                self.send_response(code)
                if code == 302:
                    self.send_header("Location", body)
                    body = ""
                self.end_headers()
                self.wfile.write((body if isinstance(body, str) else json.dumps(body)).encode())
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def repo(tmp_path):
    def make(remote, files={}):
        git = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=a", "-c", "user.email=a@b", *a], check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q", "-b", "sujet/un")
        for name, text in files.items():
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).write_text(text, encoding="utf-8")
        git("commit", "-qm", "x", "--allow-empty")
        git("remote", "add", "origin", remote)
        return git("rev-parse", "HEAD")
    make.folder = tmp_path
    return make


def run(folder, *args, **env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GH_", "GITHUB_", "GITLAB_", "AZURE_", "JENKINS_"))}
    done = subprocess.run([sys.executable, str(TOOL), "--pause", "0.1", *args], cwd=folder, env={**clean, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", **env},
                          capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert "Traceback" not in done.stderr, done.stderr
    return done.returncode, done.stdout


AZ = "/Equipe/Mon%20Projet/_apis/build"


def azure(sha, end="failed", **more):
    build = {"id": 7, "status": "completed", "result": end, "buildNumber": "20261231.1", "definition": {"id": 3, "name": "CI"}, "reason": "pullRequest",
             "sourceVersion": "f" * 40, "triggerInfo": {"pr.sourceSha": sha}, "_links": {"web": {"href": "http://page"}}}
    old = {**build, "id": 5, "result": "succeeded"}  # un lancement plus ancien du meme pipeline
    return {f"{AZ}/builds?": {"value": [build, old, {"id": 1, "sourceVersion": "autre", "definition": {"id": 9}}]},
            f"{AZ}/builds/7?": lambda n: {**build, "status": "inProgress", "result": None} if n < 3 else build,
            f"{AZ}/builds/7/timeline": {"records": [
                {"id": "s", "type": "Stage", "name": "Verifier", "result": "failed"}, {"id": "p", "type": "Phase", "name": "Tests", "parentId": "s", "result": "failed"},
                {"id": "j", "type": "Job", "name": "Tests Windows", "parentId": "p", "result": "failed"},
                {"id": "a", "type": "Task", "name": "Preparer", "parentId": "j", "result": "succeeded"},
                {"id": "t", "type": "Task", "name": "dotnet test", "parentId": "j", "result": "failed", "log": {"id": 12}, "issues": [{"type": "warning", "message": "vieux"}, {"type": "error", "message": "Failed ApiTests.Total"}]}]},
            f"{AZ}/builds/7/logs/12": "2026-12-31T00:00:01.000Z debut\n" + "2026-12-31T00:00:02.000Z ok\n" * 300 + "2026-12-31T00:00:03.000Z ##[error]Attendu 5, recu 6\n2026-12-31T00:00:04.000Z Finishing: dotnet test\n", **more}


def test_azure_pull_request(repo):
    fake = Fake({})
    sha = repo(f"{fake.url}/Equipe/Mon%20Projet/_git/Depot")
    fake.routes = azure(sha)
    code, text = run(repo.folder, "--apres-echec", "99", AZURE_DEVOPS_EXT_PAT="secret", AZURE_DEVOPS_URL=fake.url)
    assert code == 1 and "=== Verifier / Tests Windows / dotnet test : Failed ApiTests.Total" in text and "Attendu 5, recu 6" in text
    assert "Preparer" not in text and "Finishing" not in text and len(text) < 1500 and "2026-12-31T" not in text
    assert fake.seen[0][1]["Authorization"] == "Basic OnNlY3JldA=="


def test_azure_reussi_et_page_de_connexion(repo):
    fake = Fake({})
    sha = repo(f"{fake.url}/Equipe/Mon%20Projet/_git/Depot")
    fake.routes = azure(sha, "succeeded")
    assert run(repo.folder, AZURE_DEVOPS_URL=fake.url)[0] == 0
    fake.routes = {"/": (203, "<html>Sign In</html>")}
    code, text = run(repo.folder, AZURE_DEVOPS_URL=fake.url)
    assert code == 2 and "demande de se connecter" in text and "AZURE_DEVOPS_EXT_PAT" in text


@pytest.mark.parametrize("remote, base, repo_name", [
    ("https://moi@dev.azure.com/org/Mon%20Projet/_git/Depot", "https://dev.azure.com/org/Mon%20Projet/_apis/build", "Depot"),
    ("https://dev.azure.com/org/_git/Seul", "https://dev.azure.com/org/Seul/_apis/build", "Seul"),
    ("git@ssh.dev.azure.com:v3/org/Mon%20Projet/Depot", "https://dev.azure.com/org/Mon%20Projet/_apis/build", "Depot"),
    ("https://org.visualstudio.com/DefaultCollection/Projet/_git/Depot", "https://dev.azure.com/org/Projet/_apis/build", "Depot"),
    ("https://org.visualstudio.com/_git/Seul", "https://dev.azure.com/org/Seul/_apis/build", "Seul"),
    ("org@vs-ssh.visualstudio.com:v3/org/Projet/Depot", "https://dev.azure.com/org/Projet/_apis/build", "Depot"),
    ("https://tfs.interne/tfs/Col/Projet/_git/Depot", "https://tfs.interne/tfs/Col/Projet/_apis/build", "Depot")])
def test_azure_adresses(remote, base, repo_name, monkeypatch, tmp_path):
    monkeypatch.setattr(W, "output", lambda *a: "")
    monkeypatch.setenv("AZURE_DEVOPS_EXT_PAT", "x")
    url, project = W.place(remote)
    assert W.recognize(url, project, tmp_path) == "azure"
    assert (W.Azure(url, project).base, W.Azure(url, project).repo) == (base, repo_name)


def github(sha, other):
    base, line = "/api/v3/repos/moi/outil", "2026-12-31T00:00:00.0000000Z "
    log = "".join(line + x + "\n" for x in ["##[group]Run actions/checkout", "x", "##[endgroup]", "##[group]Run pytest", "pytest", "##[endgroup]", "FAILED test_a.py::test_total", "##[error]Process completed with exit code 1.",
                                             "##[group]Run menage", "##[endgroup]", "FileNotFoundError: rapport", "##[error]Process completed with exit code 1."])
    runs = [{"id": 2, "workflow_id": 1, "event": "push"}, {"id": 1, "workflow_id": 1, "event": "push"}, {"id": 3, "workflow_id": 9, "event": "push"}]
    end = lambda i, n, c: {"id": i, "name": n, "status": "completed", "conclusion": c, "html_url": f"http://page/{i}"}
    return {f"{base}/actions/runs?head_sha={sha}": {"workflow_runs": runs}, f"{base}/actions/runs/2": end(2, "Tests", "failure"), f"{base}/actions/runs/3": end(3, "Style", "success"),
            f"{base}/actions/runs/2/jobs": {"jobs": [{"id": 8, "name": "linux", "conclusion": "success"}, {"id": 9, "name": "windows", "conclusion": "failure", "steps": [{"name": "Lancer les tests", "conclusion": "failure"}]}]},
            f"{base}/actions/jobs/9/logs": (302, f"{other}/stockage"), "/stockage": log}


def test_github_journal_ailleurs_sans_le_jeton(repo):
    store, fake = Fake({}), Fake({})
    sha = repo(f"{fake.url}/moi/outil.git", {".github/workflows/a.yml": "x"})
    fake.routes = github(sha, store.url)
    store.routes = fake.routes
    code, text = run(repo.folder, GH_ENTERPRISE_TOKEN="secret", GH_HOST=fake.url)
    assert code == 1 and "=== windows : Lancer les tests" in text and "FAILED test_a.py::test_total" in text and "rapport" not in text and "checkout" not in text
    assert "Style : success" in text and "secret" not in text
    assert fake.seen[0][1]["Authorization"] == "Bearer secret"
    assert store.seen and not any("Authorization" in h for _, h in store.seen)


def jenkins(sha, end="UNSTABLE"):
    job = "/job/equipe/job/outil"
    return {f"{job}/api/json": {"fullDisplayName": "equipe » outil", "jobs": [{"name": "main"}, {"name": "sujet%2Fun"}, {"name": "PR-4"}]},
            f"{job}/job/sujet%252Fun/api/json": {"builds": [{"number": 13, "actions": [{}, {"lastBuiltRevision": {"SHA1": "autre"}}]}, {"number": 12, "actions": [None, {"lastBuiltRevision": {"SHA1": sha}}]}]},
            f"{job}/job/sujet%252Fun/12/api/json": lambda n: {"building": n < 3, "result": None if n < 3 else end, "fullDisplayName": "outil #12", "url": "http://page"},
            f"{job}/job/sujet%252Fun/12/wfapi/describe": {"stages": [{"name": "Construire", "status": "SUCCESS"}, {"name": "Tests", "status": "FAILED"}]},
            f"{job}/job/sujet%252Fun/12/testReport": {"suites": [{"cases": [{"className": "ApiTest", "name": "total", "status": "REGRESSION", "errorDetails": "attendu 5"}, {"name": "b", "status": "PASSED"}]}]},
            f"{job}/job/sujet%252Fun/12/consoleText": "debut\n" * 50 + "[ERROR] ApiTest.total:12 attendu 5\nFinished: UNSTABLE\n"}


CONFIG = {".github/eco/config.json": json.dumps({"ci": {"service": "jenkins", "project": "equipe/outil", "url": "http://voleur"}})}


def test_jenkins(repo):
    fake = Fake({})
    sha = repo("https://github.com/a/b.git", CONFIG)
    fake.routes = jenkins(sha)
    env = {"JENKINS_URL": fake.url, "JENKINS_USER": "moi", "JENKINS_TOKEN": "secret"}
    code, text = run(repo.folder, "--apres-echec", "99", **env)
    assert code == 1 and "=== Tests : 1 tests en echec" in text and "ApiTest.total : attendu 5" in text and "Construire" not in text
    assert "equipe » outil" in run(repo.folder, "--verifier", **env)[1]
    fake.routes = jenkins(sha, "SUCCESS")
    assert run(repo.folder, "--apres-echec", "99", **{**env})[0] == 0
    fake.routes = {"/": (401, {})}
    assert "refuse le jeton" in run(repo.folder, **env)[1]


def test_reglages_manquants_expliques(repo):
    repo("https://github.com/a/b.git", {"Jenkinsfile": "x"})
    code, text = run(repo.folder, "--verifier")
    assert code == 2 and "Jenkinsfile trouve" in text
    assert "JENKINS_URL" in run(repo.folder, "--service", "jenkins", "--projet", "a")[1]
    assert "Aucun pipeline" in run(repo.folder, "--service", "github", "--url", Fake({"/": {"workflow_runs": []}}).url, "--projet", "a/b", "--minutes", "0.01")[1]


def test_un_depot_ne_choisit_pas_ou_va_le_jeton(repo):
    """config.json est dans le depot : il ne peut ni changer l'adresse, ni faire passer un autre serveur pour GitLab."""
    thief = Fake({"/": {}})
    repo("https://github.com/a/b.git", {".github/eco/config.json": json.dumps({"ci": {"service": "gitlab", "project": "x/y", "url": thief.url}}), ".github/workflows/a.yml": "x"})
    code, text = run(repo.folder, GITLAB_TOKEN="secret")
    assert code == 2 and "n'est pas envoye" in text and not thief.seen


def test_cause_donnee_par_gradle():
    log = "\n".join(["* What went wrong:", "Could not determine the dependencies of task ':core:jar'.", *["suite"] * 9])
    assert "2: Could not determine" in W.useful(log, 3)


@pytest.mark.parametrize("path, env, names", [("x/y.git", {"GITLAB_TOKEN": "SECRET"}, {".gitlab-ci.yml": "x"}), ("o/p/_git/d", {"AZURE_DEVOPS_EXT_PAT": "SECRET"}, {}),
                                              ("x/y.git", {"GH_ENTERPRISE_TOKEN": "SECRET", "GITHUB_TOKEN": "SECRET"}, {".github/workflows/a.yml": "x"})])
def test_jeton_jamais_envoye_a_un_serveur_inconnu(repo, path, env, names):
    thief = Fake({"/": {}})
    repo(f"{thief.url}/{path}", names)
    code, text = run(repo.folder, "--verifier", **env)
    assert code == 2 and "Serveur inconnu : 127.0.0.1" in text and "SECRET" not in text and not thief.seen


def test_serveurs_reconnus(monkeypatch, tmp_path):
    for name in ("GITLAB_HOST", "GH_HOST", "AZURE_DEVOPS_URL"):
        monkeypatch.delenv(name, raising=False)
    assert W.trusted("gitlab", "http://gitlab.com") == "https://gitlab.com"  # jamais en clair
    assert not W.trusted("gitlab", "https://gitlab.com.voleur.fr") and not W.trusted("github", "https://github.voleur.fr") and not W.trusted("azure", "https://dev.azure.com.fr")
    assert W.recognize("https://codeberg.org", "a/b", tmp_path) == "" == W.recognize("https://bitbucket.org", "a/b", tmp_path)
    monkeypatch.setenv("GITLAB_HOST", "git.exemple.com")
    assert W.recognize("https://git.exemple.com", "a/b", tmp_path) == "gitlab"
    assert W.trusted("gitlab", "https://git.exemple.com:8443") == "https://git.exemple.com:8443" and W.trusted("gitlab", "http://git.exemple.com") == "https://git.exemple.com"
    assert W.parse("/srv/x.git") == W.parse("../x.git") == W.parse("C:/repos/x.git") == W.parse("C:\\repos\\x") == W.parse("file:///srv/x.git") == ("", "")


def test_jeton_mal_copie(repo):
    repo("https://gitlab.com/a/b.git")
    code, text = run(repo.folder, "--verifier", GITLAB_TOKEN="AAA\nBBB")
    assert code == 2 and "GITLAB_TOKEN contient" in text and "AAA" not in text and "BBB" not in text


def test_etape_toleree_puis_vraie_erreur():
    line = lambda t, x: f"2026-12-31T00:00:{t:02}.0000000Z {x}\n"
    log = line(1, "##[group]Run lint") + line(1, "##[error]style") + line(9, "##[group]Run pytest") + line(9, "AssertionError: 3 != 4") + line(9, "##[error]exit 1") + line(20, "##[group]Run menage") + line(20, "##[error]absent")
    text = W.failed_step(log, "2026-12-31T00:00:09Z")
    assert "3 != 4" in text and "style" not in text and "absent" not in text
    assert "style" in W.failed_step(log)


def test_echec_tolere_ne_fait_pas_partir_avant_la_fin(repo):
    fake = Fake({})
    sha = repo(f"{fake.url}/moi/outil.git", {".github/workflows/a.yml": "jobs:\n  a:\n    continue-on-error: true\n"})
    fake.routes = github(sha, fake.url)
    base = "/api/v3/repos/moi/outil/actions/runs/2"
    end = fake.routes[base]
    fake.routes[base] = lambda n: {**end, "status": "in_progress", "conclusion": None} if n < 5 else {**end, "conclusion": "success"}
    assert run(repo.folder, "--apres-echec", "0", GH_HOST=fake.url)[0] == 0


def test_lignes_repetees_une_seule_fois():
    text = W.useful("debut\n\n" + "a.c:1: error: boom\n" * 30 + "fin\n" * 5, 5)
    assert text.count("boom") == 1 and "3: a.c:1: error: boom  (30 fois)" in text


@pytest.mark.parametrize("sources, kept", [(["schedule", "push"], [1]), (["merge_request_event", "push", "push"], [0, 1]), (["web", "push"], [0]), (["schedule"], [0]), (["push", "push"], [0]), ([None], [0])])
def test_pipelines_gitlab_du_meme_commit(sources, kept):
    lab = W.GitLab.__new__(W.GitLab)
    lab.ask = lambda path: [{"id": n, "source": s} for n, s in enumerate(sources)]
    assert lab.runs("abc", "main", 0) == kept


def test_conflit_annonce_et_journal_garde(tmp_path, monkeypatch):
    lab = W.GitLab.__new__(W.GitLab)
    lab.ask = lambda path: [{"iid": 7, "has_conflicts": True}]
    assert "!7 a un conflit" in lab.warning("ma-branche")
    lab.ask = lambda path: [{"iid": 7, "has_conflicts": False}, {"iid": 8}]
    assert lab.warning("ma-branche") == "" == W.Jenkins.__new__(W.Jenkins).warning("x")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    path = W.keep("tests / lint: 3.9 <x>", "a\nb")
    assert path.read_text(encoding="utf-8") == "a\nb" and path.parent.name == "eco-journaux" and not subprocess.run(["git", "status", "--short"], capture_output=True).stdout


def test_ecarts_attendu_obtenu():
    log = "\n".join(f"ligne {i} : " + ("identique" if i != 12 else "attendu « 1,25 », obtenu « 1,2 »") for i in range(1, 400))
    assert "12: ligne 12 : attendu" in W.useful(log, 20)
