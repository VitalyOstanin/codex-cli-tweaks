import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from uuid import uuid4


SCRIPT = Path(__file__).with_name("statusline.sh")


def git(directory, *args):
    subprocess.run(["git", "-C", str(directory), *args], check=True, capture_output=True)


def completed(kind, **fields):
    return {
        "type": "event_msg",
        "payload": {"type": "item_completed", "item": {
            "type": kind, "status": "completed", **fields,
        }},
    }


class ActiveProjectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repos = {}
        for name in ("workspace", "alpha repo", "beta"):
            directory = self.root / name
            directory.mkdir()
            git(directory, "init", "-b", name.replace(" ", "-") + "-main")
            git(directory, "remote", "add", "origin",
                "https://github.com/example/" + name.replace(" ", "-") + ".git")
            (directory / "source.py").write_text("print('sample')\n")
            self.repos[name] = directory
        self.cwd = self.repos["workspace"]
        self.session = str(uuid4())
        day = self.root / "sessions/2026/01/01"
        day.mkdir(parents=True)
        self.history = day / f"rollout-test-{self.session}.jsonl"
        self.env = dict(os.environ, CODEX_HOME=str(self.root),
                        CODEX_STATUSLINE_GIT_CACHE=str(self.root / "git.json"))

    def append(self, item):
        with self.history.open("a") as history:
            history.write(json.dumps(item) + "\n")

    def footer(self, session=None):
        state = {
            "app": {"width": 134},
            "thread": {"id": session or self.session, "workspace": {"cwd": str(self.cwd)}},
            "config": {"statusline_items": ["current-dir", "git-branch", "branch-changes"]},
        }
        return subprocess.check_output(["/bin/sh", str(SCRIPT)], input=json.dumps(state),
                                       env=self.env, text=True, timeout=2)

    def expect(self, name, session=None):
        result = self.footer(session)
        slug = name.replace(" ", "-")
        for value in (name, slug + "-main", "https://github.com/example/" + slug, "dirty"):
            self.assertIn(value, result)

    def test_reads_commands_file_changes_and_isolation(self):
        self.expect("workspace")

        self.append(completed("CommandExecution", cwd=self.cwd.as_uri(), exit_code=0,
                              parsed_cmd=[{"type": "read", "path":
                                           str(self.repos["alpha repo"] / "source.py")}]))
        self.expect("alpha repo")
        self.append(completed("CommandExecution", cwd=self.repos["beta"].as_uri(),
                              exit_code=1, parsed_cmd=[]))
        self.expect("alpha repo")
        self.append(completed("FileChange", changes={str(self.repos["beta"] / "source.py"): {}}))
        self.expect("beta")
        self.expect("workspace", str(uuid4()))
        self.expect("beta")
        rules = self.cwd / "AGENTS.md"
        rules.touch()
        self.append(completed("CommandExecution", cwd=self.cwd.as_uri(), exit_code=0,
                              parsed_cmd=[{"type": "read", "path": str(rules)}]))
        self.expect("beta")
        self.append(completed("CommandExecution", cwd=self.cwd.as_uri(), exit_code=0,
                              parsed_cmd=[{"type": "unknown", "cmd": "git status --short"}]))
        self.expect("workspace")

    def test_explicit_git_directory_and_removed_checkout(self):
        project = self.repos["alpha repo"]
        self.append(completed("CommandExecution", cwd=self.cwd.as_uri(), exit_code=0,
                              parsed_cmd=[{"type": "unknown", "cmd":
                                           f'git -C "{project}" status --short'}]))
        self.expect("alpha repo")
        shutil.rmtree(project / ".git")
        self.expect("workspace")


if __name__ == "__main__":
    unittest.main()
