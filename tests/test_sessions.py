import csv,datetime,json,sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"kit"))
import sessions
NOW=datetime.datetime.now(datetime.timezone.utc)
def ts(days=0): return (NOW-datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.123Z")
def use(credits,read=100,cache=50,out=10,model="gpt-6-luna",days=0,**k): return {"type":"session.usage_record","timestamp":ts(days),"data":{"usage":{"model":model,"inputTokens":read,"cacheReadTokens":cache,"outputTokens":out,"copilotUsage":{"totalNanoAiu":credits*1e9},"interactionType":"conversation-agent"}},**k}
def make(root,name,events,days=0,extra=""):
    d=root/name;d.mkdir(parents=True);first=[{"type":"session.start","timestamp":ts(days),"data":{"startTime":ts(days),"context":{"cwd":"C:\\Users\\x\\mon projet"}}},{"type":"user.message","timestamp":ts(days),"data":{"content":"=Corrige\n le bug é"}},{"type":"user.message","timestamp":ts(days),"data":{"content":"autre"}}]
    (d/"events.jsonl").write_text(extra+"\n".join(json.dumps(e) for e in first+events),encoding="utf-8")
def test_totals(tmp_path,capsys):
    make(tmp_path,"a",[use(.25),use(.05,agentId="s1",model="haiku"),{"type":"session.shutdown","data":{"totalNanoAiu":9e9}}],extra="pas du json\n[]\n{\"type\":\"session.usage_record\",\"data\":null}\n")
    r=sessions.read_session(tmp_path/"a/events.jsonl")
    assert (r["credits"],r["dont_sous_agents"],r["appels"],r["tokens_lus"],r["dont_cache_%"],r["projet"],r["modeles"])==(.3,.05,2,200,50,"mon projet","gpt-6-luna + haiku") and r["demande"]=="=Corrige le bug é"
    assert sessions.main(["--dossier",str(tmp_path),"--details","--csv",str(tmp_path/"o.csv")])==0
    o=capsys.readouterr().out;assert "1 conversations, 0.300 credits, dont 0.050" in o and "(sous-agent)" in o
    rows=list(csv.reader(open(tmp_path/"o.csv",encoding="utf-8-sig"),delimiter=";"));assert len(rows)==2 and len(rows[0])==len(rows[1]) and rows[1][2]=="'=Corrige le bug é" and rows[1][9]=="0,3"
def test_days(tmp_path,capsys):
    make(tmp_path,"old",[use(1,days=3)],days=3);assert sessions.main(["--dossier",str(tmp_path)])==1;assert sessions.main(["--dossier",str(tmp_path),"--jours","5"])==0
def test_nothing(tmp_path,capsys): make(tmp_path,"a",[]);assert sessions.main(["--dossier",str(tmp_path)])==1 and sessions.main(["--dossier",str(tmp_path/"absent")])==1
@pytest.mark.parametrize("bad",[{"model":None},{"inputTokens":"x"},{"copilotUsage":None},{"copilotUsage":{"totalNanoAiu":None}}])
def test_missing_fields(tmp_path,bad): e=use(.1);e["data"]["usage"].update(bad);make(tmp_path,"a",[e]);assert sessions.read_session(tmp_path/"a/events.jsonl")["appels"]==1
def test_started_yesterday(tmp_path,capsys): make(tmp_path,"a",[use(1,days=2),use(5)],days=2);assert sessions.main(["--dossier",str(tmp_path)])==0 and "5.000 credits" in capsys.readouterr().out
def test_tools(tmp_path,capsys):
    t=lambda i,n,c:[{"type":"tool.execution_start","timestamp":ts(),"data":{"toolCallId":i,"toolName":n}},{"type":"tool.execution_complete","timestamp":ts(),"data":{"toolCallId":i,"result":{"content":c}}}]
    make(tmp_path,"a",t("1","github-list","x"*4000)+t("2","github-list","y"*400)+t("3","view",None)+[{"type":"tool.execution_complete","timestamp":ts(),"data":{"toolCallId":"9","result":None}}])
    assert sessions.main(["--dossier",str(tmp_path),"--outils"])==0;o=capsys.readouterr().out.split("\n")[1].split();assert o==["github-list","2","1100","1000"]
def test_no_tools(tmp_path): assert sessions.main(["--dossier",str(tmp_path),"--outils"])==1

def test_waiting_for_a_subagent(tmp_path, monkeypatch):
    import importlib.util, json, os, pathlib, sys, time
    monkeypatch.setattr(sys, "argv", ["x", "--refaire"])
    root = pathlib.Path(__file__).parent.parent
    text = (root / "essais/essai_vscode.py").read_text(encoding="utf-8")
    code = text[text.index("def wait_for_copilot"):text.index("def new_project")]
    log = tmp_path / "s/events.jsonl"; log.parent.mkdir()
    now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    kinds = [("user.message", {}), ("subagent.started", {"toolCallId": "a"}), ("hook.end", {"hookType": "agentStop"})]
    space = {"time": type("T", (), {"time": time.time, "sleep": lambda s: time.sleep(.02), "strftime": time.strftime, "gmtime": time.gmtime}), "SESSIONS": tmp_path,
             "events": lambda p: [json.loads(x) for x in p.read_text().splitlines()]}
    exec(code, space)
    def write(items):
        log.write_text("\n".join(json.dumps({"type": k, "timestamp": now, "data": d}) for k, d in items)); os.utime(log, (time.time() - 20,) * 2)
    write(kinds); assert space["wait_for_copilot"](time.time() - 60, .3) is None
    write([*kinds, ("subagent.completed", {"toolCallId": "a"}), kinds[2]]); assert space["wait_for_copilot"](time.time() - 60, 3) == log
