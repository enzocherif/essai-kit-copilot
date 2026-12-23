import json,os,subprocess,sys,asyncio,threading,time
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
def test_filter(srv):
    g,o=talk(flt(srv,"--outils","t1,t2","--max","300"),req(1,"initialize"),req("a","tools/list"),req(3,"tools/call",name="t1",arguments={"n":200}),req(4,"tools/call",name="t9",arguments={}),req(5,"ping"),req(6,"tools/call",name="t2",arguments={"n":1}))
    assert [t["name"] for t in g["a"]["result"]["tools"]]==["t1","t2"] and "outputSchema" not in g["a"]["result"]["tools"][0] and g["a"]["result"]["nextCursor"]=="b"
    r=g[3]["result"];x=r["content"][0]["text"];assert "structuredContent" not in r and "CUT: 300" in x and len(x)<700 and r["content"][1]["type"]=="image"
    f=x.split("Full answer in ")[1].split(". Search")[0];assert len(json.loads(Path(f).read_text(encoding="utf-8")))==200
    assert "not enabled" in g[4]["error"]["message"] and g[5]["result"]=={} and g[6]["result"]["content"][0]["text"]=='[{"id":0,"titre":"'+"é"*20+'"}]' and len(o)==2
def test_no_options(srv): g,_=talk(flt(srv,"--max","0"),req(1,"tools/list"),req(2,"tools/call",name="t1",arguments={"n":500}));assert len(g[1]["result"]["tools"])==23 and "CUT" not in g[2]["result"]["content"][0]["text"]
def test_server_dies(tmp_path): f=tmp_path/"x.py";f.write_text("raise SystemExit(3)");p=subprocess.Popen(flt(f),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.wait(20)==3 and b"Fatal" not in p.stderr.read()
def test_bad_result(): assert M.slim_result({"content":None},9)=={"content":None} and M.slim_result({"structuredContent":1,"content":[]},9)=={"structuredContent":1,"content":[]} and M.slim_result({"content":[5,{"type":"text"}, {"type":"text","text":"{bad"}],"isError":True},99)=={"content":[5,{"type":"text"},{"type":"text","text":"{bad"}],"isError":True}
def test_two_texts(): r=M.slim_result({"content":[{"type":"text","text":"a"*80},{"type":"text","text":"b"*80}]},100);assert len(r["content"])==1 and r["content"][0]["text"].startswith("a"*80+"\n"+"b"*19+"\n[CUT")
D=[{"id":i,"date":d,"n":v,"ok":True,"t":"2026-01-01 x" if i else "z"} for i,(d,v) in enumerate([("2026-05-01",3),("2026-02-08T10:00:00Z",-1),("2026-12-22",None),("2026-03-15",9.5),("2026-06-01",0)])]
def test_computed():
    x=M.computed(json.dumps(D));assert "5 items; date: lowest 2026-02-08T10:00:00Z (id 1), highest 2026-12-22 (id 2); n: lowest -1 (id 1), highest 9.5 (id 3), 1 empty." in x and "ok:" not in x and "; t:" not in x
    assert "5 items" in M.computed(json.dumps({"total":9,"items":D}))
@pytest.mark.parametrize("v",["x","5","[1,2,3,4,5]",'{"a":[],"b":[]}',json.dumps(D[:4]),"null",'[{"a":1},{"a":"2026-01-01"},{"a":2},{},{}]'])
def test_not_computed(v): assert "lowest" not in M.computed(v)
def test_computed_survives_cut(): r=M.slim_result({"content":[{"type":"text","text":json.dumps(D)}]},50)["content"][0]["text"];assert "CUT: 50" in r and "lowest 2026-02-08" in r
def test_computed_one_text_per_item(): r=M.slim_result({"content":[{"type":"text","text":json.dumps(d)} for d in D]},0)["content"];assert len(r)==6 and "lowest 2026-02-08" in r[5]["text"]
def conf(p,srv,**k):
    (p/".vscode").mkdir();(p/".vscode/mcp.json").write_text('// commentaire\n{"servers": {"faux": '+json.dumps({"command":PY,"args":[str(srv)],**k})+', /* a */ "secret": {"command":"x","args":["${input:cle api}"]}, "url": {"url":"http://127.0.0.1:9/mcp"}, "casse": {"command":"commande_absente_x"},}, "inputs": []}',encoding="utf-8")
def run(p,*a): return subprocess.run([PY,"-X","utf8",str(S),*a],cwd=p,capture_output=True,text=True,encoding="utf-8",timeout=60)
def test_measure(tmp_path,srv):
    conf(tmp_path,srv);o=run(tmp_path,"mesurer","--delai","20");assert o.returncode==0,o.stderr;assert "46 outils" in o.stdout and o.stdout.count("non mesure")==3 and "MCP_CLE_API" in o.stdout
    n=int(o.stdout.split("46 outils")[1].split()[0]);assert 3000<n<8000
    assert run(tmp_path,"mesurer","--serveur","faux").stdout.count("  t")==46
def test_measure_absent(tmp_path): assert run(tmp_path,"mesurer").returncode==1
def test_measure_filtered(tmp_path,srv):
    (tmp_path/".vscode").mkdir();c=flt(srv,"--outils","t1,t2");(tmp_path/".vscode/mcp.json").write_text(json.dumps({"servers":{"f":{"command":c[0],"args":c[1:]}}}),encoding="utf-8");assert "  2 outils" in run(tmp_path,"mesurer").stdout
def test_agent(tmp_path):
    assert run(tmp_path,"agent","mon serveur","--outils","a, b").returncode==0;t=(tmp_path/".github/agents/mcp-mon-serveur.agent.md").read_text(encoding="utf-8");assert "tools: ['mon serveur/a', 'mon serveur/b']" in t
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
    t,r=asyncio.run(asyncio.wait_for(go(),40));assert [x.name for x in t]==["liste"] and not getattr(r,'isError',getattr(r,'is_error',False)) and sum(len(c.text) for c in r.content if c.type=="text")<2500
AG=sorted((S.parent.parent/"agents").glob("*.agent.md"))
@pytest.mark.parametrize("f",AG,ids=lambda f:f.stem)
def test_agents(f):
    t=f.read_text(encoding="utf-8");h,b=t.split("---\n",2)[1:];d=dict(l.split(": ",1) for l in h.strip().split("\n"));assert {"name","description","tools"}<=set(d) and len(b)<2800 and ("*" not in d["tools"]) and ": " not in d["description"]
