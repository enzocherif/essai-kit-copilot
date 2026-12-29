"""Le navigateur donne a Copilot seul demarre-t-il ? Sans Copilot : on lui parle directement, et il ouvre le site d'essai."""
import json, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "longues")]
from banc_long import BROWSER
from site_web import Site

server = BROWSER["navigateur"]
program = subprocess.Popen([shutil.which(server["command"]), *server["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
threading.Timer(180, program.kill).start()


def ask(number, method, params):
    program.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params}) + "\n")
    program.stdin.flush()
    for line in program.stdout:
        found = json.loads(line) if line.startswith("{") else {}
        if found.get("id") == number:
            return found.get("result") or sys.exit(f"{method} : {found}")
    sys.exit(f"{method} : pas de reponse")


site = Site(901, Path(tempfile.mkdtemp()) / "p")
site.build()
site.after_commit(None)
ask(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "essai", "version": "1"}})
program.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
tools = ask(2, "tools/list", {})["tools"]
print(f"{len(tools)} outils, {len(json.dumps(tools)) // 4} tokens environ")
for number in range(3, 8):  # une page sur neuf plante, c'est voulu
    text = json.dumps(ask(number, "tools/call", {"name": "browser_navigate", "arguments": {"url": site.url}}), ensure_ascii=False)
    if "Identifiant" in text:
        break
text += json.dumps(ask(20, "tools/call", {"name": "browser_snapshot", "arguments": {}}), ensure_ascii=False)
program.kill()
site.close()
print(text[:1500])
sys.exit(0 if "Identifiant" in text else "Le navigateur n'a pas ouvert le site")
