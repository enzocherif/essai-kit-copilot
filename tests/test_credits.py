import subprocess,sys
from pathlib import Path
S=str(Path(__file__).resolve().parent.parent/'kit/credits.py')
H="date,username,product,sku,model,quantity,unit_type,applied_cost_per_quantity,gross_amount,discount_amount,net_amount,total_monthly_quota,organization,repository,cost_center_name,aic_quantity,aic_gross_amount,input,output,cache_read,cache_write\n"
def row(d,u,m,q,unit="ai-credits",aic=None,prod="copilot"): return f"{d},{u},{prod},x,{m},{q},{unit},0.01,1,0,1,1900,o,r,,{q if aic is None else aic},1,100,20,50,0\n"
def go(p,t,*a,enc="utf-8"):
    f=p/"r.csv"; f.write_bytes(t.encode(enc)); return subprocess.run([sys.executable,S,str(f),*a],capture_output=True,text=True)
def test_sum(tmp_path):
    t=H+row("2026-12-01","ann","Claude Opus 5.5",60)+row("2026-12-02","bob","Auto: Claude Haiku 5.5",40)
    o=go(tmp_path,t); assert o.returncode==0,o.stderr; assert "100 credits, soit 1.00 $" in o.stdout and "60%" in o.stdout and "ann" not in o.stdout and "bob" not in o.stdout
    assert "Gros modeles (Claude Opus 5.5) : 60 credits, 60% du total" in o.stdout
def test_me(tmp_path): t=H+row("2026-12-01","Ann","a",60)+row("2026-12-02","bob","b",40); assert "60 credits" in go(tmp_path,t,"--moi","ann").stdout; assert go(tmp_path,t,"--moi","zed").returncode!=0
def test_requests_not_counted(tmp_path): o=go(tmp_path,H+row("2026-12-01","a","m",5,"requests",aic="")+row("2026-12-01","a","m",7)).stdout; assert "7 credits" in o and "ATTENTION : 1 ligne" in o
def test_other_product(tmp_path): assert "7 credits" in go(tmp_path,H+row("2026-12-01","a","m",5,prod="spark")+row("2026-12-01","a","m",7)).stdout
def test_semicolon_bom_decimal(tmp_path): o=go(tmp_path,"date;username;product;model;quantity;unit_type\n2026-12-01;a;copilot;m;12,5;ai-credits\n",enc="utf-8-sig"); assert "0.12 $" in o.stdout or "0.13 $" in o.stdout,o
def test_bad(tmp_path):
    for t in ("","a,b\n1,2\n",H): o=go(tmp_path,t); assert o.returncode!=0 and "Traceback" not in o.stderr
def test_users(tmp_path): o=go(tmp_path,H+"".join(row("2026-12-01",f"u{i}","m",50 if i==0 else 10) for i in range(6))).stdout; assert "6 personnes. Les 1 plus gros usages font 50%" in o
def test_nan(tmp_path): o=go(tmp_path,H+row("2026-12-01","a","m","abc")+row("2026-12-01","a","m",7)).stdout; assert "7 credits" in o and "ATTENTION" in o

def test_both_separators(tmp_path):
    for q in ("1.234,5","1 234,5","1,234.5"): o=go(tmp_path,f'date;username;product;model;quantity;unit_type\n2026-12-01;a;copilot;m;{q};ai-credits\n').stdout; assert "12.35 $" in o or "12.34 $" in o,(q,o)
def test_french_dates(tmp_path): o=go(tmp_path,"date;model;quantity;unit_type\n30/11/2026;m;1;ai-credits\n01/12/2026;m;1;ai-credits\n").stdout; assert "2026-11-30 au 2026-12-01" in o
def test_no_name_leak(tmp_path): o=go(tmp_path,row("2026-12-01","jdupont","m",1)+row("2026-12-01","jdupont","m",1)); assert o.returncode and "jdupont" not in o.stdout+o.stderr
def test_only_requests(tmp_path): o=go(tmp_path,H+row("2026-12-01","a","m",5,"requests",aic="")); assert o.returncode and "ATTENTION" in o.stdout
def test_nan2(tmp_path): o=go(tmp_path,H+row("2026-12-01","a","m","nan")+row("2026-12-01","a","m",7)); assert o.returncode==0 and "ATTENTION" in o.stdout
def test_cp1252(tmp_path): assert "7 credits" in go(tmp_path,H+row("2026-12-01","é","m",7),enc="cp1252").stdout
def test_others_reported(tmp_path): assert "spark (1 lignes)" in go(tmp_path,H+row("2026-12-01","a","m",5,prod="spark")+row("2026-12-01","a","m",7)).stdout
def test_tokens(tmp_path): assert "entree 100, sortie 20, relus" in go(tmp_path,H+row("2026-12-01","a","m",7)).stdout
def test_reviews(tmp_path):
    t=H+row("2026-12-01","a","m",30).replace(",x,",",Copilot AI Credits,")+row("2026-12-01","a","Code Review model",70).replace(",x,",",Copilot Code Review,")
    o=go(tmp_path,t).stdout; assert "Par fonction" in o and "Relectures de pull requests par Copilot : 70% du total" in o and "Relectures" not in go(tmp_path,H+row("2026-12-01","a","m",7)).stdout
