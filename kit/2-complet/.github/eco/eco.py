"""Copilot hooks: automatic checks that cost no model tokens.

  eco.py start     sessionStart   remember the state of the project
  eco.py guard     preToolUse     stop a few destructive commands
  eco.py after     postToolUse    shorten a long command output, note the files it changed
  eco.py stop      agentStop      run the tests and look for common mistakes
  eco.py reviewed  subagentStop   note that the Verifier has run
  eco.py stats     (by hand)      count what each check caught, from the local journal

A safety net against accidents, not a security boundary. Any internal error lets the work go on.
"""
import calendar
import hashlib
import json
import os
import posixpath
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".html", ".css", ".sql", ".java", ".cs", ".go", ".rb",
        ".php", ".c", ".cpp", ".h", ".rs", ".vue", ".sh", ".ps1", ".kt", ".swift", ".cshtml", ".razor", ".vb", ".fs", ".xaml",
        ".csproj", ".vbproj", ".fsproj", ".props", ".targets", ".bicep", ".tf", ".jinja", ".j2", ".scss", ".less"}
MAX_BLOCKS = 3


# ---------------------------------------------------------------- journal

def journal_path():
    return Path.home() / ".eco-copilot" / "journal.csv"


def record(event, *kinds):
    """Append day, hashed project, and what a check did. No code, file name, person, or request. Never fails."""
    try:
        if load_config().get("journal", True) is False or event.get("sessionId") == "eco-check":
            return
        file = journal_path()
        file.parent.mkdir(parents=True, exist_ok=True)
        project = hashlib.sha256(str(event.get("cwd") or "").encode("utf-8", "replace")).hexdigest()[:8]
        with open(file, "a", encoding="utf-8", newline="") as log:
            log.write("".join(f"{time.strftime('%Y-%m-%d')},{project},{kind}\n" for kind in kinds))
    except Exception as exc:
        print(f"eco: journal skipped ({exc})", file=sys.stderr)


LABELS = {
    "changed": "Changements termines par l'agent", "blocked": "Commandes ou fichiers bloques", "secret": "Secrets reperes",
    "conflict": "Marqueurs de conflit", "tests_removed": "Tests supprimes", "test_skipped": "Tests desactives",
    "package": "Nouveaux paquets a verifier", "shortened": "Sorties de commandes raccourcies", "tests_failed": "Suite de tests en echec", "tests_not_run": "Suite impossible a lancer, ou partie sans test", "config": "Reglages illisibles",
    "review_sensitive": "Relectures : fichier sensible", "review_size": "Relectures : gros changement",
    "review_sample": "Relectures : tirage au hasard", "verdict_pass": "Verdict : accepte", "verdict_fail": "Verdict : refuse",
    "verdict_unknown": "Verdict : incertain ou illisible", "long_chat": "Conversations longues signalees"}


def stats():
    try:
        rows = [x.split(",") for x in journal_path().read_text(encoding="utf-8", errors="replace").splitlines()]
    except OSError:
        return print(f"Pas encore de journal ({journal_path()}).")
    rows = [r for r in rows if len(r) == 3]
    if not rows:
        return print("Le journal est vide.")
    print(f"Du {min(r[0] for r in rows)} au {max(r[0] for r in rows)}, {len({r[1] for r in rows})} projet(s)\n")
    for kind, label in LABELS.items():
        print(f"{sum(r[2] == kind for r in rows):>5}  {label}")
    saved = sum(int(r[2][6:-1]) for r in rows if re.match(r"saved_\d+k$", r[2]))
    print(f"\nTexte epargne au modele : environ {saved} 000 caracteres, soit {saved // 4} 000 tokens a chaque relecture." if saved else "")
    print("Une ligne a zero apres deux mois d'usage reel : candidate a la suppression.")


# ---------------------------------------------------------------- guard

WRAPPERS = {"sudo", "command", "env", "nohup", "time", "&"}
REMOVERS = {"rm", "del", "erase", "rd", "rmdir", "ri", "remove-item"}
LISTERS = {"ls", "dir", "gci", "get-childitem"}
FETCHERS = {"curl", "wget", "iwr", "irm", "invoke-webrequest", "invoke-restmethod"}
RUNNERS = {"sh", "bash", "zsh", "iex", "invoke-expression", "pwsh", "powershell", "cmd"}
DATABASES = {"sqlite3", "psql", "mysql", "mariadb", "sqlcmd", "duckdb"}
WRITERS = {"set-content", "add-content", "out-file", "tee", "tee-object"}
COPIERS = {"cp", "copy", "copy-item", "mv", "move", "move-item"}
BROAD = re.compile(r"^(?:|\.|(?:\.\./?)+|~|\$\{?home\}?|\$env:userprofile|%userprofile%|\.git|[a-z]:|[a-z]:/users(?:/[^/]+)?"
                   r"|/(?:home|users|usr|etc|var|bin|opt|root|mnt|c)(?:/[^/]+)?)$")


def split_commands(text):
    """Split a shell line into (tokens, piped_from_previous), respecting quotes."""
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", r"\3", text, flags=re.S | re.M)
    text = re.sub(r"`\r?\n", " ", text)  # PowerShell line continuation
    text = re.sub(r"@(['\"])\r?\n.*?^\1@", "''", text, flags=re.S | re.M)  # PowerShell here-strings
    commands, tokens, word, quote, piped, started = [], [], "", "", False, False

    def end_word():
        nonlocal word, started
        if started:
            tokens.append(word)
        word, started = "", False

    def end_command(pipe):
        nonlocal tokens, piped
        end_word()
        if tokens:
            commands.append((tokens, piped))
        tokens, piped = [], pipe

    i = 0
    while i < len(text):
        char, after = text[i], text[i + 1:i + 2]
        if quote:
            if char == quote:
                quote = ""
            elif char == "\\" and quote == '"' and after == '"':
                word += after
                i += 1
            else:
                word += char
        elif char in "'\"":
            quote, started = char, True
        elif char == "\\" and after in (" ", "\n") and after and not word.endswith(":"):
            word, started = word + (" " if after == " " else ""), True
            i += 1
        elif char == ">":
            end_word()
            if tokens and tokens[-1].isdigit():
                tokens.pop()
            tokens.append(">")
            i += after == ">"
        elif char == "|":
            end_command(after != "|")
            i += after == "|"
        elif char in ";\n" or char == "&" and (tokens or word):
            end_command(False)
            i += char == "&" and after == "&"
        elif char == "{" and not word or char == "}" and "{" not in word:
            end_command(False)
        elif char.isspace() or char in "()":
            end_word()
        else:
            word, started = word + char, True
        i += 1
    end_command(False)
    return commands


def program(tokens):
    """Return (name, arguments) without sudo, variables, path, or .exe."""
    tokens = list(tokens)
    while tokens and (tokens[0].lower() in WRAPPERS or re.match(r"^\w+=", tokens[0])):
        tokens.pop(0)
    if not tokens:
        return "", []
    name = re.split(r"[\\/]", tokens[0])[-1].lower()
    return re.sub(r"\.(?:exe|cmd)$", "", name), tokens[1:]


def is_broad(target):
    path = target.lower().replace("\\", "/")
    path = re.sub(r"/\*$|^\*$|/\.$", "", path)
    path = re.sub(r"^(?:\./)+", "", path)
    return bool(BROAD.match(path.rstrip("/") if path != "/" else ""))


def option(args, names):
    """Value of a PowerShell-style option, or None."""
    return next((args[i + 1] for i, a in enumerate(args[:-1]) if a.lower() in names), None)


def written_paths(name, args):
    paths = [args[i + 1] for i, a in enumerate(args[:-1]) if a == ">"]
    plain = [a for i, a in enumerate(args) if not a.startswith("-") and a != ">" and args[i - 1:i] != [">"]]
    if name in WRITERS:
        paths += [option(args, {"-path", "-filepath", "-literalpath"}) or (plain or [""])[0]]
    elif name in COPIERS and len(plain) > 1:
        source, target = plain[0], option(args, {"-destination"}) or plain[-1]
        if not source.endswith((".example", ".sample", ".template")):
            paths += [target]
    return [p for p in paths if p]


def check_remove(name, args, previous):
    slash = name in {"del", "erase", "rd", "rmdir"}
    flags = [a.lower() for a in args if a.startswith("-") or slash and re.match(r"^/[a-z]$", a, re.I)]
    targets = [a for a in args if a.lower() not in flags and a != "--"]
    recursive = any(f in {"/s", "--recursive"} or re.match(r"^-(?:rec\w*|r)$", f)
                    or re.match(r"^-[a-z]{1,4}$", f) and "r" in f and f not in {"-fo", "-for", "-forc"} for f in flags)
    filters = {"-filter", "-include"}
    if not recursive or filters & {a.lower() for a in args + (previous[1] if previous and previous[0] in LISTERS else [])}:
        return None
    if previous and previous[0] in LISTERS and not targets:
        listed = [a for a in previous[1] if not a.startswith("-")]
        targets = listed or ["."]
    return "recursive delete of a whole folder tree" if any(map(is_broad, targets)) else None


def check_git(args):
    args = list(args)
    while args and args[0].startswith("-"):
        args = args[2:] if args[0] in {"-C", "-c", "--git-dir", "--work-tree"} else args[1:]
    if not args:
        return None
    action, rest = args[0].lower(), args[1:]
    long = {a.split("=")[0] for a in rest if a.startswith("--")}
    short = [a[1:] for a in rest if re.match(r"^-[A-Za-z]+$", a)]
    has = lambda letter: any(letter in s.split("m")[0] for s in short)
    names = [a for a in rest if not a.startswith("-")]
    if action == "push" and ("--force" in long or has("f") or any(n.startswith("+") for n in names)):
        return "git push --force"
    if action == "reset" and "--hard" in long:
        return "git reset --hard discards uncommitted work"
    if action == "clean" and ("--force" in long or has("f")) and not ("--dry-run" in long or has("n") or has("X") or names):
        return "git clean -f deletes untracked files"
    if action in {"checkout", "switch"} and ("--force" in long or "--discard-changes" in long or has("f")):
        return "this discards uncommitted work"
    if action in {"checkout", "restore"} and any(n in {".", ":/", "*"} or n.endswith("/") for n in names) \
            and not long & {"--ours", "--theirs"} and not ("--staged" in long and "--worktree" not in long):
        return "this discards all uncommitted work"
    if action == "stash" and names[:1] in (["clear"], ["drop"]):
        return "this deletes saved work"
    if "--no-verify" in long and action in {"commit", "push"} or action == "commit" and has("n"):
        return "this skips the project's own checks"
    return None


AZ_LOCAL = {"bicep", "login", "logout", "account", "config", "extension", "version", "find", "upgrade", "repos", "boards", "feedback"}
AZ_READ = re.compile(r"(?:list|show|get|check)(?:-.*)?|what-if.*|validate|tail|exists|query|wait|download|browse")
AZ_SECRET = re.compile(r"\b(?:secret (?:show|download|list-versions)|keys? (?:list|show)|list-?keys|admin-key show|query-key list|get-access-token"
                       r"|show-connection-string|list-connection-strings?|connection-string (?:list|show)|appsettings list|settings list"
                       r"|list-publishing-\w+|credentials? (?:show|list)|create-for-rbac|generate-sas)\b")
VALUED = {"-n", "--namespace", "--context", "--kube-context", "--kubeconfig", "--cluster", "-e", "--environment", "-c", "--cwd", "--user", "-s"}


def check_cloud(name, args):
    """Commands that change what runs in the cloud, or print a secret. They stay in the user's hands."""
    low = [a.lower() for a in args]
    if {"--help", "-h"} & set(low) or any(a.startswith("--dry-run") for a in low):
        return None
    changes, secret = "changing what runs in the cloud", "this prints a secret in the conversation"
    if name == "az":
        words = []
        for a in low:
            if a.startswith("-"):
                break
            words.append(a)
        if AZ_SECRET.search(" ".join(words)):
            return secret
        if not words or words[0] in AZ_LOCAL and "delete" not in words:
            return None
        if words[0] == "rest":
            method = next((low[i + 1] for i, a in enumerate(low[:-1]) if a in {"--method", "-m"}), "get")
            return None if method == "get" else changes
        return None if AZ_READ.fullmatch(words[-1]) else changes
    words, skip = [], False
    for a in low:
        if skip or a.startswith("-"):
            skip = not skip and a in VALUED
            continue
        words.append(a)
    first, second = (words + ["", ""])[:2]
    if name == "azd":
        return changes if first in {"up", "deploy", "provision", "down"} else secret if first == "env" and second.startswith("get-value") else None
    if name == "func":
        return changes if "publish" in words else None
    if name in {"terraform", "tofu"}:
        return changes if first in {"apply", "destroy", "import", "taint"} or first == "state" and second in {"rm", "mv", "push"} \
            or first == "workspace" and second == "delete" else None
    if name == "kubectl":
        if first in {"get", "describe"} and re.match(r"secrets?(?:/|$)", second) and any(a.startswith(("-o", "--output")) for a in low):
            return secret
        return changes if first in {"delete", "apply", "create", "replace", "patch", "scale", "edit", "drain", "cordon", "set", "autoscale"} \
            or first == "rollout" and second in {"restart", "undo"} else None
    if name == "helm":
        return changes if first in {"uninstall", "upgrade", "install", "rollback", "delete"} else None
    if name == "dotnet" and (words[:3] == ["ef", "database", "drop"] or words[:2] == ["nuget", "push"]):
        return "deleting a database or publishing a package"
    return None


def check_command(text, protected, depth=0):
    previous = None
    for tokens, piped in split_commands(text):
        name, args = program(tokens)
        why = None
        source = previous if piped else None
        if name in REMOVERS:
            why = check_remove(name, args, source)
            for target in args:
                if not why and not target.startswith("-") and (is_protected(target, protected)
                                                              or target.replace("\\", "/").strip("./").lower() == "github"):
                    why = f"{target} is protected"
        elif name == "git":
            why = check_git(args)
        elif name in {"az", "azd", "func", "terraform", "tofu", "kubectl", "helm", "dotnet"} and load_config().get("block_cloud_changes", True):
            why = check_cloud(name, args)
        elif name in DATABASES:
            sql = " ".join(args)
            if re.search(r"\bdrop\s+(?:table|database|schema)\s+(?:if\s+exists\s+)?(?!#|\w*te?mp)", sql, re.I) or \
                    re.search(r"\bdelete\s+from\s+(?!#|\w*te?mp)[^\s;]+\s*(?:;|$)", sql, re.I):
                why = "deleting a table or all of its rows"
        if source and source[0] in FETCHERS and (name in RUNNERS or name.startswith("python") and args[:1] in ([], ["-"])) \
                or name in {"iex", "invoke-expression"} and any(re.search(r"\b(?:iwr|irm|invoke-web|invoke-rest|downloadstring)", a, re.I) for a in args):
            why = "running a script straight from the network"
        written = written_paths(name, args)
        for path in written:
            if is_protected(path, protected):
                why = f"{path} is protected"
        if why:
            return why
        if name in RUNNERS and depth < 2:
            for i, arg in enumerate(args[:-1]):
                if re.match(r"^(?:-(?:\w*c|command)|/c)$", arg, re.I):
                    inner = check_command(" ".join(args[i + 1:]), protected, depth + 1)
                    if inner:
                        return inner
        previous = (name, args)
    return None


def is_protected(path, protected):
    path = posixpath.normpath("/" + path.strip().replace("\\", "/").lower())
    name = path.rsplit("/", 1)[-1]
    for item in map(str.lower, protected):
        if item.endswith("/"):
            if "/" + item.strip("/") + "/" in path + "/":
                return True
        elif item.startswith("*"):
            if name.endswith(item[1:]):
                return True
        elif name == item or name.startswith(item + ".") and not name.endswith((".example", ".sample", ".template")):
            return True
    return False


def tool_args(event):
    args = next((event[k] for k in ("toolArgs", "tool_input", "toolInput") if event.get(k) is not None), None)
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {"command": args, "patch": args}
    return args if isinstance(args, dict) else {}


def guard(event):
    calls = event.get("toolCalls")
    if isinstance(calls, list) and not (event.get("toolName") or event.get("tool_name")):  # several actions in one event
        answers = [guard({**event, "toolCalls": None, "toolName": c.get("name"), "toolArgs": c.get("args")}) for c in calls if isinstance(c, dict)]
        return next((a for a in answers if a), {})
    tool = str(event.get("toolName") or event.get("tool_name") or "").lower()
    args = tool_args(event)
    protected = load_config().get("protected_paths", [])
    why, touched = None, []
    if tool in {"bash", "powershell", "shell", "execute"}:
        command = str(args.get("command") or args.get("script") or "")
        why = check_command(command, protected)
        for tokens, _ in split_commands(command):
            name, rest = program(tokens)
            touched += written_paths(name, rest)
            if name in {"npm", "pnpm", "yarn"} and rest[:1] and rest[0] in {"install", "i", "add"} and len(rest) > 1:
                touched.append("package.json")
    elif tool in {"edit", "create", "write", "multiedit", "str_replace_editor", "apply_patch"} and args.get("command") != "view":
        paths = [str(args[k]) for k in ("path", "file_path", "filePath") if args.get(k)]
        for value in args.values():
            if isinstance(value, str) and "*** " in value:
                paths += re.findall(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$", value, re.M)
        why = next((f"{p} is protected" for p in paths if is_protected(p, protected)), None)
        touched = paths or ["?"]  # "?": an edit whose path could not be read, so check every changed file
    if not why:
        session = Session(event)
        if touched:
            session.touch(touched)
        if tool in {"bash", "powershell", "shell", "execute"} and session.root:
            snapshot_file(session, command).write_text(json.dumps(snapshot(session.root)), encoding="utf-8")
        return {}
    record(event, "blocked")
    return {"permissionDecision": "deny", "permissionDecisionReason":
            f"Blocked: {why}. Do not look for another way. Tell the user what is needed so they can do it themselves."}


# ---------------------------------------------------------------- project state

DEFAULT_PROTECTED = [".env", ".github/eco/", ".github/hooks/", ".github/agents/", "local.settings.json", "*.pfx", "*.tfstate"]


def load_config():
    """Settings. A broken file gives safe defaults and says so under "broken"."""
    try:
        config = json.loads((HERE / "config.json").read_text(encoding="utf-8-sig"))
        if isinstance(config, dict):
            return config
        raise ValueError("an object is expected")
    except (OSError, ValueError) as exc:
        print(f"eco: config.json ignored ({exc})", file=sys.stderr)
        return {"protected_paths": DEFAULT_PROTECTED, "broken": str(exc)}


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
        top = git(self.here, "rev-parse", "--show-toplevel").strip()
        self.root = Path(top) if top else None
        key = str(event.get("sessionId") or event.get("session_id") or "") + top
        self.file = Path(tempfile.gettempdir()) / f"eco-{hashlib.sha256(key.encode('utf-8', 'replace')).hexdigest()[:20]}.json"
        try:
            self.data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def touch(self, paths):
        if self.root:
            with open(self.file.with_suffix(".touched"), "a", encoding="utf-8") as log:
                log.write("".join(json.dumps(str(p) if p == "?" else str((self.here / p.strip()).resolve())) + "\n" for p in paths))

    def touched(self):
        """Paths edited by the agent, relative to the project. None means unknown: consider every file."""
        try:
            lines = [json.loads(x) for x in self.file.with_suffix(".touched").read_text(encoding="utf-8").splitlines()]
        except (OSError, ValueError):
            return set()
        if "?" in lines:
            return None
        root = os.path.normcase(str(self.root.resolve())) + os.sep
        return {os.path.normcase(x)[len(root):].replace("\\", "/") for x in lines if os.path.normcase(x).startswith(root)}

    def save(self):
        partial = self.file.with_suffix(f".{os.getpid()}.tmp")
        partial.write_text(json.dumps(self.data), encoding="utf-8")
        os.replace(partial, self.file)


def start(event):
    session = Session(event)
    purge(output_folder(session))
    if session.root and "base" not in session.data:
        base = git(session.root, "rev-parse", "--verify", "-q", "HEAD").strip()
        session.data = {"base": base, "before": dirty_files(session.root, base), "setup": test_setup(session.root)}
        session.save()
    return {}


# ---------------------------------------------------------------- after a command

READERS = {"cat", "type", "gc", "get-content", "more", "less", "head", "tail", "sed", "awk", "jq", "diff", "fc", "compare-object"}
MOVES = {"merge", "rebase", "pull", "stash", "reset", "restore", "cherry-pick", "revert", "am", "apply"}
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


def output_folder(session):
    if session.root:
        return Path(git(session.root, "rev-parse", "--absolute-git-dir").strip()) / "eco-output"
    return Path.home() / ".eco-copilot" / "output"


def purge(folder, days=1):
    for old in folder.glob("*.txt") if folder.is_dir() else ():
        if time.time() - old.stat().st_mtime > days * 86400:
            old.unlink()


def save_output(session, text):
    """Keep the full text for this user only, with known kinds of secrets masked."""
    folder = output_folder(session)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    purge(folder)
    path = folder / f"{hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()[:12]}.txt"
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8", errors="replace") as file:
        file.write("\n".join("[line with a secret masked]" if CONNECTION.search(x[:2000]) else x for x in SECRET.sub("[secret masked]", text).split("\n")))
    return path


def after(event):
    """Runs after a successful shell command."""
    answer, session = shell_result(event), Session(event)
    try:  # undocumented, but sent by Copilot (seen in VS Code 1.151): the exact size of the conversation
        size = float(event["toolResult"]["toolTelemetry"]["metrics"]["context_current_tokens"])
        limit = float(load_config().get("long_chat_tokens", 80000) or 0)
    except (KeyError, TypeError, ValueError):
        return answer
    if 0 < limit <= size and not session.data.get("long_chat"):
        session.data["long_chat"] = True
        session.save()
        record(event, "long_chat")
        answer["additionalContext"] = (
            f"This conversation now holds about {size / 1000:.0f},000 tokens, sent again at each step. Some models cost several times more above "
            "100,000. Finish the current request normally. In your final answer, add one line: advise the user to type /compact, or to start a "
            "new chat for the next request.")
    return answer


def shell_result(event):
    args = tool_args(event)
    command = str(args.get("command") or args.get("script") or "")
    commands = [(*program(t), piped) for t, piped in split_commands(command)]
    session = Session(event)
    if session.root:
        note_changed_files(session, command, commands)
    result = event.get("toolResult") or event.get("tool_result") or {}
    text = result.get("textResultForLlm") or result.get("text_result_for_llm") if isinstance(result, dict) else None
    limit = int(load_config().get("max_output_characters", 8000) or 0)
    if not isinstance(text, str) or limit <= 0 or len(text) <= 1500:
        return {}
    if any(not piped and (n in READERS or n == "git" and {"diff", "show", "log", "blame"} & set(a)) for n, a, piped in commands):
        limit *= 5  # the agent asked for this exact text: only stop what is out of proportion
        short, dropped = text, False
    else:
        short, dropped = tidy(text)
    if len(short) > limit:
        short, full = shorten(short, limit), save_output(session, text)
        lines = text.count("\n") + 1
        short = (f"[Output shortened from {lines} lines. Full text in {full}]\n{short}\n"
                 f"[INCOMPLETE: the lines cut above may hold the real cause or an odd value among normal lines. Before you conclude, "
                 f"search {full} for the names, files, and values that matter here (search, do not read it all). "
                 "Skip this only if the visible lines fully prove your answer. Do not run the command again.]")
    elif len(short) > len(text) * 0.9:
        return {}
    elif dropped:
        short += f"\n[Repeated lines and progress steps removed. Full text in {save_output(session, text)}]"
    if len(short) > len(text) * 0.9:
        return {}
    record(event, "shortened", f"saved_{(len(text) - len(short)) // 1000}k")
    return {"modifiedResult": {"resultType": "success", "textResultForLlm": short}}


def snapshot(root):
    """Commit and state of every file that differs from it. Taken before a shell command, compared after."""
    files = {}
    for line in git(root, "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames").split("\0"):
        if len(line) > 3:
            try:
                info = (root / line[3:]).stat()
                files[line[3:]] = [info.st_mtime_ns, info.st_size]
            except OSError:
                files[line[3:]] = None
    return {"head": git(root, "rev-parse", "--verify", "-q", "HEAD").strip(), "files": files}


def snapshot_file(session, command):
    return session.file.with_suffix(f".{hashlib.sha256(command.encode('utf-8', 'replace')).hexdigest()[:12]}.before")


def note_changed_files(session, command, commands):
    """A script or `sed -i` can change files without an edit tool: compare with the snapshot taken before."""
    path = snapshot_file(session, command)
    try:
        before = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
    except (OSError, ValueError):
        return
    actions = {a for n, args, _ in commands if n == "git" for a in args}
    if MOVES & actions:
        return  # these bring in other people's changes
    now = snapshot(session.root)
    changed = [p for p, state in now["files"].items() if p not in before["files"] or before["files"][p] != state]
    if "commit" in actions and before["head"] and now["head"] != before["head"] and not {"checkout", "switch"} & actions:
        changed += git(session.root, "diff", "--name-only", "--no-renames", before["head"], now["head"]).splitlines()
    names = {"package.json", "pyproject.toml"}
    changed = [str(session.root / p) for p in changed if Path(p).suffix.lower() in CODE or Path(p).name.lower() in names
               or Path(p).name.lower().startswith("requirements")]
    if changed:
        session.touch(changed)


# ---------------------------------------------------------------- checks before finishing

SECRET = re.compile(
    r"\b[A-Za-z0-9_~.-]{3}\dQ~[A-Za-z0-9_~.-]{31,34}|\bSharedAccessKey=[A-Za-z0-9+/=]{30,}|[?&]sig=[A-Za-z0-9%]{40,}|"
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{36,}\b"
    r"|\bgithub_pat_\w{40,}\b|\bsk-[A-Za-z0-9_-]{32,}\b|\bxox[bpars]-[A-Za-z0-9-]{20,}|\bAccountKey=[A-Za-z0-9+/=]{40,}")
FAKE = r"(?![{$<*%#(]|__|(?:your\w*|example\w*|change\w*|postgres|password|secret|admin|root|test\w*|x+|\.+)(?:[;\"'\s@]|$))"
CONNECTION = re.compile(r"^(?=.*\b(?:server|data source|host)\s*=).*\b(?:password|pwd)\s*=\s*[\"']?" + FAKE + r"[^;\"'\s]{8,}"
                        r"|\b(?:postgres(?:ql)?|mysql|mariadb|mssql|mongodb|rediss?|amqps?)(?:\+\w+)?://[^\s:/@]*:" + FAKE + r"[^\s:/@]{6,}@(?!localhost|127\.)", re.I)
SKIP = re.compile(r"@(?:pytest\.mark\.)?(?:skip|xfail)\b|pytest\.skip\(|\b(?:it|test|describe)\.(?:skip|only)\("
                  r"|@Disabled\b|@Ignore\b|\bSkip\s*=\s*\"|\[Ignore\b|Assert\.(?:Inconclusive|Ignore)\(")
TEST_DEF = re.compile(r"^\s*(?:async\s+)?def (test_\w+)|\b(?:it|test)\(\s*['\"`](.+?)['\"`]"
                      r"|^\s*public\s+(?:async\s+)?(?:Task|void|ValueTask)\s+(?!Dispose|Initialize|Set[Uu]p|TearDown|Cleanup)(\w+)\s*\(")
TEST_FILE = re.compile(r"(^|/)([\w.-]*(\b[Tt]|T)ests?|specs?|__tests__)/|(^|/)test_|[._](test|spec)\.|Tests?\.\w+$")


def declared(path, text):
    """Names of the packages declared in a dependency file."""
    name = Path(path).name.lower()
    clean = lambda spec: re.split(r"[\s<>=!~;\[@(]", spec.strip(), maxsplit=1)[0].lower().replace("_", "-")
    if name == "package.json":
        try:
            data = json.loads(text or "{}")
            groups = [data.get(k) for k in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")]
            return {n for g in groups if isinstance(g, dict) for n in g}
        except (ValueError, AttributeError):
            return set()
    if re.match(r"requirements.*\.(txt|in)$", name):
        return {clean(x) for x in text.splitlines() if re.match(r"\s*[A-Za-z0-9]", x)}
    if name.endswith((".csproj", ".fsproj", ".vbproj", ".props", ".targets")):
        return {n.lower() for n in re.findall(r"<Package(?:Reference|Version)\b[^>]*?\bInclude\s*=\s*\"([^\"$]+)\"", text)}
    if name == "packages.config":
        return {n.lower() for n in re.findall(r"<package\b[^>]*?\bid\s*=\s*\"([^\"]+)\"", text)}
    if name == "pyproject.toml":
        try:
            import tomllib
            project = tomllib.loads(text).get("project", {})
            return {clean(x) for g in [project.get("dependencies", []), *project.get("optional-dependencies", {}).values()] for x in g}
        except (ImportError, ValueError, AttributeError, TypeError):
            return set()
    return set()


def new_packages(root, base, paths):
    found = set()
    for path in paths:
        now = declared(path, read_text(root / path))
        if now:
            found |= now - declared(path, git(root, "show", f"{base}:{path}") if base else "")
    return sorted(found)


def static_problems(changes, before):
    problems = []
    for path, (added, _) in changes.items():
        if any(SECRET.search(line) or CONNECTION.search(line) for line in added):
            problems.append(("secret", f"{path} seems to contain a secret or private key. If you put it there, remove it and read it from the environment. If the user did, warn them."))
        if any(re.match(r"^(?:<{7} |>{7} )", line) for line in added):
            problems.append(("conflict", f"{path} still has merge conflict markers."))
    # Files the user had already changed before the session are not the agent's to answer for.
    tests = {p: c for p, c in changes.items() if TEST_FILE.search(p) and p not in before}

    def names(side):
        found = set()
        for change in tests.values():
            for i, line in enumerate(change[side]):
                m = TEST_DEF.search(line)
                if m and (not m.group(3) or any(re.search(r"\[(?:\w+\.)*(?:Fact|Theory|Test\w*|DataTestMethod)\b", x) for x in change[side][max(0, i - 4):i + 1])):
                    found.add(m.group(1) or m.group(2) or m.group(3))
        return found

    lost = names(1) - names(0)
    if lost and len(names(0) - names(1)) < len(lost):
        problems.append(("tests_removed", "These tests are gone: " + ", ".join(sorted(lost)[:5])
                        + ". If you removed them, restore them or tell the user why they are obsolete. If the user did, leave them."))
    if any(SKIP.search(line) for a, _ in tests.values() for line in a):
        problems.append(("test_skipped", "A test was skipped or isolated. If you did it, make it run or tell the user why it cannot."))
    return problems


def execute(command, root, limit):
    """Run a command and everything it starts. Return (exit code or None on timeout, output)."""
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
    if uncovered and not state.get("told_uncovered"):
        state["told_uncovered"] = True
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


def path_words(path):
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", path)
    return {w.lower().rstrip("s") for w in re.split(r"[^A-Za-z0-9]+", spaced)}


def sampled(mark, percent):
    """Pick about `percent` % of the changes. Same change, same answer."""
    try:
        return int(hashlib.sha256(mark.encode()).hexdigest()[:8], 16) % 100 < float(percent)
    except (TypeError, ValueError):
        return False


def review_reason(changes, config, reviewed):
    code = {p: c for p, c in changes.items() if Path(p).suffix.lower() in CODE and not TEST_FILE.search(p)}
    words = {w.lower().rstrip("s") for w in config.get("review_words", [])}
    limit = config.get("review_min_changed_lines", 80)
    sensitive = sorted(p for p, c in code.items() if path_words(p) & words and any(line.strip() for side in c for line in side))
    size = sum(len(a) + len(r) for a, r in code.values())
    if set(sensitive) - set(reviewed.get("files", [])):
        return f"it touches sensitive files ({', '.join(sensitive[:3])})", sensitive, size
    if size >= reviewed.get("size", 0) + limit:
        return f"it changes {size} lines", sensitive, size
    return None, sensitive, size


def verifier_running(event):
    """Copilot may run the Verifier in the background: the main agent then stops before the verdict, and is called again when it comes."""
    try:
        path = Path(event["transcriptPath"])
        with open(path, "rb") as file:
            file.seek(max(0, path.stat().st_size - 4_000_000))
            lines = file.read().decode("utf-8", "replace").splitlines()
    except (KeyError, TypeError, ValueError, OSError):
        return False
    running = {}
    for line in lines:
        if '"subagent.' not in line[:4000]:
            continue
        try:
            item = json.loads(line)
            kind, data = item["type"], item["data"]
            if kind == "subagent.started" and "verifier" in f"{data.get('agentName')} {data.get('agentDisplayName')}".lower():
                running[data["toolCallId"]] = item.get("timestamp", "")
            elif kind in ("subagent.completed", "subagent.failed"):
                running.pop(data.get("toolCallId"), None)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return any(age(start) < 900 for start in running.values())


def age(stamp):
    """Seconds since an ISO date in UTC. Unreadable: very old."""
    try:
        return time.time() - calendar.timegm(time.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return 1e9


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
    early = state.pop("early", False)  # a verdict nobody asked for only counts for the change that ends here
    touched = session.touched()
    busy = any((root / git(root, "rev-parse", "--git-path", n).strip()).exists() for n in ("MERGE_HEAD", "rebase-merge", "rebase-apply"))
    if touched == set() or busy or state["blocks"] >= MAX_BLOCKS:
        session.save()
        return {}
    head = git(root, "rev-parse", "--verify", "-q", "HEAD").strip()
    if state["base"] and head != state["base"]:  # after a rebase or a branch switch, restart from the common point
        state["base"] = git(root, "merge-base", state["base"], head).strip() or head
    before = state["before"]
    now = dirty_files(root, state["base"])
    mine = {p for p, h in now.items() if before.get(p) != h and not p.startswith(".github/eco/")
            and (touched is None or os.path.normcase(p).replace("\\", "/") in touched)}
    if not mine:
        session.save()
        return {}

    changes = collect(root, state["base"], mine)
    mark = hashlib.sha256(json.dumps(sorted((p, now[p]) for p in mine)).encode()).hexdigest()
    reason = None
    if state.get("checked") != mark:
        problems = static_problems(changes, before)
        if config.get("broken"):
            problems.append(("config", f"The settings file .github/eco/config.json cannot be read ({config['broken']}), so NO test ran. Tell the user. "
                             "In JSON, write folders with / and never with a single backslash."))
        packages = new_packages(root, state["base"], [p for p in mine if p not in before])
        if set(packages) - set(state.get("packages", [])):
            state["packages"] = packages
            problems.append(("package", "New dependencies: " + ", ".join(packages[:8]) + ". AI models sometimes invent package names, and "
                            "attackers publish them. Check on the official registry that each one exists, is the well-known package "
                            "you meant, and is really needed. Then tell the user which ones you added and why."))
        if any(Path(p).suffix.lower() in CODE for p in mine):
            try:
                failure = run_tests(root, config, state, mine)
            except Exception as exc:  # keep the other findings
                failure = "tests_not_run", f"The automatic tests could not start ({type(exc).__name__}: {exc}). Tell the user to check .github/eco/config.json."
            if failure:
                problems.append(failure)
        state["checked"] = mark
        if problems:
            record(event, *(kind for kind, _ in problems))
            reason = "Automatic check before finishing:\n- " + "\n- ".join(text for _, text in problems)
    if not reason:
        why, sensitive, size = review_reason(changes, config, state.get("reviewed", {}))
        done, kind = {"files": sensitive, "size": size}, "review_sensitive" if why and why.startswith("it touches") else "review_size"
        if not state.get("counted"):  # once per session, so that a long session weighs as much as a short one
            state["counted"] = True
            record(event, "changed")
        if size and not state.get("drawn"):
            state["drawn"] = True
            if not why and not state.get("reviewed") and not early and sampled(str(session.file.name) + mark, config.get("review_sample_percent", 10)):
                why, kind = "it was picked at random, to check small changes too", "review_sample"
        if why and early:
            state["reviewed"], why = done, None
        if why and state.get("pending_mark") == mark and verifier_running(event):
            why = None  # already asked for exactly this change, and under way
            if not state.get("waited"):
                state["waited"] = True
                reason = ("The Verifier is still running. Wait for its answer (for example with read_agent) and handle it as asked before you finish. "
                          "Do not start a second one.")
        if why:
            record(event, kind)
            state["asked"] = state.get("asked", 0) + 1 if state.get("pending") == done and state.get("kind") == kind else 1
            state["kind"] = kind
            state["pending"] = done
            state["pending_mark"], state["waited"] = mark, False
            if state["asked"] >= 2:  # do not insist: consider these files settled, but watch for new ones
                state.update(reviewed=done, asked=0)
            since = f" since commit {state['base'][:12]}" if state["base"] else ""
            reason = (f"This change needs an independent review because {why}. Run the Verifier subagent and wait for its answer (sync, not in the background). Give it only the "
                      f"user's original request, word for word, and the changed files: {', '.join(sorted(mine)[:15])}{since}. Do not give it "
                      "your explanation or your opinion. Reproduce each MUST FIX defect yourself, fix the real ones with the smallest edit, without "
                      "redesigning what works, and rerun the tests. Mention the "
                      "MINOR ones without fixing them. Finish with its verdict. If the Verifier cannot start, do not review your own work and "
                      "do not give a verdict: tell the user, in the first line of your answer, that no independent review took place, and why.")
    if reason:
        state["blocks"] += 1
    session.save()
    return {"decision": "block", "reason": reason} if reason else {}


def reviewed(event):
    if "verifier" in f"{event.get('agentName')} {event.get('agent_name')} {event.get('agentDisplayName')}".lower():
        if "response" in event and "VERDICT" not in str(event["response"]):
            return {}  # it crashed or was stopped: not a review
        verdict = re.search(r"VERDICT\W+(\w+)", str(event.get("response") or ""))
        word = verdict.group(1).upper() if verdict else ""
        record(event, "verdict_pass" if word == "PASS" else "verdict_fail" if word == "FAIL" else "verdict_unknown")
        session = Session(event)
        if session.data.get("pending"):
            session.data.update(reviewed=session.data.pop("pending"), asked=0)
        else:
            session.data["early"] = True
        session.save()
    return {}


if __name__ == "__main__":
    if sys.argv[1:] == ["stats"]:
        sys.exit(stats())
    answer = {}
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace") or "{}")
        answer = {"start": start, "guard": guard, "after": after, "stop": stop, "reviewed": reviewed}[sys.argv[1]](payload)
    except Exception as exc:  # a broken check must never lock the user out of Copilot
        print(f"eco: check skipped ({type(exc).__name__}: {exc})", file=sys.stderr)
    print(json.dumps(answer))
