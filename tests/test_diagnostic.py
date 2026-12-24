import datetime,json,sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"kit"))
import diagnostic as D
NOW=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(hours=2)
T=lambda s=0:(NOW+datetime.timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def call(inp,cached=0,out=0,s=0,p=(10,1,50),model="haiku",tools=0,effort="medium",think=0,agent=None,ttl=3600,cost=None):
    k=lambda n,v:{"tokenType":n,"costPerBatch":v*1e9,"batchSize":1000000,"tokenCount":0}
    c=((inp-cached)*p[0]+cached*p[1]+out*p[2])*1000 if cost is None else cost
    return {"type":"session.usage_record","timestamp":T(s),**({"agentId":agent} if agent else {}),"data":{"usage":{"model":model,"inputTokens":inp,"cacheReadTokens":cached,"outputTokens":out,"reasoningTokens":think,"reasoningEffort":effort,"toolTokenCount":tools,"cacheExpiresAt":T(s+ttl),"copilotUsage":{"totalNanoAiu":c,"tokenDetails":[k("input",p[0]),k("cache_read",p[1]),k("output",p[2])]}}}}
def tool(i,size,name="t",args=None,ok=True,agent=None): a={"agentId":agent} if agent else {};return [{"type":"tool.execution_start","timestamp":T(),**a,"data":{"toolCallId":i,"toolName":name,"arguments":args or {"i":i}}},{"type":"tool.execution_complete","timestamp":T(),**a,"data":{"toolCallId":i,"success":ok,"result":{"content":"x"*size*4}}}]
def go(tmp,*ev,name="a",project="P"):
    d=tmp/name;d.mkdir();(d/"events.jsonl").write_text("\n".join(json.dumps(e) for e in [{"type":"session.start","timestamp":T(),"data":{"context":{"cwd":"C:\\x\\"+project}}},*ev])+"\npas du json\n[]\n",encoding="utf-8");return D.leaks([D.read(d/"events.jsonl")])
near=lambda a,b:abs(a/1e9-b)<1e-6
def test_catalogue(tmp_path):
    x=go(tmp_path,call(40000,0,tools=30000),call(41000,40000,s=5,tools=30000))["outils"];assert near(x[0],.33) and near(x[1],.33*.8)
def test_catalogue_small(tmp_path): assert go(tmp_path,call(12000,0,tools=4800))["outils"][1]==0
@pytest.mark.parametrize("second,reason",[(dict(model="autre"),"changement de modele"),(dict(s=7200),"pause trop longue"),(dict(tools=9),"outils ou serveur MCP modifies en route"),(dict(effort="high"),"changement d'effort"),({},"raison inconnue")])
def test_cache(tmp_path,second,reason): x=go(tmp_path,call(20000),call(21000,0,**{"s":60,**second}))["cache"];assert near(x[0],20000*9/1e6) and list(x[2])==[reason]
def test_cache_kept(tmp_path): assert "cache" not in go(tmp_path,call(20000),call(21000,19000,s=60))
def test_cache_other_agent(tmp_path): assert "cache" not in go(tmp_path,call(20000),call(9000,0,agent="s1"),call(21000,20000))
def test_long(tmp_path): x=go(tmp_path,call(160000,150000))["longues"];assert near(x[0],.1) and near(x[1],.07)
def test_model(tmp_path): x=go(tmp_path,call(10000,0,1000,p=(200,10,1000),model="sonnet"))["modele"];assert near(x[0],3) and near(x[1],(3-.15)/2) and "sonnet" in x[2]
def test_cheap_model(tmp_path): assert "modele" not in go(tmp_path,call(10000,0,1000))
def test_effort(tmp_path): assert near(go(tmp_path,call(100,0,2000,effort="high",think=1500))["effort"][0],.075) and "effort" not in go(tmp_path,call(100,0,9,think=5),name="b")
def test_answers(tmp_path): x=go(tmp_path,call(100),*tool("1",10000,"mcp-x"),call(10100),call(10200,10100),call(10300,10200))["reponses"];assert near(x[0],10000*12/1e6) and near(x[1],.12*.9) and "mcp-x" in x[2]
def test_answer_last(tmp_path): assert "reponses" not in go(tmp_path,call(100),*tool("1",10000))
def test_answer_subagent(tmp_path): x=go(tmp_path,call(100),*tool("1",10000,agent="s"),call(10100,agent="s"),call(200))["reponses"];assert near(x[0],.1)
def test_loop(tmp_path): e=[z for i in "1234" for z in tool(i,1,"sh",{"c":"test"})];x=go(tmp_path,*e,call(1000));assert near(x["boucles"][0],.02)
def test_missing_fields(tmp_path):
    e=call(100);e["data"]["usage"]={"copilotUsage":None};f=call(9000);f["data"]["usage"].update(cacheExpiresAt=None,toolTokenCount=None,reasoningEffort=None);g=call(9000);del g["data"]["usage"]["copilotUsage"]["tokenDetails"]
    go(tmp_path,e,f,f,g,{"type":"session.usage_record","data":None},{"type":"tool.execution_complete","timestamp":T(),"data":{"toolCallId":"z","result":None}})
def test_report(tmp_path,capsys):
    go(tmp_path,call(100000,0,2000,tools=30000,p=(200,10,1000),model="sonnet"),*tool("1",5000,"git",ok=False),{"type":"session.error","data":{}},call(106000,0,10,s=9000,tools=30000,p=(200,10,1000),model="sonnet"));go(tmp_path,call(10),name="b",project="Q")
    assert D.main(["--dossier",str(tmp_path)])==0;o=capsys.readouterr().out;assert "2 conversations" in o and "1. " in o and "Modele cher" in o and "pause trop longue" in o and "1 erreur(s) de Copilot et 1 action(s)" in o
    assert D.main(["--dossier",str(tmp_path),"--projet","q"])==0 and "1 conversations, 1 appels" in capsys.readouterr().out;assert D.main(["--dossier",str(tmp_path/"absent")])==1 and D.main(["--dossier",str(tmp_path),"--projet","zz"])==1
@pytest.mark.parametrize("day,spent,words",[(11,1000,"1 000 credits sur 12 800 (8% du plafond). A ce rythme : environ 3 1"),(11,8000,"vide vers le 17"),(11,13000,"(102% du plafond). Plafond atteint."),(2,8000,"(62% du plafond)."),(20,0," 0 credits sur 12 800 (0% du plafond).")])
def test_cap(day,spent,words):
    now=datetime.datetime(2026,12,day,tzinfo=datetime.timezone.utc);old={"cost":9e15,"when":now-datetime.timedelta(days=40)}
    o=D.cap([old,{"cost":spent*1e9,"when":now-datetime.timedelta(hours=1)}],12800,now);assert words in o and ("rythme" in o)==(day==11 and spent<12800)
