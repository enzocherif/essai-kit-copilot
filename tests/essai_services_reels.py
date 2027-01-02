"""Lit de vrais serveurs publics, sans jeton : Azure DevOps (projet public de .NET) et Jenkins, GitLab.com. Quelques lectures seulement."""
import importlib.util, json, sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("attendre", Path(__file__).resolve().parents[1] / "kit/.github/eco/attendre_ci.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)
W.output = lambda *a: ""

print("=== Azure DevOps")
az = W.Azure("https://dev.azure.com", "dnceng-public/public")
print("pret :", az.ready())
builds = az.ask("builds?$top=60&queryOrder=queueTimeDescending&resultFilter=failed&statusFilter=completed")["value"]
print(len(builds), "echecs ; champs de triggerInfo :", sorted({k for b in builds for k in b.get("triggerInfo") or {}}))
shown = 0
for b in builds:
    sha = (b.get("triggerInfo") or {}).get("pr.sourceSha") or b["sourceVersion"]
    state = az.look(b["id"])
    fails = az.failures(b["id"])
    if fails:
        shown += 1
        print(state, "\n  commit", sha, "retrouve :", b["id"] in az.runs(sha, "", 0))
        for label, why, log in fails[:2]:
            print("  ->", label, ":", why, "\n" + "\n".join("     " + x[:160] for x in W.useful(log(), 8).split("\n")[:16]))
    if shown == 3:
        break
assert shown, "aucun echec lu"

print("=== Jenkins")
read = 0
places = [("https://ci-builds.apache.org", "Lucene/Lucene-Check-main"), ("https://ci.jenkins.io", "Core/jenkins")]
for folder in ("Lucene", "Solr", "Tomcat", "Kafka", "HBase", "Hadoop", "Maven"):  # un travail en echec aujourd'hui, pour lire un vrai journal rouge
    try:
        jk = W.Jenkins("https://ci-builds.apache.org", folder)
        places += [("https://ci-builds.apache.org", f"{folder}/{j['name']}") for j in jk.get(jk.base + "/api/json?tree=jobs[name,color]").get("jobs") or [] if str(j.get("color", "")) in ("red", "yellow")][:2]
    except SystemExit:
        pass
for url, project in places[:9]:
    print("---", url, project)
    try:
        jk = W.Jenkins(url, project)
        print("pret :", jk.ready())
        jobs = [j["name"] for j in jk.get(jk.base + "/api/json?tree=jobs[name]").get("jobs") or []]
        print(len(jobs), "branches ou demandes, par exemple", jobs[:4])
        job = f"{jk.base}/job/{W.quote(jobs[0])}" if jobs else jk.base
        found = jk.get(job + "/api/json?tree=builds[number,result,actions[lastBuiltRevision[SHA1],revision[hash,pullHash]]]" + W.quote("{0,20}")).get("builds") or []
        shas = [v for b in found for a in b["actions"] if a for p in ("lastBuiltRevision", "revision") for v in (a.get(p) or {}).values()]
        print(len(found), "lancements,", len(shas), "avec un commit")
        if shas:
            print("commit", shas[0], "->", jk.runs(shas[0], W.urllib.parse.unquote(jobs[0]) if jobs else "", 0))
        for b in ([b for b in found if b["result"] in ("FAILURE", "UNSTABLE")] or found)[:1]:
            run = f"{job}/{b['number']}"
            print(jk.look(run))
            read += 1
            for label, why, log in jk.failures(run):
                print("  ->", label, ":", why, "\n" + "\n".join("     " + x[:160] for x in W.useful(log(), 8).split("\n")[:24]))
    except SystemExit:
        print("non lisible sans compte")
assert read, "aucun Jenkins lu"

print("=== GitLab")
read = 0
for project in ("gitlab-org/cli", "gitlab-org/gitlab-runner", "inkscape/inkscape", "gnutls/gnutls", "libeigen/eigen", "wireshark/wireshark"):
    lab = W.GitLab.__new__(W.GitLab)  # projets publics : lisibles sans jeton
    lab.headers, lab.base, lab.project = {}, "https://gitlab.com/api/v4/projects/", W.quote(project)
    print("---", project)
    try:
        print("pret :", lab.ready())
        for status in ("success", "failed"):
            for p in lab.ask(f"/pipelines?status={status}&per_page={1 if status == 'success' else 3}"):
                print(lab.look(p["id"]), "retrouve :", p["id"] in lab.runs(p["sha"], p["ref"], 0))
                for label, why, log in lab.failures(p["id"])[:2] if status == "failed" else []:
                    read += 1
                    print("  ->", label, ":", why)
                    try:
                        print("\n".join("     " + x[:160] for x in W.useful(log(), 8).split("\n")[:24]))
                    except SystemExit:
                        print("     journal reserve aux membres")
    except SystemExit:
        print("non lisible sans compte")
assert read, "aucun echec GitLab lu"
