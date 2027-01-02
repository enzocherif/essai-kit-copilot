import json,re,os,subprocess,sys,asyncio,threading,time
from pathlib import Path
import pytest
S=Path(__file__).resolve().parent.parent/"kit/.github/eco/mcp_econome.py";sys.path.insert(0,str(S.parent));import mcp_econome as M
PY=sys.executable
SERVER='''
import sys,json,time
sys.stdin.reconfigure(encoding="utf-8");sys.stdout.reconfigure(encoding="utf-8")
print("demarrage du serveur",flush=True)
def out(i,r): print(json.dumps({"jsonrpc":"2.0","id":i,"result":r},ensure_ascii=False),flush=True)
T=[{"name":f"t{i}","description":"Liste les é "*20,"inputSchema":{"type":"object","properties":{"n":{"type":"integer"}}},"outputSchema":{"type":"object","description":"z"*900}} for i in range(46)]
for l in sys.stdin:
    m=json.loads(l);i=m.get("id")
    if m["method"]=="initialize": out(i,{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"faux","version":"1"}})
    elif m["method"]=="tools/list":
        c=(m.get("params") or {}).get("cursor");out(i,{"tools":T[23:]} if c else {"tools":T[:23],"nextCursor":"b"})
    elif m["method"]=="tools/call":
        n=m["params"]["arguments"].get("n",1);d=[{"id":k,"titre":"é"*20} for k in range(n)]
        print(json.dumps({"jsonrpc":"2.0","method":"notifications/message","params":{"level":"info","data":"x"}}),flush=True)
        out(i,{"content":[{"type":"text","text":json.dumps(d,indent=4,ensure_ascii=False)},{"type":"image","data":"AA","mimeType":"image/png"}],"structuredContent":{"d":d}})
    elif m["method"]=="ping": out(i,{})
'''
@pytest.fixture
def srv(tmp_path): f=tmp_path/"s é.py";f.write_text(SERVER,encoding="utf-8");return f
def talk(cmd,*msgs):
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    p.stdin.write(b"".join(json.dumps(m,ensure_ascii=False).encode()+b"\n" for m in msgs));p.stdin.flush();want={m["id"] for m in msgs if "id" in m};got={};other=[]
    t=threading.Timer(30,p.kill);t.start()
    while want-set(got):
        l=p.stdout.readline();assert l,"arret";m=json.loads(l);got.update({m["id"]:m}) if "id" in m else other.append(m)
    b=time.time();p.stdin.close();p.wait(15);t.cancel();assert time.time()-b<10;p.stdout.close();return got,other
def flt(srv,*a): return [PY,str(S),"filtre",*a,"--",PY,str(srv)]
req=lambda i,m,**p:{"jsonrpc":"2.0","id":i,"method":m,"params":p}
TXT=lambda m:m["result"]["content"][0]["text"]
def test_filter(srv):
    g,o=talk(flt(srv,"--outils","t1,t2","--max","300"),req(1,"initialize"),req("a","tools/list"),req("b","tools/list",cursor="b"),req(3,"tools/call",name="t1",arguments={"n":200}),req(4,"tools/call",name="t9",arguments={}),req(5,"ping"),req(6,"tools/call",name="t2",arguments={"n":1}))
    assert [t["name"] for t in g["a"]["result"]["tools"]]==["t1","t2"] and "outputSchema" not in g["a"]["result"]["tools"][0] and g["a"]["result"]["nextCursor"]=="b" and [t["name"] for t in g["b"]["result"]["tools"]]==[M.SEARCH]
    r=g[3]["result"];x=TXT(g[3]);assert "structuredContent" not in r and "of 200 items shown" in x and len(x)<900 and r["content"][1]["type"]=="image" and x.startswith("[200 items in this page: the server may have more. Only ") and json.loads(next(l for l in x.split("\n") if l.startswith("{")))["columns"]==["id","titre"]
    assert "not enabled" in g[4]["error"]["message"] and g[5]["result"]=={} and TXT(g[6])=='[{"id":0,"titre":"'+"é"*20+'"}]' and len(o)==2
def test_no_options(srv): g,_=talk(flt(srv,"--max","0"),req(1,"tools/list"),req(2,"tools/call",name="t1",arguments={"n":500}));assert len(g[1]["result"]["tools"])==23 and "CUT" not in TXT(g[2]) and len(json.loads(TXT(g[2]).split("\n")[0])["rows"])==500
def ask(p,m): p.stdin.write(json.dumps(m).encode()+b"\n");p.stdin.flush();return next(d for d in (json.loads(l) for l in p.stdout) if d.get("id")==m["id"])
def test_search_live(srv):
    p=subprocess.Popen(flt(srv,"--max","500"),stdin=subprocess.PIPE,stdout=subprocess.PIPE);x=TXT(ask(p,req(1,"tools/call",name="t1",arguments={"n":300})));ref=x.split("with ref ")[1].split()[0]
    s=lambda **k:TXT(ask(p,req(2,"tools/call",name=M.SEARCH,arguments=k)))
    assert s(ref=ref,query="299")=='[1 of 300 items match, 1 shown from 0]\n[{"id":299,"titre":"'+"é"*20+'"}]' and s(ref=ref,sort="-id",fields=["id"],limit=2)=='[300 of 300 items match, 2 shown from 0]\n[{"id":299},{"id":298}]\n[Computed on this whole answer: 300 items.]'
    assert "Unknown ref. Available: r1" in s(ref="zz") and "Unknown ref" in s() and "No item" in s(ref=ref,query="absent") and "No field x. Fields: id, titre" in s(ref=ref,sort="x") and '"id":250' in s(ref=ref,offset=250,limit=1)
    for bad in({"ref":ref,"limit":"x","offset":-5,"fields":"id","query":5,"sort":7},{"ref":ref,"limit":10**9,"offset":10**9},{"ref":[1]},{"ref":ref,"fields":[1,None]}): assert isinstance(s(**bad),str)
    p.stdin.close();assert p.wait(10)==0
def test_server_dies(tmp_path): f=tmp_path/"x.py";f.write_text("raise SystemExit(3)");p=subprocess.Popen(flt(f),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.wait(20)==3 and b"Fatal" not in p.stderr.read()
A=lambda n=0:M.Answers(n)
one=lambda t,n=0:A(n).slim({"content":[{"type":"text","text":t}]})["content"][0]["text"]
def test_bad_result(): assert A(9).slim({"content":None})=={"content":None} and A(9).slim({"structuredContent":1,"content":[]})=={"structuredContent":1,"content":[]} and A(99).slim({"content":[5,{"type":"text"},{"type":"text","text":"{bad"}],"isError":True})=={"content":[{"type":"text","text":"{bad"},5,{"type":"text"}],"isError":True}
def test_two_texts(): r=A(100).slim({"content":[{"type":"text","text":"a"*80},{"type":"text","text":"b"*80}]})["content"];assert len(r)==1 and r[0]["text"].startswith("a"*75) and "CUT" in r[0]["text"]
D=[{"id":i,"date":d,"n":v,"ok":True,"t":"2026-01-01 x" if i else "z"} for i,(d,v) in enumerate([("2026-05-01",3),("2026-02-08T10:00:00Z",-1),("2026-12-22",None),("2026-03-15",9.5),("2026-06-01",0)])]
def test_computed():
    x=one(json.dumps(D));assert "5 items; date: lowest 2026-02-08T10:00:00Z (id 1), highest 2026-12-22 (id 2); n: lowest -1 (id 1), highest 9.5 (id 3), 1 empty." in x and "ok:" not in x and "; t:" not in x
    x=one(json.dumps({"total":9,"vide":None,"items":D}));assert "5 items" in x and x.startswith('{"total":9}\n')
@pytest.mark.parametrize("v",["x","5","[1,2,3,4,5]",'{"a":[],"b":[]}',json.dumps(D[:4]),"null",'[{"a":1},{"a":"2026-01-01"},{"a":2},{},{}]',"[]","{}",""])
def test_not_computed(v): assert "lowest" not in one(v) and "lowest" not in one(v,50)
def test_computed_survives_cut(): r=one(json.dumps(D),50);assert "CUT" in r and "lowest 2026-02-08" in r
def test_one_text_per_item(): r=A().slim({"content":[{"type":"text","text":json.dumps(d)} for d in D]})["content"];assert len(r)==1 and "lowest 2026-02-08" in r[0]["text"] and '"columns":["id","date","n","ok","t"]' in r[0]["text"]
def test_clean(): assert json.loads(one(json.dumps({"a":None,"b":"","c":[],"d":{"e":None},"f":0,"g":False,"h":"x","i":"A"*900,"j":"data:image/png;base64,"+"iVBO"*200,"k":"mot "*300})))=={"f":0,"g":False,"h":"x","i":"[binary data, 900 characters, not shown]","j":"[binary data, 822 characters, not shown]","k":"mot "*300}
def test_long_text_shortened(): x=one(json.dumps([{"id":i,"body":"mot "*2000} for i in range(9)]),4000);assert "9 of 9 items shown, long texts shortened" in x and "...(+7840)" in x and len(x)<4500
def test_huge_record(): x=one(json.dumps([{"id":i,"l":list(range(3000))} for i in range(3)]),500);assert len(x)<900 and "1 of 3 items" in x
def test_log_cut_and_searched():
    a=A(400);t="\n".join(f"ligne {i} "+("ÉCHEC capteur" if i==777 else "ok") for i in range(1000));x=a.slim({"content":[{"type":"text","text":t}]})["content"][0]["text"];assert "CUT" in x and len(x)<700
    assert a.search({"ref":"r1","query":"echec CAPTEUR"})=="[1 of 1000 lines match, 1 to 1 shown]\n778: ligne 777 ÉCHEC capteur"
def test_deep_json_searched(): a=A(100);a.slim({"content":[{"type":"text","text":json.dumps({"a":{"b":{"cle":"valeur "*30,"z":[1,2]}}})}]});assert "cle" in a.search({"ref":"r1","query":"cle"})
def test_memory_bounded():
    a=A(10)
    for i in range(50): a.slim({"content":[{"type":"text","text":"x"*99+str(i)}]})
    assert len(a.saved)==20 and "r50" in a.saved
def test_random_nothing_lost():
    import random;R=random.Random(7);cell=lambda:R.choice([None,"",0,-3,2.5,True,False,"é\"\n,|","2026-01-02",[1,None],{"x":None,"y":[]},{"k":"v"},"long "*30])
    for _ in range(400):
        keys=["c%d"%i for i in range(R.randint(1,14))];rows=[{k:cell() for k in keys if R.random()<R.choice([1,.7])} for _ in range(R.randint(1,12))]
        x=one(json.dumps(rows));first=json.loads(x.split("\n")[0]) if rows else [];back=[dict(zip(first["columns"],v)) for v in first["rows"]] if isinstance(first,dict) else first
        assert M.clean(back)==M.clean(rows)
        for n in(60,300,2000): y=one(json.dumps(rows),n);assert len(y)<n+1700
def test_schema(): s={"$schema":"x","title":"T","type":"object","properties":{"title":{"title":"Title","type":"string"},"d":{"default":{"title":"garde"},"anyOf":[{"title":"z","type":"null"}]}},"required":["title"]};assert M.slim_schema(s)=={"type":"object","properties":{"title":{"type":"string"},"d":{"default":{"title":"garde"},"anyOf":[{"type":"null"}]}},"required":["title"]}
def conf(p,srv,**k):
    (p/".vscode").mkdir();(p/".vscode/mcp.json").write_text('// commentaire\n{"servers": {"faux": '+json.dumps({"command":PY,"args":[str(srv)],**k})+', /* a */ "secret": {"command":"x","args":["${input:cle api}"]}, "url": {"url":"http://127.0.0.1:9/mcp"}, "casse": {"command":"commande_absente_x"},}, "inputs": []}',encoding="utf-8")
def run(p,*a): return subprocess.run([PY,"-X","utf8",str(S),*a],cwd=p,capture_output=True,text=True,encoding="utf-8",timeout=60)
def test_measure(tmp_path,srv):
    conf(tmp_path,srv);o=run(tmp_path,"mesurer","--delai","20");assert o.returncode==0,o.stderr;assert "46 outils" in o.stdout and o.stdout.count("non mesure")==3 and "MCP_CLE_API" in o.stdout
    n=int(o.stdout.split("46 outils")[1].split()[0]);assert 3000<n<8000
    assert run(tmp_path,"mesurer","--serveur","faux").stdout.count("  t")==46
def test_measure_absent(tmp_path): assert run(tmp_path,"mesurer").returncode==1
def test_measure_filtered(tmp_path,srv):
    (tmp_path/".vscode").mkdir();c=flt(srv,"--outils","t1,t2");(tmp_path/".vscode/mcp.json").write_text(json.dumps({"servers":{"f":{"command":c[0],"args":c[1:]}}}),encoding="utf-8");assert "  3 outils" in run(tmp_path,"mesurer").stdout
def test_agent(tmp_path):
    assert run(tmp_path,"agent","mon serveur","--outils","a, b").returncode==0;t=(tmp_path/".github/agents/mcp-mon-serveur.agent.md").read_text(encoding="utf-8");assert "tools: ['mon serveur/a', 'mon serveur/b', 'mon serveur/search_saved_answer']" in t
    assert run(tmp_path,"agent","mon serveur").returncode==1 and run(tmp_path,"agent","x").returncode==0 and "['x/*']" in (tmp_path/".github/agents/mcp-x.agent.md").read_text()
def test_jsonc(tmp_path): f=tmp_path/"a.json";f.write_text('{"u":"http://x/*y*/", //c\n "l":[1,2,],}');assert M.read_jsonc(f)=={"u":"http://x/*y*/","l":[1,2]}
def test_http(tmp_path):
    from http.server import BaseHTTPRequestHandler,HTTPServer
    class H(BaseHTTPRequestHandler):
        def log_message(s,*a): pass
        def do_POST(s):
            m=json.loads(s.rfile.read(int(s.headers["Content-Length"])))
            if s.path=="/non": s.send_response(401);s.end_headers();return
            if m["method"]=="tools/list": assert s.headers["Mcp-Session-Id"]=="s1"
            s.send_response(200);s.send_header("Mcp-Session-Id","s1");s.end_headers()
            if "id" in m: s.wfile.write(b"event: message\ndata: "+json.dumps({"jsonrpc":"2.0","id":m["id"],"result":{"tools":[{"name":"z"}]}}).encode()+b"\n\n")
    h=HTTPServer(("127.0.0.1",0),H);threading.Thread(target=h.serve_forever,daemon=True).start();u=f"http://127.0.0.1:{h.server_port}"
    assert M.list_http({"url":u+"/mcp"},tmp_path,5)==[{"name":"z"}]
    with pytest.raises(ValueError,match="connexion"): M.list_http({"url":u+"/non"},tmp_path,5)
    h.shutdown()
def test_official_client(tmp_path):
    pytest.importorskip("mcp");from mcp import ClientSession,StdioServerParameters;from mcp.client.stdio import stdio_client
    f=tmp_path/"off.py";f.write_text('try:\n    from mcp.server.mcpserver import MCPServer as F\nexcept ImportError:\n    from mcp.server.fastmcp import FastMCP as F\nm=F("o")\n@m.tool()\ndef liste(n:int)->list[dict]:\n    "Liste"\n    return [{"id":i,"texte":"é"*30} for i in range(n)]\n@m.tool()\ndef autre()->str:\n    return "x"\nm.run()\n',encoding="utf-8")
    async def go():
        async with stdio_client(StdioServerParameters(command=PY,args=flt(f,"--outils","liste","--max","500")[1:])) as (a,b):
            async with ClientSession(a,b) as s:
                await s.initialize();t=(await s.list_tools()).tools;r=await s.call_tool("liste",{"n":300});return t,r
    t,r=asyncio.run(asyncio.wait_for(go(),40));assert [x.name for x in t]==["liste",M.SEARCH] and not getattr(r,'isError',getattr(r,'is_error',False)) and sum(len(c.text) for c in r.content if c.type=="text")<2500
AG=sorted((S.parent.parent/"agents").glob("*.agent.md"))
@pytest.mark.parametrize("f",AG,ids=lambda f:f.stem)
def test_agents(f):
    t=f.read_text(encoding="utf-8");h,b=t.split("---\n",2)[1:];d=dict(l.split(": ",1) for l in h.strip().split("\n"));assert {"name","description","tools"}<=set(d) and len(b)<2800 and ("*" not in d["tools"]) and ": " not in d["description"]
class Srv:
    """Serveur distant de test : session, reponses JSON ou evenements, pannes."""
    def __init__(s,sse=True):
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        me=s;s.seen=[];s.deleted=0
        class H(BaseHTTPRequestHandler):
            def log_message(h,*a): pass
            def do_DELETE(h): me.deleted+=1;h.send_response(200);h.end_headers()
            def do_POST(h):
                m=json.loads(h.rfile.read(int(h.headers["Content-Length"])));me.seen.append((m.get("method"),dict(h.headers)))
                if h.headers.get("Authorization")!="Bearer jeton": h.send_response(401);h.end_headers();return
                if "id" not in m: h.send_response(202);h.end_headers();return
                if m["method"]!="initialize" and h.headers.get("Mcp-Session-Id")!="s1": h.send_response(400);h.end_headers();h.wfile.write(b"no session");return
                a=(m.get("params") or {}).get("arguments") or {}
                if a.get("panne"): h.connection.close();return
                time.sleep(a.get("attend",0));r={"initialize":{"protocolVersion":"2025-06-18"},"tools/list":{"tools":[{"name":"a","inputSchema":{}},{"name":"b"}]}}.get(m["method"],{"content":[{"type":"text","text":json.dumps([{"id":i,"v":i*2} for i in range(a.get("n",3))])}]})
                h.send_response(200);h.send_header("Mcp-Session-Id","s1");body=json.dumps({"jsonrpc":"2.0","id":m["id"],"result":r})
                if sse: h.send_header("Content-Type","text/event-stream; charset=utf-8");h.end_headers();h.wfile.write((': bonjour\r\n\r\nevent: message\r\ndata: {"jsonrpc":"2.0","method":"notifications/progress"}\r\n\r\nid: 4\r\ndata: '+body.replace(",",",\r\ndata: ",1)+"\r\n\r\n").encode())
                else: h.send_header("Content-Type","application/json");h.end_headers();h.wfile.write(body.encode())
        s.h=ThreadingHTTPServer(("127.0.0.1",0),H);threading.Thread(target=s.h.serve_forever,daemon=True).start();s.url=f"http://127.0.0.1:{s.h.server_port}/mcp"
@pytest.mark.parametrize("sse",[True,False])
def test_remote(sse,monkeypatch):
    monkeypatch.setenv("JETON_X","jeton");w=Srv(sse);t=time.time()
    c=[PY,str(S),"filtre","--outils","a","--max","300","--url",w.url,"--entete","Authorization: Bearer ${env:JETON_X}"]
    g,o=talk(c,req(1,"initialize"),{"jsonrpc":"2.0","method":"notifications/initialized"},req(2,"tools/list"),req(3,"tools/call",name="a",arguments={"n":400}),req(4,"tools/call",name="b"),*[req(i,"tools/call",name="a",arguments={"attend":1}) for i in range(10,15)])
    assert [x["name"] for x in g[2]["result"]["tools"]]==["a",M.SEARCH] and "of 400 items shown" in TXT(g[3]) and "error" in g[4] and time.time()-t<4.5 and w.deleted==1
    assert [h.get("MCP-Protocol-Version",h.get("Mcp-Protocol-Version")) for m,h in w.seen if m=="tools/list"]==["2025-06-18"] or any(k.lower()=="mcp-protocol-version" for m,h in w.seen if m=="tools/list" for k in h)
def test_remote_problems():
    w=Srv();c=[PY,str(S),"filtre","--url",w.url];g,_=talk(c,req(1,"initialize"));assert "asks for a login" in g[1]["error"]["message"]
    g,_=talk(c+["--entete","Authorization: Bearer jeton"],req(1,"initialize"),req(2,"tools/call",name="a",arguments={"panne":1}));assert g[2]["error"]["message"]
    g,_=talk([PY,str(S),"filtre","--url","http://127.0.0.1:9/x"],req(1,"initialize"));assert "error" in g[1]
def test_bad_command_line():
    for a in(["filtre"],["filtre","--url","http://x","--","cmd"],["filtre","--url","http://x","--entete","A: ${input:cle}"]): assert subprocess.run([PY,str(S),*a],stdin=subprocess.DEVNULL,capture_output=True,timeout=20).returncode==2
def test_client_garbage(srv):
    p=subprocess.Popen(flt(srv),stdin=subprocess.PIPE,stdout=subprocess.PIPE);p.stdin.write(b'pas du json\n\n5\nnull\n[{"jsonrpc":"2.0","id":1,"method":"ping"}]\n{"jsonrpc":"2.0","id":2,"method":"tools/call","params":null}\n');p.stdin.flush()
    assert json.loads(p.stdout.readline().decode())["id"]==1;p.stdin.close();p.wait(10)

def rows(n): return [{"id":i,"texte":"mot "*60} for i in range(n)]
def say(d,asked=None,n=0): return A(n).slim({"content":[{"type":"text","text":json.dumps(d)}]},asked)["content"][0]["text"]
@pytest.mark.parametrize("d,asked,why",[(rows(37),{"limite":37},"asked for 37"),(rows(37),{"perPage":"37"},"asked for 37"),(rows(30),{},"one page"),(rows(100),{"limit":500},"one page"),({"items":rows(7),"total_count":90},None,"has 90"),({"items":rows(7),"nextCursor":"x"},{},"there are more"),({"items":rows(3),"has_more":True},{},"there are more")])
def test_incomplete(d,asked,why):
    for n in(0,400): x=say(d,asked,n);assert "MAYBE INCOMPLETE" in x and why in x
@pytest.mark.parametrize("d,asked",[(rows(37),{"limit":100}),(rows(37),{"id":37}),(rows(3),{"limit":3}),({"items":rows(7),"total":7,"nextCursor":None,"has_more":False},{}),(rows(37),None),(rows(37),[37])])
def test_complete(d,asked):
    for n in(0,400): assert "INCOMPLETE" not in say(d,asked,n)
def test_page_searched(srv):
    a=A(400);a.slim({"content":[{"type":"text","text":json.dumps(rows(50))}]},{"limite":50});x=a.search({"ref":"r1","query":"B47"});assert "No item matches among the 50 items" in x and "asked for 50" in x and "INCOMPLETE" in a.search({"ref":"r1","query":"mot"})

PAGE="# Titre\n\nIntro sans interet.\n\n"+"\n\n".join(f"## Partie {i}\n\n"+"Texte de remplissage sur les plans. "*12 for i in range(40))+"\n\n## Délais\n\n| Plan | Défaut | Max |\n| --- | --- | --- |\n| Consumption | 5 | 10 |\n| Flex | 30 | Illimité |\n\n"+"Suite et fin. "*200
def test_passages_keep_the_useful_table():
    a=A(2000);a.slim({"content":[{"type":"text","text":"ok"}]},{"query":"délais Consumption Flex"});x=a.slim({"content":[{"type":"text","text":PAGE}]},{"url":"https://x.example/consumption"})["content"][0]["text"]
    assert "## Délais\n| Plan | Défaut | Max |\n| --- | --- | --- |\n| Consumption | 5 | 10 |\n| Flex | 30 | Illimité |" in x and len(x)<2600 and "parts about: delais consumption flex" in x
    r=a.search({"ref":"r1","query":"Flex illimité introuvable"});assert "No line has all" in r and "Illimité" in r and a.search({"ref":"r1","query":"introuvable"})=="[No line matches.]"
def test_without_question_the_beginning(): x=one(PAGE,1000);assert x.startswith("# Titre\n\nIntro") and "parts about" not in x
def test_list_then_a_note():
    d={"results":[{"title":f"P{i}","content":PAGE[i*300:]} for i in range(10)]};x=A(4000).slim({"content":[{"type":"text","text":json.dumps(d)},{"type":"text","text":"Note du serveur. "*50}]},{"query":"délais Consumption"})["content"]
    assert len(x)==1 and "items shown" in x[0]["text"] and "| Consumption | 5 | 10 |" in x[0]["text"] and "INCOMPLETE" not in x[0]["text"] and "Note du serveur. "*17+"Note du ser" in x[0]["text"] and "300 of 850 characters of this remark" in x[0]["text"] and len(x[0]["text"])<5400
def test_passages_random():
    import random;R=random.Random(3)
    for _ in range(300):
        t="".join(R.choice(["mot ","capteur ","é ","\n","\n\n","# T\n\n","| a | b |\n","| --- | --- |\n","x"*50]) for _ in range(R.randint(0,300)));n=R.choice([50,200,900]);x=M.passages(t,R.choice([[],["capteur"],["absent"]]),n);assert len(x)<=n+30 and isinstance(x,str) and (len(t)>n or x==t)
# ---------------------------------------------------------------- un serveur depuis le terminal
SAME=[["wiki","chercher_pages","query=module maintenance"],["wiki","chercher_pages","module maintenance"],["wiki","chercher_pages","module","maintenance"],["wiki","chercher_pages","--query","module maintenance"],["wiki","chercher_pages","--query=module maintenance"],["--max","4000","wiki","chercher_pages","-query","module maintenance"]]
@pytest.mark.parametrize("words",SAME)
def test_every_way_to_write_the_same_call(tmp_path,words):
    """Vu avec de vrais modeles : ils ecrivent --query x, --query=x, ou le mot tout seul."""
    project(tmp_path);first=run(tmp_path,"appel",*SAME[0]).stdout;o=run(tmp_path,"appel",*words).stdout;assert re.sub(r"r\d+","r",o)==re.sub(r"r\d+","r",first) and re.search(r'^\[\{"titre":"maintenance"',o,re.M)
def test_search_the_last_answer(tmp_path):
    sys.path.insert(0,str(SERVERS.parent));import donnees
    d=donnees.tickets("85");project(tmp_path);run(tmp_path,"appel","tickets","lister_tickets")
    for words in(["fouiller",d["code"]],["fouiller","r1",d["code"]],["appel","tickets","fouiller",d["code"]]): assert d["phrase"] in run(tmp_path,*words).stdout,words
    assert "Unknown ref" in run(tmp_path/".vscode","fouiller","mot").stdout
@pytest.mark.parametrize("words",[["find={}"],["{}"],["--filtre","{}"],["description={}"],["--search={}"]])
def test_an_unknown_field_is_a_search(tmp_path,words):
    """Vu avec de vrais modeles : ils inventent un filtre que le serveur n'a pas."""
    sys.path.insert(0,str(SERVERS.parent));import donnees
    d=donnees.tickets("85");project(tmp_path);o=run(tmp_path,"appel","tickets","lister_tickets",*[w.format(d["code"]) for w in words]).stdout
    assert d["phrase"] in o and f'"id":{d["ticket"]}' in o and "[1 of 80 items match" in o and len(o)<1500
def test_find_in_a_page(tmp_path): project(tmp_path);o=run(tmp_path,"appel","wiki","lire_page","titre=maintenance","find=Delais en vigueur").stdout;assert "Delais en vigueur" in o and len(o)<4500
def test_a_page_read_after_a_search_shows_the_right_part(tmp_path):
    """La recherche et la lecture sont deux programmes differents : le second connait les mots du premier."""
    found=0
    sys.path.insert(0,str(SERVERS.parent));from demandes import TASKS
    for seed in range(1,21):
        t=TASKS["LireWiki"](seed);(tmp_path/str(seed)).mkdir();project(tmp_path/str(seed),seed=str(t.seed));page=re.search(r"du module (\w+)",t.question)[1];op=re.search(r"operation (\w+)",t.question)[1]
        run(tmp_path/str(seed),"appel","wiki","chercher_pages",f"query={page} {op}");o=run(tmp_path/str(seed),"appel","wiki","lire_page",f"titre={page}").stdout;found+=all(re.search(rf"\b{x}\b",o) for x in t.truth())
    assert found>=19,found
def test_the_wrong_answer_named(tmp_path):
    a=M.OnDisk(500,tmp_path);a.keep(json.dumps([{"titre":"maintenance","extrait":"rien"}]*3));a.keep("# Maintenance\n\n"+"Texte sans interet.\n"*200+"| Lecture | 67 s | 741 s |\n"+"Fin.\n"*50)
    for words in(["r1","Lecture"],["Lecture"],["r2","Lecture"],["r1","maintenance","Lecture"],["r9","Lecture"]): assert "741 s" in a.look(words),words
    assert a.look(["r1","maintenance"]).startswith("[3 of 3") and "[No " in a.look(["introuvable"])
def test_items_with_some_of_the_words():
    a=M.Answers(4000);a.keep(json.dumps([{"id":i,"t":f"module {i}"} for i in range(9)]+[{"id":99,"t":"module B47 en panne"}]));o=a.search({"ref":"r1","query":"module B47 arret"});assert "2 of the 3" in o and '"id":99' in o and '"id":3' not in o
def test_best_title_first(): r=[{"titre":f"page {i}","texte":"module maintenance "*9} for i in range(9)]+[{"titre":"Maintenance","texte":"x"}];assert M.best_first(r,["module","maintenance"])[0]["titre"]=="Maintenance" and M.best_first(r,[]) is r and M.best_first(r,["zut"])==r
SERVERS = Path(__file__).resolve().parent.parent / "etude" / "serveur.py"
def project(tmp,seed="85",place=".vscode/mcp.json",wrap=False,**more):
    raw=[sys.executable,str(SERVERS)];one=lambda n:raw+[n,seed];filtered=lambda c:[sys.executable,str(Path(M.__file__)),"filtre","--outils","x","--",*c]
    servers={n:{"command":c[0],"args":c[1:]} for n in("tickets","wiki","pipelines") for c in[filtered(one(n)) if wrap else one(n)]};servers.update(more)
    p=tmp/place;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps({"servers":servers}),encoding="utf-8")
def test_call_lists_tools(tmp_path):
    project(tmp_path);o=run(tmp_path,"appel","wiki","--outils","lire_page");assert o.returncode==0 and o.stdout.strip()=="lire_page(titre?)  Renvoie une page complete en Markdown."
    assert len(run(tmp_path,"appel","tickets").stdout.strip().split("\n"))==46
@pytest.mark.parametrize("wrap",[False,True])
def test_call_and_search_again_in_another_process(tmp_path,wrap):
    sys.path.insert(0,str(SERVERS.parent));import donnees
    d=donnees.tickets("85");project(tmp_path,wrap=wrap);o=run(tmp_path,"appel","tickets","lister_tickets","champs=id,description").stdout;ref=re.search(r"fouiller (r\d+)",o)[1];assert "[CUT" in o and len(o)<5000
    x=run(tmp_path,"fouiller",ref,d["code"]).stdout;assert d["phrase"] in x and str(d["ticket"]) in x and "1 of" in x
    assert d["phrase"] in run(tmp_path,"fouiller","r999",d["code"]).stdout
def test_call_types(tmp_path):
    project(tmp_path);o=run(tmp_path,"appel","tickets","lister_tickets","limite=2","champs=id").stdout;assert o.count('"id"')==2 or "rows" in o
    t=lambda kind,v:M.typed({"properties":{"a":{"type":kind}}},["a="+v])[0]["a"];assert (t("integer","3"),t("number","1.5"),t("boolean","oui"),t("array","a, b"),t("array","[1]"),t("object",'{"x":1}'),t("string","3"),t(["null","integer"],"4"))==(3,1.5,True,["a","b"],[1],{"x":1},"3",4)
@pytest.mark.parametrize("args,words",[(("rien",),"Serveur rien absent"),(("tickets","zut"),"Pas d'outil zut"),(("tickets","lister_tickets","zut=1"),"pas de champ zut"),(("tickets","lister_tickets","--view","[1, 5]"),"pas de champ view"),(("tickets","lister_tickets","limite=beaucoup"),"Echec")])
def test_call_mistakes(tmp_path,args,words): project(tmp_path);o=run(tmp_path,"appel",*args);assert o.returncode==1 and words in o.stdout and "Traceback" not in o.stderr
def test_call_dead_server(tmp_path): project(tmp_path,mort={"command":sys.executable,"args":["-c","1"]},absent={"command":"programme-absent"});assert "Echec" in run(tmp_path,"appel","mort").stdout and "Echec" in run(tmp_path,"appel","absent").stdout
def test_private_file_too(tmp_path): project(tmp_path);project(tmp_path,place=".github/eco/serveurs.json",seul={"command":sys.executable,"args":[str(SERVERS),"wiki","3"]});assert run(tmp_path,"appel","seul").returncode==0;(tmp_path/".github/eco/serveurs.json").write_text(json.dumps({"servers":{"prive":{"command":sys.executable,"args":[str(SERVERS),"wiki","3"]}}}),encoding="utf-8");assert run(tmp_path,"appel","prive").returncode==0 and run(tmp_path,"appel","tickets").returncode==0 and "prive" in run(tmp_path,"mesurer").stdout
def test_connect_servers(tmp_path):
    project(tmp_path);f=tmp_path/".github/copilot-instructions.md";f.parent.mkdir(exist_ok=True);f.write_text("# Regles\n\nUne regle.\n",encoding="utf-8")
    assert run(tmp_path,"brancher","tickets","--outils","lister_tickets").returncode==0 and run(tmp_path,"brancher","wiki","--outils","lire_page").returncode==0;t=f.read_text(encoding="utf-8");assert t.startswith("# Regles\n\nUne regle.\n\n<!-- serveurs -->") and t.count("# Servers")==1 and "appel tickets lister_tickets`" in t and "- lire_page(titre?)" in t and M.tokens(t)<400
    run(tmp_path,"brancher","wiki","--outils","lire_page");assert f.read_text(encoding="utf-8")==t
    run(tmp_path,"brancher","tickets","--enlever");assert "tickets" not in f.read_text(encoding="utf-8").split("## wiki")[1];run(tmp_path,"brancher","wiki","--enlever");assert f.read_text(encoding="utf-8")=="# Regles\n\nUne regle.\n"
    assert run(tmp_path,"brancher","wiki","--enlever").returncode==1 and run(tmp_path,"brancher","rien").returncode==1
@pytest.mark.parametrize("seed",range(1,101))
def test_hundred_answers_from_the_terminal(tmp_path,seed):
    """Chercher un mot dans une reponse coupee, sans serveur : cent jeux de donnees."""
    sys.path.insert(0,str(SERVERS.parent));import donnees
    d=donnees.tickets(seed);a=M.OnDisk(4000,tmp_path);x=a.slim({"content":[{"type":"text","text":json.dumps(d["items"],ensure_ascii=False)}]},{})["content"][0]["text"];ref=re.search(r"fouiller (r\d+)",x)
    assert d["phrase"] in (M.OnDisk(4000,tmp_path).search({"ref":ref[1],"query":d["code"]}) if ref else x)

# ---------------------------------------------------------------- rien ne se perd en silence
ODD=str(Path(__file__).resolve().parent/"serveur_bizarre.py")
def odd(tmp,*a): project(tmp,b={"command":sys.executable,"args":[ODD]});return run(tmp,"appel","b",*a)
@pytest.mark.parametrize("tool,words",[("structure",'"nombre":3'),("ressource","Le texte utile"),("lien","https://exemple/a.pdf"),("image","cannot be shown"),("vide","Empty answer")])
def test_every_kind_of_answer_says_something(tmp_path,tool,words): o=odd(tmp_path,tool);assert o.returncode==0 and words in o.stdout
def test_a_record_too_long_is_searched(tmp_path):
    o=odd(tmp_path,"gros").stdout;assert '"etat":"ouvert"' in o and "Only 1 shown" in o and len(o)<4600
    for o in(run(tmp_path,"fouiller","B47").stdout,odd(tmp_path,"gros","find=B47").stdout): assert "B47 en panne" in o and len(o)<4600
def test_a_long_error_keeps_its_cause(tmp_path): o=odd(tmp_path,"erreur");assert o.returncode==1 and "cle absente" in o.stdout and "[CUT" in o.stdout and len(o.stdout)<4600
def test_a_long_remark_is_kept(tmp_path): o=odd(tmp_path,"note").stdout;assert "of this remark shown" in o and "FIN UTILE" in run(tmp_path,"fouiller","UTILE").stdout
def test_the_server_says_it_is_complete(tmp_path): assert "MAYBE INCOMPLETE" not in odd(tmp_path,"complet","limit=300").stdout
def test_dates_with_time_zones(tmp_path): assert "cree: lowest 2026-01-05T10:00:00+02:00" in odd(tmp_path,"dates").stdout and "highest 2026-01-07 " in odd(tmp_path,"dates").stdout
def test_find_a_number(tmp_path): assert "[1 of 300 items match" in odd(tmp_path,"complet","find=299").stdout
@pytest.mark.parametrize("words,given",[(["ids=1,2"],{"ids":[1,2]}),(["etat=Ouvert"],{"etat":"ouvert"}),(["filtre.a=1","filtre.b.c=x"],{"filtre":{"a":1,"b":{"c":"x"}}}),(['filtre={"a":1}'],{"filtre":{"a":1}})])
def test_values_sent(tmp_path,words,given): assert json.loads(odd(tmp_path,"echo",*words).stdout)==given
@pytest.mark.parametrize("words,said",[(["etat=ouvrt"],"valeurs possibles : ouvert, ferme"),(["filtre={a:1}"],"objet.champ=valeur")])
def test_values_refused(tmp_path,words,said): o=odd(tmp_path,"echo",*words);assert o.returncode==1 and said in o.stdout
def test_unknown_tool_named(tmp_path): project(tmp_path);o=run(tmp_path,"brancher","tickets","--outils","lister_tickets,zut");assert o.returncode==1 and "Outils inconnus sur tickets : zut" in o.stdout and not (tmp_path/".github/copilot-instructions.md").exists()
def test_line_ends_kept(tmp_path): project(tmp_path);f=tmp_path/".github/copilot-instructions.md";f.parent.mkdir(exist_ok=True);f.write_bytes(b"# A\r\n\r\nb\r\n");run(tmp_path,"brancher","wiki","--outils","lire_page");b=f.read_bytes();assert b.count(b"\n")==b.count(b"\r\n")>5;run(tmp_path,"brancher","wiki","--enlever");assert f.read_bytes()==b"# A\r\n\r\nb\r\n"
def test_measure_unknown_server(tmp_path): project(tmp_path);o=run(tmp_path,"mesurer","--serveur","zut");assert o.returncode==1 and "absent" in o.stdout
def test_bad_settings_file(tmp_path): project(tmp_path);(tmp_path/".vscode/mcp.json").write_text("{oups");o=run(tmp_path,"appel","wiki");assert o.returncode==1 and "JSON valide" in o.stderr and "Traceback" not in o.stderr
def test_filter_without_program(tmp_path): o=run(tmp_path,"filtre","--","programme-absent");assert "introuvable" in o.stderr and "Traceback" not in o.stderr
def test_from_a_sub_folder(tmp_path):
    import shutil;project(tmp_path);(tmp_path/".github/eco").mkdir(parents=True);t=tmp_path/".github/eco/mcp_econome.py";shutil.copy(M.__file__,t);(tmp_path/"src/api").mkdir(parents=True)
    o=subprocess.run([sys.executable,str(t),"appel","wiki"],cwd=tmp_path/"src/api",capture_output=True,text=True,encoding="utf-8");assert o.returncode==0 and "lire_page" in o.stdout
def test_old_answers_are_deleted(tmp_path): a=M.OnDisk(500,tmp_path);a.keep("vieux");os.utime(a.place/"r1.json",(1,1));assert "r1" not in M.OnDisk(500,tmp_path).saved and not (a.place/"r1.json").exists()
def test_remote_list_in_pages(tmp_path):
    import http.server,threading;sys.path.insert(0,str(Path(ODD).parent));import serveur_bizarre as B
    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            m=json.loads(self.rfile.read(int(self.headers["Content-Length"])));b=json.dumps({"jsonrpc":"2.0","id":m["id"],"result":B.answer(m)}).encode() if "id" in m else b"";self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
        def do_GET(self): self.send_response(405);self.end_headers()
        do_DELETE=do_GET
        def log_message(self,*a): pass
    h=http.server.ThreadingHTTPServer(("127.0.0.1",0),H);threading.Thread(target=h.serve_forever,daemon=True).start();project(tmp_path,loin={"url":f"http://127.0.0.1:{h.server_port}/"})
    assert f"{len(B.TOOLS)} outils" in run(tmp_path,"mesurer","--serveur","loin").stdout.replace("   "," ") and "Le texte utile" in run(tmp_path,"appel","loin","ressource").stdout;h.shutdown()

# ---------------------------------------------------------------- longs journaux
def answer(text, limit=4000):
    a = M.Answers(limit)
    return a, a.slim({"content": [{"type": "text", "text": text}]}, {"execution": 1})["content"][0]["text"]


def test_the_cause_in_a_long_log_is_shown_at_once():
    sys.path.insert(0, str(SERVERS.parent))
    import donnees
    found = 0
    for seed in range(1, 101):
        d = donnees.pipelines(seed)
        a, shown = answer(donnees.journal(d))
        assert len(shown) < 4600
        found += d["cause"] in shown
        if "CUT" in shown and "CS0246" in d["cause"]:
            assert d["cause"] in a.search({"ref": "r1", "query": "error"})
    assert found == 100


def test_the_same_line_many_times_does_not_hide_the_rare_one():
    a, _ = answer("\n".join(f"0 Error(s) dans le projet {i}" for i in range(500)) + "\nerror CS1: vraie cause\n" + "\n".join(f"0 Error(s) dans le projet {i}" for i in range(500)))
    text = a.search({"ref": "r1", "query": "error"})
    assert "vraie cause" in text and "[and 999 similar lines]" in text and "1001 of" in text
    assert "501: error CS1" in a.search({"ref": "r1", "query": "vraie"}) and "[1001 of 1001 lines match, 11 to 20 shown]" in a.search({"ref": "r1", "query": "error", "offset": 10})


def test_ordinary_text_is_not_a_log():
    page = "\n\n".join(f"Partie {i}. Une erreur de type {'abcdefghij'[i % 10]}{'klmnopqrst'[i // 10 % 10]} est possible." for i in range(200))
    assert answer(page, 1000)[1].startswith("Partie 0") and "look like a problem" not in answer(page, 1000)[1]


def test_only_the_chosen_tools_can_be_called(tmp_path):
    project(tmp_path)
    assert run(tmp_path, "brancher", "wiki", "--outils", "lire_page").returncode == 0
    refused = run(tmp_path, "appel", "wiki", "supprimer_page", "id=3")
    assert refused.returncode == 1 and "n'est pas un outil choisi" in refused.stdout and "lire_page" in refused.stdout
    assert "n'est pas un outil choisi" not in run(tmp_path, "appel", "wiki", "lire_page").stdout + run(tmp_path, "appel", "wiki", "fouiller", "mot").stdout
