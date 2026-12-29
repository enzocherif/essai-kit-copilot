"""Attend la fin du pipeline GitLab du dernier commit publie, puis affiche seulement ce qui a echoue. Aucun credit pendant l'attente.

  python attendre_ci.py                 attend, 25 minutes au plus
  python attendre_ci.py --minutes 60    attend plus longtemps
  python attendre_ci.py --verifier      dit seulement si tout est pret

Il faut un jeton GitLab limite au droit « read_api », dans la variable GITLAB_TOKEN. Le script lit, il ne modifie rien.
Code de sortie : 0 reussi, 1 echec, 2 pas de resultat (encore en cours, ou reglage a revoir).
"""
import argparse, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime

RUNNING = {"created", "waiting_for_resource", "preparing", "pending", "running", "scheduled", "canceling"}
ERROR = re.compile(r"error|erreur|failed|failure|echec|exception|fatal|traceback|assert", re.I)


def stop(text):
    print(text)
    sys.exit(2)


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        stop(f"git {' '.join(args)} : {done.stderr.strip()}")
    return done.stdout.strip()


def place(remote):
    """L'adresse de GitLab et le projet, d'apres l'adresse du depot (https ou ssh)."""
    m = re.match(r"(https?)://(?:[^@/]+@)?([^/]+)/(.+?)(?:\.git)?/?$", remote)
    if m:
        return f"{m[1]}://{m[2]}", m[3]
    m = re.match(r"ssh://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", remote) or re.match(r"(?:[^@/]+@)?([^/:]+):(.+?)(?:\.git)?/?$", remote)
    if m:
        return f"https://{m[1]}", m[2]
    stop("Adresse du depot non reconnue. Ajouter --url https://VOTRE-GITLAB --projet groupe/projet")


class GitLab:
    def __init__(self, url, project, token):
        self.base, self.token = f"{url.rstrip('/')}/api/v4/projects/", token
        self.project = urllib.parse.quote(project, safe="")

    def get(self, path, project=None, text=False):
        """Une lecture. Une coupure passagere est reessayee : la page qui plante ne coute rien."""
        request = urllib.request.Request(f"{self.base}{project or self.project}{path}", headers={"PRIVATE-TOKEN": self.token})
        for wait in (3, 10, 30, 60, None):
            try:
                with urllib.request.urlopen(request, timeout=60) as answer:
                    raw = answer.read().decode("utf-8", "replace")
                    return raw if text else json.loads(raw)
            except urllib.error.HTTPError as exc:
                if exc.code == 401:
                    stop("GitLab refuse le jeton : il est faux ou expire. Il faut le droit read_api.")
                if exc.code in (403, 404):
                    stop(f"GitLab repond {exc.code} : projet introuvable, ou jeton sans acces a ce projet.")
                if wait is None or exc.code < 500 and exc.code != 429:
                    stop(f"GitLab repond {exc.code}.")
            except (urllib.error.URLError, OSError, ValueError) as exc:
                if wait is None:
                    stop(f"GitLab ne repond pas : {exc}")
            time.sleep(wait)

    def pipeline(self, sha, branch, since):
        """Le dernier pipeline de ce commit, y compris celui d'une merge request."""
        found = self.get(f"/pipelines?sha={sha}&order_by=id&sort=desc&per_page=1")
        if found:
            return found[0]["id"]
        for mr in self.get(f"/merge_requests?state=opened&source_branch={urllib.parse.quote(branch, safe='')}"):
            head = self.get(f"/merge_requests/{mr['iid']}").get("head_pipeline") if mr["sha"] == sha else None
            if head and datetime.fromisoformat(head["created_at"].replace("Z", "+00:00")).timestamp() >= since:
                return head["id"]
        return None

    def failures(self, pipeline, project=None):
        """Les travaux en echec, aussi dans les pipelines enfants."""
        jobs = self.get(f"/pipelines/{pipeline}/jobs?scope[]=failed&per_page=100", project)
        out = [(project, j) for j in jobs if not j.get("allow_failure")]
        for bridge in self.get(f"/pipelines/{pipeline}/bridges?per_page=100", project):
            child = bridge.get("downstream_pipeline")
            if child and child["status"] == "failed":
                out += self.failures(child["id"], str(child.get("project_id") or project or self.project))
        return out


def useful(log, size):
    """La fin du journal, et les lignes d'erreur situees avant."""
    log = re.sub(r"\x1b\[[0-9;]*[A-Za-z]|section_(?:start|end):\d+:[^\r\n]*\r?", "", log)
    lines = [x.split("\r")[-1].rstrip()[:300] for x in log.replace("\r\n", "\n").split("\n")]
    lines = [x for x in lines if x]
    early = [f"{i + 1}: {x}" for i, x in enumerate(lines[:-size]) if ERROR.search(x)]
    early = list(dict.fromkeys(early))
    kept = early if len(early) <= 20 else early[:10] + [f"[... {len(early) - 20} autres lignes d'erreur]"] + early[-10:]
    return "\n".join((["Lignes d'erreur plus haut :", *kept, "", "Fin du journal :"] if kept else []) + lines[-size:])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--minutes", type=float, default=25)
    p.add_argument("--pause", type=float, default=20, help="secondes entre deux regards")
    p.add_argument("--apres-echec", type=float, default=60, help="secondes laissees aux autres travaux apres le premier echec")
    p.add_argument("--lignes", type=int, default=40, help="lignes gardees a la fin de chaque journal")
    p.add_argument("--distant", default="origin")
    p.add_argument("--url")
    p.add_argument("--projet")
    p.add_argument("--verifier", action="store_true")
    a = p.parse_args()
    token = os.environ.get("GITLAB_TOKEN", "").strip()
    if not token:
        stop("La variable GITLAB_TOKEN est vide. Creer un jeton read_api dans GitLab, puis le ranger dans cette variable.")
    url, project = (a.url, a.projet) if a.url and a.projet else place(git("config", "--get", f"remote.{a.distant}.url"))
    if re.search(r"(^|[./@])(github\.com|bitbucket\.org|dev\.azure\.com|visualstudio\.com)", a.url or url):
        stop(f"{a.url or url} n'est pas un GitLab : le jeton n'est pas envoye. Pour GitHub : gh run watch --exit-status")
    lab = GitLab(a.url or url, a.projet or project, token)
    if a.verifier:
        print(f"Tout est pret : {lab.get('')['path_with_namespace']}")
        return 0
    sha, branch, since = git("rev-parse", "HEAD"), git("rev-parse", "--abbrev-ref", "HEAD"), int(git("log", "-1", "--format=%ct"))
    begin, number, state, broken = time.time(), None, "aucun pipeline", None
    while True:
        number = number or lab.pipeline(sha, branch, since)
        if number:
            pipeline = lab.get(f"/pipelines/{number}")
            state = pipeline["status"]
            if state not in RUNNING:
                break
            broken = broken or (time.time() if lab.failures(number) else None)
            if broken and time.time() - broken > a.apres_echec:  # inutile d'attendre les autres travaux pour commencer a corriger
                break
        elif time.time() - begin > 180:
            stop(f"Aucun pipeline pour le commit {sha[:8]} apres 3 minutes. A-t-il ete publie (git push) ?")
        if time.time() - begin > a.minutes * 60:
            stop(f"Pipeline {number} encore en cours ({state}) apres {a.minutes:g} minutes. Relancer la meme commande.")
        time.sleep(a.pause)
    print(f"Pipeline {number}, commit {sha[:8]} : {state}, {round(time.time() - begin)} s d'attente\n{pipeline.get('web_url', '')}")
    if state == "success":
        return 0
    if broken and state in RUNNING:
        print("Des travaux ont deja echoue, d'autres tournent encore : il peut y avoir d'autres echecs.")
    elif state != "failed":
        print("Ni reussi ni en echec : une action a la main est sans doute attendue dans GitLab.")
        return 2
    failed = lab.failures(number)
    for owner, job in failed[:5]:
        log = lab.get(f"/jobs/{job['id']}/trace", owner, True)
        print(f"\n=== {job['stage']} / {job['name']} : {job.get('failure_reason') or 'echec'}\n{useful(log, a.lignes)}")
    if len(failed) > 5:
        print("\nAutres travaux en echec : " + ", ".join(j["name"] for _, j in failed[5:]))
    if not failed:
        print(f"Aucun travail en echec. Erreur de configuration : {pipeline.get('yaml_errors') or 'voir la page'}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
