"""Rendre les serveurs MCP moins chers. Python seul, rien a installer.

  python .github/eco/mcp_econome.py mesurer                     cout de chaque serveur de .vscode/mcp.json
  python .github/eco/mcp_econome.py mesurer --serveur X         detail, outil par outil
  python .github/eco/mcp_econome.py agent X --outils a,b        ecrit un agent qui n'a que ces outils du serveur X
  python .github/eco/mcp_econome.py filtre --outils a,b --max 4000 -- COMMANDE ARGUMENTS
  python .github/eco/mcp_econome.py filtre --outils a,b --max 4000 --url https://... --entete "Authorization: Bearer ${env:JETON}"
        a mettre dans mcp.json a la place du serveur : ne montre que ces outils, allege les reponses, et ajoute un outil pour
        fouiller une reponse coupee
  python .github/eco/mcp_econome.py brancher X --outils a,b     apprend aux agents a appeler le serveur X depuis le terminal
  python .github/eco/mcp_econome.py appel X                     ses outils, une ligne chacun (--outils a,b pour choisir)
  python .github/eco/mcp_econome.py appel X OUTIL cle=valeur    une question au serveur X, depuis le terminal : rien au catalogue
  python .github/eco/mcp_econome.py fouiller r3 MOTS            la suite d'une reponse coupee par « appel »

Mesurer lance vos serveurs locaux comme VS Code le fait, demande leur liste d'outils, puis les arrete. Aucun outil n'est appele.
"""
import argparse
import contextlib
import datetime
import hashlib
import io
import json
import queue
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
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


# ---------------------------------------------------------------- filtre : le catalogue

SEARCH = "search_saved_answer"
SEARCH_TOOL = {
    "name": SEARCH,
    "description": "Looks inside an answer of this server that was cut. No new request is sent. Without query: sorts or pages through it.",
    "inputSchema": {"type": "object", "required": ["ref"], "properties": {
        "ref": {"type": "string", "description": "Given in the cut answer, for example r3."},
        "query": {"type": "string", "description": "Words that must all be in the item or line."},
        "fields": {"type": "array", "items": {"type": "string"}, "description": "Fields to return."},
        "sort": {"type": "string", "description": "Field to sort by, with - in front for descending."},
        "offset": {"type": "integer"}, "limit": {"type": "integer", "description": "10 by default."}}}}


def slim_schema(schema):
    """Drop what generators add and no model uses. A property may itself be called title: keep it."""
    if isinstance(schema, list):
        return [slim_schema(x) for x in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for key, value in schema.items():
        if key == "$schema" or key == "title" and isinstance(value, str):
            continue
        if key in ("properties", "$defs", "definitions", "patternProperties") and isinstance(value, dict):
            out[key] = {name: slim_schema(x) for name, x in value.items()}
        elif key in ("default", "const", "enum", "examples", "required"):
            out[key] = value
        else:
            out[key] = slim_schema(value)
    return out


def slim_tool(tool):
    """What the model needs to call the tool, without the description of the answer."""
    return {k: slim_schema(v) if k == "inputSchema" else v for k, v in tool.items() if k not in ("outputSchema", "icons", "_meta")}


# ---------------------------------------------------------------- filtre : les reponses

def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def parse(text):
    try:
        return json.loads(text) if text.lstrip()[:1] in ("{", "[") else None
    except ValueError:
        return None


def rows_of(data):
    """(list of records, what surrounds it) for [..] or {"items": [..], "total": 9}, else (None, None)."""
    around = {}
    if isinstance(data, dict):
        lists = [k for k, v in data.items() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if len(lists) != 1:
            return None, None
        around = {k: v for k, v in data.items() if k != lists[0]}
        data = data[lists[0]]
    if isinstance(data, list) and data and all(isinstance(x, dict) for x in data):
        return data, around
    return None, None


def clean(value):
    """Without empty fields and without files hidden in text."""
    if isinstance(value, dict):
        value = {k: clean(v) for k, v in value.items()}
        return {k: v for k, v in value.items() if v is not None and v != "" and v != [] and v != {}}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str) and len(value) > 400 and re.fullmatch(r"(?:data:[\w/+.;=-]+,)?[A-Za-z0-9+/=_\r\n-]{400,}", value):
        return f"[binary data, {len(value)} characters, not shown]"
    return value


def empty(value):
    return value is None or value == "" or value == [] or value == {}


def table(rows):
    """Records that share their fields: write the names once. As short as possible, still JSON."""
    plain = dump(clean(rows))
    names = list(dict.fromkeys(k for x in rows for k in x))
    names = [n for n in names if not all(empty(x.get(n)) for x in rows)]
    if len(rows) < 5 or not 1 < len(names) <= 12 or sum(n in x for x in rows for n in names) < 0.8 * len(rows) * len(names):
        return plain
    short = dump({"columns": names, "rows": [[clean(x.get(n)) for n in names] for x in rows]})
    return short if len(short) < len(plain) * 0.85 else plain


def rank_of(value):
    """Dates with different time zones or formats, in one order."""
    if not isinstance(value, str):
        return value
    try:
        when = datetime.datetime.fromisoformat(re.sub(r"[zZ]$", "+00:00", value))
        return (when if when.tzinfo else when.replace(tzinfo=datetime.timezone.utc)).timestamp()
    except (ValueError, OverflowError):
        return None


def computed(rows):
    """Count, smallest and largest of each date or number field. Small models misread these by eye."""
    if len(rows) < 5:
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
        rank = rank_of if all(rank_of(v) is not None for v, _ in values) else lambda v: v
        low, high = min(values, key=lambda p: rank(p[0])), max(values, key=lambda p: rank(p[0]))
        empty = f", {len(rows) - len(values)} empty" if len(values) < len(rows) else ""
        parts.append(f"{field}: lowest {low[0]}{label(low[1])}, highest {high[0]}{label(high[1])}{empty}")
    return (f"[Computed on this whole answer: {len(rows)} items" + "".join("; " + p for p in parts) + ".]")


ASKED = re.compile(r"limit|per_?page|page_?size|^size$|max|first|^top$|count|take|nombre|results", re.I)
PAGES = (10, 20, 25, 30, 40, 50, 100, 200, 250, 500, 1000)


def partial(rows, around, asked):
    """Say it when the server probably has more records: a small model takes one page for the whole list."""
    number = len(rows)
    wanted = [str(v) for k, v in asked.items() if ASKED.search(k)] if isinstance(asked, dict) else []
    if any("total" in k.lower() and type(v) is int and v == number for k, v in around.items()):
        return ""  # the server says that this is everything
    known = next((v for k, v in around.items() if "total" in k.lower() and isinstance(v, int) and v > number), None)
    more = any(re.search(r"next|has_?more|truncated|incomplete", k, re.I) and v not in (None, False, "", "false") for k, v in around.items())
    if known:
        why = f"the server has {known}"
    elif more:
        why = "the server says there are more"
    elif number >= 5 and str(number) in wanted:
        why = f"the request asked for {number}, so there are probably more"
    elif number in PAGES and not words_of(asked):  # a search gives its best results first
        why = "this may be one page of a longer list"
    else:
        return ""
    return (f"[MAYBE INCOMPLETE: {number} items here, {why}. Before you count, compare, or say that something does not exist,"
            " ask the server for the next page or a larger limit.]")


def plain(text):
    return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()


def words_of(asked):
    """The words of a search request: they tell which part of a long answer matters."""
    texts = [v for k, v in asked.items() if isinstance(v, str) and QUESTION.search(k) and "://" not in v] if isinstance(asked, dict) else []
    return [w for w in dict.fromkeys(re.findall(r"\w{3,}", plain(" ".join(texts)))) if w not in COMMON][:20]


QUESTION = re.compile(r"quer|search|question|keyword|phrase|prompt|recherche|terme|^q$|^text", re.I)
COMMON = {"the", "and", "for", "with", "from", "what", "how", "are", "les", "des", "une", "que", "qui", "est", "pour", "dans", "sur", "avec", "quel", "quels", "site"}


def excerpt(line, words, size):
    """A line too long to be shown: the part where the first of these words is."""
    if len(line) <= size:
        return line
    low = plain(line) if len(plain(line)) == len(line) else line.lower()
    places = [low.find(w) for w in words if w in low]
    begin = max(0, min(min(places) - size // 3, len(line) - size)) if places else 0
    return ("..." if begin else "") + line[begin:begin + size] + ("..." if begin + size < len(line) else "")


def passages(text, words, size):
    """The parts of a long text that say most about these words, in their order. Without words: the beginning."""
    if len(text) <= size:
        return text
    if not words:
        head = text[:size]
        head = head[:head.rfind("\n") + 1].rstrip() or head
        return head if size < 1000 else with_problems(text, head, size)
    blocks, title = [], ""
    for block in re.split(r"\n\s*\n", text):
        lines = block.strip("\n").split("\n")
        if len(lines) == 1 and lines[0].startswith("#"):
            title = lines[0]
            continue
        top = "\n".join(lines[:2]) if len(lines) > 3 and re.match(r"\s*\|?[\s:|-]+$", lines[1]) else ""  # names of the columns of a table
        part = []
        for line in lines[2:] if top else lines:
            for piece in [line] if len(line) <= size // 2 else re.split(r"(?<=[.!?;]) ", line):
                if part and sum(map(len, part)) + len(piece) > max(size // 3, 200):
                    blocks.append((title, top, "\n".join(part)))
                    part = []
                part.append(excerpt(piece, words, size // 2 - 6))
        blocks.append((title, top, "\n".join(part)))
    found = [{w for w in words if w in plain(" ".join(b))} for b in blocks]
    weight = {w: 1 / max(1, sum(w in f for f in found)) ** 0.5 for w in words}  # a rare word says more than a common one
    chosen, left = [], size
    for i in sorted(range(len(blocks)), key=lambda i: -sum(weight[w] for w in found[i])):
        cost = sum(len(x) + 1 for x in blocks[i]) + 6
        if found[i] and cost <= left:
            chosen.append(i)
            left -= cost
    if not chosen:
        return passages(text, [], size)
    out, before = [], (None, None)
    for i in sorted(chosen):
        title, top, body = blocks[i]
        if i and i - 1 not in chosen:
            out.append("[...]")
        out += [x for x, old in ((title, before[0]), (top, before[1])) if x and x != old] + [body]
        before = title, top
    return "\n".join(out)


PROBLEM = re.compile(r"\berror\b|\berr!|erreur|\bfail|echec|exception|traceback|fatal|panic|denied|not found|introuvable|undefined|cannot|unable", re.I)
HARMLESS = re.compile(r"\b(?:0|no|aucune?) (?:errors?|erreurs?|failures?|failed|echecs?)\b|\bwarn", re.I)


def kind_of(line):
    """The line without what varies (dates, numbers, identifiers): two lines of the same kind say the same thing."""
    return " ".join(re.sub(r"\S*\d\S*", "#", plain(line[:300])).split())


def with_problems(text, head, size):
    """A long log says what matters near its end or in one line of the middle: add these lines to its beginning."""
    lines = text.split("\n")
    wrong, kinds = [], set()
    for i, line in enumerate(lines):
        if PROBLEM.search(line) and not HARMLESS.search(line) and kind_of(line) not in kinds:
            kinds.add(kind_of(line))
            wrong.append(i)
    if len(lines) < 40 or not wrong or len(wrong) > 30:  # ordinary text, not a log
        return head
    out, left = [], size * 6 // 10
    for i in wrong[-12:]:
        line = f"{i + 1}: {lines[i][:400]}"
        if len(line) < left:
            out.append(line)
            left -= len(line) + 1
    tail = [f"{len(lines) - 2 + i}: {x[:200]}" for i, x in enumerate(lines[-3:]) if x.strip()]
    short = head[:size * 3 // 10]
    return "\n".join([short[:short.rfind("\n") + 1].rstrip() or short, "[Lines that look like a problem:]", *out, "[End:]", *tail])


def fit(rows, limit, words=()):
    """As many records as the limit allows, long texts shortened first. Return (text, number of records shown)."""
    if words:  # search results: a few useful passages say more than ten beginnings
        for size in (1500, 1000, 700, 450, 300):
            text, number = fill_up([shorten(x, size, words) for x in rows], limit)
            if number >= min(len(rows), 4):
                return text, number
    text, number = fill_up([shorten(x, 160, words) for x in rows], limit)
    return (text, number) if number or not rows else (lean(rows[0], limit, words), 1)


def best_first(rows, words):
    """The records whose title or other short field has the words asked for come first: the others may be cut."""
    if not words:
        return rows
    score = lambda x: sum(w in names for names in [plain(" ".join(v for v in x.values() if isinstance(v, str) and len(v) <= 80 and "://" not in v))] for w in words)
    return sorted(rows, key=score, reverse=True)


def shorten(value, size, words=()):
    if isinstance(value, str) and len(value) > size + 40:
        text = passages(value, words, size) if words else value[:size]
        return text + f"...(+{len(value) - len(text)})"
    if isinstance(value, dict):
        return {k: shorten(v, size, words) for k, v in value.items()}
    return [shorten(v, size, words) for v in value] if isinstance(value, list) else value


def fill_up(rows, limit):
    low, high = 0, len(rows)
    while low < high:  # the largest number of records that fits
        middle = (low + high + 1) // 2
        low, high = (middle, high) if len(table(rows[:middle])) <= limit else (low, middle - 1)
    return table(rows[:low]), low


def lean(row, limit, words=()):
    """One record too long to be shown: the fields that have the words, then the short ones, and the names of the others."""
    row = clean(row)
    has = lambda v: sum(w in plain(dump(v)) for w in words)
    order = sorted(row, key=lambda k: (-has(row[k]), len(dump(row[k]))))
    out, left = {}, limit
    for name in order:
        value = shorten(row[name], 160, words)
        if len(dump(value)) > limit // 2:  # a long list or a deep object: its useful lines
            lines = json.dumps(row[name], ensure_ascii=False, indent=1)
            some = [w for w in words if w in plain(lines)]
            value = passages(lines, some, limit // 2) if some else dump(value)[:limit // 4] + "...[long, cut]"
        size = len(dump({name: value}))
        if size <= left:
            out[name] = value
            left -= size
    rest = [k for k in row if k not in out]
    return dump({k: out[k] for k in row if k in out}) + (f"\n[Fields too long to show here: {', '.join(rest)[:300]}]" if rest else "")


def readable(result):
    """The same answer with its text where this program looks for it: some servers put it in a resource or in structuredContent."""
    content, out = result.get("content"), []
    for c in content if isinstance(content, list) else []:
        inside = c.get("resource") if isinstance(c, dict) and isinstance(c.get("resource"), dict) else {}
        if isinstance(inside.get("text"), str):
            out.append({"type": "text", "text": inside["text"]})
        elif isinstance(c, dict) and c.get("type") == "resource_link":
            out.append({"type": "text", "text": f"[Link: {c.get('uri')} {c.get('name') or ''}".rstrip() + "]"})
        elif isinstance(c, dict) and c.get("type") != "text":
            out.append({"type": "text", "text": f"[{c.get('type')} {inside.get('uri') or c.get('mimeType') or ''}".rstrip() + ": cannot be shown in a terminal]"})
        elif isinstance(c, dict):
            out.append(c)
    if not any((c.get("text") or "").strip() for c in out):
        data = result.get("structuredContent")
        out = [{"type": "text", "text": "[Empty answer: the server returned nothing.]" if data in (None, {}, []) else dump(data)}]
    return {**result, "content": out}


class Answers:
    """Makes the answers lighter and keeps the last ones that were cut, in memory, for the search tool."""

    def __init__(self, limit):
        self.limit, self.saved, self.count, self.asked, self.words = limit, {}, 0, {}, []

    def keep(self, text):
        self.count += 1
        self.saved[f"r{self.count}"] = text, self.asked
        for old in list(self.saved)[:-20]:
            del self.saved[old]
        return f"r{self.count}"

    def slim(self, result, asked=None):
        self.asked = asked or {}
        self.words = words_of(asked) or self.words  # a page is often read because of the search before it
        content = result.get("content")
        is_text = lambda c: isinstance(c, dict) and c.get("type") == "text" and isinstance(c.get("text"), str)
        texts = [c["text"] for c in content if is_text(c)] if isinstance(content, list) else []
        if not texts:
            return result
        rest = [c for c in content if not is_text(c)]
        result = {k: v for k, v in result.items() if k != "structuredContent"}  # the same data a second time
        if len(texts) > 1 and all(isinstance(parse(t), dict) for t in texts):
            texts = ["[" + ",".join(texts) + "]"]  # some servers send one text per record
        lists = [t for t in texts if rows_of(parse(t))[0]]
        notes = []
        if len(texts) > 1 and len(lists) == 1:  # a list, then a remark of the server
            notes, texts = [t if len(t) <= 300 else f"{t[:300]}\n{self.cut(t, f'300 of {len(t)} characters of this remark shown')}" for t in texts if t is not lists[0]], lists
        full = "\n".join(texts)
        text = self.lighter(full)
        return {**result, "content": [{"type": "text", "text": "\n".join([text, *notes])}, *rest]}

    def lighter(self, full):
        data = parse(full)
        if data is None:
            if not self.limit or len(full) <= self.limit:
                return full
            head = passages(full, self.words, self.limit * 3 // 4)
            about = f", the parts about: {' '.join(self.words)}" if self.words else ""
            return f"{head}\n{self.cut(full, f'{len(head)} of {len(full)} characters shown{about}')}"
        rows, around = rows_of(data)
        facts = "\n".join(x for x in (computed(rows), partial(rows, around, self.asked)) if x) if rows else ""
        if rows:
            text = "\n".join(x for x in (dump(clean(around)) if around else "", table(rows), facts) if x)
        else:
            text = dump(clean(data))
        if not self.limit or len(text) <= self.limit + len(facts):
            return text
        if not rows:
            return f"{text[:self.limit]}\n{self.cut(full, f'{self.limit} of {len(text)} characters shown')}"
        shown, number = fit(best_first(rows, self.words), self.limit, self.words)
        about = dump(clean(around))[:500] if around else ""
        return "\n".join(x for x in (f"[{len(rows)} items in this {'page: the server may have more' if 'MAYBE INCOMPLETE' in facts else 'answer'}. Only {number} shown here.]", facts, about, shown, self.cut(full, f"{number} of {len(rows)} items shown, long texts shortened")) if x)

    def cut(self, full, what):
        return f"[CUT: {what}. The rest is kept: call the tool {SEARCH} with ref {self.keep(full)} and, in query, one or two words you look for. Do not ask the server for the same thing again.]"

    def nearest(self, lines, words):
        text = "\n".join(lines)
        some = [w for w in words if w in plain(text)]
        return f"[No line has all these words. Nearest parts:]\n{passages(text, some, self.limit or 4000)}" if some else "[No line matches.]"

    def search(self, args):
        full, asked = self.saved.get(str(args.get("ref")), (None, None))
        if full is None:
            return f"Unknown ref. Available: {', '.join(self.saved) or 'none, ask the server again'}."
        words = plain(args.get("query") or "").split()
        whole = lambda value, usual: max(value, 0) if isinstance(value, int) else usual
        offset, limit = whole(args.get("offset"), 0), min(whole(args.get("limit"), 10) or 10, 200)
        rows, around = rows_of(parse(full))
        if rows is None:
            data = parse(full)
            lines = (json.dumps(data, ensure_ascii=False, indent=1) if data is not None else full).split("\n")
            found = [(i, x) for i, x in enumerate(lines) if all(w in plain(x) for w in words)]
            kinds = {}
            for i, x in found:
                kinds.setdefault(kind_of(x), []).append(i)
            total = len(found)
            if words and not offset and total > limit and len(kinds) < total:  # the same line a hundred times would hide the one that matters
                order = sorted(kinds.values(), key=lambda k: (len(k), k[0]))[:limit]
                page = "\n".join(f"{k[0] + 1}: {excerpt(lines[k[0]], words, 600)}" + (f"  [and {len(k) - 1} similar lines]" if len(k) > 1 else "") for k in sorted(order))[:self.limit or None]
                return f"[{total} of {len(lines)} lines match, of {len(kinds)} kinds. The rarest kinds, one line each:]\n{page}"
            found = [f"{i + 1}: {excerpt(x, words, 600)}" for i, x in found]
            page = "\n".join(found[offset:offset + limit])[:self.limit or None]
            return f"[{len(found)} of {len(lines)} lines match, {offset + 1} to {min(offset + limit, len(found))} shown]\n{page}" if found else self.nearest(lines, words)
        warning = partial(rows, around, asked)
        found, few = [x for x in rows if all(w in plain(dump(x)) for w in words)], ""
        if not found and len(words) > 1:
            count = [sum(w in plain(dump(x)) for w in words) for x in rows]
            if max(count):
                found, few = [x for x, n in zip(rows, count) if n == max(count)], f"[No item has all these words. Below: those with {max(count)} of the {len(words)}.]\n"
        order = args.get("sort")
        if isinstance(order, str) and order.strip("-"):
            name = order.strip("-")
            if not any(name in x for x in rows):
                return f"No field {name}. Fields: {', '.join(dict.fromkeys(k for x in rows for k in x))}."
            rank = lambda v: (0, v, "") if isinstance(v, (int, float)) else (1, 0, str(v))
            have = sorted((x for x in found if x.get(name) is not None), key=lambda x: rank(x[name]), reverse=order.startswith("-"))
            found = have + [x for x in found if x.get(name) is None]
        if not found:
            return f"[No item matches among the {len(rows)} items and the fields the server sent.]\n{warning}".rstrip()
        fields = [f for f in args.get("fields") or [] if isinstance(f, str)] if isinstance(args.get("fields"), list) else []
        chosen = [{f: x.get(f) for f in fields} for x in found] if fields else found
        page, shown = chosen[offset:offset + limit], limit
        text = table(page) if page else "[]"
        if self.limit and len(text) > self.limit:
            text, shown = fit(page, self.limit, words)
        return few + f"[{len(found)} of {len(rows)} items match, {min(len(page), shown)} shown from {offset}]\n" + "\n".join(x for x in (text, computed(found), warning) if x)


# ---------------------------------------------------------------- filtre : les deux sortes de serveur

class Local:
    """A server started as a program. One message per line."""

    def __init__(self, command, receive):
        self.process, self.receive = start(command), receive

    def send(self, message):
        self.process.stdin.write(dump(message).encode("utf-8") + b"\n")
        self.process.stdin.flush()

    def run(self):
        for line in self.process.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue  # a server that prints text there would break the client
            self.receive(message)
        return self.process.wait()

    def close(self):
        stop(self.process)


class Remote:
    """A server reached by its address (Streamable HTTP). One request per message, answered in JSON or as events."""

    def __init__(self, url, headers, receive):
        self.url, self.receive, self.ended = url, receive, threading.Event()
        self.headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "mcp-econome", **headers}

    def send(self, message):
        if message.get("method") == "initialize":
            self.post(message)  # its answer gives the session that the next messages need
        else:
            threading.Thread(target=self.post, args=(message,), daemon=True).start()

    def post(self, message):
        answered = False
        try:
            request = urllib.request.Request(self.url, dump(message).encode("utf-8"), self.headers)
            with urllib.request.urlopen(request, timeout=300) as reply:
                if reply.headers.get("Mcp-Session-Id"):
                    self.headers["Mcp-Session-Id"] = reply.headers["Mcp-Session-Id"]
                for item in self.messages(reply):
                    if "method" not in item and item.get("id") == message.get("id"):
                        answered = True
                        if message.get("method") == "initialize":
                            self.headers["MCP-Protocol-Version"] = str((item.get("result") or {}).get("protocolVersion") or HELLO["protocolVersion"])
                    self.receive(item)
            problem = "the server closed the connection without an answer"
        except urllib.error.HTTPError as exc:
            problem = (f"HTTP {exc.code}: the server asks for a login. Check --entete and its environment variable" if exc.code in (401, 403)
                       else f"HTTP {exc.code} {exc.read(300).decode('utf-8', 'replace')}")
        except (OSError, ValueError) as exc:
            problem = "this address answered, but not with MCP (a web page?)" if isinstance(exc, json.JSONDecodeError) else str(exc)
        if "id" in message and "method" in message and not answered:
            self.receive({"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32000, "message": problem}})

    @staticmethod
    def messages(reply):
        if "event-stream" not in (reply.headers.get("Content-Type") or ""):
            body = reply.read()
            parts = [body] if body.strip() else []
        else:
            parts = Remote.events(reply)
        for part in parts:
            data = json.loads(part)
            for item in data if isinstance(data, list) else [data]:
                if isinstance(item, dict):
                    yield item

    @staticmethod
    def events(reply):
        data = []
        for line in reply:
            line = line.rstrip(b"\r\n")
            if line.startswith(b"data:"):
                data.append(line[5:].lstrip())
            elif not line and data:
                yield b"\n".join(data)
                data = []
        if data:
            yield b"\n".join(data)

    def run(self):
        self.ended.wait()
        return 0

    def close(self):
        if "Mcp-Session-Id" in self.headers:
            try:
                urllib.request.urlopen(urllib.request.Request(self.url, headers=self.headers, method="DELETE"), timeout=5).close()
            except (OSError, ValueError):
                pass
        self.ended.set()


def proxy(connect, allowed, limit):
    """Sit between VS Code and the server: same messages, lighter list of tools, lighter answers."""
    waiting, lock, answers = {}, threading.Lock(), Answers(limit)

    def to_client(message):
        with lock:
            sys.stdout.buffer.write(dump(message).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()

    def from_server(message):
        if isinstance(message, dict) and "method" not in message and isinstance(message.get("result"), dict):
            (method, asked), result = waiting.pop(dump(message.get("id")), ("", {})), message["result"]
            if method == "tools/list" and isinstance(result.get("tools"), list):
                tools = [slim_tool(t) for t in result["tools"] if not allowed or t.get("name") in allowed]
                message["result"] = {**result, "tools": tools + ([SEARCH_TOOL] if limit and not result.get("nextCursor") else [])}
            elif method == "tools/call":
                try:
                    message["result"] = answers.slim(result, asked)
                except Exception as exc:  # the original answer is better than none
                    print(f"mcp-econome: answer not shortened ({type(exc).__name__}: {exc})", file=sys.stderr)
        to_client(message)

    server = connect(from_server)

    def from_client():
        for line in sys.stdin.buffer:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            for item in message if isinstance(message, list) else [message]:
                if not isinstance(item, dict):
                    continue
                if "method" in item and "id" in item:
                    call = item.get("params") if isinstance(item.get("params"), dict) else {}
                    if item["method"] == "tools/call" and call.get("name") == SEARCH and limit:
                        try:
                            text = answers.search(call.get("arguments") or {})
                        except Exception as exc:
                            text = f"Search failed: {type(exc).__name__}: {exc}"
                        to_client({"jsonrpc": "2.0", "id": item["id"], "result": {"content": [{"type": "text", "text": text}]}})
                        continue
                    if item["method"] == "tools/call" and allowed and call.get("name") not in allowed:
                        to_client({"jsonrpc": "2.0", "id": item["id"], "error": {"code": -32602, "message": f"Tool {call.get('name')} is not enabled in this project."}})
                        continue
                    waiting[dump(item["id"])] = item["method"], call.get("arguments")
                try:
                    server.send(item)
                except OSError:
                    break
        server.close()

    threading.Thread(target=from_client, daemon=True).start()
    return server.run()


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
    tools, cursor = [], None
    for number in range(2, 52):
        answer = ask({"jsonrpc": "2.0", "id": number, "method": "tools/list", "params": {"cursor": cursor} if cursor else {}})
        tools, cursor = tools + (answer.get("tools") or []), answer.get("nextCursor")
        if not cursor:
            break
    return tools


def measure(args):
    servers, path = config_of(args)
    if not servers:
        print(f"{path} : aucun serveur. Donner le fichier avec --config (celui de l'utilisateur s'ouvre avec « MCP: Open User Configuration »).")
        return 1
    if args.serveur and args.serveur not in servers:
        print(f"Serveur {args.serveur} absent de {path}. Serveurs : {', '.join(servers)}.")
        return 1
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
    print(f"Pour ne plus rien payer au catalogue : {ME} brancher SERVEUR --outils OUTIL1,OUTIL2")
    return 0


# ---------------------------------------------------------------- appel : un serveur MCP comme une commande

def python():
    """The command that starts Python on this PC. On Windows, `python` can be a shortcut to the Store that starts nothing."""
    for name, command in (("python", "python"), ("py", "py -3"), ("python3", "python3")):
        path = shutil.which(name)
        if path and "WindowsApps" not in path:
            return command
    return "python"


ME = f"{python()} .github/eco/mcp_econome.py"


class OnDisk(Answers):
    """The same answers, kept in the temporary folder of this project: each command is a new process."""

    def __init__(self, limit, folder):
        super().__init__(limit)
        self.place = Path(tempfile.gettempdir()) / f"eco-mcp-{hashlib.sha256(str(folder).encode()).hexdigest()[:12]}"
        self.place.mkdir(exist_ok=True)
        for old in self.place.glob("*.json"):  # what the servers said does not stay on the disk for ever
            with contextlib.suppress(OSError):
                if time.time() - old.stat().st_mtime > 7 * 86400:
                    old.unlink()
        numbers = sorted(int(p.stem[1:]) for p in self.place.glob("r*.json") if p.stem[1:].isdigit())
        self.count = numbers[-1] if numbers else 0
        for n in numbers[-20:]:
            try:
                self.saved[f"r{n}"] = tuple(json.loads((self.place / f"r{n}.json").read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass
        for n in numbers[:-20]:
            (self.place / f"r{n}.json").unlink(missing_ok=True)
        self.last = self.place / "words.json"
        try:  # the search made just before says what to show of the page read now
            self.words = json.loads(self.last.read_text(encoding="utf-8")) if time.time() - self.last.stat().st_mtime < 600 else []
        except (OSError, ValueError):
            pass

    def slim(self, result, asked=None):
        out = super().slim(result, asked)
        if words_of(asked):
            self.last.write_text(json.dumps(self.words), encoding="utf-8")
        return out

    def look(self, words, **more):
        """Search the answer named first (r3), otherwise the last one. Models often name the wrong one: then look in the others too."""
        named = words[0] if words and re.fullmatch(r"r\d+", words[0]) else ""
        query, order = " ".join(words[bool(named):]), list(reversed(self.saved))
        first = named or next(iter(order), "r0")
        answer = self.search({"ref": first, "query": query, **more})
        if not query or not answer.startswith(("[No ", "Unknown ref")):
            return answer
        others = [r for r in order if r != first]
        for ref in others:
            other = self.search({"ref": ref, "query": query, **more})
            if not other.startswith("[No "):
                return f"[Not in {first}. Found in {ref}:]\n{other}"
        wanted = plain(query).split()
        best = max([first, *others] if first in self.saved else others, key=lambda r: sum(w in plain(self.saved[r][0]) for w in wanted), default=first)
        return answer if best == first else f"[Not in {first}. Nearest, in {best}:]\n" + self.search({"ref": best, "query": query, **more})

    def keep(self, text):
        ref = super().keep(text)
        (self.place / f"{ref}.json").write_text(json.dumps([text, self.asked], ensure_ascii=False), encoding="utf-8")
        return ref

    def cut(self, full, what):
        return f"[CUT: {what}. The rest is kept. To look inside: {ME} fouiller {self.keep(full)} ONE OR TWO WORDS (or --tri FIELD). Do not ask the server for the same thing again.]"


def signature(tool):
    """name(needed, optional?) and the first sentence of its description."""
    schema = tool.get("inputSchema") or {}
    needed = schema.get("required") or []
    names = [n + ("" if n in needed else "?") + (":" + "|".join(map(str, v["enum"])) if isinstance(v, dict) and v.get("enum") and len(v["enum"]) < 8 else "") for n, v in (schema.get("properties") or {}).items()]
    first = re.split(r"(?<=[.!?])\s", " ".join((tool.get("description") or "").split()))[0]
    return f"{tool['name']}({', '.join(names)})  {first[:120]}".rstrip()


def loosely(argv):
    """`appel` as models write it: `--query x`, `--query=x` and `query=x` are the same thing. Return (server, tool, pairs, our own options)."""
    names, pairs, ours, i = [], [], [], 0
    while i < len(argv):
        word, following = argv[i], argv[i + 1] if i + 1 < len(argv) else None
        i += 1
        if word in ("--outils", "--config", "--max", "--delai") and following is not None:
            ours += [word, following]
            i += 1
        elif word in ("-h", "--help"):
            ours.append(word)
        elif re.match(r"--?[A-Za-z]", word):
            key, equal, value = word.lstrip("-").partition("=")
            if not equal and following is not None and not re.match(r"--?[A-Za-z]", following):
                value, i = following, i + 1
            pairs.append(f"{key}={value or 'true'}")
        elif len(names) < 2 and not pairs and "=" not in word:
            names.append(word)
        else:
            pairs.append(word)
    return names, pairs, ours


def typed(schema, pairs):
    """cle=valeur -> the types that the server expects."""
    out, fields, words = {}, schema.get("properties") or {}, []
    loose = [p for p in pairs if not re.match(r"[\w.-]+=", p)]
    if loose:  # words without a name: for the only field that can take them
        texts = [n for n, v in fields.items() if isinstance(v, dict) and v.get("type", "string") == "string" and not v.get("enum")]
        search = [n for n in texts if QUESTION.search(n)] or [n for n in texts if n in (schema.get("required") or [])] or texts
        pairs = [p for p in pairs if p not in loose] + [f"{search[0] if len(search) == 1 else 'find'}={' '.join(loose)}"]
    for pair in pairs:
        key, _, value = pair.partition("=")
        known = fields.get(key)
        parent, dot, _ = key.partition(".")
        if known is None and dot and isinstance(fields.get(parent), dict):  # filter.state=open: PowerShell breaks the quotes of {"state": "open"}
            inside = out
            for name in key.split(".")[:-1]:
                inside = inside.setdefault(name, {})
            inside[key.split(".")[-1]] = guess(value)
            continue
        if known is None and (fields or key == "find"):  # models invent « filter=B47 »: they want the items that have this word
            if key == "find" and value or re.search(r"[A-Za-z]", value) and value != "true":
                words.append(value)
                continue
            raise ValueError(f"pas de champ {key}. Champs : {', '.join(fields)}. Pour chercher un mot : find=MOT")
        kind = (known or {}).get("type")
        kind = next((k for k in kind if k != "null"), None) if isinstance(kind, list) else kind
        if kind in ("integer", "number"):
            value = float(value) if kind == "number" and not re.fullmatch(r"-?\d+", value) else int(value)
        elif kind == "boolean":
            value = value.lower() in ("true", "1", "yes", "oui")
        elif kind == "array" and not value.startswith("["):
            item = known.get("items") if isinstance(known.get("items"), dict) else {}
            value = [choice(item, guess(x.strip()) if item.get("type") in ("integer", "number") else x.strip(), key) for x in value.split(",") if x.strip()]
        elif kind in ("array", "object") or kind is None and value[:1] in "[{":
            value = json.loads(value)
        out[key] = choice(known or {}, value, key)
    return out, " ".join(words)


def guess(value):
    """3 -> 3, true -> True, open -> "open"."""
    try:
        return json.loads(value)
    except ValueError:
        return value


def choice(known, value, key):
    """A value outside the list would give an empty answer, taken for « there is none »."""
    allowed = known.get("enum")
    if not isinstance(allowed, list) or value in allowed:
        return value
    same = [x for x in allowed if str(x).lower() == str(value).lower()]
    if not same:
        raise ValueError(f"{key}={value} : valeurs possibles : {', '.join(map(str, allowed))}")
    return same[0]


def connection(server, folder, receive):
    """The real server behind an entry of mcp.json, even when the entry already goes through « filtre »."""
    if server.get("url"):
        return Remote(fill(server["url"], folder), {k: fill(v, folder) for k, v in (server.get("headers") or {}).items()}, receive)
    command = [fill(server["command"], folder), *[fill(a, folder) for a in server.get("args") or []]]
    if "filtre" in command:
        rest = command[command.index("filtre") + 1:]
        if "--" in rest:
            command = rest[rest.index("--") + 1:]
        else:
            headers = {}
            for i, x in enumerate(rest):
                if x == "--entete":
                    k, _, v = rest[i + 1].partition(":")
                    headers[k.strip()] = fill(v.strip(), folder)
            return Remote(rest[rest.index("--url") + 1], headers, receive)
    os.environ.update({k: fill(v, folder) for k, v in (server.get("env") or {}).items()})
    return Local(command, receive)


PRIVATE = ".github/eco/serveurs.json"  # same format as .vscode/mcp.json, but VS Code does not read it: nothing in any catalogue


def config_of(args):
    """The project's servers: those of VS Code, then the private ones."""
    paths = [Path(x) for x in ([args.config] if args.config else [".vscode/mcp.json", PRIVATE]) if Path(x).exists()]
    servers = {}
    for path in paths:
        try:
            servers.update(read_jsonc(path).get("servers") or {})
        except ValueError as exc:
            sys.exit(f"{path} n'est pas un JSON valide : {exc}")
    return servers, " et ".join(map(str, paths)) or args.config or ".vscode/mcp.json"


RULES_FILE = ".github/copilot-instructions.md"


def allowed(server, folder):
    """Les outils choisis pour ce serveur avec `brancher`, ou rien s'il n'est pas branche."""
    return set().union(*(allowed_in(server, folder / name) for name in (RULES_FILE, "AGENTS.md", "CLAUDE.md")))


def allowed_in(server, file):
    text = file.read_bytes().decode("utf-8-sig", "replace").replace("\r\n", "\n") if file.is_file() else ""
    block = re.search(r"<!-- serveurs -->\n(.*?)<!-- fin serveurs -->", text, re.S)
    lines = re.search(rf"^## {re.escape(server)}\n\n(?:Example.*\n\n)?((?:- .*\n)+)", block[1], re.M) if block else None
    return {re.split(r"[\s(:]", x[2:], maxsplit=1)[0] for x in lines[1].strip().split("\n")} if lines else set()


def call(args):
    folder, (servers, path) = Path.cwd(), config_of(args)
    chosen = allowed(args.serveur, folder) if args.outil else set()
    if chosen and args.outil not in chosen | {"fouiller", SEARCH}:
        print(f"{args.outil} n'est pas un outil choisi pour {args.serveur}. Outils choisis : {', '.join(sorted(chosen))}. Seul l'utilisateur peut en ajouter, avec `brancher`.")
        return 1
    if args.serveur not in servers:
        print(f"Serveur {args.serveur} absent de {path}. Serveurs : {', '.join(servers) or 'aucun'}.")
        return 1
    inbox, link = queue.Queue(), None
    try:
        link = connection(servers[args.serveur], folder, inbox.put)
        threading.Thread(target=lambda: (link.run(), inbox.put(None)), daemon=True).start()

        def ask(number, method, params):
            link.send({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
            while True:
                message = inbox.get(timeout=args.delai)
                if message is None:
                    raise ValueError("le serveur s'est arrete")
                if message.get("id") == number and "method" not in message:
                    if "error" in message:
                        raise ValueError(str(message["error"].get("message")))
                    return message.get("result") or {}

        ask(1, "initialize", HELLO)
        link.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools, cursor, number = [], None, 2
        while number < 50:
            page = ask(number, "tools/list", {"cursor": cursor} if cursor else {})
            tools, cursor, number = tools + (page.get("tools") or []), page.get("nextCursor"), number + 1
            if not cursor:
                break
        chosen = {x.strip() for x in (args.outils or "").split(",") if x.strip()}
        absent = sorted(chosen - {t["name"] for t in tools})
        if absent:
            print(f"Outils inconnus sur {args.serveur} : {', '.join(absent)}. Outils : {', '.join(t['name'] for t in tools)}")
            return 1
        if not args.outil:
            print("\n".join(signature(t) for t in tools if not chosen or t["name"] in chosen))
            return 0
        tool = next((t for t in tools if t["name"] == args.outil), None)
        if tool is None and args.outil in ("fouiller", SEARCH):
            print(find(folder, args.valeurs, args.max))
            return 0
        if tool is None:
            print(f"Pas d'outil {args.outil}. Outils : {', '.join(t['name'] for t in tools)}")
            return 1
        given, words = typed(tool.get("inputSchema") or {}, args.valeurs)
        answer, kept = readable(ask(99, "tools/call", {"name": args.outil, "arguments": given})), OnDisk(max(args.max, 0), folder)
        whole = "\n".join(c["text"] for c in answer.get("content") or [] if isinstance(c, dict) and isinstance(c.get("text"), str))
        if words and whole and not answer.get("isError"):
            kept.asked = given
            print(kept.look([kept.keep(whole), words]))
            return 0
        result = kept.slim(answer, given)
        print("\n".join(c.get("text") or "" for c in result["content"]))
        return 1 if result.get("isError") else 0
    except queue.Empty:
        print(f"Pas de reponse du serveur en {args.delai} secondes.")
    except json.JSONDecodeError as exc:
        print(f"Echec : JSON attendu, texte recu. Verifier l'adresse du serveur, ou les guillemets d'un champ (ecrire objet.champ=valeur). {exc}")
    except FileNotFoundError as exc:
        print(f"Echec : programme introuvable ({exc.filename}). Le serveur est-il installe ?")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Echec : {exc}")
    finally:
        if link:
            link.close()
    return 1


SERVERS = f"""<!-- serveurs -->
# Servers

This data is on servers, NOT in the repository: no folder and no file has it. When a request needs it, your first step is the command below, in the terminal. Do not search the files.

`{ME} appel SERVER TOOL key=value key2=a,b`

To find a word, add `find="WORD"`: the whole answer is searched, only what has it comes back. A long answer is shortened and kept: search inside the last one with `{ME} fouiller WORD`, do not ask the server again. "[MAYBE INCOMPLETE" means one page: get the rest before you count or answer "not found". A field that is not shown is empty.
"""


def shown(name):
    return f'"{name}"' if re.search(r"\s", name) else name


def example(line):
    """The first tool, with the field a model will need first."""
    name, _, names = line[2:].partition("(")
    names = [n for n in names.partition(")")[0].split(", ") if n]
    ask = next((n for n in names if QUESTION.search(n.partition("?")[0])), None) or next((n for n in names if "?" not in n), None)
    return name + (f' {re.split("[?:]", ask)[0]}="WORDS"' if ask else "")


def connect_servers(args):
    """Write the few lines that agents need, once, in the project's instructions."""
    file = Path(args.fichier)
    raw = file.read_bytes().decode("utf-8-sig") if file.exists() else ""
    end, text = "\r\n" if "\r\n" in raw else "\n", raw.replace("\r\n", "\n")
    found = re.search(r"\n*<!-- serveurs -->\n(.*?)<!-- fin serveurs -->\n?", text, re.S)
    known = dict(re.findall(r"^## (.+)\n\n(?:Example.*\n\n)?((?:- .*\n)+)", found[1], re.M)) if found else {}
    if args.enlever:
        if known.pop(args.serveur, None) is None:
            print(f"{args.serveur} n'est pas branche.")
            return 1
    else:
        args.outil, args.valeurs = None, []
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = call(args)
        lines = out.getvalue().strip().split("\n")
        if code or not lines[0]:
            print("\n".join(lines))
            return 1
        known[args.serveur] = "".join(f"- {x}\n" for x in lines)
    body = SERVERS + "".join(f"\n## {name}\n\nExample: `{ME} appel {shown(name)} {example(lines.split(chr(10))[0])}`\n\n{lines}" for name, lines in known.items()) + "<!-- fin serveurs -->\n" if known else ""
    text = text[:found.start()] + "\n" + text[found.end():] if found else text
    file.parent.mkdir(parents=True, exist_ok=True)
    text = (text.rstrip("\n") + "\n\n" + body).lstrip("\n") if body else text
    file.write_bytes(text.replace("\n", end).encode("utf-8"))
    print(f"{file} : {', '.join(known) or 'aucun serveur'}. Environ {tokens(body)} tokens.")
    if known and not Path(PRIVATE).exists():
        print(f"Pour que Copilot normal ne charge plus ces serveurs non plus, les deplacer de .vscode/mcp.json vers {PRIVATE}.")
    return 0


def find(folder, words, size, **more):
    """Search inside a kept answer: the one named first (r3), otherwise the last one."""
    return OnDisk(max(size, 0), folder).look(words, **more)


def look(args):
    print(find(Path.cwd(), args.mots, args.max, sort=args.tri, offset=args.debut, limit=args.nombre))
    return 0


AGENT = """---
name: MCP {name}
description: Questions about the {name} server. For a server with a login page, that the terminal cannot reach.
tools: [{tools}]
---

You answer questions with the {name} server. Every line you read stays in the conversation and is paid again at each step.

- Use the server's own search, filter, and field arguments first.
- If an answer is marked "[CUT", use search_saved_answer with its ref to search, sort, or page through it. Do not send the request again.
- "[MAYBE INCOMPLETE" means that you hold one page. Get the rest before you count, compare, or answer "not found". If you cannot, say how many items you checked.
- To count, rank, or find the oldest or largest: use the server's own sort or total, or the line "[Computed on this whole answer". Without either, write the values in order before you choose. Never judge by eye.
- Never repeat a call with the same arguments. After two calls without the answer, say what is missing.
- A field that is missing or null is empty on the server.
- Answer in at most 15 lines: the facts asked for, with their identifiers or links.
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
    file.write_text(AGENT.format(name=args.nom, tools=", ".join(f"'{args.nom}/{t}'" for t in [*names, *([SEARCH] if names else ["*"])])), encoding="utf-8")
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
    m.add_argument("--config")
    m.add_argument("--serveur")
    m.add_argument("--delai", type=int, default=60)
    a = sub.add_parser("agent")
    a.add_argument("nom")
    a.add_argument("--outils")
    a.add_argument("--dossier", default=".github/agents")
    f = sub.add_parser("filtre")
    f.add_argument("--outils", default="")
    f.add_argument("--max", type=int, default=4000)
    f.add_argument("--url")
    f.add_argument("--entete", action="append", default=[])
    c = sub.add_parser("appel")
    c.add_argument("serveur")
    c.add_argument("outil", nargs="?")
    c.add_argument("--outils")
    c.add_argument("--config")
    c.add_argument("--max", type=int, default=4000)
    c.add_argument("--delai", type=int, default=60)
    b = sub.add_parser("brancher")
    b.add_argument("serveur")
    b.add_argument("--outils")
    b.add_argument("--enlever", action="store_true")
    b.add_argument("--fichier", default=RULES_FILE)
    b.add_argument("--config")
    b.add_argument("--max", type=int, default=4000)
    b.add_argument("--delai", type=int, default=60)
    l = sub.add_parser("fouiller")
    l.add_argument("mots", nargs="*")
    l.add_argument("--tri")
    l.add_argument("--debut", type=int, default=0)
    l.add_argument("--nombre", type=int, default=10)
    l.add_argument("--max", type=int, default=4000)
    root = Path(__file__).resolve().parents[2]
    if argv[:1] != ["filtre"] and root in Path.cwd().parents:  # started from a sub-folder of the project
        os.chdir(root)
    pairs = []
    if argv[:1] == ["appel"]:
        names, pairs, ours = loosely(argv[1:])
        argv = ["appel", *names, *ours]
    args = parser.parse_args(argv)
    if args.action == "appel":
        args.valeurs = pairs
        return call(args)
    if args.action == "brancher":
        return connect_servers(args)
    if args.action == "fouiller":
        return look(args)
    if args.action == "mesurer":
        return measure(args)
    if args.action == "agent":
        return write_agent(args)
    if bool(command) == bool(args.url):
        parser.error("filtre : donner la commande du serveur apres --, ou --url")
    try:
        headers = {k.strip(): fill(v.strip(), Path.cwd()) for k, _, v in (h.partition(":") for h in args.entete)}
    except ValueError as exc:
        parser.error(str(exc))
    if command and not shutil.which(command[0]) and not Path(command[0]).exists():
        parser.error(f"filtre : programme introuvable : {command[0]}")
    connect = (lambda receive: Remote(args.url, headers, receive)) if args.url else (lambda receive: Local(command, receive))
    return proxy(connect, {x.strip() for x in args.outils.split(",") if x.strip()}, max(args.max, 0))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "filtre" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace", **({"encoding": "utf-8"} if sys.argv[1] in ("appel", "fouiller") else {}))  # read by the agent
    code = main()
    if sys.argv[1:2] == ["filtre"]:
        os._exit(code)  # the thread that waits for VS Code cannot be stopped another way
    sys.exit(code)
