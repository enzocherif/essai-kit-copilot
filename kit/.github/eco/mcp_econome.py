"""Rendre les serveurs MCP moins chers. Python seul, rien a installer.

  python .github/eco/mcp_econome.py mesurer                     cout de chaque serveur de .vscode/mcp.json
  python .github/eco/mcp_econome.py mesurer --serveur X         detail, outil par outil
  python .github/eco/mcp_econome.py agent X --outils a,b        ecrit un agent qui n'a que ces outils du serveur X
  python .github/eco/mcp_econome.py filtre --outils a,b --max 4000 -- COMMANDE ARGUMENTS
        a mettre dans mcp.json a la place de la commande du serveur : ne montre que ces outils et raccourcit les reponses

Mesurer lance vos serveurs locaux comme VS Code le fait, demande leur liste d'outils, puis les arrete. Aucun outil n'est appele.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

HELLO = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "mcp-econome", "version": "1"}}


def tokens(value):
    """Estimation : 4 caracteres par token."""
    return len(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))) // 4


def start(command, env=None):
    program = shutil.which(command[0]) or command[0]  # npx est npx.cmd sous Windows
    return subprocess.Popen([program, *command[1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, **(env or {})})


def stop(process):
    try:
        process.stdin.close()
    except OSError:
        pass
    try:
        process.wait(3)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
        else:
            process.kill()
        process.wait(5)


# ---------------------------------------------------------------- filtre

def slim_tool(tool):
    """What the model needs to call the tool, without the description of the answer."""
    return {k: v for k, v in tool.items() if k not in ("outputSchema", "icons", "_meta")}


def compact(text):
    """The same JSON without its layout. Anything else is unchanged."""
    if text[:1] in "{[":
        try:
            return json.dumps(json.loads(text), ensure_ascii=False, separators=(",", ":"))
        except ValueError:
            pass
    return text


def computed(text):
    """Count, smallest and largest of each date or number field of a JSON list. Small models misread these by eye."""
    try:
        rows = json.loads(text)
    except ValueError:
        return ""
    if isinstance(rows, dict):
        lists = [v for v in rows.values() if isinstance(v, list)]
        rows = lists[0] if len(lists) == 1 else None
    if not isinstance(rows, list) or len(rows) < 5 or not all(isinstance(x, dict) for x in rows):
        return ""
    key = next((k for k in ("id", "number", "key", "iid", "name") if all(k in x for x in rows)), None)
    label = lambda x: f" ({key} {str(x[key])[:40]})" if key else ""
    parts = []
    for field in dict.fromkeys(k for x in rows for k in x):
        values = [(x[field], x) for x in rows if x.get(field) is not None]
        dates = all(isinstance(v, str) and re.match(r"\d{4}-\d\d-\d\d(?:$|[T ])", v) for v, _ in values)
        numbers = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v, _ in values)
        if field == key or len(values) < 2 or not (dates or numbers) or len(parts) == 5:
            continue
        low, high = min(values, key=lambda p: p[0]), max(values, key=lambda p: p[0])
        empty = f", {len(rows) - len(values)} empty" if len(values) < len(rows) else ""
        parts.append(f"{field}: lowest {low[0]}{label(low[1])}, highest {high[0]}{label(high[1])}{empty}")
    return f"\n[Computed on this whole answer: {len(rows)} items" + "".join("; " + p for p in parts) + ". If you asked for a page or a limit and it came back full, ask for the rest.]"


def slim_result(result, limit):
    """Compact JSON, then keep the start of a long answer. The full text stays in a temporary file."""
    content = result.get("content")
    is_text = lambda c: isinstance(c, dict) and c.get("type") == "text" and isinstance(c.get("text"), str)
    texts = [c["text"] for c in content if is_text(c)] if isinstance(content, list) else []
    if not texts:
        return result
    result = {k: v for k, v in result.items() if k != "structuredContent"}  # the same data a second time
    rows = texts if len(texts) == 1 else ["[" + ",".join(texts) + "]"]  # some servers send one text per item
    facts = computed(rows[0])
    if not limit or sum(len(compact(t)) for t in texts) <= limit:
        items = [{**c, "text": compact(c["text"])} if is_text(c) else c for c in content]
        return {**result, "content": items + ([{"type": "text", "text": facts.strip()}] if facts else [])}
    full, text = "\n".join(texts), "\n".join(compact(t) for t in texts)
    file = Path(tempfile.gettempdir()) / f"mcp-{hashlib.sha256(full.encode('utf-8', 'replace')).hexdigest()[:12]}.txt"
    file.write_text(full, encoding="utf-8", errors="replace")
    text = (f"{text[:limit]}\n[CUT: {limit} of {len(text)} characters shown. Full answer in {file}. Search that file, or call again asking "
            "for fewer fields or fewer items. Do not repeat the same call.]" + facts)
    return {**result, "content": [{"type": "text", "text": text}, *[c for c in content if not is_text(c)]]}


def proxy(command, allowed, limit):
    """Sit between VS Code and the server: same messages, lighter list of tools, lighter answers."""
    process = start(command)
    waiting, lock = {}, threading.Lock()

    def send(message):
        with lock:
            sys.stdout.buffer.write(json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()

    def from_client():
        for line in sys.stdin.buffer:
            try:
                message = json.loads(line)
            except ValueError:
                message = None
            if isinstance(message, dict) and "method" in message and "id" in message:
                name = (message.get("params") or {}).get("name")
                if message["method"] == "tools/call" and allowed and name not in allowed:
                    send({"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32602, "message": f"Tool {name} is not enabled in this project."}})
                    continue
                waiting[json.dumps(message["id"])] = message["method"]
            try:
                process.stdin.write(line)
                process.stdin.flush()
            except OSError:
                break
        stop(process)

    threading.Thread(target=from_client, daemon=True).start()
    for line in process.stdout:
        try:
            message = json.loads(line)
        except ValueError:
            continue  # a server that prints text there would break the client
        if isinstance(message, dict) and "method" not in message and isinstance(message.get("result"), dict):
            method, result = waiting.pop(json.dumps(message.get("id")), ""), message["result"]
            if method == "tools/list" and isinstance(result.get("tools"), list):
                message["result"] = {**result, "tools": [slim_tool(t) for t in result["tools"] if not allowed or t.get("name") in allowed]}
            elif method == "tools/call":
                message["result"] = slim_result(result, limit)
        send(message)
    return process.wait()


# ---------------------------------------------------------------- mesure

def read_jsonc(path):
    """VS Code accepts comments and trailing commas in its JSON files."""
    text = path.read_text(encoding="utf-8-sig")
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", text, flags=re.S)
    text = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m.group(1) or "", text)
    return json.loads(text)


def fill(value, folder):
    """Replace the variables that can be known here. Raise for a secret that VS Code asks the user."""
    value = str(value).replace("${workspaceFolder}", str(folder)).replace("${userHome}", str(Path.home()))
    value = re.sub(r"\$\{env:(\w+)\}", lambda m: os.environ.get(m.group(1), ""), value)
    unknown = re.search(r"\$\{input:([^}]+)\}", value)
    if unknown:
        name = "MCP_" + re.sub(r"\W", "_", unknown.group(1)).upper()
        if name not in os.environ:
            raise ValueError(f"VS Code demande « {unknown.group(1)} ». Le mettre dans la variable {name} pour mesurer")
        return re.sub(r"\$\{input:[^}]+\}", lambda m: os.environ[name], value)
    return value


def list_stdio(server, folder, limit):
    env = {k: fill(v, folder) for k, v in (server.get("env") or {}).items()}
    process = start([fill(server["command"], folder), *[fill(a, folder) for a in server.get("args") or []]], env)
    timer = threading.Timer(limit, process.kill)
    timer.start()
    try:
        def ask(number, method, params):
            process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params}).encode() + b"\n")
            process.stdin.flush()
            for line in process.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict) and message.get("id") == number and "method" not in message:
                    if "error" in message:
                        raise ValueError(str(message["error"].get("message")))
                    return message["result"]
            raise ValueError("pas de reponse du serveur")

        ask(1, "initialize", HELLO)
        process.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        process.stdin.flush()
        tools, cursor, number = [], None, 2
        while True:
            answer = ask(number, "tools/list", {"cursor": cursor} if cursor else {})
            tools += answer.get("tools") or []
            cursor, number = answer.get("nextCursor"), number + 1
            if not cursor or number > 50:
                return tools
    finally:
        timer.cancel()
        stop(process)


def list_http(server, folder, limit):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               **{k: fill(v, folder) for k, v in (server.get("headers") or {}).items()}}

    def ask(message):
        request = urllib.request.Request(fill(server["url"], folder), json.dumps(message).encode(), headers)
        try:
            with urllib.request.urlopen(request, timeout=limit) as reply:
                if reply.headers.get("Mcp-Session-Id"):
                    headers["Mcp-Session-Id"] = reply.headers["Mcp-Session-Id"]
                text = reply.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            raise ValueError("connexion demandee : regarder la liste dans VS Code (Configure Tools)" if exc.code in (401, 403) else f"HTTP {exc.code}")
        for part in [text] + [x[5:] for x in text.splitlines() if x.startswith("data:")]:
            try:
                answer = json.loads(part)
            except ValueError:
                continue
            if isinstance(answer, dict) and answer.get("id") == message.get("id"):
                return answer.get("result") or {}
        return {}

    ask({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": HELLO})
    ask({"jsonrpc": "2.0", "method": "notifications/initialized"})
    return ask({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}).get("tools") or []


def measure(args):
    path = Path(args.config)
    if not path.exists():
        print(f"{path} est absent. Donner le fichier avec --config (celui de l'utilisateur s'ouvre avec « MCP: Open User Configuration »).")
        return 1
    servers = read_jsonc(path).get("servers") or {}
    total, folder = 0, Path.cwd()
    for name, server in servers.items():
        if args.serveur and name != args.serveur:
            continue
        try:
            tools = (list_http if server.get("url") else list_stdio)(server, folder, args.delai)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"{name:<24} non mesure : {exc}")
            continue
        sizes = sorted(((tokens(slim_tool(t)), t["name"]) for t in tools), reverse=True)
        total += sum(s for s, _ in sizes)
        print(f"{name:<24} {len(tools):>4} outils  {sum(s for s, _ in sizes):>7} tokens a chaque appel au modele")
        for size, tool in sizes if args.serveur else sizes[:3]:
            print(f"      {size:>6}  {tool}")
    print(f"\nTotal : environ {total} tokens (estimation, 4 caracteres par token), si VS Code charge tout.")
    print("Pour reduire : python .github/eco/mcp_econome.py agent SERVEUR --outils OUTIL1,OUTIL2")
    return 0


AGENT = """---
name: MCP {name}
description: Asks the {name} server and returns only the answer. Give it one precise question and the exact fields wanted.
tools: [{tools}]
---

You answer one question with the {name} server. Your caller pays for every line you return.

- Ask for the fewest items and fields that answer the question: use the limit, filter, and field arguments.
- To count, rank, or find the oldest or largest: use the server's own sort or total, or the line "[Computed on this whole answer". Without either, write the values in order before you choose. Never judge by eye.
- Never repeat a call with the same arguments. After two calls without the answer, say what is missing.
- Return at most 15 lines: the facts asked for, with their identifiers or links. No raw JSON, no description of your steps.
- Change something on the server only if the request asks for that exact change.
"""


def write_agent(args):
    names = [x.strip() for x in (args.outils or "").split(",") if x.strip()]
    slug = re.sub(r"[^a-z0-9]+", "-", args.nom.lower()).strip("-")
    file = Path(args.dossier) / f"mcp-{slug}.agent.md"
    if file.exists():
        print(f"{file} existe deja : le modifier ou le supprimer.")
        return 1
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(AGENT.format(name=args.nom, tools=", ".join(f"'{args.nom}/{t}'" for t in names or ["*"])), encoding="utf-8")
    print(f"Ecrit : {file}" + ("" if names else "\nSans --outils, il charge tous les outils du serveur. Mieux : en choisir 2 a 5."))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if "--" in argv:
        command, argv = argv[argv.index("--") + 1:], argv[:argv.index("--")]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    m = sub.add_parser("mesurer")
    m.add_argument("--config", default=".vscode/mcp.json")
    m.add_argument("--serveur")
    m.add_argument("--delai", type=int, default=60)
    a = sub.add_parser("agent")
    a.add_argument("nom")
    a.add_argument("--outils")
    a.add_argument("--dossier", default=".github/agents")
    f = sub.add_parser("filtre")
    f.add_argument("--outils", default="")
    f.add_argument("--max", type=int, default=4000)
    args = parser.parse_args(argv)
    if args.action == "mesurer":
        return measure(args)
    if args.action == "agent":
        return write_agent(args)
    if not command:
        parser.error("filtre : donner la commande du serveur apres --")
    return proxy(command, {x.strip() for x in args.outils.split(",") if x.strip()}, max(args.max, 0))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "filtre" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    code = main()
    if sys.argv[1:2] == ["filtre"]:
        os._exit(code)  # the thread that waits for VS Code cannot be stopped another way
    sys.exit(code)
