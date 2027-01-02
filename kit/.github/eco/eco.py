"""Copilot hooks: run the right tests once, when the agent says it has finished. No model tokens unless something fails.

  eco.py start   sessionStart   remember the state of the project, give DECISIONS.md to the new chat
  eco.py stop    agentStop      if code changed: run its tests, look for removed tests, warn about a very long chat;
                                if the user settled something for later and nothing was noted: ask once to note it

Any internal error lets the work go on.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit(3)  # the hook then tries the next Python
HERE = Path(__file__).resolve().parent
CODE = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".html", ".css", ".sql", ".java", ".cs", ".go", ".rb",
        ".php", ".c", ".cpp", ".h", ".rs", ".vue", ".sh", ".ps1", ".kt", ".swift", ".cshtml", ".razor", ".vb", ".fs", ".xaml",
        ".cc", ".cxx", ".hpp", ".hh", ".hxx", ".kts", ".gradle", ".groovy", ".scala", ".dart", ".cmake", ".m", ".mm", ".pas", ".adb", ".ads", ".vhd", ".vhdl", ".sv", ".st",
        ".csproj", ".vbproj", ".fsproj", ".props", ".targets", ".bicep", ".tf", ".jinja", ".j2", ".scss", ".less"}
CONFIG = {".yml", ".yaml", ".json", ".xml", ".config", ".ini", ".toml", ".bicepparam", ".tfvars", ".properties", ".resx"}
MAX_BLOCKS = 3
SETUP = {"package.json", "pyproject.toml", "requirements.txt", "CMakeLists.txt", "Makefile", "go.mod", "go.sum", "Gemfile", "Cargo.lock"}


# ---------------------------------------------------------------- project state

def load_config():
    """Settings. A broken file gives safe defaults and says so under "broken"."""
    try:
        config = json.loads((HERE / "config.json").read_text(encoding="utf-8-sig"))
        if isinstance(config, dict):
            return config
        raise ValueError("an object is expected")
    except (OSError, ValueError) as exc:
        print(f"eco: config.json ignored ({exc})", file=sys.stderr)
        return {"broken": str(exc)}


def git(root, *args):
    done = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return done.stdout if done.returncode == 0 else ""


def read_text(path):
    try:
        if path.stat().st_size > 1_000_000:
            return ""
        data = path.read_bytes()
    except OSError:
        return ""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    return "" if b"\0" in data[:4000] else data.decode("utf-8-sig", "replace")


def digest(path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.stat().st_size < 20_000_000 else str(path.stat())
    except OSError:
        return "absent"


def dirty_files(root, base):
    names = git(root, "diff", "--name-only", "--no-renames", base).splitlines() if base else git(root, "ls-files").splitlines()
    names += git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    return {n: digest(root / n) for n in dict.fromkeys(names) if n}


def test_setup(root):
    """What decides which tests run. Compared with the session start before running anything."""
    scripts = {}
    for name in git(root, "ls-files", "--", "package.json", "*/package.json").splitlines()[:200]:
        try:
            scripts[name] = json.loads(read_text(root / name) or "{}")["scripts"]["test"]
        except (ValueError, KeyError, TypeError):
            pass
    config = load_config()
    return [str(config.get("test_command") or ""), scripts, config.get("tests") or [], config.get("tests_to_fix") or []]


def collect(root, base, only):
    """Return {path: (added_lines, removed_lines)} since `base` for the given files."""
    changes, path = {}, None
    if base:
        diff = git(root, "diff", "--no-ext-diff", "--no-color", "-M", "--unified=0", "--src-prefix=a/", "--dst-prefix=b/", base)
        for line in diff.splitlines():
            if line.startswith("diff --git "):
                path = line.rsplit(" b/", 1)[-1]
                changes[path] = ([], [])
            elif path and line.startswith("+") and not line.startswith("+++ "):
                changes[path][0].append(line[1:])
            elif path and line.startswith("-") and not line.startswith("--- "):
                changes[path][1].append(line[1:])
    tracked = set(changes)
    for name in only:
        if name not in tracked and (root / name).is_file():
            changes[name] = (read_text(root / name).splitlines(), [])
        elif name in tracked and not any(changes[name]) and read_text(root / name)[:1] and git(root, "diff", "--numstat", base, "--", name).startswith("-"):
            changes[name] = (read_text(root / name).splitlines(), [])
    return {p: c for p, c in changes.items() if p in only}


class Session:
    def __init__(self, event):
        self.here = Path(event.get("cwd") or ".").resolve()
        top, _, folder = git(self.here, "rev-parse", "--show-toplevel", "--absolute-git-dir").strip().partition("\n")
        self.root = Path(top) if top else None
        self.busy = any(Path(folder, n).exists() for n in ("MERGE_HEAD", "rebase-merge", "rebase-apply")) if top else False
        key = str(event.get("sessionId") or event.get("session_id") or "") + top
        self.file = Path(tempfile.gettempdir()) / f"eco-{hashlib.sha256(key.encode('utf-8', 'replace')).hexdigest()[:20]}.json"
        try:
            self.data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def save(self):
        partial = self.file.with_suffix(f".{os.getpid()}.tmp")
        partial.write_text(json.dumps(self.data), encoding="utf-8")
        os.replace(partial, self.file)


NOTES = "DECISIONS.md"
LATER = re.compile(r"plus tard|pour la suite|ensuite|prochaine|\bdemain\b|une autre fois|pas (?:encore|maintenant|aujourd)|viendr(?:a|ont) apr[e\u00e8]s|d'apr[e\u00e8]s,|retien[st]|retenus?\b|garde(?:z)? en t[e\u00ea]te|note[- ]le"
                   r"|(?:on|nous|j)\W{0,2}(?:a|ai|avons) (?:valid|d[e\u00e9]cid|tranch|choisi|convenu)|a tranch[e\u00e9]|finalement|je reviens sur|d[e\u00e9]sormais|dor[e\u00e9]navant"
                   r"|\blater\b|next time|not yet|don't code|remember|keep in mind|(?:we|i) (?:have )?(?:decided|agreed|settled)|from now on|changed my mind|note (?:that|it)", re.I)


def notes_of(root):
    path = Path(root) / NOTES
    return read_text(path) if path.is_file() and not path.is_symlink() else ""


def last_request(event):
    """The user's last message, from Copilot's own log (undocumented). Empty when unknown."""
    try:
        path, text = Path(event["transcriptPath"]), ""
        with open(path, "rb") as file:
            file.seek(max(0, path.stat().st_size - 2_000_000))
            for line in file:
                if b'"user.message"' in line:
                    try:
                        item = json.loads(line)
                        if item.get("type") == "user.message" and not item.get("agentId"):
                            text = str(item["data"]["content"])
                    except (ValueError, KeyError, TypeError, AttributeError):
                        continue
        return text
    except (KeyError, TypeError, OSError):
        return ""


def start(event):
    session = Session(event)
    if session.root and "base" not in session.data:
        base = git(session.root, "rev-parse", "--verify", "-q", "HEAD").strip()
        session.data = {"since": int(time.time()), "base": base, "before": dirty_files(session.root, base), "setup": test_setup(session.root)}
        session.save()
        for old in session.file.parent.glob("eco-*.json"):  # les conversations finies depuis une semaine
            try:
                if re.fullmatch(r"eco-[0-9a-f]{20}\.json", old.name) and time.time() - old.stat().st_mtime > 7 * 86400:
                    old.unlink()
            except OSError:
                pass
    if not session.root:
        return {}
    notes = notes_of(session.root).strip()
    session.data["noted"] = digest_text(notes)
    session.save()
    if not re.search(r"(?m)^\s*[-*] \S", notes):
        return {}
    return {"additionalContext": f"Choices already settled in this project ({NOTES}). Follow every line that touches the request, without asking again, and name the ones you applied. "
                                 f"The user's current request wins over them.\n\n{notes[:6000]}"}


def digest_text(text):
    return hashlib.sha256(text.strip().encode("utf-8", "replace")).hexdigest()


def missing_note(event, state, root):
    """Asked once per message: the user speaks of later, or of a choice, and DECISIONS.md did not move."""
    request, now = last_request(event), digest_text(notes_of(root))
    mark = digest_text(request)
    before, asked = state.get("noted", now), state.get("note_asked")
    state["noted"] = now
    if not request or now != before or asked == mark or not LATER.search(request):
        return ""
    state["note_asked"] = mark
    return (f"The user's message may settle or change something for later. If it does, write it now in {NOTES} at the project root, one line per subject "
            "(`- DATE | subject: choice, because reason`; replace the line of a choice that changed), in the user's words and without any doubt added. "
            "An open question is not a choice: do not note it. Nothing settled: change nothing. Do not repeat your answer: one sentence is enough.")


SIGNAL = re.compile(r"error|erreur|fail|echec|\u00e9chec|exception|traceback|assert|fatal|panic|denied|refus|not found|introuvable"
                    r"|undefined|cannot|unable|impossible|warning|avertissement|^E  |^FAILED|^ERROR", re.I)
CAUSE = re.compile(r"^\W*(?:caused by|root cause|cause racine|cause\b)", re.I)
CODES = re.compile(r"\b(?:CS|MSB|NU|NETSDK|CA|TS|BCP|FS|BC|AZFD|ORA-|SQL)\d{2,5}\b")
WEAK = re.compile(r"\b(?:0|no) (?:errors?|failures?|failed|warnings?)\b|\bwarn", re.I)


def tidy(text):
    """Remove what carries no information. Return (text, True if lines were dropped and not only colours)."""
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", text).replace("\r\n", "\n")
    out, count, dropped = [], 0, False
    for line in text.split("\n"):
        steps = [x.rstrip() for x in line.split("\r") if x.strip()] or [""]
        for i, step in enumerate(steps):
            if i + 1 < len(steps) and shape(step) == shape(steps[i + 1]):  # a progress bar redrawing itself
                dropped = True
                continue
            if out and step == out[-1] and step:
                count, dropped = count + 1, True
                continue
            if count:
                out.append(f"[previous line repeated {count} more times]")
            out.append(step)
            count = 0
    if count:
        out.append(f"[previous line repeated {count} more times]")
    return "\n".join(out), dropped


def shape(line):
    """The line without what varies: dates, numbers, identifiers."""
    return re.sub(r"[\w./\\:+-]*\d[\w./\\:+-]*", "#", line[:160]).strip()


def shorten(text, limit):
    """Keep the start, the end, and the lines that look like a problem with their neighbours."""
    lines = [x if len(x) <= 600 else x[:400] + f" [{len(x) - 500} characters cut] " + x[-100:] for x in text.split("\n")]
    keep, size = set(), 0

    def add(numbers, budget):
        nonlocal size
        for i in numbers:
            if 0 <= i < len(lines) and i not in keep:
                cost = len(lines[i]) + 1 + (0 if i - 1 in keep or i + 1 in keep else 26)  # 26: the "lines cut" mark
                if size + cost > budget:
                    return
                keep.add(i)
                size += cost

    def header(i):
        """The nearest line above that is less indented: file name, test name, section."""
        indent = len(lines[i]) - len(lines[i].lstrip())
        for j in range(i - 1, max(-1, i - 60) if indent else i, -1):
            if lines[j].strip() and len(lines[j]) - len(lines[j].lstrip()) < indent:
                return j
        return i

    add(range(len(lines) - 1, -1, -1), limit * 0.25)
    add(range(len(lines)), limit * 0.35)
    causes = [i for i, x in enumerate(lines) if CAUSE.search(x)]
    for i in reversed(causes):  # the deepest cause comes last
        add((i, i + 1), limit * 0.55)
    strong = [i for i, x in enumerate(lines) if SIGNAL.search(x) and not WEAK.search(x)]
    weak = [i for i, x in enumerate(lines) if SIGNAL.search(x) and WEAK.search(x)]
    codes = {}
    for i, line in enumerate(lines):  # compilers: one example of each kind of message, warnings included
        found = CODES.search(line[:400])
        if found:
            codes.setdefault(found.group(), i)
    for i in codes.values():
        add((i,), limit * 0.65)
    kinds = {}
    for line in lines:
        first = " ".join(shape(line).split()[:5])
        kinds[first] = kinds.get(first, 0) + 1
    rare = [i for i, x in enumerate(lines) if x.strip() and kinds[" ".join(shape(x).split()[:5])] <= 2]
    for group, budget in ((strong, limit * 0.8), (rare, limit * 0.95), (weak, limit)):
        seen = set()
        for i in group:
            if shape(lines[i]) not in seen:  # the same message with another number adds little
                seen.add(shape(lines[i]))
                add((i,) if group is rare else (i, header(i), i + 1, i - 1, i + 2, i - 2), budget)
    out, last = [], -1
    for i in sorted(keep):
        if i > last + 1:
            out.append(f"[... {i - last - 1} lines cut ...]")
        out.append(lines[i])
        last = i
    if last < len(lines) - 1:
        out.append(f"[... {len(lines) - 1 - last} lines cut ...]")
    return "\n".join(out)


# ---------------------------------------------------------------- checks before finishing

SKIP = re.compile(r"@(?:pytest\.mark\.)?(?:skip|xfail)\b|pytest\.skip\(|\b(?:it|test|describe)\.(?:skip|only)\("
                  r"|@Disabled\b|@Ignore\b|\bSkip\s*=\s*\"|\[Ignore\b|Assert\.(?:Inconclusive|Ignore)\("
                  r"|\bt\.Skip(?:f|Now)?\(|#\[ignore\b|\bGTEST_SKIP\(|\bTEST\w*\([^)]*\bDISABLED_|\bmarkTestSkipped\(|\bXCTSkip|^\s*x(?:it|describe|context)\b")
TEST_DEF = re.compile(r"^\s*(?:async\s+)?def (test_\w+)|\b(?:it|test)\(\s*['\"`](.+?)['\"`]|^\s*it\s+['\"](.+?)['\"]\s+do\b"
                      r"|^func (Test\w+)\(|^\s*(?:TEST|TEST_F|TEST_P|TYPED_TEST)\(\s*(\w+\s*,\s*\w+)|\b(?:TEST_CASE|SCENARIO)\(\s*\"([^\"]+)\""
                      r"|\bfunc(?:tion)?\s+(test\w+)\s*\(")
MARKED = re.compile(r"^\s*(?:(?:public|private|protected|internal|static|final|async|pub|suspend)\s+)*(?:Task|void|ValueTask|fun|fn)\s+(?!Dispose|Initialize|Set[Uu]p|TearDown|Cleanup)(\w+|`[^`]+`)\s*\(")
MARK = re.compile(r"\[(?:\w+\.)*(?:Fact|Theory|Test\w*|DataTestMethod)\b|@(?:\w+\.)*(?:Test|ParameterizedTest|RepeatedTest)\b|#\[(?:\w+::)*test\b")
TEST_FILE = re.compile(r"(^|/)([\w.-]*(\b[Tt]|T)ests?|specs?|__tests__)/|(^|/)test_|[._](test|spec)\.|Tests?\.\w+$|\.rs$")


def static_problems(changes, before):
    problems = []
    for path, (added, _) in changes.items():
        if any(re.match(r"^(?:<{7} |>{7} )", line) for line in added):
            problems.append(("conflict", f"{path} still has merge conflict markers."))
    # Files the user had already changed before the session are not the agent's to answer for.
    tests = {p: c for p, c in changes.items() if TEST_FILE.search(p) and p not in before}

    def names(side):
        found = set()
        for change in tests.values():
            for i, line in enumerate(change[side]):
                m = TEST_DEF.search(line)
                if m:
                    found.add(next(filter(None, m.groups())))
                elif (m := MARKED.search(line)) and any(MARK.search(x) for x in change[side][max(0, i - 4):i + 1]):
                    found.add(m[1])
        return found

    lost = names(1) - names(0)
    if lost and len(names(0) - names(1)) < len(lost):
        problems.append(("tests_removed", "These tests are gone: " + ", ".join(sorted(lost)[:5])
                        + ". If you removed them, restore them or tell the user why they are obsolete. If the user did, leave them."))
    if any(SKIP.search(line) for a, _ in tests.values() for line in a):
        problems.append(("test_skipped", "A test was skipped or isolated. If you did it, make it run or tell the user why it cannot."))
    return problems


def on_path(name):
    return "WindowsApps" not in (shutil.which(name) or "WindowsApps")  # a shortcut to the Store starts nothing


def adapted(command, windows=os.name == "nt"):
    """config.json is shared: the same command, whether a colleague wrote it on Windows, a Mac or Linux."""
    if windows:
        command = re.sub(r"(^|&& )sh (mvnw|gradlew)\b", lambda m: m[1] + m[2] + (".cmd" if m[2] == "mvnw" else ".bat"), command)
        command = re.sub(r"\"([^\"]*venv)/bin/python\"", lambda m: '"' + m[1].replace("/", "\\") + '\\Scripts\\python.exe"', command)
        if re.search(r"(^|&& )python3 ", command) and not on_path("python3"):
            command = re.sub(r"(^|&& )python3 ", r"\1python " if on_path("python") else r"\1py -3 ", command)
        return command
    command = re.sub(r"(^|&& )(mvnw|gradlew)\.(?:cmd|bat)\b", r"\1sh \2", command)
    command = re.sub(r"\"([^\"]*venv)\\Scripts\\python\.exe\"", lambda m: '"' + m[1].replace("\\", "/") + '/bin/python"', command)
    if re.search(r"(^|&& )(?:python|py -3) ", command) and not on_path("python"):
        command = re.sub(r"(^|&& )(?:python|py -3) ", r"\1python3 ", command)
    return command


def execute(command, root, limit):
    """Run a command and everything it starts. Return (exit code or None on timeout, output)."""
    command = adapted(command)
    with tempfile.TemporaryFile() as output:
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        process = subprocess.Popen(command, shell=True, cwd=root, stdin=subprocess.DEVNULL, stdout=output,
                                   stderr=subprocess.STDOUT, env={**os.environ, "CI": "1"}, **extra)
        try:
            code = process.wait(limit)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
            else:
                os.killpg(process.pid, signal.SIGKILL)
            return None, ""
        output.seek(0)
        return code, output.read().decode("utf-8", "replace").strip()


def groups_of(value):
    """[(folders, command)] from the settings, whatever way the folders were typed."""
    for group in value if isinstance(value, list) else []:
        if isinstance(group, dict):
            paths = group.get("paths") or []
            paths = [paths] if isinstance(paths, str) else paths if isinstance(paths, list) else []
            clean = [re.sub(r"^(?:\./)+|/\*+$", "", re.sub(r"[\\/]+", "/", str(p).strip())).strip("/").lower() for p in paths]
            yield ["" if p in {"", ".", "*", "**"} else p + "/" for p in clean], str(group.get("command") or "")


def chosen_tests(setup, files):
    """(commands to run for these files, code files that no working test covers)."""
    general, groups, broken = setup[0], list(groups_of(setup[2])), list(groups_of(setup[3]))
    inside = lambda paths: {f for f in files if any(f.lower().startswith(p) for p in paths)}
    commands, covered = [], set()
    for paths, command in groups:
        if command and inside(paths):
            commands.append(command)
            covered |= inside(paths)
    rest = set(files) - covered
    if general and (rest or not groups):
        commands.append(general)
        rest = set()
    for paths, _ in broken:
        rest |= inside(paths) if any(paths) else set()
    return list(dict.fromkeys(commands)), sorted(f for f in rest if Path(f).suffix.lower() in CODE) if groups or broken else []


def run_tests(root, config, state, files):
    """Return (kind, message for the agent), or None when the tests pass or none are configured."""
    now, known = test_setup(root), state["setup"]
    if not isinstance(known, list) or len(known) != len(now):
        known = state["setup"] = now  # the kit was updated during the session
    if not known[0] and not known[2]:
        known[0], known[2], known[3] = now[0], now[2], now[3]  # filled in after the session started
    commands, uncovered = chosen_tests(known, files)
    problems, kind = [], "tests_not_run"
    told = set(state.get("told_uncovered") or []) if isinstance(state.get("told_uncovered"), list) else set()
    uncovered = [f for f in uncovered if f not in told]
    if uncovered:
        state["told_uncovered"] = sorted(told | set(uncovered))
        problems.append(f"No working test covers {', '.join(uncovered[:5])}. Check it another way if you can, and say in your report that "
                        "no automatic test ran for it.")
    if not commands:
        return (kind, problems[0]) if problems else None
    if now != known:
        state["setup"] = now
        return "tests_not_run", ("The test command was changed during this session, so the automatic run was skipped this time. "
                                 "Tell the user about that change.")
    limit = min(int(config.get("test_timeout_seconds", 240)), 270)
    end = time.time() + limit
    for command in commands:
        left = int(end - time.time())
        code, text = execute(command, root, left) if left >= 1 else (None, "")
        if code == 0:
            continue
        if code is None:
            problems.append(f"`{command}` did not finish within {limit} s. Say so in your report.")
            continue
        missing = re.search(r"is not recognized as an internal|n'est pas reconnu en tant que|No module named pytest", text)
        if code in (126, 127, 9009) or missing or code == 5 and "pytest" in command:
            problems.append(f"`{command}` could not run, so NOTHING was tested. Say so clearly in your report. Do not install anything "
                            f"for it.\n{text[-400:]}")
            continue
        kind, short = "tests_failed", tidy(text)[0]
        problems.append(f"`{command}` failed:\n{shorten(short, 2500) if len(short) > 2500 else short}\nFix the cause if your change created "
                        "it. If it failed before your change, or if you have already tried two fixes, stop and tell the user what fails "
                        "and what you know.")
    return (kind, "\n- ".join(problems)) if problems else None


def chat_size(event):
    """Tokens now held by the conversation: Copilot writes the exact figure in its own log (undocumented, seen in VS Code 1.151)."""
    try:
        path = Path(event["transcriptPath"])
        with open(path, "rb") as file:
            file.seek(max(0, path.stat().st_size - 2_000_000))
            found = re.findall(rb'"context_current_tokens":\s*(\d+)', file.read())
        return int(found[-1]) if found else 0
    except (KeyError, TypeError, ValueError, OSError):
        return 0


def stop(event):
    session = Session(event)
    if not session.root:
        return {}
    root, state, config = session.root, session.data, load_config()
    if "base" not in state:
        state.update(base=git(root, "rev-parse", "--verify", "-q", "HEAD").strip(), before={}, setup=test_setup(root))
    if not event.get("stop_hook_active"):
        state["blocks"] = 0
    state.setdefault("blocks", 0)
    problems = []
    if state["blocks"] < MAX_BLOCKS and not session.busy:
        problems = check_changes(root, state, config)
    note = missing_note(event, state, root) if not session.busy else ""
    if note:
        problems.append(note)
    size, limit = chat_size(event), config.get("long_chat_tokens", 50000)
    told = int(state.get("long_chat") or 0)  # une alerte a la limite, une derniere juste avant 100 000
    if isinstance(limit, (int, float)) and limit > 0 and size >= (limit if not told else max(limit * 1.5, 90000)) and told < 2:
        state["long_chat"] = 2 if size >= 90000 else told + 1
        problems.append(f"This conversation now holds about {size // 1000},000 tokens, sent again at each step, and Claude Haiku 5.5 costs "
                        "five times more above 100,000. Do not repeat your answer: add one sentence, in the user's language, that advises "
                        "/compact or a new chat for the next request.")
    if problems:
        state["blocks"] += 1
    session.save()
    return {"decision": "block", "reason": "Automatic check before finishing:\n- " + "\n- ".join(problems)} if problems else {}


def check_changes(root, state, config):
    head = git(root, "rev-parse", "--verify", "-q", "HEAD").strip()
    if state["base"] and head != state["base"]:
        dates = git(root, "log", "--format=%ct", f"{state['base']}..{head}").split()
        if not dates or min(map(int, dates)) <= state.get("since", 0):  # branch switch, merge, pull: other people's work came in
            state["base"] = head
    before = state["before"]
    folders = [p for paths, _ in groups_of(config.get("tests")) for p in paths if p]  # whatever is there has a test: YAML, JSON, documents
    useful = lambda p: Path(p).suffix.lower() in CODE | CONFIG or Path(p).name in SETUP or any(p.lower().startswith(f) for f in folders)

    def look():
        now = dirty_files(root, state["base"])
        mine = {p for p, h in now.items() if before.get(p) != h and not p.startswith(".github/eco/")}
        code = sorted((p, now[p]) for p in mine if useful(p))
        return mine, code, hashlib.sha256(json.dumps(code).encode()).hexdigest()

    mine, code, mark = look()
    if not code or state.get("checked") == mark:
        return []
    state["checked"] = mark
    problems = [text for _, text in static_problems(collect(root, state["base"], mine), before)]
    if config.get("broken"):
        problems.append(f"The settings file .github/eco/config.json cannot be read ({config['broken']}), so NO test ran. Tell the user. "
                        "In JSON, write folders with / and never with a single backslash.")
    try:
        failure = run_tests(root, config, state, mine)
        state["checked"] = look()[2]  # the tests may write files: that is not a new change of the agent
    except Exception as exc:  # keep the other findings
        failure = "", f"The automatic tests could not start ({type(exc).__name__}: {exc}). Tell the user to check .github/eco/config.json."
    return problems + ([failure[1]] if failure else [])


if __name__ == "__main__":
    answer = {}
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace") or "{}")
        answer = {"start": start, "stop": stop}[sys.argv[1]](payload)
    except Exception as exc:  # a broken check must never lock the user out of Copilot
        print(f"eco: check skipped ({type(exc).__name__}: {exc})", file=sys.stderr)
    print(json.dumps(answer))
