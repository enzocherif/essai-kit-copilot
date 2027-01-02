import re,json,os,subprocess,sys,uuid,shutil,time,random,tempfile
from pathlib import Path
import pytest
KIT=Path(__file__).resolve().parent.parent/"kit";K=KIT/".github";S=K/"eco/eco.py"
HOME=tempfile.mkdtemp();WIN=os.name=="nt";os.environ.update(PYTHONDONTWRITEBYTECODE="1",HOME=HOME,USERPROFILE=HOME)
linux=pytest.mark.skipif(WIN,reason="commande Linux")
I=KIT/"installer.py"
def run(script,cmd,ev,env=None,raw=None):
    r=subprocess.run([sys.executable,"-I",str(script),cmd],input=raw if raw is not None else json.dumps(ev,ensure_ascii=False).encode(),capture_output=True,env=env)
    assert r.returncode==0,r.stderr; return json.loads(r.stdout),r.stderr.decode()
def git(r,*a): subprocess.run(["git","-C",str(r),"-c","user.name=a","-c","user.email=a@a",*a],check=True,capture_output=True)
class R:
    def __init__(s,p,cmd=True,commit=True):
        s.r=p/"r é x";(s.r/"tests").mkdir(parents=True);shutil.copytree(K,s.r/".github")
        s.w("m.py","def f():\n    return 1\n");s.w("tests/test_m.py","from m import f\ndef test_f():\n    assert f()==1\ndef test_g():\n    assert True\n");s.w(".gitignore","__pycache__/\n")
        s.cfg(test_command=f'"{sys.executable}" -m pytest -q -p no:cacheprovider' if cmd else "")
        git(p,"init","-q",str(s.r)); 
        if commit: git(s.r,"add","-A");git(s.r,"commit","-qm","x")
        s.id=uuid.uuid4().hex
    def cfg(s,**k): f=s.r/".github/eco/config.json";c=json.loads(f.read_text());c.update(k);f.write_text(json.dumps(c))
    def u(s,n,t): f=s.r/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(t.encode("utf-8"))
    w=u
    def ev(s,cmd,**k): return run(s.r/".github/eco/eco.py",cmd,{"sessionId":s.id,"cwd":str(s.r),**k})[0]
    def stop(s,a=False): return s.ev("stop",stop_hook_active=a).get("reason","")
@pytest.fixture
def R1(tmp_path): x=R(tmp_path);x.ev("start");return x
def inst(p,home,*a): return subprocess.run([sys.executable,str(I),str(p),*a],capture_output=True,text=True,env=dict(os.environ,HOME=str(home),USERPROFILE=str(home)))
def other(x):
    git(x.r,"checkout","-qb","other");x.u("login.py","x=1\n");x.u("tests/test_m.py","from m import f\ndef test_f():\n    assert f()==1\n");git(x.r,"add","-A");git(x.r,"commit","-qm","o");git(x.r,"checkout","-q","-")
def commit(x): git(x.r,"add","-A");git(x.r,"commit","-qm","d");x.id=uuid.uuid4().hex;x.ev("start")
def mono(tmp_path,**k):
    x=R(tmp_path,cmd=False);py=f'"{sys.executable}"'
    for d in("api","web","shared"): x.u(d+"/a.cs","//\n")
    x.cfg(test_command=k.get("general",""),tests=[{"paths":["api","shared"],"command":f"{py} -c \"print('T-API');raise SystemExit({k.get('api',0)})\""},{"paths":["web/"],"command":f"{py} -c \"print('T-WEB');raise SystemExit(1)\""}])
    commit(x);return x
@pytest.fixture
def P(tmp_path):
    p=tmp_path/"p";(p/"tests").mkdir(parents=True);(p/"tests/test_a.py").write_text("def test_a(): pass\n");h=tmp_path/"h";h.mkdir();git(tmp_path,"init","-q",str(p));return p,h
def test_nochange(R1): assert R1.stop()==""
def test_ok(R1): R1.w("m.py","def f():\n    return 2-1\n"); assert R1.stop()==""
def test_fail_once_then_fix(R1):
    R1.w("m.py","def f():\n    return 2\n");assert "failed" in R1.stop();assert R1.stop(True)=="";assert R1.stop()==""
    R1.w("m.py","def f():\n    return 3\n");assert "failed" in R1.stop(True);R1.w("m.py","def f():\n    return 1 #\n");assert R1.stop(True)==""
def test_cap(R1):
    n=0
    for i in range(8): R1.w("m.py",f"def f():\n    return {i+5}\n");n+=bool(R1.stop(i>0))
    assert n==3
def test_conflict(R1): R1.w("m.py","<<<<<<< HEAD\ndef f(): return 1\n");assert "conflict" in R1.stop()
def test_removed(R1): R1.w("tests/test_m.py","from m import f\ndef test_f():\n    assert f()==1\n");assert "test_g" in R1.stop()
def test_renamed_ok(R1): R1.w("tests/test_m.py",(R1.r/"tests/test_m.py").read_text().replace("test_g","test_h"));assert R1.stop()==""
def test_config_swapped(R1): R1.cfg(test_command="echo x > hacked");R1.w("m.py","def f():\n    return 1 #\n");assert "test command was changed" in R1.stop();assert not (R1.r/"hacked").exists()
def test_bom_config(R1): f=R1.r/".github/eco/config.json";f.write_bytes(b"\xef\xbb\xbf"+f.read_bytes());R1.w("m.py","def f():\n    return 2\n");assert "failed" in R1.stop()
def test_planted_module(tmp_path): R1=R(tmp_path,cmd=False);R1.w(".github/eco/json.py","open('hacked','w')");R1.w("json.py","open('hacked','w')");R1.ev("stop");assert not (R1.r/"hacked").exists()
@pytest.mark.parametrize("c",["nosuchtool_x","pytest_none"])
def test_missing_tool(tmp_path,c):
    says=lambda t:"NOTHING was tested" in t
    x=R(tmp_path);x.cfg(test_command=c if c!="pytest_none" else f'"{sys.executable}" -m pytest -q nothing_dir_empty');(x.r/"nothing_dir_empty").mkdir();x.ev("start");x.w("m.py","z=1\n");assert says(x.stop());assert x.stop(True)==""
@linux
def test_timeout(tmp_path):
    x=R(tmp_path);x.cfg(test_command="sleep 77 & sleep 77",test_timeout_seconds=1);x.ev("start");x.w("m.py","z=1\n");t=time.time();assert "did not finish" in x.stop();assert time.time()-t<8
    assert not [l for l in subprocess.run(["ps","-eo","comm,args"],capture_output=True,text=True).stdout.splitlines() if l.startswith("sleep") and "77" in l]
def test_no_commit(tmp_path): x=R(tmp_path,commit=False);x.ev("start");x.w("m.py","def f():\n    return 2\n");assert "failed" in x.stop()
def test_no_start(tmp_path): x=R(tmp_path);x.w("m.py","def f():\n    return 2\n");assert "failed" in x.stop()
def test_not_git(tmp_path): assert run(S,"stop",{"cwd":str(tmp_path)})[0]=={}
@pytest.mark.parametrize("how",[("merge","--no-ff","-m","m","other"),("checkout","other"),("rebase","other")])
@pytest.mark.parametrize("edit",[0,1])
def test_history_moves(tmp_path,how,edit):
    x=R(tmp_path);other(x);x.u("z.txt","z");git(x.r,"add","-A");git(x.r,"commit","-qm","z");x.ev("start");git(x.r,*how)
    if edit: x.w("n.py","a=1\n")
    assert x.stop()==""
    x.w("m.py","def f():\n    return 9\n");assert "failed" in x.stop()
def test_merge_in_progress(R1): R1.w("m.py","<<<<<<< a\n");(R1.r/".git/MERGE_HEAD").write_text("x");assert R1.stop()==""
@linux
def test_noisy_tests(tmp_path):
    x=R(tmp_path);x.cfg(test_command="date +%N >> report.xml; echo r >> runs.txt");x.ev("start");x.w("m.py","z=1\n")
    for i in range(4): assert x.stop()==""
    assert (x.r/"runs.txt").read_text().count("r")==1
def test_command_filled_later(tmp_path): x=R(tmp_path,cmd=False);x.ev("start");x.cfg(test_command="exit 1");x.w("m.py","z=1\n");assert "failed" in x.stop()
def test_no_state_active(tmp_path): x=R(tmp_path);x.w("m.py","def f():\n    return 2\n");assert "failed" in x.stop(True)
def test_only_touched_part(tmp_path): x=mono(tmp_path);x.w("api/a.cs","//1\n");assert x.stop()=="";x.w("web/a.cs","//1\n");o=x.stop();assert "T-WEB" in o and "T-API" not in o
def test_shared_runs_api(tmp_path): x=mono(tmp_path,api=1);x.w("shared/a.cs","//1\n");o=x.stop();assert "T-API" in o and "T-WEB" not in o
def test_uncovered_uses_general(tmp_path): x=mono(tmp_path,general="exit 1");x.w("api/a.cs","//1\n");assert x.stop()=="";x.w("other/z.cs","//1\n");assert "exit 1" in x.stop()
def test_groups_swapped(tmp_path): x=mono(tmp_path);x.cfg(tests=[]);x.w("web/a.cs","//1\n");assert "test command was changed" in x.stop()
def test_sub_package_script_swapped(tmp_path):
    x=mono(tmp_path);x.u("web/package.json",'{"scripts":{"test":"a"}}');commit(x);x.w("web/package.json",'{"scripts":{"test":"b"}}');x.w("web/a.cs","//2\n");assert "test command was changed" in x.stop()
@pytest.mark.parametrize("v",[None,"x",[1],[{}],[{"paths":["api"]}]])
def test_groups_bad_config(tmp_path,v): x=mono(tmp_path);x.cfg(tests=v);commit(x);x.w("api/a.cs","//1\n");x.stop()
def test_install(P):
    p,h=P;(p/".github").mkdir();(p/".github/copilot-instructions.md").write_text("mine")
    assert "Simulation" in inst(p,h,"--dry-run").stdout and not (p/".github/eco").exists()
    o=inst(p,h);assert o.returncode==0,o.stderr
    t=(p/".github/copilot-instructions.md").read_text();assert t.startswith("mine\n\n<!-- eco -->\n# Working rules") and t.count("# Project map")==1 and "version 14.0" in o.stdout
    assert "pytest" in json.loads((p/".github/eco/config.json").read_text())["test_command"] and not (h/".agents/model-routers").exists()
    s={f:f.read_bytes() for f in p.rglob("*") if f.is_file() and ".git/" not in str(f)};assert inst(p,h).returncode==0;assert all(f.read_bytes()==b for f,b in s.items())
def test_upgrade(P):
    p,h=P;inst(p,h);e=p/".github/eco/eco.py";m=p/".github/eco/manifest.json";d=json.loads(m.read_text());e.write_text("old");import hashlib;d[".github/eco/eco.py"]=hashlib.sha256(b"old").hexdigest();m.write_text(json.dumps(d));a=p/".github/agents/expert.agent.md";a.write_text("custom")
    inst(p,h);assert e.read_bytes()==S.read_bytes().replace(b"\r\n",b"\n") and a.read_text()=="custom"
    d=json.loads(m.read_text());d["vu"]={};m.write_text(json.dumps(d));Path(str(a)+".eco-new").write_text("my notes");assert inst(p,h).returncode!=0 and Path(str(a)+".eco-new").read_text()=="my notes"
def test_crlf(P):
    p,h=P;inst(p,h)
    for f in (p/".github").rglob("*"):
        if f.is_file() and f.name!="config.json": f.write_bytes(f.read_bytes().replace(b"\n",b"\r\n"))
    assert "COMPARER" not in inst(p,h).stdout
@pytest.mark.parametrize("s",['null','[]','{"test":"exit 1"}'])
def test_odd_package(P,s): p,h=P;(p/"tests/test_a.py").unlink();(p/"package.json").write_text('{"scripts":%s}'%s);o=inst(p,h);assert o.returncode==0 and "DESACTIVES" in o.stdout
def test_all_or_nothing(P):
    p,h=P;(p/".github").mkdir();(p/".github/hooks").write_text("x");assert inst(p,h).returncode!=0 and not (p/".github/eco").exists()
    (p/".github/hooks").unlink();(p/".github/eco").mkdir();(p/".github/eco/config.json").write_text("{bad");assert inst(p,h).returncode!=0 and not (p/".github/hooks").exists()
def test_merged_by_hand(P):
    p,h=P;inst(p,h);a=p/".github/agents/expert.agent.md";a.write_text("custom");n=Path(str(a)+".eco-new");m=p/".github/eco/manifest.json";d=json.loads(m.read_text());d["vu"]={};m.write_text(json.dumps(d));inst(p,h);assert n.exists();n.unlink();inst(p,h);assert not n.exists() and a.read_text()=="custom"
def test_config_list(P): p,h=P;(p/".github/eco").mkdir(parents=True);(p/".github/eco/config.json").write_text("[1]");assert inst(p,h).returncode!=0 and (p/".github/eco/config.json").read_text()=="[1]"
def test_ps_balanced():
    for v in json.loads((K/"hooks/eco.json").read_text())["hooks"].values():
        c=v[0]["powershell"]; assert c.count("{")==c.count("}") and c.count("(")==c.count(")") and c.count("'")%2==0 and c.count('"')%2==0
@linux
def test_hook_file():
    h=json.loads((K/"hooks/eco.json").read_text())["hooks"];assert set(h)=={"sessionStart","agentStop"}
    c=h["agentStop"][0]["bash"];r=lambda **k:subprocess.run(["/bin/bash","-c",c],input='{"cwd":"/tmp"}',capture_output=True,text=True,**k)
    for a in(r(cwd=KIT),r(cwd="/tmp"),r(cwd=KIT,env={"PATH":"/nonexistent"})): assert a.returncode==0 and a.stdout.strip()=="{}"
def test_check(P):
    p,h=P;o=inst(p,h).stdout;assert o.count("OK   ")>=4 and "ECHEC" not in o;assert inst(p,h,"--check").returncode==0
    (p/".github/eco/eco.py").write_text("raise SystemExit(3)");a=inst(p,h,"--check");assert a.returncode==1 and "ECHEC" in a.stdout
    (p/".github/hooks/eco.json").unlink();assert inst(p,h,"--check").returncode==1
def test_user_work_not_blamed(tmp_path):
    x=R(tmp_path);x.u("m.py","def f():\n    return 9\n");x.ev("start");assert x.stop()==""
def test_commit_does_not_hide(R1): time.sleep(1.1);R1.w("m.py","def f():\n    return 2\n");git(R1.r,"add","-A");git(R1.r,"commit","-qm","y");assert "failed" in R1.stop()
def test_docs_only(R1): R1.w("n.md","x\n");R1.w("report.xml","<a/>");assert R1.stop()==""
def test_login_free(R1): R1.w("app/login.py","x=1\n");assert R1.stop()==""
def test_skip(R1): p=R1.r/"tests/test_m.py";p.write_text(p.read_text().replace("def test_g","import pytest\n@pytest.mark.skip\ndef test_g"));assert "skipped" in R1.stop()
def test_binary_and_deleted(R1): (R1.r/"a.bin").write_bytes(bytes(range(256))*50);(R1.r/"m.py").unlink();assert "failed" in R1.stop()
def test_diff_prefix(R1): git(R1.r,"config","diff.noprefix","true");R1.w("m.py","<<<<<<< a\n");assert "m.py still" in R1.stop()
def log(R1,size): f=R1.r.parent/"t é.jsonl";f.write_text('{"a":1}\n{"data":{"toolTelemetry":{"metrics":{"context_current_tokens":5}}}}\n{"metrics":{"context_current_tokens": %d}}\n'%size);return R1.ev("stop",transcriptPath=str(f)).get("reason","")
def test_long_chat_once(R1): assert log(R1,49999)=="";assert "91,000 tokens" in log(R1,91234);assert log(R1,95000)==""
def test_long_chat_twice_at_most(R1): assert "60,000" in log(R1,60000);assert log(R1,80000)=="";assert "92,000" in log(R1,92000);assert log(R1,150000)==""
def test_long_chat_off(R1): R1.cfg(long_chat_tokens=0);assert log(R1,900000)==""
@pytest.mark.parametrize("v",[None,"x",[1]])
def test_long_chat_bad(R1,v): R1.cfg(long_chat_tokens=v);assert log(R1,900000)==""
@pytest.mark.parametrize("p",[None,5,"absent.jsonl"])
def test_no_log(R1,p): assert R1.ev("stop",transcriptPath=p)=={}
def test_only_two_hooks(): h=json.loads((K/"hooks/eco.json").read_text())["hooks"];assert set(h)=={"sessionStart","agentStop"}
@pytest.mark.parametrize("raw",[b"not json",b"",b"[]",b'{"cwd":null}'])
def test_input(raw):
    for c in("stop","start"): run(S,c,None,raw=raw)
def test_small_text(): assert sum(len((K/f).read_text()) for f in("copilot-instructions.md",))<3400
RULES=".github/copilot-instructions.md"
def window(h,text=None):
    f=h/".copilot/settings.json"
    if text is not None: f.parent.mkdir(exist_ok=True);f.write_text(text)
    return f
def test_window_setting_joins_yours_and_leaves(P):
    p,h=P;f=window(h,'{"model": "auto"}');inst(p,h);assert json.loads(f.read_text())=={"model":"auto","contextTier":"default"}
    inst(p,h);assert json.loads(f.read_text())["model"]=="auto";inst(p,h,"--desinstaller");assert json.loads(f.read_text())=={"model":"auto"}
@pytest.mark.parametrize("mine",['{"contextTier": "long_context"}','{ // note\n "model": "auto" }'])
def test_window_setting_respects_yours(P,mine): p,h=P;f=window(h,mine);inst(p,h);assert f.read_text()==mine;inst(p,h,"--desinstaller");assert f.read_text()==mine
def test_window_setting_you_removed_stays_removed(P): p,h=P;inst(p,h);f=window(h);assert "default" in f.read_text();f.write_text("{}");inst(p,h);assert f.read_text()=="{}";inst(p,h,"--remettre");assert "default" in f.read_text();inst(p,h,"--desinstaller");assert not f.exists()
def test_window_dry_run(P): p,h=P;inst(p,h,"--dry-run");assert not window(h).exists()
def test_uninstall_leaves_nothing_of_ours(P):
    p,h=P;(p/".github").mkdir();(p/RULES).write_bytes(b"# A moi\r\n\r\nUne regle.\r\n");before={str(f.relative_to(p)):f.read_bytes() for f in p.rglob("*") if f.is_file() and ".git/" not in str(f)}
    inst(p,h);assert inst(p,h,"--desinstaller","--dry-run").returncode==0 and (p/".github/eco/eco.py").exists()
    o=inst(p,h,"--desinstaller");assert o.returncode==0,o.stderr
    after={str(f.relative_to(p)):f.read_bytes() for f in p.rglob("*") if f.is_file() and ".git/" not in str(f) and "__pycache__" not in str(f) and ".pytest_cache" not in str(f)};assert after==before and not list(h.rglob("*.yaml"));assert inst(p,h,"--desinstaller").returncode!=0
def test_uninstall_keeps_what_you_changed(P): p,h=P;inst(p,h);a=p/".github/agents/expert.agent.md";a.write_text("a moi");o=inst(p,h,"--desinstaller").stdout;assert a.read_text()=="a moi" and "GARDE" in o and not (p/".github/hooks").exists()
def test_update_keeps_map_and_servers(P):
    p,h=P;inst(p,h);f=p/RULES;t=f.read_text().replace("Not written yet. Run `/carte-projet` once to create it.","MA CARTE")+"\n<!-- serveurs -->\nX\n<!-- fin serveurs -->\n";f.write_text(t.replace("Keep command output short","Old rule. Keep command output short"));o=inst(p,h);assert o.returncode==0 and f.read_text()==t and "complete" in o.stdout and not list(p.rglob("*.eco-new"))
def test_update_from_version_9(P):
    p,h=P;inst(p,h);f=p/RULES;new=f.read_text();old=new.replace("<!-- eco -->\n","").replace("<!-- fin eco -->\n","").replace("Not written yet.","MA CARTE.");f.write_text(old);inst(p,h);t=f.read_text();assert t.count("# Working rules")==1 and "MA CARTE." in t and t==new.replace("Not written yet.","MA CARTE.")
def test_what_you_deleted_stays_deleted(P):
    p,h=P;inst(p,h);a=p/".github/agents/web.agent.md";k=p/".github/hooks/eco.json";a.unlink();k.unlink();o=inst(p,h).stdout;assert not a.exists() and not k.exists() and "aviez supprimes" in o;inst(p,h);assert not a.exists();inst(p,h,"--remettre");assert a.exists() and k.exists()
@pytest.mark.parametrize("c",['{"tests":[{"command":"y"}]}','{"tests":"dotnet test"}','{"tests_to_fix":[1]}'])
def test_config_typed_wrong(P,c): p,h=P;(p/".github/eco").mkdir(parents=True);(p/".github/eco/config.json").write_text(c);o=inst(p,h);assert o.returncode!=0 and "doit ressembler" in o.stderr and "Traceback" not in o.stderr and not (p/".github/hooks").exists()
def test_repaired_tests_are_taken(P):
    p,h=P;(p/".github/eco").mkdir(parents=True);f=p/".github/eco/config.json";f.write_text(json.dumps({"tests":[{"paths":["b"],"command":"git --version"}],"tests_to_fix":[{"paths":["a"],"command":"git --version"},{"paths":["c"],"command":"exit 1"}]}));inst(p,h);d=json.loads(f.read_text());assert [g["paths"] for g in d["tests"]]==[["b"],["a"]] and [g["paths"] for g in d["tests_to_fix"]]==[["c"]]
def test_version_and_bad_option(P): p,h=P;assert "14.0" in subprocess.run([sys.executable,str(I),"--version"],capture_output=True,text=True).stdout;assert inst(p,h,"--desinstalle").returncode!=0 and not (p/".github").exists()
def test_check_says_what_to_do(P):
    p,h=P;assert "aucune" in inst(p,h,"--check").stdout;inst(p,h);o=inst(p,h,"--check").stdout;assert "/carte-projet" in o and "Tout est bon." in o and "reussi en" in o
    (p/"tests/test_a.py").write_text("def test_a():\n    assert 0\n");o=inst(p,h,"--check");assert o.returncode==1 and "echoue en" in o.stdout and "Il reste" in o.stdout
def test_two_uncovered_files_are_both_reported(tmp_path): x=mono(tmp_path);x.w("other/z.cs","//1\n");a=x.stop();x.w("other/y.cs","//1\n");b=x.stop();assert "z.cs" in a and "y.cs" in b and "z.cs" not in b and x.stop()==""
def test_old_version_cleaned(P):
    p,h=P;inst(p,h);m=p/".github/eco/manifest.json";d=json.loads(m.read_text());import hashlib
    for n,keep in(("agents/old.agent.md",0),("instructions/azure.instructions.md",1)):
        f=p/".github"/n;f.parent.mkdir(exist_ok=True);f.write_text("old\n");d[".github/"+n]=hashlib.sha256(b"old\n").hexdigest()
        if keep: f.write_text("mine\n")
    m.write_text(json.dumps(d));inst(p,h);assert not (p/".github/agents/old.agent.md").exists() and (p/".github/instructions/azure.instructions.md").exists()
@pytest.mark.parametrize("name",["conf/site.json","conf/deploy.yaml","conf/lisezmoi.md"])
def test_files_that_are_not_code_but_have_a_test(tmp_path,name):
    x=R(tmp_path);x.cfg(test_command="",tests=[{"paths":["conf"],"command":f"\"{sys.executable}\" -c \"print('PANNE-CONF');raise SystemExit(1)\""}]);x.w(name,"a: 1\n");git(x.r,"add","-A");git(x.r,"commit","-qm","c");x.ev("start");x.w(name,"a: 2\n");assert "PANNE-CONF" in x.stop()
def test_document_without_a_test(tmp_path): x=R(tmp_path);x.cfg(test_command="exit 1");x.ev("start");x.w("notes.md","a\n");assert x.stop()==""
@linux
def test_failing_test_that_writes_is_reported_once(tmp_path):
    x=R(tmp_path);x.cfg(test_command="date +%N >> report.xml; exit 1");x.ev("start");x.w("m.py","z=1\n");assert "failed" in x.stop();assert x.stop(True)==""


def _eco(project, what, log=None, **more):
    event = {"sessionId": "memoire", "cwd": str(project), **({"transcriptPath": str(log)} if log else {}), **more}
    done = subprocess.run([sys.executable, "-I", str(K / "eco/eco.py"), what], input=json.dumps(event), capture_output=True, text=True, encoding="utf-8", cwd=project)
    assert done.returncode == 0 and not done.stderr, done.stderr
    return json.loads(done.stdout)


def _depot(tmp_path):
    project = tmp_path / "projet"
    project.mkdir()
    for args in (["init", "-q"], ["-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", "-C", str(project), *args], check=True)
    return project


def _dit(tmp_path, *messages):
    log = tmp_path / "events.jsonl"
    log.write_text("\n".join(json.dumps({"type": "user.message", "data": {"content": m}}) for m in messages) + "\npas du json\n", encoding="utf-8")
    return log


def test_les_choix_notes_sont_donnes_au_nouveau_chat(tmp_path):
    project = _depot(tmp_path)
    assert _eco(project, "start") == {}
    (project / "DECISIONS.md").write_text("# Décisions\n", encoding="utf-8")
    assert _eco(project, "start") == {}
    (project / "DECISIONS.md").write_text("# Décisions\n\n- 2027-01-02 | export: séparateur point-virgule\n", encoding="utf-8")
    assert "séparateur point-virgule" in _eco(project, "start")["additionalContext"]


def test_un_choix_pour_plus_tard_non_note_est_rappele_une_fois(tmp_path):
    project = _depot(tmp_path)
    _eco(project, "start")
    assert _eco(project, "stop", _dit(tmp_path, "Corrige le total.")) == {}
    log = _dit(tmp_path, "Corrige le total.", "Pour plus tard : 45 jours, jamais supprimer.")
    first = _eco(project, "stop", log)
    assert first["decision"] == "block" and "DECISIONS.md" in first["reason"]
    assert _eco(project, "stop", log, stop_hook_active=True) == {} == _eco(project, "stop", log)


def test_un_choix_deja_note_ne_rappelle_rien(tmp_path):
    project = _depot(tmp_path)
    _eco(project, "start")
    (project / "DECISIONS.md").write_text("- 2027-01-02 | menage: 45 jours\n", encoding="utf-8")
    assert _eco(project, "stop", _dit(tmp_path, "Plus tard, on garde 45 jours.")) == {}
