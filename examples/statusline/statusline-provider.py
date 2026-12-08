"""Expose the adjacent statusline.sh as a Codex MCP status line provider."""

import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time


SCRIPT = Path(__file__).resolve().with_name("statusline.sh")
SCRIPT_TIMEOUT = 0.65
RESET_REFRESH_SECONDS = 300
RESET_READ_TIMEOUT = 8
RESET_GENERATION_FILE = "statusline-reset-generation"
URI = "ui://personal-statusline/footer"
STATE_KEY = "com.openai/codex-statusline-state"
TOOL = {
    "name": "statusline",
    "title": "Personal statusline",
    "description": "Show the current session in the Codex footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}},
}


def read_reset_credits():
    requests = (
        {"id": 1, "method": "initialize", "params": {
            "clientInfo": {"name": "personal-statusline", "version": "1.0"},
        }},
        {"method": "initialized"},
        {"id": 2, "method": "account/rateLimits/read"},
    )
    with subprocess.Popen(
        ["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as client, selectors.DefaultSelector() as selector:
        try:
            client.stdin.write(("".join(json.dumps(request) + "\n" for request in requests)).encode())
            client.stdin.flush()
            selector.register(client.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + RESET_READ_TIMEOUT
            buffer = b""
            while selector.select(max(0, deadline - time.monotonic())):
                chunk = os.read(client.stdout.fileno(), 65536)
                if not chunk:
                    break
                *lines, buffer = (buffer + chunk).split(b"\n")
                for line in lines:
                    response = json.loads(line)
                    if response.get("id") == 2:
                        return response.get("result", {}).get("rateLimitResetCredits")
                if time.monotonic() >= deadline:
                    break
        finally:
            client.kill()
    return None


class Provider:
    def __init__(self, cache_dir):
        self.script_env = dict(os.environ, CODEX_STATUSLINE_GIT_CACHE=str(Path(cache_dir) / "git.json"))
        self.thread_id = None
        self.last_tree = None
        self.script_failed = False
        codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
        self.reset_generation_file = codex_home / RESET_GENERATION_FILE
        self.reset_generation = None
        self.reset_sample = (None, None, 0)
        self.reset_refresh = None

    def refresh_reset_summary(self, generation):
        try:
            summary = read_reset_credits()
        except (OSError, ValueError):
            summary = None
        self.reset_sample = (generation, summary, time.monotonic() + RESET_REFRESH_SECONDS)

    def fallback_reset_summary(self):
        try:
            generation = self.reset_generation_file.read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            generation = ""
        if generation and generation != self.reset_generation:
            self.reset_generation = generation
            self.last_tree = None

        sample_generation, summary, refresh_after = self.reset_sample
        invalidated = sample_generation != self.reset_generation
        if (invalidated or time.monotonic() >= refresh_after) and (
            self.reset_refresh is None or not self.reset_refresh.is_alive()
        ):
            self.reset_refresh = Thread(
                target=self.refresh_reset_summary, args=(self.reset_generation,), daemon=True,
            )
            self.reset_refresh.start()
        return None if invalidated else summary

    def render(self, state):
        account = state.get("account", {})
        items = state.get("config", {}).get("statusline_items", ("weekly-limit",))
        if ("weekly-limit" in items and "reset_credit_summary" not in account
                and any(snapshot.get("limit_id") == "codex" for snapshot in account.get("rate_limits", []))):
            state = {**state, "account": {**account, "reset_credit_summary": self.fallback_reset_summary()}}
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
