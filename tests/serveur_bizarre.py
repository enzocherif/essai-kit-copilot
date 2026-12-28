"""Un serveur MCP qui fait tout ce que les vrais serveurs font de travers."""
import json, sys

LONG = "x" * 9000 + " B47 en panne " + "y" * 9000
TEXT = lambda t: {"content": [{"type": "text", "text": t}]}
ANSWERS = {
    "structure": {"content": [], "structuredContent": {"etat": "ouvert", "nombre": 3}},
    "ressource": {"content": [{"type": "resource", "resource": {"uri": "doc://a", "text": "Le texte utile"}}]},
    "lien": {"content": [{"type": "resource_link", "uri": "https://exemple/a.pdf", "name": "a.pdf"}]},
    "image": {"content": [{"type": "image", "data": "AAAA", "mimeType": "image/png"}]},
    "vide": {"content": []},
    "gros": TEXT(json.dumps([{"id": 1, "journal": LONG, "etat": "ouvert", "liste": list(range(4000))}])),
    "erreur": {**TEXT("debut\n" + "\n".join(f"etape {i} terminee" for i in range(600)) + "\nERROR cause finale : cle absente"), "isError": True},
    "note": {"content": [{"type": "text", "text": json.dumps([{"id": i} for i in range(6)])}, {"type": "text", "text": "Remarque. " * 60 + "FIN UTILE"}]},
    "complet": TEXT(json.dumps({"total": 300, "items": [{"id": i} for i in range(300)]})),
    "dates": TEXT(json.dumps([{"id": i, "cree": d} for i, d in enumerate(["2026-01-05T10:00:00+02:00", "2026-01-05T09:00:00Z", "2026-01-07", "2026-01-06T00:00:00Z", "2026-01-05T08:30:00Z"])])),
}
SCHEMA = {"type": "object", "properties": {"limit": {"type": "integer"}, "etat": {"type": "string", "enum": ["ouvert", "ferme"]}, "ids": {"type": "array", "items": {"type": "integer"}}, "filtre": {"type": "object"}}}
TOOLS = [{"name": n, "description": "Essai.", "inputSchema": SCHEMA} for n in [*ANSWERS, "echo"]]


def answer(m):
    if m["method"] == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "bizarre", "version": "1"}}
    if m["method"] == "tools/list":  # une page de 5 outils a la fois
        at = int((m.get("params") or {}).get("cursor") or 0)
        return {"tools": TOOLS[at:at + 5], **({"nextCursor": str(at + 5)} if at + 5 < len(TOOLS) else {})}
    call = m["params"]
    return ANSWERS.get(call["name"]) or TEXT(json.dumps(call.get("arguments")))


if __name__ == "__main__":
    for line in sys.stdin:
        m = json.loads(line)
        if "id" in m:
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": answer(m)}), flush=True)
