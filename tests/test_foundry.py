"""Runs the hooks the way Claude Code does: JSON on stdin, in a throwaway repo."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "foundry.py"
sys.path.insert(0, str(SCRIPT.parent))
import foundry  # noqa: E402


class Hooks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.write("app.py", 5)
        self.git("add", ".")
        self.git("commit", "-qm", "start")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t",
                        *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def write(self, name, lines, text="x"):
        (self.repo / name).write_text("".join("{}{} = 1\n".format(text, i) for i in range(lines)))

    def hook(self, name, **event):
        env = dict(os.environ, CLAUDE_PLUGIN_DATA=str(Path(self.tmp.name) / "data"),
                   CLAUDE_PROJECT_DIR=str(self.repo))
        env.pop("FOUNDRY_OFF", None)
        done = subprocess.run([sys.executable, str(SCRIPT), name], env=env, text=True,
                              input=json.dumps(dict(session_id="s1", cwd=str(self.repo), **event)),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout

    def bash(self, name, command):
        return self.hook(name, tool_input={"command": command})

    def start(self):
        return self.hook("session-start", source="startup")

    def test_no_change_is_silent(self):
        self.start()
        self.assertEqual(self.hook("stop"), "")

    def test_work_from_before_the_session_is_ignored(self):
        self.write("old.py", 200)
        self.start()
        self.assertEqual(self.hook("stop"), "")

    def test_small_and_docs_changes_are_silent(self):
        self.start()
        self.write("app.py", 9)
        (self.repo / "notes.md").write_text("word\n" * 500)
        self.assertEqual(self.hook("stop"), "")

    def test_medium_change_wants_checks_and_asks_once(self):
        self.start()
        self.write("new.py", 30)
        self.assertIn("passing test", json.loads(self.hook("stop"))["reason"])
        self.assertEqual(self.hook("stop"), "")

    def test_medium_change_with_passing_tests_is_silent(self):
        self.start()
        self.write("new.py", 30)
        self.bash("post-bash", "npm test")
        self.assertEqual(self.hook("stop"), "")

    def test_large_change_wants_checker_even_when_committed_and_tested(self):
        self.start()
        self.write("new.py", 200)
        self.bash("post-bash", "npm test")
        self.git("add", ".")
        self.git("commit", "-qm", "big")
        self.assertIn("foundry:verify", json.loads(self.hook("stop"))["reason"])

    def test_checker_satisfies_large_change(self):
        self.start()
        self.write("new.py", 200)
        self.hook("checker-start", agent_type="foundry:checker")
        self.assertEqual(self.hook("stop"), "")

    def test_small_steps_add_up(self):
        self.start()
        self.write("new.py", 6)
        self.assertEqual(self.hook("stop"), "")
        self.write("new.py", 14)
        self.assertIn("14 lines", self.hook("stop"))

    def test_never_loops_and_waits_for_background_agents(self):
        self.start()
        self.write("new.py", 200)
        self.assertEqual(self.hook("stop", stop_hook_active=True), "")
        busy = [{"type": "subagent", "status": "running"}]
        self.assertEqual(self.hook("stop", background_tasks=busy), "")
        self.assertNotEqual(self.hook("stop"), "")

    def test_compaction_keeps_the_baseline(self):
        self.start()
        self.write("new.py", 200)
        self.hook("session-start", source="compact")
        self.assertNotEqual(self.hook("stop"), "")

    def test_pulled_code_is_not_claudes(self):
        self.start()
        self.write("new.py", 200)
        self.bash("post-bash", "git pull")
        self.assertEqual(self.hook("stop"), "")

    def test_project_repo_is_untouched(self):
        self.start()
        self.write("new.py", 30)
        objects = sorted(str(p) for p in (self.repo / ".git" / "objects").rglob("*"))
        index = (self.repo / ".git" / "index").read_bytes()
        self.hook("stop")
        self.assertEqual(objects, sorted(str(p) for p in (self.repo / ".git" / "objects").rglob("*")))
        self.assertEqual(index, (self.repo / ".git" / "index").read_bytes())

    def test_release_pauses_once_per_commit(self):
        self.assertIn('"deny"', self.bash("pre-bash", "git push origin 0.7.0"))
        self.assertEqual(self.bash("pre-bash", "git push origin 0.7.0"), "")
        self.write("app.py", 8)
        self.git("commit", "-qam", "more")
        self.assertIn('"deny"', self.bash("pre-bash", "gh release create 0.7.1"))

    def test_off_switch(self):
        (self.repo / ".foundry").mkdir()
        (self.repo / ".foundry" / "off").touch()
        self.assertEqual(self.start(), "")
        self.assertEqual(self.bash("pre-bash", "npm publish"), "")

    def test_folder_without_git(self):
        subprocess.run(["rm", "-rf", str(self.repo / ".git")], check=True)
        self.assertIn("Foundry is active", self.start())
        self.write("new.py", 200)
        self.assertEqual(self.hook("stop"), "")

    def test_briefing_reads_the_project(self):
        (self.repo / "package.json").write_text('{"scripts": {"test": "vitest", "build": "x"}}')
        (self.repo / ".foundry").mkdir()
        (self.repo / ".foundry" / "decisions.md").write_text("## 2026-12-01: No custom keys\nDecided: no\n")
        out = self.start()
        self.assertIn("npm run test, npm run build", out)
        self.assertIn("No custom keys", out)


class Patterns(unittest.TestCase):
    def check(self, pattern, yes, no):
        for c in yes:
            self.assertTrue(pattern.search(foundry.bare(c)), c)
        for c in no:
            self.assertFalse(pattern.search(foundry.bare(c)), c)

    def test_release(self):
        self.check(foundry.RELEASE, [
            "git push origin 0.7.0", "git push origin v1.2.3", "git push --tags", 'git push origin "0.6.1"',
            "git -C ~/x push --follow-tags", "npm run build && npm publish", "gh release create 1.0.0 main.js",
            "npx supabase db push", "vercel deploy --prod", "git push origin main && git push origin 2.0.0",
        ], [
            "git push", "git push origin main", "git push -u origin release-notes", "git tag -l", "gh release list",
            'git commit -m "npm publish; git push --tags"', "grep -r 'npm publish' .", "vercel ls", "echo npm publish",
            "git commit -F - <<'EOF'\nnpm publish\nEOF",
        ])

    def test_verify(self):
        self.check(foundry.VERIFY, [
            "npm test", "npm run build 2>&1 | tail", "cd x && npx vitest run", "xcodebuild -scheme R build",
            "CI=1 npm test", "python3 -m pytest", "swift test", "npx tsc --noEmit", "node test/run.mjs",
        ], ["npm install", "git status", "cat test.py", 'echo "npm test"'])

    def test_moves(self):
        self.check(foundry.MOVES, ["git pull", "git checkout main", "git merge x"],
                   ["git checkout -b new", "git switch -c new", "git checkout -- a.py", "git commit -m x"])


if __name__ == "__main__":
    unittest.main()
