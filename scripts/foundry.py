#!/usr/bin/env python3
"""Foundry's hooks. Standard library only.

Every hook fails open: if anything goes wrong, Claude carries on as if Foundry
weren't installed. Nothing here calls a model or the network.

How "unverified" is decided: the project's code files are snapshotted into a
private git index (never the project's own) at session start, after a passing
test or build, and when the checker agent launches. When Claude finishes, the
current code is compared with the last snapshot.
"""
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SMALL_LINES = 10    # changes below this are left alone
LARGE_LINES = 150   # changes this big need the checker, not just passing tests
LARGE_FILES = 5
STATE_DAYS = 14

CODE_EXTS = {
    ".astro", ".c", ".cc", ".cpp", ".cs", ".css", ".dart", ".go", ".h", ".html",
    ".java", ".js", ".jsx", ".kt", ".m", ".mjs", ".cjs", ".mm", ".php", ".py",
    ".rb", ".rs", ".scss", ".sh", ".sql", ".svelte", ".swift", ".ts", ".tsx", ".vue",
}

# Start of a command, allowing VAR=value prefixes and "git -C path".
START = r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*"
GIT = START + r"git\s+(?:-C\s+\S+\s+)?"
REST = r"[^;&|\n]*"

VERIFY = re.compile(
    START + r"(?:(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:test|build|check|typecheck|type-check)\b"
    r"|(?:(?:npx|bunx|pnpm\s+exec|uv\s+run|poetry\s+run)\s+)?(?:vitest|jest|playwright\s+test|tsc|pytest)\b"
    r"|python3?\s+(?:-m\s+(?:pytest|unittest)|\S*test\S*\.py)\b"
    r"|node\s+(?:--test|\S*test\S*\.m?js)"
    r"|(?:swift|cargo|go)\s+(?:test|build)\b|xcodebuild\b|make\s+(?:test|check|build)\b)"
)
RELEASE = re.compile(
    GIT + r"push\b" + REST + r"(?:--tags|--follow-tags|refs/tags/|\stag\s|\sv?\d+\.\d+(?:\.\d+)?)"
    r"|" + START + r"gh\s+release\s+create\b"
    r"|" + START + r"(?:npm|pnpm|yarn|bun)\s+publish\b"
    r"|" + START + r"(?:npx\s+)?vercel\b" + REST + r"--prod\b"
    r"|" + START + r"(?:npx\s+)?supabase\s+db\s+push\b"
    r"|" + START + r"(?:npx\s+)?prisma\s+migrate\s+deploy\b"
    r"|" + START + r"xcrun\s+altool\b" + REST + r"--upload"
    r"|" + START + r"(?:cargo\s+publish|twine\s+upload)\b"
)
DRY_RUN = re.compile(r"--(?:dry-run|help)\b")
# Commands that bring in code Claude didn't just write.
MOVES = re.compile(GIT + r"(?:pull|merge|rebase|checkout|switch)\b(?!\s+-[bcBC]\b)(?!" + REST + r"\s--\s)")


def data_dir():
    base = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.expanduser("~/.claude/plugins/data/foundry")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def bare(command):
    """Drop heredoc bodies and quoted prose so a commit message can't look like a command."""
    command = re.sub(r"<<-?\s*(['\"]?)(\w+)\1.*?\n\s*\2\b", " ", command, flags=re.S)
    command = command.replace("\\\n", " ")

    def unquote(match):
        text = match.group(0)[1:-1]
        return text if re.fullmatch(r"[\w./@:+-]*", text) else " "

    return re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", unquote, command)


class Session:
    def __init__(self, event):
        start = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
        self.root = Path(start)
        top = self.run("rev-parse", "--show-toplevel")
        self.is_git = bool(top)
        if top:
            self.root = Path(top)
        sid = re.sub(r"[^\w-]", "", str(event.get("session_id", "none"))) or "none"
        self.dir = data_dir() / "sessions" / sid
        self.file = self.dir / "state.json"
        try:
            self.state = json.loads(self.file.read_text())
        except (OSError, ValueError):
            self.state = {}

    def run(self, *args, env=None, data=None):
        done = subprocess.run(
            ["git", "-C", str(self.root), *args], input=data, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
        )
        return done.stdout.decode("utf-8", "surrogateescape").strip() if done.returncode == 0 else ""

    def env(self):
        objects = self.dir / "objects"
        objects.mkdir(parents=True, exist_ok=True)
        real = self.run("rev-parse", "--path-format=absolute", "--git-path", "objects")
        return dict(
            os.environ, GIT_INDEX_FILE=str(self.dir / "index"),
            GIT_OBJECT_DIRECTORY=str(objects), GIT_ALTERNATE_OBJECT_DIRECTORIES=real,
        )

    def snapshot(self):
        """Return a git tree id for the code as it is on disk now."""
        env = self.env()
        index = self.dir / "index"
        if not index.exists():
            real = self.run("rev-parse", "--path-format=absolute", "--git-path", "index")
            if real and Path(real).exists():
                index.write_bytes(Path(real).read_bytes())
        listed = self.run("ls-files", "-z", "-m", "-o", "-d", "--exclude-standard", env=env)
        paths = {p for p in listed.split("\0") if Path(p).suffix.lower() in CODE_EXTS}
        if paths:
            self.run("update-index", "--add", "--remove", "-z", "--stdin", env=env,
                     data="\0".join(sorted(paths)).encode("utf-8", "surrogateescape"))
        return self.run("write-tree", env=env)

    def changes(self, old, new):
        """Code files and lines that differ between two snapshots."""
        files = lines = 0
        out = self.run("diff", "--numstat", "--no-renames", old, new, env=self.env())
        for row in out.splitlines():
            parts = row.split("\t")
            if len(parts) == 3 and parts[0] != "-" and Path(parts[2]).suffix.lower() in CODE_EXTS:
                files += 1
                lines += int(parts[0]) + int(parts[1])
        return files, lines

    def mark(self, *keys):
        tree = self.snapshot()
        if tree:
            for key in keys:
                self.state[key] = tree
            self.save()

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(self.state))

    def log(self, what, **extra):
        row = {"at": datetime.datetime.now().isoformat(timespec="seconds"),
               "project": self.root.name, "event": what, **extra}
        with open(data_dir() / "log.jsonl", "a") as handle:
            handle.write(json.dumps(row) + "\n")


def facts(root):
    """What a session should know about the project, read from the project itself."""
    out = []
    try:
        scripts = json.loads((root / "package.json").read_text()).get("scripts") or {}
    except (OSError, ValueError, AttributeError):
        scripts = {}
    checks = ["npm run " + n for n in ("test", "typecheck", "check", "build")
              if n in scripts and "no test specified" not in str(scripts[n])]
    if (root / "Package.swift").exists():
        checks.append("swift test")
    if any(root.glob("*.xcodeproj")) or any(root.glob("*/*.xcodeproj")) or (root / "project.yml").exists():
        checks.append("xcodebuild")
    if (root / "Cargo.toml").exists():
        checks.append("cargo test")
    if (root / "go.mod").exists():
        checks.append("go test ./...")
    if (root / "pytest.ini").exists() or (root / "conftest.py").exists():
        checks.append("pytest")
    if checks:
        out.append("Checks available: " + ", ".join(checks) + ".")
    if (root / "manifest.json").exists() and (root / "versions.json").exists():
        out.append("This is an Obsidian plugin.")
    decisions = root / ".foundry" / "decisions.md"
    if decisions.exists():
        titles = re.findall(r"^## (.+)$", decisions.read_text(errors="replace"), re.M)[-12:]
        if titles:
            out.append("Settled decisions (.foundry/decisions.md; read before reopening one): "
                       + "; ".join(titles) + ".")
    if (root / ".foundry" / "release.md").exists():
        out.append("Release checks for this project are in .foundry/release.md.")
    return out


POLICY = """Foundry is active. It works in the background: don't announce it or ask the user to pick a tool.
- Wishes are proposals, not decisions. When the user floats a new feature, setting or direction ("I'd like to add", "I'm thinking about", "what if", "should we") without a spec, your first reply is foundry:challenge: no code until they answer. Just build when they say so ("yes", "build it", "go ahead"), hand you a spec or detailed notes, or ask for a fix or small tweak.
- Substantial change finished: use foundry:verify before calling it done. Small edits only need the project's checks.
- About to tag, publish, submit or migrate production: use foundry:release first.
Interrupt only for decisions that are the user's. Give one recommendation and one yes/no question."""


def session_start(event, s):
    if s.is_git and (event.get("source") in ("startup", "clear") or "seen" not in s.state):
        s.mark("seen", "checked")
    tidy(s)
    print("\n".join([POLICY, *facts(s.root)]))


def pre_bash(event, s):
    command = bare(str((event.get("tool_input") or {}).get("command", "")))
    if not RELEASE.search(command) or DRY_RUN.search(command):
        return
    head = s.run("rev-parse", "HEAD") or "none"
    if s.state.get("release") == head:
        s.log("release-continued")
        return
    s.state["release"] = head
    s.save()
    s.log("release-check")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason":
            "Foundry paused this release once so it can be checked. Run the foundry:release skill "
            "now, unless you already did for this commit. If it is ready and the user asked for this "
            "release, run the same command again and it will go through.",
    }}))


def post_bash(event, s):
    command = bare(str((event.get("tool_input") or {}).get("command", "")))
    if not s.is_git:
        return
    if MOVES.search(command):
        s.mark("seen", "checked")
    elif VERIFY.search(command):
        s.mark("seen")


def checker_start(event, s):
    if s.is_git:
        s.mark("seen", "checked")
        s.log("checker")


def stop(event, s):
    if event.get("stop_hook_active") or not s.is_git:
        return
    if any(t.get("status") == "running" and t.get("type") != "shell"
           for t in event.get("background_tasks") or []):
        return
    tree = s.snapshot()
    if not tree:
        return
    if "seen" not in s.state:
        s.state.update(seen=tree, checked=tree)
        s.save()
        return
    if tree == s.state.get("asked"):
        return
    files, lines = s.changes(s.state["checked"], tree)
    new_files, new_lines = s.changes(s.state["seen"], tree)
    large = lines >= LARGE_LINES or files >= LARGE_FILES
    if large:
        reason = (
            "Foundry: {} lines of code changed (files: {}) with no independent check. If this work is "
            "finished, run the foundry:verify skill before reporting it done."
        ).format(lines, files)
    elif new_lines >= SMALL_LINES:
        reason = (
            "Foundry: {} lines of code changed since the last passing test or build. Run the project's "
            "checks, or exercise the change directly if it has none."
        ).format(new_lines)
    else:
        return
    # Ask once. Later questions are about work done after this point.
    s.state.update(asked=tree, seen=tree, checked=tree)
    s.save()
    s.log("verify-asked", size="large" if large else "medium")
    print(json.dumps({"decision": "block", "reason": reason + (
        " If it is unfinished and you are waiting on the user, or this doesn't apply, skip it and end "
        "with your answer. The user may only read your last message, so make it complete: repeat what you "
        "built and what they need to know, with the check's result included. Don't mention this reminder.")}))


def tidy(s):
    cutoff = datetime.datetime.now().timestamp() - STATE_DAYS * 86400
    for old in (data_dir() / "sessions").glob("*"):
        if old != s.dir and old.stat().st_mtime < cutoff:
            import shutil
            shutil.rmtree(old, ignore_errors=True)


def stats():
    counts = {}
    for log in Path(os.path.expanduser("~/.claude/plugins/data")).glob("foundry*/log.jsonl"):
        for line in log.read_text().splitlines():
            row = json.loads(line)
            key = (row["project"], row["event"])
            counts[key] = counts.get(key, 0) + 1
    if not counts:
        print("No Foundry activity recorded yet.")
    for (project, what), n in sorted(counts.items()):
        print("{:24} {:20} {}".format(project, what, n))


HOOKS = {"session-start": session_start, "pre-bash": pre_bash, "post-bash": post_bash,
         "checker-start": checker_start, "stop": stop}


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    if name == "stats":
        return stats()
    event = json.load(sys.stdin)
    session = Session(event)
    if os.environ.get("FOUNDRY_OFF") or (session.root / ".foundry" / "off").exists():
        return
    HOOKS[name](event, session)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # fail open, always
        print("foundry: {}".format(error), file=sys.stderr)
    sys.exit(0)
