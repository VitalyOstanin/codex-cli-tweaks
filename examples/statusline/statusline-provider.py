"""Expose the adjacent statusline.sh as a Codex MCP status line provider."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


SCRIPT = Path(__file__).resolve().with_name("statusline.sh")
SCRIPT_TIMEOUT = 0.65
URI = "ui://personal-statusline/footer"
STATE_KEY = "com.openai/codex-statusline-state"
TOOL = {
    "name": "statusline",
    "title": "Personal statusline",
    "description": "Show the current session in the Codex footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}},
}


class Provider:
    def __init__(self, cache_dir):
        self.script_env = dict(os.environ, CODEX_STATUSLINE_GIT_CACHE=str(Path(cache_dir) / "git.json"))
        self.thread_id = None
        self.last_tree = None
        self.script_failed = False

    def render(self, state):
        thread_id = state.get("thread", {}).get("id")
        if thread_id != self.thread_id:
            self.thread_id = thread_id
            self.last_tree = None

        try:
            result = subprocess.run(
                ["/bin/sh", str(SCRIPT)],
                input=json.dumps(state, ensure_ascii=False).encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=self.script_env,
                timeout=SCRIPT_TIMEOUT,
                check=True,
            )
            tree = json.loads(result.stdout)
            if tree is not None and not isinstance(tree, str):
                if not isinstance(tree, dict) or not isinstance(tree.get("type"), str):
                    raise ValueError("invalid UI tree root")
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            if not self.script_failed:
                print(f"statusline.sh: {type(error).__name__}", file=sys.stderr, flush=True)
            self.script_failed = True
            return self.last_tree if thread_id else None

        self.script_failed = False
        self.last_tree = tree
        return tree

    def respond(self, method, params):
        if method == "initialize":
            return {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "personal-statusline", "version": "1.0"},
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [TOOL]}
        if method == "tools/call" and params.get("name") == TOOL["name"]:
            return {"content": [{"type": "text", "text": f"The statusline resource is {URI}."}]}
        if method == "resources/list":
            return {"resources": [{"name": "footer", "uri": URI, "mimeType": "application/json"}]}
        if method == "resources/templates/list":
            return {"resourceTemplates": []}
        if method == "resources/read" and params.get("uri") == URI:
            state = params.get("_meta", {}).get(STATE_KEY, {})
            return {
                "contents": [{"uri": URI, "mimeType": "application/json", "text": json.dumps(self.render(state))}]
            }
        if method in {"tools/call", "resources/read"}:
            raise ValueError("unknown tool or resource")
        raise KeyError(method)


def serve(provider):
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(request.get("method"), str):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = provider.respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (AttributeError, TypeError, ValueError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="codex-statusline-") as cache_dir:
        serve(Provider(cache_dir))
