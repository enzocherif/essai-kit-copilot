import json,os,sys,tempfile
from pathlib import Path
import etude, essais_metiers
import faux_modele
old=etude.player
def player(task):
    play=old(task)
    def answer(request,number):
        last=json.dumps(request["messages"][-1],ensure_ascii=False)
        sysm=json.dumps(request["messages"][0],ensure_ascii=False)
        if not request.get("tools") or "summar" in last.lower()[:3000]:
            print("   RESUME?",number,len(request["messages"]),"outils",len(request.get("tools") or []),"debut",sysm[:200],"FIN",last[:2500],flush=True)
            if not request.get("tools"): return {"text":"<overview>resume</overview>"+"mot "*900,"out":1500}
        return play(request,number)
    return answer
etude.player=player
for ratio in sys.argv[1:] or ["","0.12"]:
    if ratio: os.environ["COPILOT_BACKGROUND_COMPACTION_THRESHOLD"]=ratio
    base=Path(tempfile.mkdtemp())
    arm=etude.Arm(base,"terminal");arm.chained=True
    r=arm.chain(601,8)
    print("RATIO",ratio,r["credits"],r["defauts"][:3],r["appels"],flush=True)
    for f in base.rglob("events.jsonl"):
        for l in open(f,encoding="utf-8"):
            if "compact" in l[:200].lower(): print(l[:1500])
