"""Exercise the CCT status-line example with synthetic inputs on the host OS."""

import json
import platform
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def request(method, **params):
    return {"jsonrpc": "2.0", "id": method, "method": method, "params": params}


def main():
    example = Path(sys.argv[1]).resolve()
    with TemporaryDirectory(prefix="cct-statusline-") as temporary:
        project = Path(temporary) / "demo project café"
        project.mkdir()
        for args in (("init", "-q", "-b", "portability"),
                     ("remote", "add", "origin", "git@github.com:example/demo.git")):
            subprocess.run(["git", "-C", str(project), *args], check=True, timeout=5)
        state = {
            "app": {"width": 120, "statusline_actions": ["toggle_tasks"]},
            "thread": {
                "id": "demo", "name": "Release checklist",
                "workspace": {"cwd": str(project)},
                "task_progress": {"completed": 1, "total": 3},
            },
            "config": {"statusline_items": ["thread-name", "current-dir", "git-branch", "task-progress"]},
        }
        read_request = request(
            "resources/read", uri="ui://personal-statusline/footer",
            _meta={"com.openai/codex-statusline-state": state},
        )
        requests = [request("initialize"), read_request, read_request, read_request]
        result = subprocess.run(
            [sys.executable, "-u", str(example / "statusline-provider.py")],
            input=("\n".join(map(json.dumps, requests)) + "\n").encode(),
            capture_output=True, check=True, timeout=10,
        )
        hello, *reads = (json.loads(line) for line in result.stdout.splitlines())
        assert len(reads) == 3, result
        assert hello["result"]["serverInfo"]["name"] == "personal-statusline", hello
        trees = [json.loads(read["result"]["contents"][0]["text"]) for read in reads]
        if trees[-1] is None:
            renderer = subprocess.run(
                ["/bin/sh", str(example / "statusline.sh")], input=json.dumps(state).encode(),
                capture_output=True, timeout=5,
            )
            raise RuntimeError(f"{result.stderr.decode(errors='replace').strip()}; "
                               f"direct formatter exit={renderer.returncode}: "
                               f"{renderer.stderr.decode(errors='replace').strip()}")
        print(f"MCP rendered {sum(tree is not None for tree in trees)}/{len(trees)} refreshes")
        rendered = json.dumps(trees[-1], ensure_ascii=False)
        for token in ("Release checklist", "demo project café", "portability",
                      "Tasks 1/3", "toggle_tasks", "https://github.com/example/demo"):
            assert token in rendered, (token, rendered)
        print(f"PASS {platform.system()} {platform.machine()}: MCP, Git remote, Unicode path and task action")


if __name__ == "__main__":
    main()
