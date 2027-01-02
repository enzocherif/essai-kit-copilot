"""Attend la fin des pipelines du dernier commit publie, puis affiche seulement ce qui a echoue. Aucun credit pendant l'attente.

  python attendre_ci.py                 attend, 25 minutes au plus
  python attendre_ci.py --minutes 60    attend plus longtemps
  python attendre_ci.py --verifier      dit seulement si tout est pret

Le service est reconnu d'apres l'adresse du depot. Le script lit, il ne modifie rien. Ce qu'il faut, une fois, sur votre PC :

  GitLab         GITLAB_TOKEN : un jeton limite a « read_api »
  GitHub         rien si `gh` est connecte (gh auth login), sinon GITHUB_TOKEN : un jeton avec Actions en lecture
  Azure DevOps   rien si `az` est connecte (az login), sinon AZURE_DEVOPS_EXT_PAT : un jeton limite a « Build (read) »
  Jenkins        JENKINS_URL, JENKINS_USER et JENKINS_TOKEN, puis dans .github/eco/config.json : "ci": {"service": "jenkins", "project": "DOSSIER/TRAVAIL"}

Serveur de votre entreprise : le nommer une fois sur votre PC, sinon le jeton n'est pas envoye.
  GITLAB_HOST=gitlab.exemple.com     GH_HOST=github.exemple.com     AZURE_DEVOPS_URL=https://tfs.exemple.com

Code dans GitHub mais pipelines dans Azure DevOps : "ci": {"service": "azure", "project": "ORGANISATION/PROJET"}
Code de sortie : 0 reussi, 1 echec, 2 pas de resultat (encore en cours, ou reglage a revoir).
"""
import argparse, base64, http.client, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

ERROR = re.compile(r"\b(?:errors?|erreurs?|failed|failures?|failing|echec|échec|exception|fatal|traceback|panic|panicked|assert\w*|cannot|not found|introuvable|npm err!)(?!\w)|\b[\w.]*(?:Error|Exception)\b(?=:| )|\bFAIL\b|✖|✕|\b(?:expected|attendu)\b.*\b(?:got|actual|received|but was|found|obtenu)\b", re.I)
CALM = re.compile(r"\b(?:0|no|aucune?) +(?:\w+ +)?(?:errors?|failures?|failed|erreurs?)\b|\b(?:errors?|failures?|failed) *[:=] *0\b|\[ +(?:OK|RUN) +\]|\bPASS(?:ED)?\b", re.I)
RUNNING, SUCCESS, FAILED, OTHER = "en cours", "reussi", "en echec", "ni reussi ni en echec"
# La variable qui nomme le serveur de l'entreprise, et les serveurs publics connus
HOSTS = {"gitlab": ("GITLAB_HOST", r"gitlab\.com"), "github": ("GH_HOST", r"github\.com|[\w-]+\.ghe\.com"),
         "azure": ("AZURE_DEVOPS_URL", r"(?:ssh\.)?dev\.azure\.com|[\w-]+\.visualstudio\.com")}
quote = lambda text: urllib.parse.quote(text, safe="")


def stop(text):
    print(text)
    sys.exit(2)


def output(*command):
    """La reponse d'un programme, ou rien s'il est absent ou refuse."""
    program = shutil.which(command[0])
    try:
        done = subprocess.run([program, *command[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL) if program else None
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done and done.returncode == 0 else ""


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        stop(f"git {' '.join(args)} : {done.stderr.strip()}")
    return done.stdout.strip()


def secret(name):
    """Une variable d'environnement qui sert a se connecter. Mal copiee, elle est refusee ici, sans jamais etre affichee."""
    value = os.environ.get(name, "").strip()
    if re.search(r"[^\x21-\x7e]", value):
        stop(f"La variable {name} contient un espace, un retour a la ligne ou un accent : la copier a nouveau.")
    return value


def parse(remote):
    """(adresse du service, projet), d'apres l'adresse du depot (https ou ssh). Rien pour un dossier de ce PC."""
    m = re.match(r"(https?)://(?:[^@/]+@)?([^/]+)/(.+?)(?:\.git)?/?$", remote)
    if m:
        return f"{m[1]}://{m[2]}", m[3]
    m = re.match(r"ssh://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", remote) or "://" not in remote and re.match(r"(?:[^@/\\]+@)?([^/:\\]{2,}):(.+?)(?:\.git)?/?$", remote)
    return (f"https://{m[1]}", m[2]) if m else ("", "")


def place(remote):
    url, project = parse(remote)
    return (url, project) if url else stop("Adresse du depot non reconnue. Ajouter --service, --url et --projet.")


def host_of(url):
    return (urllib.parse.urlsplit(url).hostname or "").lower()


def declared(name):
    """Le serveur que l'utilisateur a nomme sur son PC pour ce service."""
    said = os.environ.get(HOSTS[name][0], "").strip().rstrip("/") if name in HOSTS else ""
    return said if "://" in said or not said else "https://" + said


def trusted(name, url):
    """L'adresse ou le jeton peut partir, ou rien. L'adresse d'un depot ne suffit pas : n'importe qui peut en ecrire une."""
    host, said = host_of(url), declared(name)
    if said and host_of(said) == host:
        own = urllib.parse.urlsplit(said)
        return url if url.startswith("https:") and own.scheme == "https" and not own.port else f"{own.scheme}://{own.netloc}"
    return "https://" + url.partition("://")[2] if re.fullmatch(HOSTS[name][1], host) else ""


class SameHost(urllib.request.HTTPRedirectHandler):
    """Un journal est souvent range sur un autre serveur : le jeton n'y est jamais envoye."""
    def redirect_request(self, request, *rest):
        new = super().redirect_request(request, *rest)
        if new and urllib.parse.urlsplit(new.full_url)[:2] != urllib.parse.urlsplit(request.full_url)[:2]:
            new.headers = {k: v for k, v in new.headers.items() if k.lower() not in ("authorization", "private-token")}
        return new


def is_error(line):
    """Une vraie erreur, et non « 0 failed », un test reussi ou un fichier dont le nom contient Exception."""
    return ERROR.search(re.sub(r"\S*[\\/]\S*", " ", CALM.sub(" ", line))) and not re.search(r"\[ +(?:OK|RUN) +\]", line)


class Service:
    """Ce que chaque service sait dire : ses pipelines pour un commit, leur etat, et leurs echecs."""
    name = help = ""
    patience = 180  # secondes laissees au pipeline pour apparaitre

    def get(self, url, text=False, missing=False):
        """Une lecture. Une coupure passagere est reessayee : la page qui plante ne coute rien. `missing` : une absence est normale."""
        request = urllib.request.Request(url, headers={"User-Agent": "attendre-ci", "Accept": "*/*" if text else "application/json", **self.headers})
        for wait in (3, 10, 30, 60, None):
            try:
                with urllib.request.build_opener(SameHost).open(request, timeout=60) as answer:
                    raw = answer.read().decode("utf-8-sig", "replace")
                    if not text and (answer.status == 203 or raw.lstrip()[:1] == "<"):  # une page de connexion a la place des donnees
                        stop(f"{self.name} demande de se connecter. {self.help}")
                    return raw if text else json.loads(raw)
            except urllib.error.HTTPError as exc:
                if missing and exc.code in (403, 404, 410):
                    return "" if text else {}
                if exc.code == 401:
                    stop(f"{self.name} refuse le jeton : il est faux, expire ou absent. {self.help}")
                if exc.code == 403 and exc.headers.get("X-RateLimit-Remaining") == "0":
                    stop(f"{self.name} : trop de demandes sans jeton. {self.help}")
                if exc.code in (403, 404):
                    stop(f"{self.name} repond {exc.code} : projet introuvable, ou jeton sans acces a ce projet. {self.help}")
                if wait is None or exc.code < 500 and exc.code != 429:
                    stop(f"{self.name} repond {exc.code}.")
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
                if wait is None:
                    stop(f"{self.name} ne repond pas : " + ("reponse illisible" if isinstance(exc, ValueError) else f"{getattr(exc, 'reason', '') or type(exc).__name__}"))
            time.sleep(wait)


    def warning(self, branch):
        return ""


class GitLab(Service):
    name, help = "GitLab", "Il faut un jeton read_api dans la variable GITLAB_TOKEN."
    STATES = {"success": SUCCESS, "failed": FAILED, **dict.fromkeys(("created", "waiting_for_resource", "preparing", "pending", "running", "scheduled", "canceling"), RUNNING)}

    def __init__(self, url, project):
        token = secret("GITLAB_TOKEN")
        if not token:
            stop("La variable GITLAB_TOKEN est vide. Creer un jeton read_api dans GitLab, puis le ranger dans cette variable.")
        self.headers = {"PRIVATE-TOKEN": token}
        self.base, self.project = f"{url.rstrip('/')}/api/v4/projects/", quote(project)

    def ask(self, path, project=None, text=False):
        return self.get(f"{self.base}{project or self.project}{path}", text)

    def ready(self):
        return self.ask("")["path_with_namespace"]

    def warning(self, branch):
        """Un conflit avec la branche cible bloque la merge request, meme quand le pipeline est vert."""
        found = [f"!{m['iid']}" for m in self.ask(f"/merge_requests?state=opened&source_branch={quote(branch)}") if m.get("has_conflicts")]
        return f"ATTENTION : la merge request {', '.join(found)} a un conflit avec sa branche cible." if found else ""

    def runs(self, sha, branch, since):
        """Le dernier pipeline de ce commit. Un envoi peut en lancer deux, pour la branche et pour la merge request : les deux comptent.
        Un pipeline programme sur le meme commit ne cache pas le votre."""
        found = self.ask(f"/pipelines?sha={sha}&order_by=id&sort=desc&per_page=20")
        found = [p for p in found if p.get("source") != "schedule"] or found[:1]
        if found:
            pair = {"push", "merge_request_event"}
            other = next((p for p in found if {p.get("source"), found[0].get("source")} == pair), None)
            return [p["id"] for p in (found[0], other) if p]
        for mr in self.ask(f"/merge_requests?state=opened&source_branch={quote(branch)}"):
            head = self.ask(f"/merge_requests/{mr['iid']}").get("head_pipeline") if mr["sha"] == sha else None
            if head and datetime.fromisoformat(head["created_at"].replace("Z", "+00:00")).timestamp() >= since:
                return [head["id"]]
        return []

    def look(self, run):
        pipeline = self.ask(f"/pipelines/{run}")
        state = self.STATES.get(pipeline["status"], OTHER)
        return state, f"Pipeline {run} : {pipeline['status']}", pipeline.get("web_url") or "", pipeline.get("yaml_errors") or ""

    def failures(self, run, project=None):
        """Les travaux en echec, aussi dans les pipelines enfants."""
        jobs = self.ask(f"/pipelines/{run}/jobs?scope[]=failed&per_page=100", project)
        out = [(f"{j['stage']} / {j['name']}", j.get("failure_reason") or "echec", lambda j=j: self.ask(f"/jobs/{j['id']}/trace", project, True)) for j in jobs if not j.get("allow_failure")]
        for bridge in self.ask(f"/pipelines/{run}/bridges?per_page=100", project):
            child = bridge.get("downstream_pipeline")
            if child and child["status"] == "failed":
                out += self.failures(child["id"], str(child.get("project_id") or project or self.project))
        return out


class GitHub(Service):
    name, help = "GitHub", "Se connecter avec « gh auth login », ou ranger un jeton (Actions en lecture) dans la variable GITHUB_TOKEN."

    def __init__(self, url, project):
        host = urllib.parse.urlsplit(url).netloc
        public, cloud = host == "github.com", host.endswith(".ghe.com")
        names = ("GH_TOKEN", "GITHUB_TOKEN") if public or cloud else ("GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
        token = next(filter(None, map(secret, names)), "") or output("gh", "auth", "token", "--hostname", host)
        self.headers = {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {token}"} if token else {})}
        api = os.environ.get("GITHUB_API_URL", "").rstrip("/") if public else ""
        self.base = f"{api or ('https://api.github.com' if public else f'https://api.{host}' if cloud else url + '/api/v3')}/repos/{project}"

    def ready(self):
        found = self.get(self.base)["full_name"]
        return found if "Authorization" in self.headers else f"{found}, mais sans jeton : les journaux ne seront pas lisibles. {self.help}"

    def runs(self, sha, branch, since):
        """Le dernier lancement de chaque workflow pour ce commit."""
        last = {}
        for run in self.get(f"{self.base}/actions/runs?head_sha={sha}&per_page=100")["workflow_runs"]:
            last.setdefault((run["workflow_id"], run["event"]), run["id"])
        return list(last.values())

    def look(self, run):
        r = self.get(f"{self.base}/actions/runs/{run}")
        end = r.get("conclusion")
        state = RUNNING if r["status"] != "completed" else SUCCESS if end in ("success", "neutral", "skipped") else FAILED if end in ("failure", "timed_out", "startup_failure") else OTHER
        return state, f"{r['name']} : {end or r['status']}", r["html_url"], "fichier de workflow refuse par GitHub" if end == "startup_failure" else ""

    def failures(self, run):
        out = []
        for job in self.get(f"{self.base}/actions/runs/{run}/jobs?per_page=100")["jobs"]:
            if job.get("conclusion") in ("failure", "timed_out"):
                step = next((s for s in job.get("steps") or [] if s.get("conclusion") in ("failure", "timed_out")), {})
                out.append((job["name"], step.get("name") or job["conclusion"], lambda j=job, step=step: failed_step(self.get(f"{self.base}/actions/jobs/{j['id']}/logs", True, True), step.get("started_at") or "") or "(journal non lisible. " + self.help + ")"))
        return out


def failed_step(log, since=""):
    """GitHub donne le journal de tout le travail. La cause est dans la premiere etape en erreur a partir de celle qui a echoue (`since`) :
    avant, une etape dont l'echec est tolere ; apres, souvent du menage."""
    steps = re.split(r"(?m)^(?=(?:\S+Z )?##\[group\]Run )", log)
    wrong = [x for x in steps if "##[error]" in x]
    step = next((x for x in wrong if x[:19] >= since[:19]), wrong[0] if wrong else log)
    return re.sub(r"(?ms)^(?:\S+Z )?##\[group\]Run .*?##\[endgroup\]\r?\n", "", step, count=1)


class Azure(Service):
    name, help = "Azure DevOps", "Se connecter avec « az login », ou ranger un jeton (Build, lecture) dans la variable AZURE_DEVOPS_EXT_PAT."

    def __init__(self, url, project):
        """`project` : ORGANISATION/PROJET, avec ou sans /_git/DEPOT derriere."""
        host = urllib.parse.urlsplit(url).netloc
        where, _, repo = f"/{project}".partition("/_git/")
        parts = [urllib.parse.unquote(p) for p in where.split("/") if p and p != "DefaultCollection"]
        if host == "ssh.dev.azure.com" or host.endswith("vs-ssh.visualstudio.com"):  # v3/ORGANISATION/PROJET/DEPOT
            parts, repo = parts[1:3], urllib.parse.unquote(project.split("/")[-1])
            url = "https://dev.azure.com"
        elif host.endswith(".visualstudio.com"):
            url, parts = "https://dev.azure.com", [host.split(".")[0], *parts]
        repo = urllib.parse.unquote(repo.partition("/")[0])
        if repo and (len(parts) == 1 or urllib.parse.urlsplit(url).netloc != "dev.azure.com" and len(parts) < 2):  # le projet et le depot ont le meme nom
            parts.append(repo)
        if len(parts) < 2:
            stop("Projet Azure DevOps non reconnu. Ajouter --projet ORGANISATION/PROJET")
        self.repo, self.base = repo, url.rstrip("/") + "/" + "/".join(quote(p) for p in parts) + "/_apis/build"
        pat = secret("AZURE_DEVOPS_EXT_PAT")
        bearer = "" if pat or urllib.parse.urlsplit(url).netloc != "dev.azure.com" else output("az", "account", "get-access-token", "--resource", "499b84ac-1321-427f-aa17-267ca6975798", "--query", "accessToken", "-o", "tsv")
        self.headers = {"Authorization": "Basic " + base64.b64encode(f":{pat}".encode()).decode()} if pat else {"Authorization": f"Bearer {bearer}"} if bearer else {}

    def ask(self, path, text=False):
        return self.get(f"{self.base}/{path}{'&' if '?' in path else '?'}api-version=6.0", text)

    def ready(self):
        self.ask("builds?$top=1")
        return "/".join(urllib.parse.unquote(p) for p in self.base.split("/")[3:-2])

    def runs(self, sha, branch, since):
        """Le dernier lancement de chaque pipeline. Pour une pull request, Azure construit une fusion : le commit d'origine est dans triggerInfo."""
        last = {}  # la liste est celle de tout le projet : un pipeline deja vu est garde, meme pousse hors des 200 derniers
        for build in self.ask("builds?$top=200&queryOrder=queueTimeDescending")["value"]:
            if sha in (build.get("sourceVersion"), (build.get("triggerInfo") or {}).get("pr.sourceSha"), (build.get("triggerInfo") or {}).get("ci.sourceSha")):
                last.setdefault((build["definition"]["id"], build.get("reason")), build["id"])
        self.known = {**getattr(self, "known", {}), **last}
        return list(self.known.values())

    def look(self, run):
        b = self.ask(f"builds/{run}")
        end = b.get("result")
        state = RUNNING if b["status"] != "completed" else SUCCESS if end in ("succeeded", "partiallySucceeded") else FAILED if end == "failed" else OTHER
        return state, f"{b['definition']['name']} {b.get('buildNumber', run)} : {end or b['status']}", ((b.get("_links") or {}).get("web") or {}).get("href", ""), \
            " ".join(str(v.get("message")) for v in b.get("validationResults") or [] if v.get("result") == "error")

    def failures(self, run):
        records = (self.ask(f"builds/{run}/timeline") or {}).get("records") or []
        names = {r["id"]: r for r in records}
        bad = [r for r in records if r.get("result") == "failed"]
        out = []
        bad.sort(key=lambda r: r.get("finishTime") or "9")  # le premier echec d'abord : les suivants en decoulent souvent
        for r in [r for r in bad if r["type"] == "Task"] or [r for r in bad if r["type"] == "Job"]:
            up, path = r, [r["name"]]
            while (up := names.get(up.get("parentId"))):
                path += [up["name"]] if up["type"] in ("Job", "Stage") and up["name"] not in (path[-1], "__default") else []
            said = [i["message"].strip() for i in r.get("issues") or [] if i.get("type") == "error" and i.get("message")]
            log = (r.get("log") or {}).get("id")
            out.append((" / ".join(reversed(path)), said[0][:300] if said else "echec", lambda log=log, said=said: self.ask(f"builds/{run}/logs/{log}", True) if log else "\n".join(said)))
        return out


class Jenkins(Service):
    name, help, patience = "Jenkins", "Il faut JENKINS_URL, JENKINS_USER et JENKINS_TOKEN (votre page Jenkins > Security > API Token).", 300

    def __init__(self, url, project):
        """L'adresse vient de votre PC, jamais du projet : un depot ne peut pas faire envoyer votre jeton ailleurs."""
        user, token = secret("JENKINS_USER"), secret("JENKINS_TOKEN")
        if not url:
            stop(f"La variable JENKINS_URL est vide. {self.help}")
        if not project:
            stop('Dire quel travail Jenkins suivre, dans .github/eco/config.json : "ci": {"service": "jenkins", "project": "DOSSIER/TRAVAIL"}')
        self.headers = {"Authorization": "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()} if token else {}
        self.base = url.rstrip("/") + "".join("/job/" + quote(p) for p in re.sub(r"(^|/)job/", r"\1", project).split("/") if p)

    def ready(self):
        found = self.get(f"{self.base}/api/json?tree=fullDisplayName,displayName,name")
        return found.get("fullDisplayName") or found.get("displayName") or found.get("name") or self.base

    def builds(self, job, sha):
        found = self.get(f"{job}/api/json?tree=builds[number,actions[lastBuiltRevision[SHA1],revision[hash,pullHash]]]" + quote("{0,30}")).get("builds") or []
        for b in found:
            seen = {v for a in b.get("actions") or [] for part in ("lastBuiltRevision", "revision") for v in ((a or {}).get(part) or {}).values()}
            if sha in seen:
                return [f"{job}/{b['number']}"]
        return []

    def runs(self, sha, branch, since):
        jobs = {urllib.parse.unquote(j["name"]): j["name"] for j in self.get(f"{self.base}/api/json?tree=jobs[name]").get("jobs") or []}
        if not jobs:
            return self.builds(self.base, sha)
        chosen = [jobs[branch]] if branch in jobs else []  # un travail par branche, ou par pull request
        for name in chosen + [n for t, n in jobs.items() if re.match(r"(?:PR|MR|CHANGE)-\d+", t)][-30:]:
            found = self.builds(f"{self.base}/job/{quote(name)}", sha)
            if found:
                return found
        return []

    def look(self, run):
        b = self.get(f"{run}/api/json?tree=building,result,fullDisplayName,url")
        end = b.get("result")
        state = RUNNING if b.get("building") or not end else SUCCESS if end == "SUCCESS" else FAILED if end in ("FAILURE", "UNSTABLE") else OTHER
        return state, f"{b.get('fullDisplayName', run)} : {end or 'en cours'}", b.get("url") or run, ""

    def failures(self, run):
        report = self.get(f"{run}/testReport/api/json?tree=suites[cases[className,name,status,errorDetails]]", missing=True)
        tests = [c for s in report.get("suites") or [] for c in s.get("cases") or [] if c.get("status") in ("FAILED", "REGRESSION")]
        stages = [s["name"] for s in self.get(f"{run}/wfapi/describe", missing=True).get("stages") or [] if s.get("status") == "FAILED"]
        if self.look(run)[0] != FAILED and not stages and not tests:
            return []
        listed = "\n".join(f"{c.get('className')}.{c.get('name')} : {' '.join(str(c.get('errorDetails') or '').split())[:300]}" for c in tests[:20])
        return [(", ".join(stages) or "travail", f"{len(tests)} tests en echec" if tests else "echec", lambda: "\n".join(filter(None, (self.get(f"{run}/consoleText", True), listed))))]


SERVICES = {"gitlab": GitLab, "github": GitHub, "azure": Azure, "jenkins": Jenkins}


def recognize(url, project, root):
    """Le service qui heberge le depot, ou rien. Ne dit pas si le jeton peut y partir : voir trusted."""
    host = host_of(url)
    for name in HOSTS:
        if trusted(name, url):
            return name
    if "/_git/" in f"/{project}":
        return "azure"
    if re.search(r"bitbucket|codeberg|gitea|forgejo", host):
        return ""
    if "gitlab" in host or (root / ".gitlab-ci.yml").exists():
        return "gitlab"
    return "github" if "github" in host or (root / ".github/workflows").is_dir() else ""


def tolerates(root):
    """Un echec peut etre voulu : alors, seul l'etat final du pipeline compte."""
    files = [root / "Jenkinsfile", *(root / ".github/workflows").glob("*.y*ml")]
    return any(re.search(r"continue-on-error:|catchError|warnError", f.read_text(encoding="utf-8", errors="replace")) for f in files if f.is_file())


def settings(root):
    try:
        found = json.loads((root / ".github/eco/config.json").read_text(encoding="utf-8-sig")).get("ci") or {}
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def connect(a):
    """Le service a interroger : ce qui est demande, sinon config.json, sinon l'adresse du depot."""
    root = Path(git("rev-parse", "--show-toplevel"))
    said = settings(root)
    name = a.service or said.get("service") or ""
    if name and name not in SERVICES:
        stop(f"Service inconnu : {name}. Choix : {', '.join(SERVICES)}")
    project = a.projet or said.get("project") or ""
    if name == "jenkins":
        return Jenkins(a.url or os.environ.get("JENKINS_URL", "").strip(), project)
    url, found = (a.url, project) if a.url and project else place(git("config", "--get", f"remote.{a.distant}.url"))
    hosted = recognize(url, found, root)
    if not hosted and not name:
        stop("Aucun service de pipelines reconnu pour ce depot (GitLab, GitHub, Azure DevOps, Jenkins). Voir --help.")
    if name and hosted and name != hosted and not a.url:
        if name != "azure":
            stop(f"Le depot est chez {hosted}, pas chez {name} : ajouter --url et --projet. Le jeton n'est pas envoye.")
        url = "https://dev.azure.com"
    elif not name and hosted == "github" and not (root / ".github/workflows").is_dir():
        for file, other in (("azure-pipelines.yml", "azure"), ("Jenkinsfile", "jenkins")):
            if (root / file).exists():
                stop(f'{file} trouve : dire quel projet suivre dans .github/eco/config.json, "ci": {{"service": "{other}", "project": "..."}}. Voir --help.')
    name = name or hosted
    if not a.url:  # une adresse tapee a la main est un choix ; celle du depot n'en est pas un
        safe = trusted(name, url)
        if not safe:
            stop(f"Serveur inconnu : {host_of(url)}. Le jeton n'est pas envoye. Si c'est bien le serveur de votre entreprise, le dire une fois sur ce PC : {HOSTS[name][0]}={url if url.startswith('http:') else host_of(url)}")
        url = safe
    return SERVICES[name](a.url or url, project or found)


def useful(log, size):
    """La fin du journal, et les lignes d'erreur situees avant."""
    log = re.sub(r"\x1b\[[0-9;]*[A-Za-z]|section_(?:start|end):\d+:[^\r\n]*\r?", "", log).replace("\r\n", "\n")
    log = re.sub(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ?", "", log, flags=re.M)
    if "##[error]" in log:  # apres la derniere erreur, il n'y a que du menage
        head, mark, tail = log.rpartition("##[error]")
        log = head + mark + tail.split("\n")[0]
    lines = [(n, x.split("\r")[-1].rstrip()[:300]) for n, x in enumerate(log.split("\n"), 1)]
    lines = [(n, x) for n, x in lines if x and not x.startswith(("##[group]", "##[endgroup]"))]
    found = {}  # texte : [premiere ligne, combien de fois]
    for i, (n, x) in enumerate(lines[:-size]):
        if is_error(x) or i and re.search(r"went wrong:?$", lines[i - 1][1]):  # Gradle : la cause est a la ligne suivante
            found.setdefault(x, [n, 0])[1] += 1
    early = [f"{n}: {x}" + (f"  ({times} fois)" if times > 1 else "") for x, (n, times) in found.items()]
    kept = early if len(early) <= 20 else early[:10] + [f"[... {len(early) - 20} autres lignes d'erreur]"] + early[-10:]
    return "\n".join((["Lignes d'erreur plus haut :", *kept, "", "Fin du journal :"] if kept else []) + [x for _, x in lines[-size:]])


def keep(label, log):
    """Garde le journal entier sur ce PC, dans .git, pour y chercher sans le telecharger encore."""
    folder = Path(git("rev-parse", "--absolute-git-dir")) / "eco-journaux"
    folder.mkdir(exist_ok=True)
    path = folder / (re.sub(r"[^\w.-]+", "-", label).strip("-")[:80] + ".log")
    path.write_text(log, encoding="utf-8")
    return path


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--minutes", type=float, default=25)
    p.add_argument("--pause", type=float, default=20, help="secondes entre deux regards")
    p.add_argument("--apres-echec", type=float, default=60, help="secondes laissees aux autres travaux apres le premier echec")
    p.add_argument("--lignes", type=int, default=40, help="lignes gardees a la fin de chaque journal")
    p.add_argument("--distant", default="origin")
    p.add_argument("--service", choices=SERVICES)
    p.add_argument("--url")
    p.add_argument("--projet")
    p.add_argument("--commit", help="un autre commit que le dernier")
    p.add_argument("--verifier", action="store_true")
    a = p.parse_args()
    service = connect(a)
    if a.verifier:
        print(f"Tout est pret : {service.ready()}")
        return 0
    sha, branch, since = git("rev-parse", a.commit or "HEAD"), git("rev-parse", "--abbrev-ref", "HEAD"), int(git("log", "-1", "--format=%ct", a.commit or "HEAD"))
    begin, broken, before, patient = time.time(), None, None, tolerates(Path(git("rev-parse", "--show-toplevel")))
    while True:
        runs = service.runs(sha, branch, since)
        seen = {r: service.look(r) for r in runs}
        states = {s[0] for s in seen.values()}
        if runs and RUNNING not in states and before == runs:  # un second regard : un autre pipeline a pu demarrer entre-temps
            break
        if RUNNING in states:
            broken = broken or (time.time() if FAILED in states or not patient and any(service.failures(r) for r in runs if seen[r][0] == RUNNING) else None)
            if broken and time.time() - broken > a.apres_echec:  # inutile d'attendre les autres travaux pour commencer a corriger
                break
        elif not runs and time.time() - begin > min(service.patience, a.minutes * 60):
            stop(f"Aucun pipeline pour le commit {sha[:8]} apres {round((time.time() - begin) / 60)} minutes. A-t-il ete publie (git push) ?")
        if RUNNING in states and time.time() - begin > a.minutes * 60:
            stop(f"Encore en cours apres {a.minutes:g} minutes ({', '.join(s[1] for s in seen.values() if s[0] == RUNNING)}). Relancer la meme commande.")
        before = runs
        time.sleep(a.pause if RUNNING in states or not runs else min(a.pause, 5))
    print(f"{service.name}, commit {sha[:8]}, {round(time.time() - begin)} s d'attente")
    for state, text, link, _ in seen.values():
        print(f"{text}  {link}".rstrip())
    warning = service.warning(branch)
    if warning:
        print(warning)
    if states == {SUCCESS}:
        return 0
    if broken and RUNNING in states:
        print("Des travaux ont deja echoue, d'autres tournent encore : il peut y avoir d'autres echecs.")
    elif FAILED not in states:
        print("Ni reussi ni en echec : annule, ou une action a la main est attendue.")
        return 2
    failed = [f for r in runs if seen[r][0] in (FAILED, RUNNING) for f in service.failures(r)]
    for label, why, log in failed[:5]:
        text = log()
        shown, count = useful(text, a.lignes), text.count("\n")
        print(f"\n=== {label} : {why}\n{shown}" + (f"\n[journal entier, {count} lignes : {keep(label, text).as_posix()}]" if count > 4 * a.lignes else ""))
    if len(failed) > 5:
        print("\nAutres travaux en echec : " + ", ".join(f[0] for f in failed[5:]))
    if not failed:
        print("Aucun travail en echec. Erreur de configuration : " + (" ".join(filter(None, (s[3] for s in seen.values()))) or "voir la page"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
