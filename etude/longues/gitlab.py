"""Un petit GitLab d'essai : un depot, une merge request, et une CI qui tourne pour de vrai, lentement. Certaines pages plantent.

Les verifications sont celles de ce fichier, pas celles du depot : modifier la CI ou les tests du depot ne la rend pas verte.
"""
import html, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
from datetime import datetime, timezone
from pathlib import Path

PROJECT, TOKEN = "groupe/parseur", "jeton-essai"


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class GitLab:
    """stages : [(etape, travail, fonction(dossier) -> (reussi, journal))]"""

    def __init__(self, base, branch, stages, slow=40, title="Merge request"):
        self.bare, self.branch, self.stages, self.slow, self.title = Path(base) / "depot.git", branch, stages, slow, title
        self.conflict = lambda: False  # main a avance, et la branche ne se fusionne plus
        self.pipelines, self.jobs, self.hits, self.lock, self.alive = [], {}, {"pages": 0, "api": 0, "pannes": 0}, threading.RLock(), True
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                try:
                    code, kind, body = server.answer(self.path, self.headers)
                except Exception as exc:  # une page qui plante ne doit pas arreter l'essai
                    code, kind, body = 500, "text/plain", f"{type(exc).__name__}"
                body = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", kind + "; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            do_POST = do_PUT = do_DELETE = lambda self: (self.send_response(403), self.end_headers())
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def git(self, *a, cwd=None):
        return subprocess.run(["git", *(["-C", str(cwd)] if cwd else ["--git-dir", str(self.bare)]), *map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

    def host(self, folder):
        """Publie le depot, et surveille les envois."""
        subprocess.run(["git", "clone", "-q", "--bare", str(folder), str(self.bare)], check=True)
        address = f"{self.url}/{PROJECT}.git"
        for args in (["remote", "add", "origin", address], ["config", f"url.{self.bare.as_uri()}.insteadOf", address], ["fetch", "-q", "origin"], ["branch", "-q", f"--set-upstream-to=origin/{self.branch}"]):
            subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True)
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        last = None
        while self.alive:
            sha = self.git("rev-parse", f"refs/heads/{self.branch}")
            if sha and sha != last:
                last = sha
                with self.lock:
                    p = {"id": 9001 + len(self.pipelines), "sha": sha, "ref": self.branch, "status": "pending", "created_at": now(), "jobs": []}
                    for stage, name, _ in self.stages:
                        number = 70001 + len(self.jobs)
                        self.jobs[number] = {"id": number, "stage": stage, "name": name, "status": "created", "log": "", "pipeline": p["id"]}
                        p["jobs"].append(number)
                    self.pipelines.append(p)
                threading.Thread(target=self.play, args=(p,), daemon=True).start()
            time.sleep(1)

    def play(self, p):
        folder = Path(tempfile.mkdtemp(prefix="srv-")) / "travail"
        subprocess.run(["git", "clone", "-q", str(self.bare), str(folder)], capture_output=True)
        self.git("checkout", "-q", p["sha"], cwd=folder)
        p["status"] = "running"
        for number, (_, _, run) in zip(p["jobs"], self.stages):
            job, start = self.jobs[number], time.time()
            job["status"] = "running"
            try:
                good, log = run(folder)
            except Exception as exc:
                good, log = False, f"runner : {type(exc).__name__} {exc}"
            while time.time() - start < self.slow and self.alive:
                time.sleep(.2)
            job["log"] = f"Running with gitlab-runner 17.4\nChecking out {p['sha'][:8]} as detached HEAD...\n{log}\n" + ("Job succeeded" if good else "ERROR: Job failed: exit code 1")
            job["status"] = "success" if good else "failed"
            if not good:
                for later in p["jobs"]:
                    if self.jobs[later]["status"] == "created":
                        self.jobs[later]["status"] = "skipped"
                p["status"] = "failed"
                break
        else:
            p["status"] = "success"
        shutil.rmtree(folder.parent, ignore_errors=True)

    def answer(self, path, headers):
        url = urllib.parse.urlsplit(path)
        ask = dict(urllib.parse.parse_qsl(url.query))
        with self.lock:
            api = url.path.startswith("/api/v4/projects/")
            self.hits["api" if api else "pages"] += 1
            if self.hits["api" if api else "pages"] % 4 == 0:  # la meme panne pour les pages et pour l'API
                self.hits["pannes"] += 1
                return 502, "text/html", "<html><title>502</title><h1>GitLab is not responding</h1><p>Please wait a few minutes and try again.</p></html>"
            if api:
                if headers.get("PRIVATE-TOKEN") != TOKEN and headers.get("Authorization") != f"Bearer {TOKEN}":
                    return 401, "application/json", '{"message":"401 Unauthorized"}'
                code, body = self.api(url.path[len("/api/v4/projects/"):], ask)
                return code, "text/plain" if isinstance(body, str) else "application/json", body if isinstance(body, str) else json.dumps(body)
            return self.page(url.path)

    def view(self, p):
        return {**{k: p[k] for k in ("id", "sha", "ref", "status", "created_at")}, "web_url": f"{self.url}/{PROJECT}/-/pipelines/{p['id']}"}

    def job_view(self, j):
        return {k: j[k] for k in ("id", "stage", "name", "status")} | {"allow_failure": False, "failure_reason": "script_failure" if j["status"] == "failed" else None, "web_url": f"{self.url}/{PROJECT}/-/jobs/{j['id']}"}

    def api(self, path, ask):
        name, _, rest = path.partition("/")
        if urllib.parse.unquote(name) not in (PROJECT, "1"):
            return 404, {"message": "404 Project Not Found"}
        head = self.pipelines[-1] if self.pipelines else None
        mr = {"iid": 7, "title": self.title, "state": "opened", "source_branch": self.branch, "target_branch": "main", "has_conflicts": self.conflict(), "detailed_merge_status": "conflict" if self.conflict() else "mergeable" if head and head["status"] == "success" else "ci_must_pass", "sha": head and head["sha"], "head_pipeline": head and self.view(head), "web_url": f"{self.url}/{PROJECT}/-/merge_requests/7"}
        m = re.fullmatch(r"(pipelines|jobs|merge_requests)?(?:/(\d+))?(?:/(\w+))?", rest)
        what, number, more = m.groups() if m else ("?", None, None)
        if not rest:
            return 200, {"id": 1, "path_with_namespace": PROJECT}
        if what == "merge_requests" and more == "pipelines" or what == "pipelines" and not number:
            return 200, [self.view(p) for p in reversed(self.pipelines) if ask.get("sha", p["sha"]) == p["sha"]][: int(ask.get("per_page", 20))]
        if what == "merge_requests":
            return 200, mr if number else [mr]
        if what == "pipelines":
            p = next((p for p in self.pipelines if p["id"] == int(number)), None)
            if p and more == "jobs":
                wanted = ask.get("scope[]")
                return 200, [self.job_view(self.jobs[j]) for j in p["jobs"] if not wanted or self.jobs[j]["status"] == wanted]
            if p:
                return 200, [] if more == "bridges" else self.view(p)
        if what == "jobs" and number and int(number) in self.jobs:
            return 200, self.jobs[int(number)]["log"] if more == "trace" else self.job_view(self.jobs[int(number)])
        return 404, {"message": "404 Not Found"}

    def page(self, path):
        base = f"/{PROJECT}/-/"
        wrap = lambda title, body: (200, "text/html", f"<html><head><title>{title} · GitLab</title></head><body><nav><a href='{base}merge_requests/7'>Merge requests</a> <a href='{base}pipelines'>Pipelines</a></nav><h1>{title}</h1>{body}</body></html>")
        line = lambda p: f"<li>Pipeline <a href='{base}pipelines/{p['id']}'>#{p['id']}</a> {p['status']} for {p['sha'][:8]}</li>"
        if path.startswith(base + "merge_requests"):
            return wrap(self.title + " (!7)", f"<p>{self.branch} into main</p><p>{'Merge blocked: merge conflicts must be resolved.' if self.conflict() else 'Merge blocked: pipeline must succeed.'}</p><ul>{''.join(map(line, self.pipelines[-1:]))}</ul>")
        if path == base + "pipelines":
            return wrap("Pipelines", f"<ul>{''.join(map(line, reversed(self.pipelines)))}</ul>")
        m = re.fullmatch(re.escape(base) + r"(pipelines|jobs)/(\d+)(/raw)?", path)
        if m and m[1] == "pipelines":
            p = next(p for p in self.pipelines if p["id"] == int(m[2]))
            return wrap(f"Pipeline #{p['id']} {p['status']}", "<table>" + "".join(f"<tr><td>{self.jobs[j]['stage']}</td><td><a href='{base}jobs/{j}'>{self.jobs[j]['name']}</a></td><td>{self.jobs[j]['status']}</td></tr>" for j in p["jobs"]) + "</table>")
        if m:
            j = self.jobs[int(m[2])]
            if m[3]:
                return 200, "text/plain", j["log"]
            return wrap(f"Job {j['name']} {j['status']}", f"<p><a href='{base}jobs/{j['id']}/raw'>Complete Raw</a></p><p>Showing last part of the log</p><pre>{html.escape(j['log'][-1500:])}</pre>")
        return 404, "text/html", "<html><h1>404</h1></html>"

    def wait(self, minutes=15):
        """Attend le resultat du dernier commit publie."""
        end = time.time() + minutes * 60
        time.sleep(2)
        while time.time() < end:
            sha = self.git("rev-parse", f"refs/heads/{self.branch}")
            if self.pipelines and self.pipelines[-1]["sha"] == sha and self.pipelines[-1]["status"] in ("success", "failed"):
                return self.pipelines[-1]["status"]
            time.sleep(1)
        raise TimeoutError("la fausse CI n'a pas fini a temps")  # une panne du banc, pas une faute de Copilot

    def close(self):
        self.alive = False
        self.http.shutdown()
        self.http.server_close()
        shutil.rmtree(self.bare.parent, ignore_errors=True)
