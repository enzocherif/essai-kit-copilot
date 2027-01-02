import http.server,json,os,subprocess,sys,threading,tempfile,time,re
from pathlib import Path
import importlib.util as u
S=Path(__file__).resolve().parent.parent/'kit/.github/eco/attendre_ci.py';sp=u.spec_from_file_location('w',S);W=u.module_from_spec(sp);sp.loader.exec_module(W)
for r,w in {'https://git.ex.com/a/b/c.git':('https://git.ex.com','a/b/c'),'https://user:x@git.ex.com:8443/a/c':('https://git.ex.com:8443','a/c'),'git@git.ex.com:a/b.git':('https://git.ex.com','a/b'),'ssh://git@git.ex.com:2222/a/b.git':('https://git.ex.com','a/b')}.items(): assert W.place(r)==w,(r,W.place(r))
d=Path(tempfile.mkdtemp());g=lambda *a:subprocess.run(['git','-C',d,'-c','user.name=a','-c','user.email=a@b',*a],check=True,capture_output=True,text=True).stdout.strip()
g('init','-q','-b','sujet');g('commit','-qm','x','--allow-empty');sha=g('rev-parse','HEAD')
C={}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        C['n']=C.get('n',0)+1;m=C['mode'];p=s.path.split('/api/v4/projects/')[1];code=200
        if s.headers['PRIVATE-TOKEN']!='bon': code,b=401,{}
        elif m=='panne' and C['n'] in(2,3): code,b=502,{}
        elif '/trace' in p: b='\x1b[31mline\x1b[0m\nerror CS0246: manque\n'+'ok\n'*500+('enfant KO' if p.startswith('77/') else 'Tests: 1 failed')
        elif '/jobs?' in p: b=[{'id':5,'name':'test','stage':'test','failure_reason':'script_failure'},{'id':6,'name':'lint','stage':'t','allow_failure':True}] if m!='enfant' or p.startswith('77/') else []
        elif '/bridges' in p: b=[{'downstream_pipeline':{'id':9,'status':'failed','project_id':77}}] if m=='enfant' and not p.startswith('77/') else []
        elif '/pipelines?' in p: b=[] if m in('mr','vieux') else [{'id':3}]
        elif '/merge_requests?' in p: b=[{'iid':1,'sha':sha}]
        elif '/merge_requests/1' in p: b={'head_pipeline':{'id':3,'created_at':'2020-01-01T00:00:00.000Z' if m=='vieux' else '2099-01-01T00:00:00.000Z'}}
        elif '/pipelines/' in p: b={'status':'running' if C['n']<5 or m=='lent' else 'success' if m=='ok' else 'manual' if m=='main' else 'failed','web_url':'http://x'}
        else: b={'path_with_namespace':'a/b'}
        b=(b if isinstance(b,str) else json.dumps(b)).encode();s.send_response(code);s.end_headers();s.wfile.write(b)
v=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=v.serve_forever,daemon=True).start()
g('remote','add','origin',f'http://127.0.0.1:{v.server_port}/a/b.git')
def run(mode,*a,token='bon'):
    C.clear();C['mode']=mode;r=subprocess.run([sys.executable,S,'--pause','0.1',*a],cwd=d,env={**os.environ,'GITLAB_TOKEN':token,'GITLAB_HOST':f'http://127.0.0.1:{v.server_port}','NO_PROXY':'127.0.0.1','no_proxy':'127.0.0.1'},capture_output=True,text=True);assert 'Traceback' not in r.stderr,r.stderr;return r.returncode,r.stdout
for m,c,t in(('ok',0,'success'),('ko',1,'2: error CS0246'),('enfant',1,'enfant KO'),('mr',1,'1 failed'),('panne',1,'1 failed'),('main',2,'action a la main')):
    x=run(m);assert x[0]==c and t in x[1] and 'lint' not in x[1] and len(x[1])<900,(m,x);print(m,'ok')
assert run('lent','--minutes','0.01')[0]==2 and 'Encore en cours' in run('lent','--minutes','0.01')[1]
assert 'refuse le jeton' in run('ok',token='faux')[1] and 'GITLAB_TOKEN' in run('ok',token='')[1] and run('ok','--verifier')==(0,'Tout est pret : a/b\n')
print(run('ko')[1][:500])
