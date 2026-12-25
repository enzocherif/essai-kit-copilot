"""Faux modele, compatible OpenAI : repond selon un scenario ecrit d'avance et mesure tout ce que le vrai Copilot envoie.

Aucun credit, aucun compte. Chaque appel est note dans un fichier JSON : taille des consignes, du catalogue d'outils, de la conversation.
"""
import json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, answer):
        super().__init__(("127.0.0.1", 0), Handler)
        self.answer, self.calls, self.lock = answer, [], threading.Lock()
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, request, address):
        pass  # Copilot coupe la connexion en partant

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}/v1"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(json.dumps({"object": "list", "data": [{"id": "faux-modele", "object": "model"}]}).encode())

    def wait(self):
        """Un vrai modele peut mettre des minutes : un signe de vie toutes les cinq secondes, sinon Copilot recommence sa demande."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection, over = True, threading.Event()

        def beat():
            while not over.wait(5):
                try:
                    self.wfile.write(b": attente\n\n")
                    self.wfile.flush()
                except OSError:
                    return
        threading.Thread(target=beat, daemon=True).start()
        return over

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        over = self.wait() if getattr(self.server, "slow", False) and request.get("stream") else None
        with self.server.lock:
            number = len(self.server.calls)
            self.server.calls.append({"time": time.time(), "path": self.path, "request": request})
            answer = self.server.answer(request, number)
        text, tools = answer.get("text", ""), answer.get("tools", [])
        calls = [{"index": i, "id": f"call_{number}_{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a, ensure_ascii=False)}} for i, (n, a) in enumerate(tools)]
        self.server.calls[number]["answer"] = answer
        base = {"id": f"faux-{number}", "created": int(time.time()), "model": request.get("model", "faux-modele")}
        usage = {"prompt_tokens": 1000, "completion_tokens": 10, "total_tokens": 1010}
        reason = "tool_calls" if calls else "stop"
        if request.get("stream"):
            chunks = [{"delta": {"role": "assistant", "content": text or None}, "finish_reason": None}]
            chunks += [{"delta": {"tool_calls": [c]}, "finish_reason": None} for c in calls]
            chunks.append({"delta": {}, "finish_reason": reason})
            lines = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, **c}]} for c in chunks] + [{**base, "object": "chat.completion.chunk", "choices": [], "usage": usage}]
            body = ("".join(f"data: {json.dumps(x)}\n\n" for x in lines) + "data: [DONE]\n\n").encode()
            if over:
                over.set()
                self.wfile.write(body)
                self.wfile.flush()
            else:
                self.send(body, "text/event-stream")
        else:
            for c in calls:
                c.pop("index")
            message = {"role": "assistant", "content": text or None, **({"tool_calls": calls} if calls else {})}
            self.send(json.dumps({**base, "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": reason}], "usage": usage}).encode())
